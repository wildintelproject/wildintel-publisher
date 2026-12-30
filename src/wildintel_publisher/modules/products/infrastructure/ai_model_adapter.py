"""The adapter of an AI model: a folder with model.yaml, ``weights/`` and, optionally, ``additional_info/``. See ``ProductAdapter``.

The weights are never opened: loading some formats runs the code they carry, so all that is said about the model is read from
model.yaml. No source code is published; model.yaml may link to it.
"""
from __future__ import annotations

import re
import shutil
import zipfile
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from wildintel_publisher.modules.products.infrastructure.card_yaml import load_card_yaml, refuse_credentials, spdx_identifier
from wildintel_publisher.shared import output
from wildintel_publisher.shared.keywords import normalize_keywords
from wildintel_publisher.shared.language import normalize_language
from wildintel_publisher.modules.products.domain.hub import hub_license
from wildintel_publisher.modules.products.domain.ports import ProductAdapter
from wildintel_publisher.modules.products.infrastructure import ai_model_documentation as documentation
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.modules.products.infrastructure.yolo_documentation import Contact, Grant, Publication, Text
from wildintel_publisher.shared.archives import member_path
from wildintel_publisher.shared.errors import InvalidProduct


MODEL_YAML_FILENAME = "model.yaml"
WEIGHTS_DIRNAME = "weights"
ADDITIONAL_INFO_DIRNAME = "additional_info"
# All a model publishes of its folder.
PUBLISHED_ENTRIES = (MODEL_YAML_FILENAME, WEIGHTS_DIRNAME, ADDITIONAL_INFO_DIRNAME)

_DOI = re.compile(r"^10\.\d{4,9}/\S+$")
_WEB = re.compile(r"^https?://\S+$")


def _base_model_relations(card: "ModelCard") -> list[dict[str, str]]:
    """The relation of the record to the model it was trained from: it is derived from it.

    Args:
        card: The model card.

    Returns:
        One related work if the base model has a DOI or a web address; none otherwise (a name alone cannot be linked).

    Examples:
        >>> _base_model_relations(ModelCard(base_model={"name": "YOLOv8", "url": "https://huggingface.co/Ultralytics/YOLOv8"}))
        [{'identifier': 'https://huggingface.co/Ultralytics/YOLOv8', 'relation': 'isDerivedFrom', 'resource_type': 'model'}]
        >>> _base_model_relations(ModelCard(base_model={"name": "YOLOv8"}))
        []
        >>> _base_model_relations(ModelCard())
        []
    """
    base = card.base_model
    if not base or not base.url or not (_DOI.match(base.url.strip()) or _WEB.match(base.url.strip())):
        return []
    return [{"identifier": base.url.strip(), "relation": "isDerivedFrom", "resource_type": "model"}]


class ModelCard(BaseModel):
    """What model.yaml says. All optional here: what publishing needs is asked of the user if missing.

    A key it does not know is refused, so that a misspelt one is not silently left out of the publication.
    """

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    title: str | None = None
    description: str | None = None
    version: str | None = None
    license: str | None = None
    authors: list[product.ProductAuthor] = Field(default_factory=list)
    publisher: product.ProductPublisher | None = None
    copyright_holders: list[str] = Field(default_factory=list)
    task: str | None = None
    architecture: str | None = None
    framework: str | None = None
    input_size: str | None = None
    classes: list[str] = Field(default_factory=list)
    metrics: dict[str, str] = Field(default_factory=dict)
    limitations: str | None = None
    training_dataset: str | None = None
    code_url: str | None = None
    # The license of the code at code_url, if it is not the one of the weights (``license``): the two are often different.
    code_license: str | None = None
    keywords: list[str] = Field(default_factory=list)
    # Optional sections, which the documents of the record are written from (see ai_model_documentation).
    parameters: str | None = None
    intended_use: str | None = None
    out_of_scope: str | None = None
    ethics: str | None = None
    base_model: documentation.ModelOrigin | None = None
    training: documentation.ModelTraining | None = None
    evaluation: documentation.ModelEvaluation | None = None
    usage: documentation.ModelUsage | None = None
    inference: documentation.ModelInference | None = None
    artifact: documentation.ModelArtifact | None = None
    # Data of the record in the repositories: three letters ISO 639-3, the grants of the funders, related works and who answers.
    language: Text = None
    grants: list[Grant] = Field(default_factory=list)
    related_publications: list[Publication] = Field(default_factory=list)
    contact: Contact | None = None

    @field_validator("license", "code_license")
    @classmethod
    def _an_identifier(cls, value: str | None) -> str | None:
        """See ``spdx_identifier``."""
        return spdx_identifier(value)

    @field_validator("language")
    @classmethod
    def _a_language(cls, value: str | None) -> str | None:
        """The language as three letters.

        Args:
            value: What was written.

        Returns:
            Its ISO 639-3 code.
        """
        return normalize_language(value) if value else None

    @field_validator("keywords", mode="before")
    @classmethod
    def _keywords_as_a_list(cls, value: Any) -> list[str]:
        """Takes a list, or words separated by commas.

        Args:
            value: What was written.

        Returns:
            The keywords.
        """
        return normalize_keywords(value)

    @field_validator("classes", mode="before")
    @classmethod
    def _classes_by_number(cls, value: Any) -> Any:
        """Takes the ``{0: name}`` form of a data.yaml too.

        Args:
            value: What was written.

        Returns:
            The names, in the order of their numbers.

        Raises:
            ValueError: a key is not a whole number, two keys are the same number, or a number is missing.
        """
        if not isinstance(value, dict):
            return value
        numbered: dict[int, Any] = {}
        for key, name in value.items():
            try:
                number = int(str(key).strip())
            except ValueError:
                raise ValueError(f"the class number {key!r} is not a whole number") from None
            if number in numbered:
                raise ValueError(f"class {number} is written twice")
            numbered[number] = name
        missing = sorted(set(range(len(numbered))) - set(numbered))
        if missing or any(number < 0 for number in numbered):
            raise ValueError(f"the classes must be numbered 0, 1, 2… with none missing (missing: {missing or 'from 0'})")
        return [numbered[number] for number in sorted(numbered)]

    @field_validator("training_dataset")
    @classmethod
    def _doi_or_address(cls, value: str | None) -> str | None:
        """Checks that the dataset can be linked to.

        Args:
            value: What was written.

        Returns:
            It.

        Raises:
            ValueError: it is neither a DOI nor a web address.
        """
        if value and not (_DOI.match(value) or _WEB.match(value)):
            raise ValueError("must be a DOI (10.…/…) or a web address (https://…)")
        return value or None

    @field_validator("code_url")
    @classmethod
    def _address(cls, value: str | None) -> str | None:
        """Checks that the link to the code is a web address.

        Args:
            value: What was written.

        Returns:
            It.

        Raises:
            ValueError: it is not.
        """
        if value and not _WEB.match(value):
            raise ValueError("must be a web address (https://…)")
        return value or None


def read_model_card(directory: Path) -> ModelCard:
    """Reads model.yaml.

    Args:
        directory: The folder of the model.

    Returns:
        What it says.

    Raises:
        InvalidProduct: there is none, it is not YAML, or something in it is not valid.
    """
    path = directory / MODEL_YAML_FILENAME
    if not path.is_file():
        raise InvalidProduct(f"{directory} has no {MODEL_YAML_FILENAME}, which describes the model.")
    try:
        return ModelCard.model_validate(load_card_yaml(path.read_text(encoding="utf-8")) or {})
    except UnicodeDecodeError as exc:
        raise InvalidProduct(f"{path} is not UTF-8 text: save it as UTF-8.") from exc
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise InvalidProduct(f"{path} is not valid: {exc}") from exc


# The checks the source step of a model offers: the two warnings the tool had, one by one.
# {id: (label, what it looks over, how failures are counted, how strict it is by default)}
SOURCE_CHECKS: dict[str, tuple[str, str, tuple[str, str], str]] = {
    "base_model_license": (
        "The license is the one of the base model", "A model trained from another may only be published under terms its base allows; this only points at a difference",
        ("difference", "differences"), "warn",
    ),
    "everything_published": (
        "Everything in the folder is published", "Only model.yaml, weights/ and additional_info/ are taken: anything else, such as source code, is left out",
        ("entry", "entries"), "warn",
    ),
}


def is_hidden(path: Path, directory: Path) -> bool:
    """Whether a file of a folder is one that is never published: hidden, inside a hidden folder, or what macOS adds to a zip.

    Args:
        path: The file.
        directory: The folder.

    Returns:
        True when so.

    Examples:
        >>> is_hidden(Path("m/weights/.env"), Path("m")), is_hidden(Path("m/weights/best.pt"), Path("m"))
        (True, False)
    """
    return any(part.startswith(".") or part == "__MACOSX" for part in path.relative_to(directory).parts)


def refuse_links_out(directory: Path) -> None:
    """A link is followed when a model is published, so one may only point at something that is published too.

    Args:
        directory: The folder of the model.

    Raises:
        InvalidProduct: a link points anywhere else, as at a private file of this computer.
    """
    root = directory.resolve()
    published = [root / name for name in PUBLISHED_ENTRIES]
    for name in PUBLISHED_ENTRIES:
        entry = directory / name
        inside = entry.rglob("*") if entry.is_dir() and not entry.is_symlink() else []
        for path in (entry, *inside):
            if path.is_symlink() and not is_hidden(path, directory) and not any(
                path.resolve().is_relative_to(allowed) and not is_hidden(path.resolve(), root) for allowed in published
            ):
                raise InvalidProduct(
                    f"{path.relative_to(directory)} is a link to something that is not published: put the file itself there.",
                )


def _published_files(directory: Path) -> list[Path]:
    """The files of a model that are published.

    Args:
        directory: The folder of the model.

    Returns:
        model.yaml and everything under ``weights/`` and ``additional_info/``.
    """
    found: list[Path] = []
    for name in PUBLISHED_ENTRIES:
        entry = directory / name
        if entry.is_file():
            found.append(entry)
        elif entry.is_dir():
            found.extend(sorted(p for p in entry.rglob("*") if p.is_file() and not is_hidden(p, directory)))
    return found


class AIModelAdapter(ProductAdapter):
    """``ProductAdapter`` of an AI model, whose record always holds the weights."""
    product_type = product.AI_MODEL
    always_mirror = True

    def validate(self, input_dir: Path) -> None:
        """See ``ProductAdapter.validate``."""
        refuse_links_out(input_dir)
        refuse_credentials(input_dir / MODEL_YAML_FILENAME)
        read_model_card(input_dir)
        weights = input_dir / WEIGHTS_DIRNAME
        if not weights.is_dir() or not any(p.is_file() and not is_hidden(p, input_dir) for p in weights.rglob("*")):
            raise InvalidProduct(f"{input_dir} has no files in {WEIGHTS_DIRNAME}/, where the weights of the model go.")

    def extract_metadata(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.extract_metadata``."""
        card = read_model_card(input_dir)
        license_info = None
        if card.license:
            license_info = {
                "id": card.license, "name": card.license, "url": f"https://spdx.org/licenses/{card.license}.html",
            }
        return {
            "title": card.title,
            "description": card.description,
            "version": card.version,
            "license": license_info,
            "authors": [author.model_dump(exclude_none=True) for author in card.authors],
            "publisher": card.publisher.model_dump(exclude_none=True) if card.publisher else None,
            "copyright_holders": card.copyright_holders,
            "homepage": None,
            "training_dataset": card.training_dataset,
            "code_url": card.code_url,
            "keywords": card.keywords,
            "related_works": _base_model_relations(card),
            "contact": [{"name": card.contact.name}] if card.contact and card.contact.name else [],
            "language": card.language,
            "grants": [g.model_dump(exclude_none=True) for g in card.grants],
            "references": [p.model_dump(exclude_none=True) for p in card.related_publications],
        }

    def checkout_release(self, input_dir: Path, *, version: Optional[str]) -> Optional[str]:
        """See ``ProductAdapter.checkout_release``."""
        return None

    def prepare(
        self, input_dir: Path, output_dir: Path, *, mirror: bool, image_timeout: int,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> None:
        """See ``ProductAdapter.prepare``.

        Only model.yaml, ``weights/`` and ``additional_info/`` are taken: anything else in the folder, such as source code, is
        left out and named.
        """
        self.validate(input_dir)
        metadata = self.extract_metadata(input_dir)
        missing = [name for name in ("title", "description", "license", "authors") if not metadata.get(name)]
        if missing:
            raise InvalidProduct(f"{input_dir / MODEL_YAML_FILENAME} lacks {', '.join(missing)}: a published model needs them.")
        if warning := documentation.license_warning(read_model_card(input_dir)):
            output.say(f"[yellow]⚠[/yellow] {warning}")
        for source in _published_files(input_dir):
            destination = output_dir / source.relative_to(input_dir)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        left_out = sorted(
            entry.name for entry in input_dir.iterdir()
            if entry.name not in PUBLISHED_ENTRIES and entry.name != product.METADATA_FILENAME
        )
        if left_out:
            output.say(f"[yellow]⚠[/yellow] Not published: {', '.join(left_out)}.")

    def anonymize_coordinates(self, input_dir: Path, *, decimals: int) -> None:
        """See ``ProductAdapter.anonymize_coordinates``."""
        pass  # a model has no coordinates

    def randomize_media_ids(self, input_dir: Path, *, domain: str = "localhost") -> None:
        """See ``ProductAdapter.randomize_media_ids``."""
        pass  # a model has no media

    def extract_core_files(self, output_dir: Path, target_dir: Path) -> None:
        """See ``ProductAdapter.extract_core_files``.

        From a self-contained export, the usual one, they are taken out of its zip.
        """
        target_dir.mkdir(parents=True, exist_ok=True)
        loose = _published_files(output_dir)
        if loose:
            for source in loose:
                destination = target_dir / source.relative_to(output_dir)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
            return
        for zip_path in sorted(output_dir.glob("*.zip")):
            with zipfile.ZipFile(zip_path) as zf:
                for member in zf.infolist():
                    if member.is_dir():
                        continue
                    destination = member_path(target_dir, member.filename)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    # In pieces: the weights can be larger than the memory.
                    with zf.open(member) as source_file, destination.open("wb") as target_file:
                        shutil.copyfileobj(source_file, target_file)

    def link_media_to_hfh(self, output_dir: Path, hfh_repo_id: str) -> int:
        """See ``ProductAdapter.link_media_to_hfh``."""
        return 0  # a model has no media

    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        """See ``ProductAdapter.bundle_local_zip``."""
        with zipfile.ZipFile(zip_path, "w") as zf:
            for source in _published_files(input_dir):
                zf.write(source, source.relative_to(input_dir).as_posix())

    def readme_context(self, output_dir: Path) -> dict:
        """See ``ProductAdapter.readme_context``."""
        card = read_model_card(output_dir) if (output_dir / MODEL_YAML_FILENAME).is_file() else ModelCard()
        return {
            "model": card.model_dump(), "hub_license": hub_license(card.license or ""),
            "grants": [grant.model_dump() for grant in card.grants],
            "documentation_files": documentation.filenames(card),
        }

    def write_documentation(self, output_dir: Path, folder: str = "") -> list[str]:
        """See ``ProductAdapter.write_documentation``: the model card, the evaluation, the reproducibility and the metadata.

        They are written from model.yaml; those with nothing to say are not made. The weights are not opened.
        """
        card = read_model_card(output_dir)
        authors = [a.model_dump(exclude_none=True) for a in card.authors]
        names = ", ".join(a.name for a in card.authors if a.name)
        texts = {
            documentation.MODEL_CARD_FILENAME: documentation.render_model_card(card, names),
            documentation.EVALUATION_REPORT_FILENAME: documentation.render_evaluation_report(card),
            documentation.REPRODUCIBILITY_FILENAME: documentation.render_reproducibility(card),
            documentation.INFERENCE_FILENAME: documentation.render_inference(card),
            documentation.MODEL_METADATA_FILENAME: documentation.build_model_metadata(
                card, authors, documentation.weights_files(output_dir),
            ),
        }
        target = output_dir / folder if folder else output_dir
        target.mkdir(parents=True, exist_ok=True)
        written = []
        for name in documentation.filenames(card):
            (target / name).write_text(texts[name] or "", encoding="utf-8")
            written.append(name)
        return written

    def source_checks(self) -> list[dict]:
        """See ``ProductAdapter.source_checks``."""
        return [
            {"id": check, "label": label, "description": description, "unit": {"one": unit[0], "many": unit[1]}, "default": default}
            for check, (label, description, unit, default) in SOURCE_CHECKS.items()
        ]

    def run_source_checks(self, input_dir: Path, checks: list[str]) -> list[dict]:
        """See ``ProductAdapter.run_source_checks``: the folder is read, and not modified."""
        self.validate(input_dir)
        failures: dict[str, list[str]] = {
            "base_model_license": [w] if (w := documentation.license_warning(read_model_card(input_dir))) else [],
            "everything_published": sorted(
                entry.name for entry in input_dir.iterdir()
                if entry.name not in PUBLISHED_ENTRIES and entry.name != product.METADATA_FILENAME
            ),
        }
        results = []
        for check in checks:
            if check not in SOURCE_CHECKS:
                continue
            label, _, unit, _ = SOURCE_CHECKS[check]
            found = failures[check]
            results.append({
                "check": check, "label": label, "ok": not found, "total": len(found), "failures": found[:200], "truncated": len(found) > 200,
                "message": "Passed." if not found else f"{len(found)} {unit[0] if len(found) == 1 else unit[1]} fail it.",
                "failure_message": "What fails it.",
            })
        return results

    def completeness_data(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.completeness_data``: what the metadata says and the whole model card."""
        card = read_model_card(input_dir).model_dump(exclude_none=True)
        return {**self.extract_metadata(input_dir), **{k: v for k, v in card.items() if v not in ("", [], {})}}

    def record_summary(self, output_dir: Path) -> str:
        """See ``ProductAdapter.record_summary``: the documents beside the README, as HTML."""
        documents = [n for n in sorted(documentation.DOCUMENTATION_FILENAMES) if (output_dir / n).is_file()]
        if not documents:
            return ""
        return "<h3>Documentation</h3><p>Beside the README: " + ", ".join(f"<code>{n}</code>" for n in documents) + ".</p>"
