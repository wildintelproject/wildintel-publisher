"""How complete the description of a product is, at three levels.

* **required**: without it the product cannot be published (title, description, version, license, authors).
* **recommended**: what a record needs to be found, cited and understood by others.
* **advanced**: what makes it reproducible and reusable by someone who was not there.

Only the required level blocks anything; the other two say what is missing and nothing more. Nothing is guessed: a field counts
as there when the authors gave it.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from wildintel_publisher.modules.products.domain.envelope import REQUIRED_METADATA_FIELDS


class Level(str, Enum):
    """The three levels, from what is needed to what is only good to have."""

    REQUIRED = "required"
    RECOMMENDED = "recommended"
    ADVANCED = "advanced"


@dataclass(frozen=True)
class Check:
    """One thing a product may say.

    Attributes:
        level: How much it matters.
        key: Where it is in the data; a dot goes into a section (``training.seed``) and a list is searched in each of its items
            (``authors.orcid`` is there if any author has one).
        label: What it is, for a person to read.
        minimum: How many values it needs (3 for the keywords).
    """

    level: Level
    key: str
    label: str
    minimum: int = 1


@dataclass(frozen=True)
class Finding:
    """What a check found.

    Attributes:
        level: Its level.
        key: What it looked for.
        label: What it is.
        present: Whether the product says it.
    """

    level: Level
    key: str
    label: str
    present: bool


def _values(data: Any, parts: list[str]) -> list[Any]:
    """The values found at a path, going through the lists that are on the way.

    Args:
        data: A dict, a list or a value.
        parts: The names to follow.

    Returns:
        The leaves found that are not empty.

    Examples:
        >>> _values({"authors": [{"orcid": "x"}, {"name": "B"}]}, ["authors", "orcid"])
        ['x']
        >>> _values({"a": {"b": []}}, ["a", "b"]), _values({"a": None}, ["a"])
        ([], [])
    """
    if isinstance(data, list):
        return [v for item in data for v in _values(item, parts)]
    if not parts:
        return [] if not data else [data]  # None, "", [], {} and 0 say nothing
    if not isinstance(data, dict):
        return []
    return _values(data.get(parts[0]), parts[1:])


def _count(data: dict, key: str) -> int:
    """How many values a key has: the items of a list, or one.

    Args:
        data: The metadata.
        key: A path with dots.

    Returns:
        The number.

    Examples:
        >>> _count({"keywords": ["a", "b"]}, "keywords"), _count({"title": "T"}, "title"), _count({}, "title")
        (2, 1, 0)
    """
    head, *rest = key.split(".")
    value = data.get(head)
    if isinstance(value, list) and not rest:
        return len([v for v in value if v])
    return len(_values(value, rest))


def evaluate(checks: list[Check], data: dict) -> list[Finding]:
    """Looks for each check in the data.

    Args:
        checks: What to look for.
        data: What the product says.

    Returns:
        One finding per check, in the same order.

    Examples:
        >>> [f.present for f in evaluate([Check(Level.RECOMMENDED, "keywords", "k", 3)], {"keywords": ["a", "b"]})]
        [False]
    """
    # A snapshot of the code with no git history (a folder or a zip) has no tag to have: it is the version of its CITATION.cff.
    snapshot = bool(data.get("source_snapshot"))
    return [Finding(c.level, c.key, c.label, (snapshot and c.key == "release_tag") or _count(data, c.key) >= c.minimum) for c in checks]


_REQUIRED = [Check(Level.REQUIRED, key, key) for key in REQUIRED_METADATA_FIELDS]
_COMMON_RECOMMENDED = [
    Check(Level.RECOMMENDED, "keywords", "at least 3 keywords", 3),
    Check(Level.RECOMMENDED, "language", "language of the documentation"),
    Check(Level.RECOMMENDED, "authors.orcid", "ORCID of an author"),
    Check(Level.RECOMMENDED, "contact", "who answers (contact)"),
    Check(Level.RECOMMENDED, "grants", "funding (grants)"),
]

CHECKS: dict[str, list[Check]] = {
    "software": [
        *_REQUIRED, Check(Level.REQUIRED, "release_tag", "a git tag for the version"), *_COMMON_RECOMMENDED,
        Check(Level.RECOMMENDED, "repository_code", "address of the code repository"),
        Check(Level.RECOMMENDED, "documentation_url", "documentation"),
        Check(Level.RECOMMENDED, "issue_tracker", "where to report problems"),
        Check(Level.RECOMMENDED, "programming_languages", "programming language"),
        Check(Level.RECOMMENDED, "requirements", "requirements"),
        Check(Level.ADVANCED, "operating_systems", "operating systems"),
        Check(Level.ADVANCED, "installation", "how to install it"),
        Check(Level.ADVANCED, "usage", "how to use it"),
        Check(Level.ADVANCED, "contributing", "how to contribute"),
        Check(Level.ADVANCED, "runtime_platform", "runtime platform"),
        Check(Level.ADVANCED, "application_category", "category of the application"),
        Check(Level.ADVANCED, "release_notes", "release notes"),
        Check(Level.ADVANCED, "build_instructions", "build instructions"),
        Check(Level.ADVANCED, "continuous_integration", "continuous integration"),
        Check(Level.ADVANCED, "contributors", "other contributors with a role"),
        Check(Level.ADVANCED, "related_works", "related works (datasets, models, publications)"),
    ],
    "ai_model": [
        *_REQUIRED, *_COMMON_RECOMMENDED,
        Check(Level.RECOMMENDED, "task", "task"),
        Check(Level.RECOMMENDED, "architecture", "architecture"),
        Check(Level.RECOMMENDED, "classes", "classes"),
        Check(Level.RECOMMENDED, "metrics", "metrics"),
        Check(Level.RECOMMENDED, "limitations", "limitations"),
        Check(Level.RECOMMENDED, "intended_use", "intended use"),
        Check(Level.RECOMMENDED, "training_dataset", "the dataset it was trained with"),
        Check(Level.RECOMMENDED, "base_model.name", "the model it comes from, if any"),
        Check(Level.ADVANCED, "base_model.license", "license of the base model"),
        Check(Level.ADVANCED, "out_of_scope", "what it must not be used for"),
        Check(Level.ADVANCED, "ethics", "ethical considerations"),
        Check(Level.ADVANCED, "code_url", "address of its code"),
        Check(Level.ADVANCED, "code_license", "license of its code"),
        Check(Level.ADVANCED, "training.methodology", "training methodology"),
        Check(Level.ADVANCED, "training.hyperparameters", "hyperparameters"),
        Check(Level.ADVANCED, "training.seed", "random seed"),
        Check(Level.ADVANCED, "training.code_commit", "commit of the training code"),
        Check(Level.ADVANCED, "training.library_versions", "versions of the libraries"),
        Check(Level.ADVANCED, "training.split_strategy", "how the data was split"),
        Check(Level.ADVANCED, "evaluation.dataset", "the data it was evaluated on"),
        Check(Level.ADVANCED, "evaluation.per_class", "results per class"),
        Check(Level.ADVANCED, "evaluation.thresholds", "thresholds used"),
        Check(Level.ADVANCED, "inference.preprocessing", "preprocessing for inference"),
        Check(Level.ADVANCED, "inference.output_format", "format of the output"),
        Check(Level.ADVANCED, "usage.python", "Python version"),
        Check(Level.ADVANCED, "usage.operating_systems", "operating systems"),
        Check(Level.ADVANCED, "usage.min_gpu", "the least GPU it needs"),
    ],
    "yolo": [
        *_REQUIRED, *_COMMON_RECOMMENDED,
        Check(Level.RECOMMENDED, "acquisition", "how the images were obtained"),
        Check(Level.RECOMMENDED, "annotation", "how the images were annotated"),
        Check(Level.RECOMMENDED, "limitations", "limitations"),
        Check(Level.RECOMMENDED, "intended_use", "intended use"),
        Check(Level.ADVANCED, "inclusion_criteria", "which images were included"),
        Check(Level.ADVANCED, "preprocessing", "what was done to the images"),
        Check(Level.ADVANCED, "split_method", "how the data was split"),
        Check(Level.ADVANCED, "known_biases", "known biases"),
        Check(Level.ADVANCED, "personal_data", "personal data in the images"),
        Check(Level.ADVANCED, "usage", "how to use it"),
        Check(Level.ADVANCED, "related_publications", "related publications"),
    ],
    "image_gallery": [
        *_REQUIRED, *_COMMON_RECOMMENDED,
        Check(Level.RECOMMENDED, "credit", "how to credit the images"),
        Check(Level.RECOMMENDED, "privacy.coordinates", "what was done about positions"),
        Check(Level.RECOMMENDED, "catalog.rows", "a catalog that describes the images"),
        Check(Level.RECOMMENDED, "catalog.alt_text", "alternative text of the images"),
        Check(Level.RECOMMENDED, "catalog.creator", "creator of the images"),
        Check(Level.RECOMMENDED, "catalog.license", "license of the images that differ from the gallery"),
        Check(Level.ADVANCED, "acquisition.method", "how the images were obtained"),
        Check(Level.ADVANCED, "acquisition.period_start", "when they were obtained"),
        Check(Level.ADVANCED, "selection", "how the images were chosen"),
        Check(Level.ADVANCED, "processing", "what was done to the images"),
        Check(Level.ADVANCED, "ethics", "ethical considerations"),
        Check(Level.ADVANCED, "catalog.source", "where each image comes from"),
        Check(Level.ADVANCED, "catalog.copyright_holder", "who holds the rights of each image"),
        Check(Level.ADVANCED, "catalog.captured_at", "when each image was taken"),
        Check(Level.ADVANCED, "related_works", "related works (the dataset they come from…)"),
    ],
}


def check_completeness(product_type: str, data: dict) -> list[Finding]:
    """How complete a product is.

    Args:
        product_type: ``software``, ``ai_model``, ``yolo`` or ``image_gallery``.
        data: What the adapter gives of it (see ``ProductAdapter.completeness_data``).

    Returns:
        The findings, in the order of the checks; none for a type without checks.
    """
    return evaluate(CHECKS.get(product_type, []), data)


def summarize(findings: list[Finding]) -> dict[Level, tuple[int, int]]:
    """How many of the checks of each level are met.

    Args:
        findings: What ``check_completeness`` gave.

    Returns:
        For each level, the met and the total.

    Examples:
        >>> f = [Finding(Level.REQUIRED, "a", "a", True), Finding(Level.REQUIRED, "b", "b", False)]
        >>> summarize(f)[Level.REQUIRED]
        (1, 2)
    """
    return {
        level: (sum(f.present for f in findings if f.level is level), sum(1 for f in findings if f.level is level))
        for level in Level
    }
