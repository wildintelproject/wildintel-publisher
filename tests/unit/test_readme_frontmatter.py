"""Regression test: a dataset title containing a colon (e.g. "Iberian
CamTrap: Revision 1") used to break the YAML frontmatter HFH parses out of
README.md ("Invalid YAML in README.md: bad indentation of a mapping
entry") because pretty_name was interpolated unquoted — see
templates/common/README-{camtrapdp,yolo,software}-body.md.j2's
`pretty_name: {{ dataset_name | tojson }}`."""
import csv

import yaml

from wildintel_publisher.entrypoints.config import HFHSettings
from wildintel_publisher.modules.products.infrastructure import common, product
from wildintel_publisher.entrypoints import wiring


def _extract_frontmatter(readme_text: str) -> dict:
    _, frontmatter, _ = readme_text.split("---", 2)
    return yaml.safe_load(frontmatter)


def test_hfh_readme_frontmatter_is_valid_yaml_when_title_has_a_colon(tmp_path):
    title = "Iberian CamTrap: Revision 1"
    with (tmp_path / common.MEDIA_CSV_FILENAME).open("w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=["mediaID"]).writeheader()

    path = wiring.build_hfh().write_readme(
        tmp_path, HFHSettings(), "1.0.0", product.CAMTRAPDP,
        title=title, description="A dataset.", license_id="CC-BY-NC-4.0",
        authors=[{"given_names": "Jane", "family_names": "Doe"}], date_released="2026-01-01",
    )

    frontmatter = _extract_frontmatter(path.read_text(encoding="utf-8"))
    assert frontmatter["pretty_name"] == title
    assert frontmatter["license"] == "cc-by-nc-4.0"


def _write_zenodo_readme(tmp_path, product_type: str):
    from wildintel_publisher.modules.products.infrastructure import yolo_adapter  # noqa: F401  (registers the adapters)
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "w.pt").write_bytes(b"x")
    (tmp_path / "model.yaml").write_text("title: M\ndescription: D\nversion: '1.0'\nlicense: MIT\nauthors:\n- name: Jane\n", encoding="utf-8")
    return wiring.build_zenodo().write_readme(
        tmp_path, "1.0", product_type, title="M", description="D", license_id="MIT",
        authors=[{"name": "Jane"}], date_released="2026-01-01", hfh_repo_id=None, self_contained=True,
    )


def test_a_zenodo_readme_has_no_hugging_face_header(tmp_path):
    text = _write_zenodo_readme(tmp_path, product_type=product.AI_MODEL).read_text(encoding="utf-8")
    assert text.lstrip().startswith("# M")
    assert "pretty_name" not in text


def test_a_hugging_face_readme_keeps_its_header(tmp_path):
    (tmp_path / "weights").mkdir()
    (tmp_path / "weights" / "w.pt").write_bytes(b"x")
    (tmp_path / "model.yaml").write_text("title: M\ndescription: D\nversion: '1.0'\nlicense: MIT\nauthors:\n- name: Jane\n", encoding="utf-8")
    path = wiring.build_hfh().write_readme(
        tmp_path, HFHSettings(), "1.0", product.AI_MODEL, title="M", description="D", license_id="MIT",
        authors=[{"name": "Jane"}], date_released="2026-01-01",
    )
    assert _extract_frontmatter(path.read_text(encoding="utf-8"))["pretty_name"] == "M"
