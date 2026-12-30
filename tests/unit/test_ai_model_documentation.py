"""The documents written from the sections of a model.yaml, and what the card gives to a record."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from wildintel_publisher.modules.products.infrastructure import ai_model_documentation as documentation
from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import AIModelAdapter, ModelCard, read_model_card
from wildintel_publisher.shared.errors import InvalidProduct

FULL = {
    "title": "Detector", "description": "Finds shapes.", "version": "1.0", "license": "MIT",
    "authors": [{"name": "Jane", "ror": "https://ror.org/03a1kt624"}],
    "metrics": {"mAP50": "0.9"}, "classes": ["a", "b"],
    "parameters": 3200000, "intended_use": "Teaching.", "ethics": "No people.",
    "base_model": {"name": "YOLOv8n", "license": "AGPL-3.0"},
    "training": {"methodology": "Fine-tuned.", "epochs": 100, "seed": 42, "optimizer": "SGD", "library_versions": {"torch": "2.2"}, "hyperparameters": {"batch": 16}},
    "evaluation": {"dataset": "Held out.", "images": 200, "comparison": "Better than the base.", "per_class": {"a": {"precision": 0.9}}, "inference_time": "4 ms"},
    "usage": {"python": 3.11, "dependencies": ["torch", " "], "inference_example": "print(1)", "operating_systems": ["Linux"], "min_gpu": "4 GB"},
    "inference": {"confidence_threshold": 0.25, "iou_threshold": 0.7}, "artifact": {"precision": "FP16"},
    "language": "en", "grants": [{"funder_doi": "https://doi.org/10.13039/501100000780", "code": "101052342"}],
    "related_publications": [{"citation": "Paper.", "doi": "10.1/x"}], "contact": {"name": "Jane", "email": "j@x.org"},
}


def _folder(tmp_path: Path, data: dict) -> Path:
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "best.pt").write_bytes(b"w")
    (tmp_path / "model.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return tmp_path


def test_numbers_and_codes_are_read_as_text_and_the_language_as_three_letters():
    card = ModelCard.model_validate(FULL)
    assert card.parameters == "3200000" and card.training.epochs == "100" and card.usage.python == "3.11"
    assert card.language == "eng" and card.grants[0].funder_doi == "10.13039/501100000780"
    assert card.usage.dependencies == ["torch"]


def test_a_misspelt_section_is_refused(tmp_path):
    with pytest.raises(InvalidProduct):
        read_model_card(_folder(tmp_path, {"title": "x", "training": {"epoch": 1}}))


def test_only_the_documents_with_something_to_say_are_written(tmp_path):
    folder = _folder(tmp_path, {"title": "Bare", "license": "MIT"})
    written = AIModelAdapter().write_documentation(folder)
    assert written == ["model_card.md", "model_metadata.json"]
    assert not (folder / "evaluation_report.md").exists() and not (folder / "reproducibility.md").exists()


def test_a_full_card_writes_the_four_documents_in_the_folder_asked(tmp_path):
    folder = _folder(tmp_path, FULL)
    written = AIModelAdapter().write_documentation(folder, "documentation")
    assert written == ["model_card.md", "evaluation_report.md", "reproducibility.md", "inference.md", "model_metadata.json"]
    card = (folder / "documentation" / "model_card.md").read_text(encoding="utf-8")
    assert "Teaching." in card and "No people." in card and "`evaluation_report.md`" in card
    assert "precision" in (folder / "documentation" / "evaluation_report.md").read_text(encoding="utf-8")
    reproducibility = (folder / "documentation" / "reproducibility.md").read_text(encoding="utf-8")
    assert "`torch`" in reproducibility and "**Random seed:** 42" in reproducibility and "| torch | 2.2 |" in reproducibility
    assert "**Operating systems:** Linux" in reproducibility and "print(1)" not in reproducibility
    inference = (folder / "documentation" / "inference.md").read_text(encoding="utf-8")
    assert "```python\nprint(1)\n```" in inference and "**Confidence threshold:** 0.25" in inference
    evaluation = (folder / "documentation" / "evaluation_report.md").read_text(encoding="utf-8")
    assert "**Images:** 200" in evaluation and "Better than the base." in evaluation
    assert "**Precision:** FP16" in card
    assert json.loads((folder / "documentation" / "model_metadata.json").read_text(encoding="utf-8"))["language"] == "eng"


def test_the_card_gives_its_record_fields_to_the_repositories(tmp_path):
    meta = AIModelAdapter().extract_metadata(_folder(tmp_path, FULL))
    assert meta["language"] == "eng" and meta["contact"] == [{"name": "Jane"}]
    assert meta["grants"][0]["code"] == "101052342" and meta["references"][0]["doi"] == "10.1/x"
    assert meta["authors"][0]["ror"] == "03a1kt624"


def test_the_readme_lists_the_documents(tmp_path):
    context = AIModelAdapter().readme_context(_folder(tmp_path, FULL))
    assert context["documentation_files"][0] == "model_card.md" and context["grants"][0]["code"] == "101052342"


def test_a_license_different_from_the_one_of_the_base_model_is_pointed_out():
    warning = documentation.license_warning(ModelCard.model_validate(FULL))
    assert warning and "MIT" in warning and "AGPL-3.0" in warning
    assert documentation.license_warning(ModelCard.model_validate({**FULL, "license": "agpl-3.0"})) is None
    assert documentation.license_warning(ModelCard()) is None


def test_the_metadata_lists_the_weights_with_their_hash_and_the_titles_are_not_those_of_the_classes(tmp_path):
    import hashlib
    folder = _folder(tmp_path, FULL)
    AIModelAdapter().write_documentation(folder)
    weights = json.loads((folder / "model_metadata.json").read_text(encoding="utf-8"))["weights"]
    assert weights == [{"file": "weights/best.pt", "format": "PyTorch", "size_bytes": 1, "sha256": hashlib.sha256(b"w").hexdigest()}]
    for name in ("model_card.md", "evaluation_report.md", "reproducibility.md", "inference.md"):
        assert "Model" not in "".join(l for l in (folder / name).read_text(encoding="utf-8").splitlines() if l.startswith("#")).replace("Model card", "")


def test_the_record_is_derived_from_its_base_model_when_it_has_an_address(tmp_path):
    from wildintel_publisher.modules.repositories.zenodo.domain.deposit import build_zenodo_metadata
    base = {"name": "YOLOv8n", "url": "https://huggingface.co/Ultralytics/YOLOv8", "license": "AGPL-3.0"}
    meta = AIModelAdapter().extract_metadata(_folder(tmp_path, {**FULL, "base_model": base}))
    assert meta["related_works"] == [{"identifier": base["url"], "relation": "isDerivedFrom", "resource_type": "model"}]

    sent = build_zenodo_metadata(
        title="T", description="D", authors=[{"name": "Jane"}], license_id="MIT", communities="", related_identifier_url=None,
        related_works=meta["related_works"],
    )
    assert {"identifier": base["url"], "relation": "isDerivedFrom", "resource_type": "model", "scheme": "url"} in sent["related_identifiers"]


def test_a_base_model_with_a_doi_is_linked_by_it_and_one_without_an_address_is_not_linked(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    linked = AIModelAdapter().extract_metadata(_folder(tmp_path / "a", {**FULL, "base_model": {"name": "M", "url": "10.5281/zenodo.3908559"}}))
    assert linked["related_works"][0]["identifier"] == "10.5281/zenodo.3908559"
    unlinked = AIModelAdapter().extract_metadata(_folder(tmp_path / "b", FULL))
    assert unlinked["related_works"] == []


def test_the_license_of_the_code_is_told_apart_from_that_of_the_weights(tmp_path):
    folder = _folder(tmp_path, {**FULL, "code_url": "https://github.com/example/detector", "code_license": "Apache-2.0"})
    AIModelAdapter().write_documentation(folder)
    card = (folder / "model_card.md").read_text(encoding="utf-8")
    assert "**License of the weights:** MIT" in card and "**License of the code:** Apache-2.0" in card
    assert "**License of the base model:** AGPL-3.0" in card


def test_an_author_with_given_and_family_names_has_the_name_made_from_them(tmp_path):
    folder = _folder(tmp_path, {**FULL, "authors": [
        {"given_names": "Ana María", "family_names": "López Pérez", "orcid": "0000-0002-1825-0097"},
        {"name": "Jane Doe", "family_names": "Doe"},
    ]})

    authors = AIModelAdapter().extract_metadata(folder)["authors"]

    assert authors[0] == {
        "name": "Ana María López Pérez", "given_names": "Ana María", "family_names": "López Pérez", "orcid": "0000-0002-1825-0097",
    }
    # a pair that is not complete is not used: the name stays as it is
    assert authors[1] == {"name": "Jane Doe"}
    assert "Ana María López Pérez" in documentation.render_model_card(read_model_card(folder), "Ana María López Pérez")


def _bare_model(directory, card=b"title: T\n"):
    (directory / "weights").mkdir(parents=True)
    (directory / "weights" / "m.pt").write_bytes(b"w")
    (directory / "model.yaml").write_bytes(card)
    return directory


@pytest.mark.parametrize("link,target", [
    ("weights/x.bin", "../secret.txt"), ("additional_info", "../private"), ("weights/x.bin", "model/.env"),
    ("model.yaml", "../other.yaml"),
])
def test_a_link_to_something_that_is_not_published_is_refused(tmp_path, link, target):
    from wildintel_publisher.modules.products.infrastructure.ai_model_folders import DiskModelFolders

    model = _bare_model(tmp_path / "model")
    (model / ".env").write_text("TOKEN=1")
    (tmp_path / "secret.txt").write_text("private")
    (tmp_path / "other.yaml").write_text("title: Other\n")
    (tmp_path / "private").mkdir()
    (model / link).unlink(missing_ok=True)
    (model / link).symlink_to(tmp_path / target.removeprefix("../") if target.startswith("../") else tmp_path / target)

    with pytest.raises(RuntimeError, match="link"):
        AIModelAdapter().validate(model)
    with pytest.raises(RuntimeError, match="link"):
        DiskModelFolders().create_working_copy(model, tmp_path / "copy")


def test_a_link_between_published_files_is_kept(tmp_path):
    model = _bare_model(tmp_path / "model")
    (model / "weights" / "latest.pt").symlink_to("m.pt")

    AIModelAdapter().validate(model)


@pytest.mark.parametrize("field", ["license", "code_license"])
def test_a_license_that_is_not_written_as_an_identifier_is_refused(field):
    with pytest.raises(ValueError, match="SPDX"):
        ModelCard.model_validate({field: "Apache 2.0"})
    assert getattr(ModelCard.model_validate({field: " Apache-2.0 "}), field) == "Apache-2.0"


def test_a_model_yaml_that_is_not_utf8_is_named(tmp_path):
    model = _bare_model(tmp_path / "model", "title: caf\u00e9\n".encode("latin-1"))

    with pytest.raises(InvalidProduct, match="model.yaml is not UTF-8"):
        read_model_card(model)


def test_a_model_that_says_nothing_of_itself_is_not_prepared(tmp_path):
    model = _bare_model(tmp_path / "model", b"title: T\n")

    with pytest.raises(InvalidProduct, match="description, license, authors"):
        AIModelAdapter().prepare(model, tmp_path / "export", mirror=True, image_timeout=1)
