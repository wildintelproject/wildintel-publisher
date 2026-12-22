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
