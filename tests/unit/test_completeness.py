"""The three levels of completeness of a software, an AI model and an image gallery."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from wildintel_publisher.modules.products.domain.completeness import CHECKS, Level, check_completeness, summarize
from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import AIModelAdapter
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import ImageGalleryAdapter

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def _by_level(findings):
    return {level: [f.key for f in findings if f.level is level and not f.present] for level in Level}


def test_a_keyword_needs_three_values_and_a_list_is_searched_item_by_item() -> None:
    data = {"title": "T", "keywords": ["a", "b"], "authors": [{"name": "A"}, {"name": "B", "orcid": "0000"}]}
    findings = check_completeness("software", data)
    missing = _by_level(findings)
    assert "keywords" in missing[Level.RECOMMENDED]          # two are not three
    assert "authors.orcid" not in missing[Level.RECOMMENDED]  # one author has it
    assert "title" not in missing[Level.REQUIRED] and "description" in missing[Level.REQUIRED]


def test_nothing_is_there_when_nothing_was_said() -> None:
    for product_type in CHECKS:
        counts = summarize(check_completeness(product_type, {}))
        assert all(met == 0 for met, _ in counts.values())


def test_a_type_without_checks_has_no_findings() -> None:
    assert check_completeness("camtrapdp", {"title": "T"}) == []


def test_the_gallery_example_is_complete_where_it_says_so_and_a_plain_one_is_not(tmp_path: Path) -> None:
    full = tmp_path / "full"
    shutil.copytree(EXAMPLES / "image_gallery" / "cataloged", full)
    missing = _by_level(check_completeness("image_gallery", ImageGalleryAdapter().completeness_data(full)))
    assert missing[Level.REQUIRED] == [] and missing[Level.RECOMMENDED] == []
    plain = tmp_path / "plain"
    shutil.copytree(EXAMPLES / "image_gallery" / "described", plain)
    lacking = _by_level(check_completeness("image_gallery", ImageGalleryAdapter().completeness_data(plain)))
    assert "catalog.rows" in lacking[Level.RECOMMENDED] and "keywords" in lacking[Level.RECOMMENDED]


def test_the_model_checks_look_into_the_sections_of_the_card() -> None:
    folder = next(p for p in sorted((EXAMPLES / "ai_model").iterdir()) if (p / "model.yaml").is_file())
    findings = check_completeness("ai_model", AIModelAdapter().completeness_data(folder))
    assert {f.key for f in findings if f.level is Level.ADVANCED} >= {"training.seed", "evaluation.per_class", "inference.preprocessing"}
    assert _by_level(findings)[Level.REQUIRED] == []


@pytest.mark.parametrize("product_type", sorted(CHECKS))
def test_every_check_is_in_one_level_with_a_label_and_no_key_twice(product_type: str) -> None:
    keys = [c.key for c in CHECKS[product_type]]
    assert len(keys) == len(set(keys))
    assert all(c.label for c in CHECKS[product_type])


def test_the_tag_a_software_was_checked_out_at_counts_for_its_completeness(tmp_path: Path, monkeypatch) -> None:
    """The tag is only in metadata.json, written after the checkout: the completeness has to read it from there."""
    from wildintel_publisher.modules.products.infrastructure import product
    from wildintel_publisher.modules.products.infrastructure.product import write_metadata_json
    from wildintel_publisher.modules.products.infrastructure.software_adapter import SoftwareAdapter
    from wildintel_publisher.modules.products.infrastructure.product_store import DiskProductStore

    monkeypatch.setitem(product._ADAPTERS, "software", SoftwareAdapter(checkout_tag=lambda *_: None))
    shutil.copytree(EXAMPLES / "software" / "python-cli", tmp_path / "s")
    store = DiskProductStore()
    before = check_completeness("software", store.completeness_data("software", tmp_path / "s"))
    assert "release_tag" in _by_level(before)[Level.REQUIRED]
    write_metadata_json(tmp_path / "s", {"product_type": "software", "title": "T", "description": "D", "version": "1.0.0",
                                         "license": {"id": "MIT", "name": "MIT", "url": "https://spdx.org/licenses/MIT.html"},
                                         "authors": [{"name": "A"}], "release_tag": "v1.0.0"})
    after = check_completeness("software", store.completeness_data("software", tmp_path / "s"))
    assert "release_tag" not in _by_level(after)[Level.REQUIRED]


def test_an_ai_dataset_has_its_own_list(tmp_path):
    import yaml

    from wildintel_publisher.modules.products.domain.completeness import check_completeness
    from wildintel_publisher.modules.products.infrastructure.yolo_adapter import YoloAdapter

    (tmp_path / "data.yaml").write_text(yaml.safe_dump({
        "train": "images/train", "val": "images/val", "names": ["fox"], "title": "T", "description": "D", "version": "1.0",
        "license": "CC-BY-4.0", "authors": [{"name": "A"}], "limitations": "Only night images.",
    }), encoding="utf-8")

    found = {f.key: f.present for f in check_completeness("yolo", YoloAdapter().completeness_data(tmp_path))}

    assert found["title"] and found["limitations"] and not found["acquisition"] and not found["annotation"]
