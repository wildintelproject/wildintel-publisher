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
