"""What an AI dataset adds to the record: language, grants, related publications, contact and the ROR of an organization."""
import json
import shutil
from pathlib import Path

import pytest
import yaml

from wildintel_publisher.entrypoints.cli.hub_default import hub_repo_to_link
from wildintel_publisher.modules.products.infrastructure import yolo_adapter, yolo_documentation as docs
from wildintel_publisher.modules.repositories.zenodo.domain.deposit import build_zenodo_metadata
from wildintel_publisher.shared.language import normalize_language
from wildintel_publisher.shared.ror import normalize_ror

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "ai_datasets" / "ultralytics"


def _copy(tmp_path: Path) -> Path:
    root = tmp_path / "ds"
    shutil.copytree(EXAMPLES / "basic", root)
    return root


def _edit(root: Path, **keys) -> None:
    data = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))
    data.update(keys)
    (root / "data.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def test_the_metadata_of_the_record_has_the_grants_references_contact_and_language():
    metadata = build_zenodo_metadata(
        title="T", description="D", authors=[{"name": "Ana"}], license_id="MIT", communities=None, related_identifier_url=None,
        language="eng", grants=[{"funder_doi": "10.13039/501100000780", "code": "101052342"}],
        references=[{"citation": "Doe 2026.", "doi": "https://doi.org/10.1000/x"}, {"citation": "Roe 2025."}],
        contact=[{"name": "Jane Doe"}, {}],
    )

    assert metadata["language"] == "eng"
    assert metadata["grants"] == [{"id": "10.13039/501100000780::101052342"}]
    assert metadata["references"] == ["Doe 2026. https://doi.org/10.1000/x", "Roe 2025."]
    assert metadata["related_identifiers"] == [
        {"identifier": "10.1000/x", "relation": "isReferencedBy", "resource_type": "publication", "scheme": "doi"},
    ]
    assert metadata["contributors"] == [{"name": "Jane Doe", "type": "ContactPerson"}]


def test_the_metadata_of_the_record_has_none_of_them_when_there_are_none():
    metadata = build_zenodo_metadata(
        title="T", description="D", authors=[{"name": "Ana"}], license_id="MIT", communities=None, related_identifier_url=None,
    )

    assert not {"language", "grants", "references", "contributors", "related_identifiers"} & metadata.keys()


def test_the_repository_of_the_settings_is_linked_only_for_a_camtrap_dp(tmp_path):
    (tmp_path / "metadata.json").write_text(json.dumps({"product_type": "yolo"}), encoding="utf-8")
    assert hub_repo_to_link(None, tmp_path, "org/default") is None
    assert hub_repo_to_link("org/mine", tmp_path, "org/default") == "org/mine"

    (tmp_path / "metadata.json").write_text(json.dumps({"product_type": "camtrapdp"}), encoding="utf-8")
    assert hub_repo_to_link(None, tmp_path, "org/default") == "org/default"


def test_the_dataset_gives_its_language_grants_publications_contact_and_ror(tmp_path):
    root = _copy(tmp_path)
    _edit(
        root, language="es", contact={"name": "Jane Doe", "email": "jane@example.org"},
        grants=[{"funder_doi": "https://doi.org/10.13039/501100000780", "code": "101052342", "funder": "EC"}],
        related_publications=[{"citation": "Doe 2026.", "doi": "10.1000/x"}],
        authors=[{"name": "Jane", "affiliation": "UHU", "ror": "https://ror.org/03yxnpp24"}],
    )

    meta = yolo_adapter.YoloAdapter().extract_metadata(root)

    assert meta["language"] == "spa"
    assert meta["grants"] == [{"funder_doi": "10.13039/501100000780", "code": "101052342", "funder": "EC"}]
    assert meta["references"] == [{"citation": "Doe 2026.", "doi": "10.1000/x"}]
    assert meta["contact"] == [{"name": "Jane Doe"}]
    assert meta["authors"][0]["ror"] == "03yxnpp24"


def test_a_ror_that_is_not_one_leaves_the_author_but_not_the_ror(tmp_path):
    root = _copy(tmp_path)
    _edit(root, authors=[{"name": "Jane", "ror": "huelva"}])

    assert yolo_adapter.YoloAdapter().extract_metadata(root)["authors"] == [{"name": "Jane", "affiliation": ""}]


def test_a_wrong_language_or_grant_is_a_problem_and_not_a_lost_title(tmp_path):
    root = _copy(tmp_path)
    _edit(root, language="english", grants=[{"funder_doi": "nope", "code": "1"}])

    assert any(p.startswith("language") for p in docs.problems(yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))))
    assert yolo_adapter.YoloAdapter().extract_metadata(root)["title"]


def test_the_editor_writes_the_language_and_grants_and_an_empty_one_removes_them(tmp_path):
    root = _copy(tmp_path)
    fields = {"authors": [{"name": "Jane", "ror": "03yxnpp24"}], "license": {"id": "MIT"}, "language": "eng",
              "grants": [{"funder_doi": "10.13039/501100000780", "code": "1"}]}

    yolo_adapter.update_editable_fields(root, fields)
    data = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))
    assert data["language"] == "eng" and data["grants"][0]["code"] == "1" and data["authors"][0]["ror"] == "03yxnpp24"

    yolo_adapter.update_editable_fields(root, {"authors": [{"name": "Jane"}], "license": {"id": "MIT"}})
    data = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))
    assert "language" not in data and "grants" not in data


@pytest.mark.parametrize("value", ["03yxnpp24", "https://ror.org/03yxnpp24", " 03YXNPP24/ "])
def test_a_ror_is_kept_without_its_address(value):
    assert normalize_ror(value) == "03yxnpp24"


def test_a_language_is_kept_as_three_letters():
    assert normalize_language("ES") == "spa"
