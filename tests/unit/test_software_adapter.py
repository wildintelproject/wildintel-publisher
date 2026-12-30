"""Unit tests for services.software_adapter.SoftwareAdapter — proves the
ProductAdapter abstraction works for a git-cloned software application, the
same way test_yolo_adapter.py proves it for a YOLO dataset."""
import json
import subprocess
import zipfile
from pathlib import Path

import jinja2
import pytest
import yaml

from wildintel_publisher.modules.products.infrastructure.software_adapter import published_files
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.entrypoints import wiring  # noqa: F401 — registers the software adapter

DEFAULT_CITATION_CFF = {
    "cff-version": "1.2.0", "title": "my-app", "version": "2.1.0",
    "authors": [{"given-names": "Jane", "family-names": "Doe"}],
}


def _adapter():
    return product.get_adapter(product.SOFTWARE)

def _write_repo(root: Path, *, citation_cff: dict | None = None, with_git_dir: bool = True) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    if with_git_dir:
        (root / ".git").mkdir()
    (root / "main.py").write_text("print('hello')\n", encoding="utf-8")
    if citation_cff is not None:
        (root / "CITATION.cff").write_text(yaml.safe_dump(citation_cff), encoding="utf-8")
    return root


def _init_real_git_repo(root: Path, *, remote_url: str | None = None, citation_cff: dict | None = DEFAULT_CITATION_CFF) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "main.py").write_text("print('hello')\n", encoding="utf-8")
    if citation_cff is not None:
        (root / "CITATION.cff").write_text(yaml.safe_dump(citation_cff), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    if remote_url:
        subprocess.run(["git", "remote", "add", "origin", remote_url], cwd=root, check=True)
    return root


def test_validate_passes_when_git_dir_and_citation_cff_present(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    _adapter().validate(root)  # must not raise


def test_validate_accepts_a_folder_with_no_git_history(tmp_path):
    # A folder or a zip given as source has no .git: its snapshot is the version.
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF, with_git_dir=False)
    _adapter().validate(root)


def test_validate_fails_when_citation_cff_missing(tmp_path):
    root = _write_repo(tmp_path / "repo")
    with pytest.raises(RuntimeError, match="CITATION.cff"):
        _adapter().validate(root)


def test_extract_metadata_reads_citation_cff(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff={
        "cff-version": "1.2.0", "title": "my-app", "abstract": "A test app.", "version": "2.1.0",
        "license": "MIT", "authors": [{"given-names": "Jane", "family-names": "Doe", "affiliation": "Acme"}],
        "repository-code": "https://example.org/my-app",
    })

    metadata = _adapter().extract_metadata(root)

    assert metadata["title"] == "my-app"
    assert metadata["description"] == "A test app."
    assert metadata["version"] == "2.1.0"
    assert metadata["license"] == {"id": "MIT", "name": "MIT", "url": ""}
    assert metadata["authors"] == [{"name": "Jane Doe", "affiliation": "Acme"}]
    assert metadata["homepage"] == "https://example.org/my-app"


def test_extract_metadata_reads_an_entity_author(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff={
        "cff-version": "1.2.0", "title": "my-app",
        "authors": [{"name": "Acme Corp"}],
    })

    metadata = _adapter().extract_metadata(root)

    assert metadata["authors"] == [{"name": "Acme Corp", "affiliation": ""}]


def test_extract_metadata_falls_back_to_url_when_no_repository_code(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff={
        "cff-version": "1.2.0", "title": "my-app", "url": "https://example.org/my-app",
    })

    metadata = _adapter().extract_metadata(root)

    assert metadata["homepage"] == "https://example.org/my-app"


def test_extract_metadata_returns_none_for_fields_citation_cff_does_not_provide(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff={"cff-version": "1.2.0"})
    metadata = _adapter().extract_metadata(root)

    assert metadata["title"] is None
    assert metadata["description"] is None
    assert metadata["version"] is None
    assert metadata["license"] is None
    assert metadata["authors"] == []


def test_extract_metadata_falls_back_to_git_remote_for_homepage(tmp_path):
    root = _init_real_git_repo(
        tmp_path / "repo", remote_url="https://github.com/user/repo.git",
        citation_cff={"cff-version": "1.2.0", "title": "my-app"},
    )

    metadata = _adapter().extract_metadata(root)

    assert metadata["homepage"] == "https://github.com/user/repo.git"


def test_prepare_copies_everything_except_git_dir(tmp_path):
    input_dir = _write_repo(tmp_path / "input", citation_cff=DEFAULT_CITATION_CFF)
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    _adapter().prepare(input_dir, output_dir, mirror=True, image_timeout=60)

    assert (output_dir / "main.py").is_file()
    assert not (output_dir / ".git").exists()


def test_prepare_copies_nothing_when_mirror_is_false(tmp_path):
    # "Link"/reference-only mode (see zenodo.py/b2share.py's write_readme):
    # no source code copied — just the generically-generated README.md/
    # CITATION.cff/LICENSE/checksums, written afterwards by
    # prepare_<repo>_export on top of whatever this leaves in output_dir.
    input_dir = _write_repo(tmp_path / "input", citation_cff=DEFAULT_CITATION_CFF)
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    _adapter().prepare(input_dir, output_dir, mirror=False, image_timeout=60)

    assert list(output_dir.iterdir()) == []


def test_checkout_release_noops_when_version_is_none(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    result = _adapter().checkout_release(root, version=None)  # must not raise, no git command run
    assert result is None


def test_checkout_release_delegates_to_git_source(tmp_path, monkeypatch):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    calls = []
    monkeypatch.setattr(
        "wildintel_publisher.modules.sources.infrastructure.git_source.checkout_matching_tag",
        lambda repo_dir, version, **kwargs: calls.append((repo_dir, version)) or "v1.0.0",
    )

    result = _adapter().checkout_release(root, version="1.0.0")

    assert calls == [(root, "1.0.0")]
    assert result == "v1.0.0"


def test_checkout_release_does_not_raise_when_no_tag_matches(tmp_path, monkeypatch):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    monkeypatch.setattr(
        "wildintel_publisher.modules.sources.infrastructure.git_source.checkout_matching_tag",
        lambda repo_dir, version, **kwargs: None,
    )

    result = _adapter().checkout_release(root, version="9.9.9")  # must not raise

    assert result is None


def test_prepare_preserves_the_source_citation_cff_under_a_source_prefix(tmp_path):
    # CITATION.cff is one of product.GENERATED_FILENAMES — the pipeline
    # writes its own citation-focused version, so the repo's own copy (the
    # one extract_metadata just read from) must survive under a SOURCE_
    # prefix rather than being silently overwritten.
    input_dir = _write_repo(tmp_path / "input", citation_cff=DEFAULT_CITATION_CFF)
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    _adapter().prepare(input_dir, output_dir, mirror=True, image_timeout=60)

    assert (output_dir / "SOURCE_CITATION.cff").is_file()
    assert not (output_dir / "CITATION.cff").exists()  # left free for prepare_<repo>_export's own generated one


def test_prepare_preserves_the_source_readme_under_a_source_prefix(tmp_path):
    input_dir = _write_repo(tmp_path / "input", citation_cff=DEFAULT_CITATION_CFF)
    (input_dir / "README.md").write_text("# My project\nOwn docs.", encoding="utf-8")
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    _adapter().prepare(input_dir, output_dir, mirror=True, image_timeout=60)

    assert (output_dir / "SOURCE_README.md").read_text(encoding="utf-8") == "# My project\nOwn docs."
    assert not (output_dir / "README.md").exists()  # left free for prepare_<repo>_export's own generated one


def test_prepare_never_copies_metadata_json_itself(tmp_path):
    # metadata.json is pipeline bookkeeping (copied into output_dir
    # separately and generically by prepare_<repo>_export's own
    # product.copy_metadata_json) — not "the product's own files" prepare()
    # is responsible for, unlike README.md/LICENSE/CITATION.cff.
    input_dir = _write_repo(tmp_path / "input", citation_cff=DEFAULT_CITATION_CFF)
    (input_dir / "metadata.json").write_text(json.dumps({"product_type": "software", "publish_history": []}), encoding="utf-8")
    output_dir = tmp_path / "output"
    output_dir.mkdir()

    _adapter().prepare(input_dir, output_dir, mirror=True, image_timeout=60)

    assert not (output_dir / "metadata.json").exists()
    assert not (output_dir / "SOURCE_metadata.json").exists()


def test_generate_metadata_json_preserves_a_foreign_metadata_json(tmp_path):
    # A cloned repo could plausibly have its own metadata.json for entirely
    # unrelated reasons — generate_metadata_json must not silently destroy
    # it (see product._preserve_foreign_metadata_json).
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    (root / "metadata.json").write_text(json.dumps({"unrelated": "data"}), encoding="utf-8")

    product.generate_metadata_json(product.SOFTWARE, root)

    preserved = json.loads((root / "SOURCE_metadata.json").read_text(encoding="utf-8"))
    assert preserved == {"unrelated": "data"}
    on_disk = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    assert on_disk["product_type"] == "software"


def test_generate_metadata_json_is_idempotent_and_does_not_rename_its_own_file(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)

    product.generate_metadata_json(product.SOFTWARE, root)
    product.generate_metadata_json(product.SOFTWARE, root)  # regenerate, e.g. re-picking the same directory

    assert not (root / "SOURCE_metadata.json").exists()


def test_full_pipeline_preserves_a_foreign_metadata_json_through_prepare(tmp_path):
    """End-to-end: generate_metadata_json (preserves the foreign file) then
    prepare() + copy_metadata_json (what prepare_<repo>_export actually
    does) — proves the two fixes work together without reintroducing the
    collision one level deeper, in output_dir."""
    input_dir = _write_repo(tmp_path / "input", citation_cff=DEFAULT_CITATION_CFF)
    (input_dir / "metadata.json").write_text(json.dumps({"unrelated": "data"}), encoding="utf-8")

    product.generate_metadata_json(product.SOFTWARE, input_dir)

    output_dir = tmp_path / "output"
    output_dir.mkdir()
    _adapter().prepare(input_dir, output_dir, mirror=True, image_timeout=60)
    product.copy_metadata_json(input_dir, output_dir)

    assert json.loads((output_dir / "SOURCE_metadata.json").read_text(encoding="utf-8")) == {"unrelated": "data"}
    assert json.loads((output_dir / "metadata.json").read_text(encoding="utf-8"))["product_type"] == "software"


def test_extract_core_files_copies_loose_files(tmp_path):
    output_dir = _write_repo(tmp_path / "output", citation_cff=DEFAULT_CITATION_CFF)
    (output_dir / "README.md").write_text("citation readme", encoding="utf-8")
    target_dir = tmp_path / "target"

    _adapter().extract_core_files(output_dir, target_dir)

    assert (target_dir / "main.py").is_file()
    assert not (target_dir / "README.md").exists()


def test_extract_core_files_falls_back_to_zip_when_self_contained(tmp_path):
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    zip_path = output_dir / "software-local.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("main.py", "print('hi')")
    (output_dir / "README.md").write_text("citation readme", encoding="utf-8")
    target_dir = tmp_path / "target"

    _adapter().extract_core_files(output_dir, target_dir)

    assert (target_dir / "main.py").read_text(encoding="utf-8") == "print('hi')"
    assert not (target_dir / "README.md").exists()


def test_link_media_to_hfh_is_a_no_op(tmp_path):
    output_dir = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    assert _adapter().link_media_to_hfh(output_dir, "alice/dataset") == 0


def test_bundle_local_zip_reads_input_dir_and_keeps_real_file_names(tmp_path):
    # Reads directly from input_dir (the untouched clone) — unlike
    # prepare()'s own copy, there's no SOURCE_ rename here: the repo's own
    # README.md/CITATION.cff end up in the zip under their real names, since
    # nothing at those same names is ever generated inside input_dir itself.
    input_dir = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    (input_dir / "README.md").write_text("# hi", encoding="utf-8")
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    zip_path = output_dir / "software-local.zip"

    _adapter().bundle_local_zip(input_dir, output_dir, zip_path, embed_images=True)

    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    assert "main.py" in names
    assert "README.md" in names
    assert "CITATION.cff" in names


def test_bundle_local_zip_excludes_git_dir_and_metadata_json(tmp_path):
    input_dir = _init_real_git_repo(tmp_path / "repo")
    (input_dir / "metadata.json").write_text("{}", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=input_dir, check=True)
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    zip_path = output_dir / "software-local.zip"

    _adapter().bundle_local_zip(input_dir, output_dir, zip_path, embed_images=True)

    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    assert "main.py" in names
    assert not any(name.startswith(".git/") for name in names)
    assert "metadata.json" not in names
    assert "metadata.json" not in names


def test_readme_context_has_no_technical_data_when_there_is_none(tmp_path):
    output_dir = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF)
    context = _adapter().readme_context(output_dir)
    assert context["documentation_files"] == ["codemeta.json"]
    assert not context["programming_languages"] and not context["operating_systems"] and not context["requirements"]
    assert context["documentation_url"] is None


def test_generate_metadata_json_writes_product_type_and_history(tmp_path):
    """End-to-end through services.product, not just the adapter directly —
    proves SoftwareAdapter is properly registered and reachable via
    product.get_adapter/generate_metadata_json."""
    root = _write_repo(tmp_path / "repo", citation_cff={
        "cff-version": "1.2.0", "title": "my-app", "abstract": "A test app.", "version": "1.0",
        "license": "MIT", "authors": [{"given-names": "Jane", "family-names": "Doe"}],
    })

    result = product.generate_metadata_json(product.SOFTWARE, root)

    assert result["product_type"] == "software"
    assert result["title"] == "my-app"
    assert result["publish_history"] == []
    # Reporting-only — never part of metadata.json's own schema (see
    # ProductAdapter.checkout_release) — _write_repo's ".git" isn't a real
    # git repository, so there's no tag to actually check out here.
    assert result["checked_out_tag"] is None

    on_disk = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    assert on_disk == {k: v for k, v in result.items() if k != "checked_out_tag"}


def test_the_metadata_json_kept_aside_is_the_one_of_the_release(tmp_path):
    source = _init_real_git_repo(tmp_path / "source")

    def commit(message: str) -> None:
        for args in (["add", "."], ["-c", "user.name=Test", "-c", "user.email=test@test.com", "commit", "-qm", message]):
            subprocess.run(["git", *args], cwd=source, check=True, capture_output=True)

    (source / "metadata.json").write_text('{"of": "the release"}', encoding="utf-8")
    commit("release")
    subprocess.run(["git", "tag", "2.1.0"], cwd=source, check=True)
    (source / "metadata.json").write_text('{"of": "later work"}', encoding="utf-8")
    commit("later work")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--depth", "1", source.as_uri(), str(clone)], check=True)

    result = product.generate_metadata_json(product.SOFTWARE, clone)

    assert result["checked_out_tag"] == "2.1.0"
    kept = sorted(path.name for path in clone.glob("SOURCE_*metadata.json"))
    assert kept == ["SOURCE_metadata.json"]
    assert json.loads((clone / "SOURCE_metadata.json").read_text(encoding="utf-8")) == {"of": "the release"}


def _zipped(root, tmp_path):
    _adapter().bundle_local_zip(root, tmp_path, tmp_path / "software.zip", embed_images=True)
    with zipfile.ZipFile(tmp_path / "software.zip") as zf:
        return zf.namelist()


def test_only_what_git_follows_is_published(tmp_path):
    root = _init_real_git_repo(tmp_path / "repo")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    (root / ".env").write_text("TOKEN=secret", encoding="utf-8")
    (root / "notes.txt").write_text("mine", encoding="utf-8")

    assert _zipped(root, tmp_path) == ["CITATION.cff", "main.py"]
    (tmp_path / "out_dir").mkdir()
    _adapter().prepare(root, tmp_path / "out_dir", mirror=True, image_timeout=1)
    assert not (tmp_path / "out_dir" / ".env").exists()


def test_a_folder_with_no_git_history_leaves_its_secrets_out(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF, with_git_dir=False)
    (root / ".env").write_text("TOKEN=secret", encoding="utf-8")
    (root / ".env.example").write_text("TOKEN=", encoding="utf-8")
    (root / "sub").mkdir()
    (root / "sub" / "server.key").write_text("key", encoding="utf-8")

    assert _zipped(root, tmp_path) == [".env.example", "CITATION.cff", "main.py"]


@pytest.mark.parametrize("target", ["outside.txt", "repo/.env"])
def test_a_link_to_something_not_published_is_refused(tmp_path, target):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF, with_git_dir=False)
    (tmp_path / target).write_text("private", encoding="utf-8")
    (root / "link.txt").symlink_to(tmp_path / target)

    with pytest.raises(RuntimeError, match="not published"):
        _zipped(root, tmp_path)


def test_a_link_to_a_published_file_is_followed(tmp_path):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF, with_git_dir=False)
    (root / "link.py").symlink_to("main.py")

    assert _zipped(root, tmp_path) == ["CITATION.cff", "link.py", "main.py"]


@pytest.mark.parametrize("name", ["CITATION.cff", "software.yaml"])
def test_a_version_is_read_as_written(tmp_path, name):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF, with_git_dir=False)
    text = "version: 1.10\n" if name == "software.yaml" else "title: T\nversion: 1.10\n"
    (root / name).write_text(text, encoding="utf-8")

    assert _adapter().extract_metadata(root)["version"] == "1.10"


@pytest.mark.parametrize("name", ["CITATION.cff", "software.yaml"])
def test_a_file_that_is_not_utf8_is_named(tmp_path, name):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF, with_git_dir=False)
    (root / name).write_bytes("title: Ñ\n".encode("latin-1"))

    with pytest.raises(RuntimeError, match=name):
        _adapter().extract_metadata(root)


@pytest.mark.parametrize("name", ["CITATION.cff", "software.yaml"])
def test_a_token_in_a_published_file_stops(tmp_path, name):
    root = _write_repo(tmp_path / "repo", citation_cff=DEFAULT_CITATION_CFF, with_git_dir=False)
    key = "repository" if name == "software.yaml" else "title: T\nrepository-code"
    (root / name).write_text(f"{key}: https://ghp_abc@github.com/o/r\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="token"):
        _adapter().extract_metadata(root)


@pytest.mark.parametrize("field", ["release_notes", "build_instructions", "continuous_integration", "issue_tracker"])
def test_the_readme_has_a_technical_field_that_is_alone(field):
    folder = Path(__file__).parents[2] / "templates"
    environment = jinja2.Environment(loader=jinja2.FileSystemLoader(folder), trim_blocks=True, lstrip_blocks=True)
    body = environment.get_template("common/README-software-body.md.j2").render(
        **{field: "https://example.org/x"}, authors=[], format_template=environment.from_string(""),
    )

    assert "## Technical details" in body and "https://example.org/x" in body


def test_what_is_inside_a_folder_named_as_a_secrets_file_is_left_out(tmp_path):
    (tmp_path / ".env" / "deep").mkdir(parents=True)
    (tmp_path / ".env" / "credentials").write_text("private")
    (tmp_path / ".env" / "deep" / "token.txt").write_text("private")
    (tmp_path / "main.py").write_text("print()")

    assert [p.name for p in published_files(tmp_path)] == ["main.py"]


def test_the_tag_is_looked_for_in_a_git_worktree_too(tmp_path):
    def git(folder, *args):
        subprocess.run(["git", "-C", str(folder), "-c", "user.name=a", "-c", "user.email=a@b", *args], check=True, capture_output=True)

    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / "CITATION.cff").write_text("cff-version: 1.2.0\ntitle: T\nmessage: m\nversion: 9.9.9\nauthors: [{name: A}]\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "x")
    git(repo, "worktree", "add", "-q", str(tmp_path / "worktree"), "-b", "other")

    [result] = _adapter().run_source_checks(tmp_path / "worktree", ["release_tag"])

    assert not result["ok"]
