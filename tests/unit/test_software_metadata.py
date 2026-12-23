"""What a software repository says of itself (CITATION.cff, software.yaml, codemeta.json) and what its Zenodo record gets."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from wildintel_publisher.modules.products.infrastructure import product, software_manifest
from wildintel_publisher.modules.products.infrastructure.software_adapter import SoftwareAdapter, public_url
from wildintel_publisher.modules.repositories.zenodo.domain.deposit import build_zenodo_metadata
from wildintel_publisher.shared.errors import InvalidProduct

CFF = """cff-version: 1.2.0
title: Tool
abstract: Does things.
version: 1.0.0
license: MIT
repository-code: https://github.com/o/r
keywords: [a, b]
contact:
  - given-names: Ana
    family-names: Ruiz
authors:
  - given-names: Jane
    family-names: Doe
"""


def _repo(tmp_path: Path, *, manifest: str = "", codemeta: dict | None = None) -> Path:
    (tmp_path / "CITATION.cff").write_text(CFF, encoding="utf-8")
    if manifest:
        (tmp_path / "software.yaml").write_text(manifest, encoding="utf-8")
    if codemeta is not None:
        (tmp_path / "codemeta.json").write_text(json.dumps(codemeta), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    return tmp_path


def _adapter() -> SoftwareAdapter:
    return SoftwareAdapter(lambda *_: None)


def test_a_citation_cff_alone_gives_its_keywords_contact_and_repository(tmp_path):
    meta = _adapter().extract_metadata(_repo(tmp_path))
    assert meta["keywords"] == ["a", "b"] and meta["contact"] == [{"name": "Ana Ruiz"}]
    assert meta["repository_code"] == "https://github.com/o/r" and meta["title"] == "Tool"

def test_a_codemeta_of_the_repository_with_the_term_of_version_2_is_still_read(tmp_path):
    repo = _repo(tmp_path, codemeta={"contIntegration": "https://x/old-ci"})
    assert _adapter().extract_metadata(repo)["continuous_integration"] == "https://x/old-ci"
    repo = _repo(tmp_path, codemeta={"continuousIntegration": "https://x/new-ci"})
    assert _adapter().extract_metadata(repo)["continuous_integration"] == "https://x/new-ci"


def test_software_yaml_wins_over_the_citation_cff_and_this_over_codemeta(tmp_path):
    repo = _repo(
        tmp_path, codemeta={"programmingLanguage": "Go", "operatingSystem": ["Linux"], "keywords": "x, y"},
        manifest="programming_languages: [Python]\nlanguage: en\nkeywords: [z]\ndevelopment_status: active\n"
                 "contributors:\n  - {name: Org, type: RightsHolder}\n"
                 "related_works:\n  - {identifier: 10.5072/zenodo.1, relation: isSupplementedBy, resource_type: model}\n",
    )
    meta = _adapter().extract_metadata(repo)
    assert meta["programming_languages"] == ["Python"] and meta["operating_systems"] == ["Linux"]
    assert meta["keywords"] == ["z"] and meta["language"] == "eng" and meta["development_status"] == "active"
    assert meta["contributors"] == [{"name": "Org", "type": "RightsHolder"}]
    assert meta["related_works"][0]["relation"] == "isSupplementedBy"
    product.ProductMetadata.model_validate({"product_type": "software", **meta})  # what metadata.json will hold


def test_a_misspelt_key_or_a_relation_that_does_not_exist_is_refused(tmp_path):
    with pytest.raises(InvalidProduct):
        software_manifest.read_manifest(_repo(tmp_path, manifest="keyword: [a]\n"))
    other = tmp_path / "b"
    other.mkdir()
    with pytest.raises(InvalidProduct):
        software_manifest.read_manifest(_repo(other, manifest="related_works:\n  - {identifier: x, relation: likes}\n"))


def test_codemeta_of_a_record_has_only_what_is_known(tmp_path):
    data = json.loads(software_manifest.build_codemeta({
        "title": "Tool", "version": "1.0.0", "license": {"id": "MIT"}, "authors": [{"name": "Jane", "orcid": "0000-0002-1825-0097", "ror": "03a1kt624", "affiliation": "Uni"}],
        "contributors": [{"name": "Uni", "type": "RightsHolder"}], "grants": [{"funder": "EC", "funder_doi": "10.1/f", "code": "1"}],
    }))
    assert data["@type"] == "SoftwareSourceCode" and data["license"] == "https://spdx.org/licenses/MIT"
    assert data["author"][0]["@id"] == "https://orcid.org/0000-0002-1825-0097"
    assert data["author"][0]["affiliation"]["@id"] == "https://ror.org/03a1kt624"
    assert data["contributor"][0]["@type"] == "Organization" and data["funding"] == ["EC 1"]
    assert "programmingLanguage" not in data and "keywords" not in data


def test_the_zenodo_record_of_software_has_its_type_roles_and_relations():
    metadata = build_zenodo_metadata(
        title="T", description="D", authors=[{"name": "A"}], license_id="MIT", communities=None, related_identifier_url=None,
        product_type="software", contact=[{"name": "Ana"}],
        contributors=[{"name": "Ana", "type": "ContactPerson"}, {"name": "Org", "type": "RightsHolder"}],
        repository_code="https://github.com/o/r", release_tag="v1.0", documentation_url="https://docs.example.org",
        related_works=[{"identifier": "https://doi.org/10.1/x", "relation": "isDocumentedBy", "resource_type": "publication"}],
    )
    assert metadata["upload_type"] == "software"
    assert metadata["contributors"] == [{"name": "Ana", "type": "ContactPerson"}, {"name": "Org", "type": "RightsHolder"}]
    assert metadata["related_identifiers"] == [
        {"identifier": "https://github.com/o/r/releases/tag/v1.0", "relation": "isSupplementTo", "resource_type": "software", "scheme": "url"},
        {"identifier": "https://docs.example.org", "relation": "isDocumentedBy", "resource_type": "other", "scheme": "url"},
        {"identifier": "10.1/x", "relation": "isDocumentedBy", "resource_type": "publication", "scheme": "doi"},
    ]


def test_the_credentials_of_a_clone_never_reach_a_record():
    assert public_url("https://user:token@github.com/o/r.git") == "https://github.com/o/r.git"


def test_a_software_is_cited_as_computer_software_and_a_dataset_as_a_data_set(tmp_path: Path) -> None:
    from wildintel_publisher.modules.products.domain.citation import format_apa_citation
    from wildintel_publisher.modules.products.infrastructure import common
    kwargs = dict(authors=[{"name": "A"}], title="T", version="1", date_released="2026-01-02", publisher="Zenodo", url="https://x")
    assert "[Computer software]" in format_apa_citation(**kwargs, product_type="software")
    assert "[Computer software]" in format_apa_citation(**kwargs, product_type="ai_model")
    assert "[Data set]" in format_apa_citation(**kwargs, product_type="yolo")
    template = Path(__file__).resolve().parents[2] / "templates" / "common" / "CITATION.cff.j2"
    for kind, expected in (("software", "software"), ("yolo", "dataset")):
        out = tmp_path / kind
        out.mkdir()
        common.write_citation(
            template, out, title="T", message="m", authors=[{"name": "A"}], version="1", date_released="2026-01-02",
            license_id="MIT", repository_code=None, publisher={"name": "P"}, product_type=kind,
        )
        text = (out / "CITATION.cff").read_text()
        assert text.count(f'type: "{expected}"') == 2  # the file and its preferred-citation


def test_the_new_keys_of_software_yaml_reach_the_metadata_the_codemeta_and_the_readme(tmp_path: Path) -> None:
    repo = _repo(tmp_path, manifest=(
        "runtime_platform: [Python 3.11]\napplication_category: Research software\nrelease_notes: https://x/notes\n"
        "build_instructions: https://x/build\ncontinuous_integration: https://x/ci\ninstallation: pip install tool\n"
        "usage: tool --help\ncontributing: Open an issue.\nhardware: [4 GB of memory]\ncopyright_holders: [Some institute]\n"
    ))
    meta = SoftwareAdapter(lambda *_: None).extract_metadata(repo)
    assert meta["runtime_platform"] == ["Python 3.11"] and meta["hardware"] == ["4 GB of memory"]
    assert meta["copyright_holders"] == ["Some institute"] and meta["installation"] == "pip install tool"
    codemeta = json.loads(software_manifest.build_codemeta({**meta, "release_tag": "v1.0.0"}))
    assert codemeta["runtimePlatform"] == ["Python 3.11"] and codemeta["applicationCategory"] == "Research software"
    assert codemeta["releaseNotes"] == "https://x/notes" and codemeta["buildInstructions"] == "https://x/build"
    assert codemeta["continuousIntegration"] == "https://x/ci" and "contIntegration" not in codemeta
    assert codemeta["readme"] == "https://github.com/o/r/blob/v1.0.0/README.md"


def test_a_software_or_dataset_reference_of_citation_cff_is_a_related_work_of_that_kind() -> None:
    found = software_manifest.citation_extras({"references": [
        {"type": "software", "title": "YOLO", "doi": "10.5281/zenodo.1"}, {"type": "article", "title": "Paper", "doi": "10.1/p"},
    ]})
    assert found["related_works"] == [{"identifier": "10.5281/zenodo.1", "relation": "references", "resource_type": "software"}]
    assert [r["doi"] for r in found["references"]] == ["10.1/p"]


def test_the_page_of_the_record_says_what_it_needs_and_what_it_holds(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    (out / "software.zip").write_bytes(b"")
    (out / "metadata.json").write_text(json.dumps({
        "product_type": "software", "title": "T", "description": "D", "version": "1", "license": {"id": "MIT", "name": "MIT", "url": ""},
        "authors": [{"name": "A"}], "requirements": ["Python >= 3.11"], "installation": "pip install <tool>",
    }), encoding="utf-8")
    html = SoftwareAdapter(lambda *_: None).record_summary(out)
    assert "Python &gt;= 3.11" in html and "pip install &lt;tool&gt;" in html and "<code>software.zip</code>" in html


def test_a_software_without_a_tag_for_its_version_cannot_be_prepared_but_another_product_can() -> None:
    from wildintel_publisher.modules.products.domain.envelope import require_release_tag
    require_release_tag({"product_type": "software", "version": "1.0.0", "release_tag": "v1.0.0"})
    require_release_tag({"product_type": "yolo", "version": "1.0"})
    with pytest.raises(InvalidProduct, match=r"no git tag for version 1\.0\.0 \(1\.0\.0 or v1\.0\.0"):
        require_release_tag({"product_type": "software", "version": "1.0.0"})
    with pytest.raises(InvalidProduct, match="no git tag"):
        require_release_tag({"product_type": "software"})


def test_the_tag_is_a_required_check_of_a_software() -> None:
    from wildintel_publisher.modules.products.domain.completeness import CHECKS, Level
    assert any(c.key == "release_tag" and c.level is Level.REQUIRED for c in CHECKS["software"])
