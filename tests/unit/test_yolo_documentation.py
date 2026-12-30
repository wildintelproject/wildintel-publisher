"""The optional documentation sections of a YOLO data.yaml and the documents written from them (see yolo_documentation)."""
import json
import shutil
from pathlib import Path

import pytest
import yaml

from wildintel_publisher.modules.products.infrastructure import common, yolo_adapter, yolo_documentation as docs

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "ai_datasets" / "ultralytics"


def _copy(tmp_path: Path, name: str) -> Path:
    target = tmp_path / name
    shutil.copytree(EXAMPLES / name, target)
    return target


def test_a_section_that_is_not_valid_does_not_hide_the_others():
    data = {"limitations": "Synthetic.", "contact": {"email": "nobody"}, "acquisition": {"period": {"start": "2026-02-01", "end": "2026-01-01"}}}

    sections = docs.parse(data)

    assert sections.limitations == "Synthetic."
    assert sections.contact is None and sections.acquisition is None
    assert len(docs.problems(data)) == 2


def test_the_documents_depend_on_what_data_yaml_says():
    assert docs.filenames(docs.parse({})) == ["data_dictionary.md", "quality_report.md", "dataset_metadata.json"]
    assert "methodology.md" in docs.filenames(docs.parse({"preprocessing": "None."}))
    assert "annotation_guidelines.md" not in docs.filenames(docs.parse({"acquisition": {"description": "Cameras"}}))
    assert docs.acknowledged_work(docs.parse({})) == ""


def test_the_full_example_gets_every_document_and_the_basic_one_has_no_limitations(tmp_path):
    full = _copy(tmp_path, "extras")
    basic = _copy(tmp_path, "basic")

    full_names = yolo_adapter.YoloAdapter().write_documentation(full)
    basic_names = yolo_adapter.YoloAdapter().write_documentation(basic)

    assert set(full_names) == docs.DOCUMENTATION_FILENAMES
    assert "Limitations" in (full / "methodology.md").read_text(encoding="utf-8")
    assert "Limitations" not in (basic / "methodology.md").read_text(encoding="utf-8")
    assert "Preprocessing" not in (basic / "methodology.md").read_text(encoding="utf-8")
    assert "annotation_guidelines.md" in basic_names


def test_the_statistics_count_what_is_on_disk(tmp_path):
    root = _copy(tmp_path, "extras")

    stats = yolo_adapter.full_statistics(root, yolo_adapter.parse_data_yaml(root))

    assert stats["total_images"] == 14 and stats["total_objects"] == 16
    assert sum(s["images"] for s in stats["splits"]) == 14
    assert sum(c["objects"] for c in stats["classes"]) == 16
    assert stats["empty_images"] == 3 and stats["images_without_labels"] == 0
    assert stats["resolution"]["min"] == [640, 480]
    assert stats["duplicates"]["groups"] == 0


def test_an_image_in_two_splits_is_reported_as_a_duplicate(tmp_path):
    root = _copy(tmp_path, "basic")
    shutil.copy2(next((root / "images" / "train").iterdir()), root / "images" / "test" / "copy.jpg")

    stats = yolo_adapter.full_statistics(root, yolo_adapter.parse_data_yaml(root))

    assert stats["duplicates"]["across_splits"] == 1
    report = docs.render_quality_report("D", stats, [])
    assert "more than one split" in report


def test_the_metadata_json_holds_the_sections_and_the_numbers(tmp_path):
    root = _copy(tmp_path, "extras")

    yolo_adapter.YoloAdapter().write_documentation(root)
    data = json.loads((root / "dataset_metadata.json").read_text(encoding="utf-8"))

    assert data["limitations"].startswith("Synthetic data only")
    assert data["classes"][0] == "Ave" and data["statistics"]["total_images"] == 14
    assert data["contact"]["name"] == "Jane Researcher"


def test_a_document_the_dataset_brings_is_used_as_it_is(tmp_path):
    root = _copy(tmp_path, "basic")
    (root / "documentation").mkdir()
    (root / "documentation" / "quality_report.md").write_text("# Mine\n", encoding="utf-8")

    yolo_adapter.YoloAdapter().write_documentation(root)

    assert (root / "quality_report.md").read_text(encoding="utf-8") == "# Mine\n"


def test_the_editor_writes_the_sections_and_an_empty_one_removes_its_key(tmp_path):
    root = _copy(tmp_path, "basic")

    yolo_adapter.update_editable_fields(root, yolo_adapter.YoloEditableMetadata.model_validate({
        "authors": [{"name": "Jane"}], "license": {"id": "MIT"},
        "limitations": "  Only synthetic.  ", "annotation": {"tool": "", "criteria": "", "annotators": []},
        "acquisition": {"description": "Cameras", "period": {"start": "2026-01-01", "end": None}},
        "related_publications": [{"citation": "Doe 2026", "doi": "10.1/x"}],
    }))
    data = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))

    assert data["limitations"] == "Only synthetic."
    assert "annotation" not in data and "usage" not in data
    assert data["acquisition"] == {"description": "Cameras", "period": {"start": "2026-01-01"}}
    assert yolo_adapter.read_editable_fields(root)["related_publications"][0]["doi"] == "10.1/x"


def test_the_four_optional_fields_make_a_methodology_and_are_written_in_order(tmp_path):
    sections = docs.parse({
        "intended_use": "Train a detector.", "personal_data": "No people.", "known_biases": "Few photos at night.",
        "split_method": "By camera.",
    })

    assert "methodology.md" in docs.filenames(sections)
    text = docs.render_methodology("D", sections)
    titles = [line for line in text.splitlines() if line.startswith("## ")]
    assert titles == ["## How the splits were made", "## Intended use", "## Personal data", "## Known biases"]
    assert "By camera." in text and "No people." in text
    assert docs.parse({}).has_methodology is False

    root = _copy(tmp_path, "basic")
    yolo_adapter.update_editable_fields(root, yolo_adapter.YoloEditableMetadata.model_validate({
        "authors": [{"name": "Jane"}], "license": {"id": "MIT"}, "known_biases": "  Few photos at night. ", "split_method": "",
    }))
    data = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))
    assert data["known_biases"] == "Few photos at night." and "split_method" not in data
    assert yolo_adapter.read_editable_fields(root)["known_biases"] == "Few photos at night."
    assert json.loads(docs.build_dataset_metadata({}, sections, {}, []))["split_method"] == "By camera."


def test_an_author_with_given_and_family_names_keeps_them_to_the_records(tmp_path):
    root = _copy(tmp_path, "basic")
    yolo_adapter.update_editable_fields(root, yolo_adapter.YoloEditableMetadata.model_validate({
        "authors": [
            {"given_names": "Ana María", "family_names": "López Pérez", "affiliation": "UHU", "orcid": "0000-0002-1825-0097"},
            {"name": "Jane Doe"}, {"name": "Only Given", "given_names": "Only"},
        ],
        "license": {"id": "MIT"},
    }))
    written = yaml.safe_load((root / "data.yaml").read_text(encoding="utf-8"))["authors"]
    assert written[0] == {
        "name": "Ana María López Pérez", "given_names": "Ana María", "family_names": "López Pérez", "affiliation": "UHU",
        "orcid": "0000-0002-1825-0097",
    }
    # A name alone stays as it is, and so does a pair that is not complete: it is not split.
    assert written[1] == {"name": "Jane Doe"} and written[2] == {"name": "Only Given"}

    authors = yolo_adapter.YoloAdapter().extract_metadata(root)["authors"]
    assert authors[0]["given_names"] == "Ana María" and authors[0]["family_names"] == "López Pérez"
    assert "given_names" not in authors[1]


@pytest.mark.parametrize("fields", [
    {"contact": {"email": "nobody"}},
    {"related_publications": [{"citation": " "}]},
    {"acquisition": {"period": {"start": "2026-02-01", "end": "2026-01-01"}}},
])
def test_the_editor_rejects_a_section_that_is_not_valid(fields):
    with pytest.raises(ValueError):
        yolo_adapter.YoloEditableMetadata.model_validate(fields)


def test_the_acknowledgements_thank_for_what_the_dataset_declares():
    render = lambda **kw: common._jinja_env.from_string('{% include "common/_readme-acknowledgements.md.j2" %}').render(**kw)

    assert "fieldwork" not in render(acknowledged_work="")
    assert "took part" not in render(acknowledged_work="")
    assert "took part in the data collection and annotation" in render(acknowledged_work="data collection and annotation")


def test_the_summary_of_a_record_lists_the_classes_the_zip_and_how_to_cite(tmp_path):
    from wildintel_publisher.modules.repositories.zenodo.domain.deposit import zip_filename  # noqa: F401 — the zip name is yolo.zip

    root = _copy(tmp_path, "extras")
    out = tmp_path / "out"
    out.mkdir()
    yolo_adapter.YoloAdapter().write_documentation(root)
    for name in ("dataset_metadata.json", "quality_report.md"):
        shutil.copy2(root / name, out / name)
    import zipfile

    with zipfile.ZipFile(out / "yolo.zip", "w") as zf:
        zf.write(root / "data.yaml", "data.yaml")
        zf.write(next((root / "images" / "train").iterdir()), "images/train/a.jpg")
        zf.writestr("additional_info/lists/a.csv", "x")

    summary = yolo_adapter.YoloAdapter().record_summary(out)

    assert "<h3>Classes (5)</h3>" in summary and "<li>1: Cervus elaphus</li>" in summary
    assert "<code>additional_info</code>: the files that came with the dataset" in summary
    assert "<code>quality_report.md</code>" in summary and "How to cite" in summary


def test_the_acquisition_period_is_the_collection_period_when_there_is_no_other():
    data = {"acquisition": {"period": {"start": "2026-01-01", "end": "2026-01-31"}}}

    assert yolo_adapter._acquisition_period(data) == {"start": "2026-01-01", "end": "2026-01-31"}
    assert yolo_adapter._acquisition_period({"acquisition": {"period": {"start": "2026-01-01"}}}) is None


def test_the_settings_text_goes_after_the_acknowledgements_of_the_dataset():
    render = lambda **kw: common._jinja_env.from_string('{% include "common/_readme-acknowledgements.md.j2" %}').render(**kw)

    text = render(acknowledgements_extra="Thanks to **Foo**.", acknowledgements_suffix="Funded by Bar.")

    assert text.index("Thanks to **Foo**.") < text.index("Funded by Bar.")
    assert "Funded by Bar." not in render(acknowledgements_extra="Thanks to **Foo**.")


def test_a_readme_gets_what_the_settings_add_to_its_type_only(tmp_path):
    from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport

    root = _copy(tmp_path, "basic")
    yolo_adapter.YoloAdapter().write_documentation(root)
    export = FileProductExport(lambda product_type: {"acknowledgements_suffix": "Funded by Bar."} if product_type == "yolo" else {})
    context = {
        "dataset_name": "D", "version": "1.0", "description": "d", "hfh_repo_id": "x/y", "homepage": None, "self_contained": True,
        "zip_filename": "yolo.zip", "license_id": "MIT", "repository_code": "r", "record_noun": "record",
        "format_template": "zenodo/_readme-format-yolo.md.j2", "location_template": None, "apa_citation": "c",
    }

    readme = export.write_readme(root, "yolo", context).read_text(encoding="utf-8")

    assert readme.rstrip().count("Funded by Bar.") == 1
    assert "Funded by Bar." not in FileProductExport().write_readme(root, "yolo", context).read_text(encoding="utf-8")


def test_the_annotators_are_people_and_a_bare_name_still_reads():
    sections = docs.parse({"annotation": {"annotators": [
        "Joe", {"name": "Jane", "affiliation": "UHU", "orcid": "https://orcid.org/0000-0002-1825-0097"}, {}, " ",
    ]}})

    assert [(a.name, a.affiliation, a.orcid) for a in sections.annotation.annotators] == [
        ("Joe", None, None), ("Jane", "UHU", "0000-0002-1825-0097"),
    ]
    text = docs.render_annotation_guidelines("D", sections)
    assert "- Joe\n- Jane (UHU) · https://orcid.org/0000-0002-1825-0097" in text


def test_an_annotator_without_a_name_is_a_problem():
    assert docs.problems({"annotation": {"annotators": [{"affiliation": "UHU"}]}})


def test_the_data_dictionary_speaks_of_the_zip_only_where_there_is_one():
    from wildintel_publisher.modules.products.infrastructure.yolo_documentation import render_data_dictionary

    loose = render_data_dictionary("D", [], [], ["train"], zipped=False)

    assert "yolo.zip" not in loose and "documentation/" in loose
    assert "yolo.zip" in render_data_dictionary("D", [], [], ["train"])
