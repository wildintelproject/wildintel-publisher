"""The documentation of a YOLO dataset: the optional sections ``data.yaml`` may give, and the files written from them and from the data.

Nothing is invented: a section the user did not give is not written, and a file that has nothing to say is not made. What can be
told from the data alone (the classes, the statistics, the checks) goes in the files that are always made.

The record of Zenodo or B2SHARE keeps loose files, no folders, so these live beside the README instead of in ``documentation/``.
"""
from __future__ import annotations

import json
from datetime import date
from typing import Annotated, Any, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, field_validator, model_validator

from wildintel_publisher.shared.language import normalize_language
from wildintel_publisher.shared.orcid import normalize_orcid

METHODOLOGY_FILENAME = "methodology.md"
ANNOTATION_GUIDELINES_FILENAME = "annotation_guidelines.md"
DATA_DICTIONARY_FILENAME = "data_dictionary.md"
QUALITY_REPORT_FILENAME = "quality_report.md"
DATASET_METADATA_FILENAME = "dataset_metadata.json"
DOCUMENTATION_FILENAMES = frozenset({
    METHODOLOGY_FILENAME, ANNOTATION_GUIDELINES_FILENAME, DATA_DICTIONARY_FILENAME, QUALITY_REPORT_FILENAME,
    DATASET_METADATA_FILENAME,
})
# Where a dataset that already has one of these documents keeps it: it is used as it is, not written again.
OWN_DOCUMENTATION_DIRNAME = "documentation"
# How many examples of a problem the quality report lists.
MAX_EXAMPLES = 10


def _as_text(value: Any) -> Any:
    """A scalar of YAML as text: a date as ISO, a number as it reads.

    Args:
        value: What YAML gave.

    Returns:
        The text, or the value if it is not a scalar.

    Examples:
        >>> _as_text(date(2026, 1, 31)), _as_text(8.3), _as_text("  x  "), _as_text(None)
        ('2026-01-31', '8.3', 'x', None)
    """
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return value
    text = str(value).strip()
    return text or None


Text = Annotated[Optional[str], BeforeValidator(_as_text)]


def _texts(value: Any) -> Any:
    """A list of texts, the blank ones out; a lone text is a list of one.

    Args:
        value: What YAML gave.

    Returns:
        The list, or the value if it is not one.

    Examples:
        >>> _texts(["a", " ", None, "b"]), _texts("a"), _texts(None)
        (['a', 'b'], ['a'], [])
    """
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if isinstance(value, list):
        return [text for text in (_as_text(v) for v in value) if text]
    return value


TextList = Annotated[list[str], BeforeValidator(_texts)]


class Period(BaseModel):
    """When the data was acquired."""

    model_config = ConfigDict(extra="ignore")

    start: Text = None
    end: Text = None

    @model_validator(mode="after")
    def _end_not_before_start(self) -> "Period":
        """The end does not come before the start (ISO dates read in order as text)."""
        if self.start and self.end and self.end < self.start:
            raise ValueError("the end of the period is before its start")
        return self


class Acquisition(BaseModel):
    """How the data was obtained."""

    model_config = ConfigDict(extra="ignore")

    description: Text = None
    period: Optional[Period] = None


def _people(value: Any) -> Any:
    """A list of people; a bare name is a person with only a name, a blank one is out.

    Args:
        value: What YAML gave.

    Returns:
        The list, or the value if it is not one.

    Examples:
        >>> _people(["Jane", {"name": "Joe", "orcid": "0000-0002-1825-0097"}, " ", None])
        [{'name': 'Jane'}, {'name': 'Joe', 'orcid': '0000-0002-1825-0097'}]
        >>> _people("Jane"), _people(None)
        ([{'name': 'Jane'}], [])
    """
    if value is None:
        return []
    if isinstance(value, (str, dict)):
        value = [value]
    if not isinstance(value, list):
        return value
    people: list[Any] = []
    for entry in value:
        if isinstance(entry, dict):
            if any(_as_text(v) for v in entry.values()):
                people.append(entry)
        elif (text := _as_text(entry)):
            people.append({"name": text})
    return people


class Annotator(BaseModel):
    """Someone who labelled the data."""

    model_config = ConfigDict(extra="ignore")

    name: Text = None
    affiliation: Text = None
    orcid: Text = None

    @field_validator("orcid")
    @classmethod
    def _an_orcid_id(cls, value: Optional[str]) -> Optional[str]:
        """The ORCID iD, without the address of orcid.org."""
        return normalize_orcid(value) if value else None

    @model_validator(mode="after")
    def _has_a_name(self) -> "Annotator":
        """Someone listed has a name."""
        if not self.name:
            raise ValueError("an annotator needs a name")
        return self

    def line(self) -> str:
        """The person as a line of the guidelines.

        Examples:
            >>> Annotator(name="Jane", affiliation="UHU", orcid="0000-0002-1825-0097").line()
            'Jane (UHU) · https://orcid.org/0000-0002-1825-0097'
        """
        text = f"{self.name} ({self.affiliation})" if self.affiliation else str(self.name)
        return f"{text} · https://orcid.org/{self.orcid}" if self.orcid else text


class Annotation(BaseModel):
    """How the data was labelled."""

    model_config = ConfigDict(extra="ignore")

    tool: Text = None
    criteria: Text = None
    annotators: Annotated[list[Annotator], BeforeValidator(_people)] = Field(default_factory=list)


class Usage(BaseModel):
    """What it takes to use the dataset."""

    model_config = ConfigDict(extra="ignore")

    yolo_version: Text = None
    python: Text = None
    dependencies: TextList = Field(default_factory=list)
    train_example: Text = None


class Publication(BaseModel):
    """A work related to the dataset."""

    model_config = ConfigDict(extra="ignore")

    citation: str
    doi: Text = None

    @field_validator("citation")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        """A citation says something."""
        if not value.strip():
            raise ValueError("a related publication needs its citation")
        return value.strip()


class Grant(BaseModel):
    """A grant that funded the dataset: the DOI of the funder and the code of the grant, which is how Zenodo names it."""

    model_config = ConfigDict(extra="ignore")

    funder_doi: str
    code: str
    funder: Text = None
    title: Text = None

    @field_validator("funder_doi")
    @classmethod
    def _a_funder_doi(cls, value: str) -> str:
        """The DOI of the funder (Crossref Funder ID), without the address of doi.org."""
        text = value.strip()
        for prefix in ("https://doi.org/", "http://doi.org/", "doi.org/", "doi:"):
            if text.lower().startswith(prefix):
                text = text[len(prefix):]
        if not text.startswith("10.") or "/" not in text:
            raise ValueError(f"{value!r} is not the DOI of a funder (like 10.13039/501100000780)")
        return text

    @field_validator("code")
    @classmethod
    def _a_code(cls, value: str) -> str:
        """A grant has a code."""
        if not value.strip():
            raise ValueError("a grant needs its code")
        return value.strip()


class Contact(BaseModel):
    """Who answers about the dataset."""

    model_config = ConfigDict(extra="ignore")

    name: Text = None
    email: Text = None

    @field_validator("email")
    @classmethod
    def _an_address(cls, value: Optional[str]) -> Optional[str]:
        """An email has an at sign between two parts."""
        if value and (value.count("@") != 1 or not all(value.split("@"))):
            raise ValueError(f"{value!r} is not an email address")
        return value


class Documentation(BaseModel):
    """The optional documentation sections of data.yaml; all of them may be missing.

    Examples:
        >>> parse({"limitations": "Synthetic.", "acquisition": {"period": {"start": date(2026, 1, 1)}}}).acquisition.period.start
        '2026-01-01'
        >>> parse({}).is_empty
        True
    """

    model_config = ConfigDict(extra="ignore")

    acquisition: Optional[Acquisition] = None
    annotation: Optional[Annotation] = None
    inclusion_criteria: Text = None
    preprocessing: Text = None
    limitations: Text = None
    # What the datasets cards ask besides the limitations (Hugging Face, Croissant): for what it was made, whether it shows people,
    # what it is known to be skewed by, and how it was divided into splits.
    intended_use: Text = None
    personal_data: Text = None
    known_biases: Text = None
    split_method: Text = None
    usage: Optional[Usage] = None
    related_publications: list[Publication] = Field(default_factory=list)
    contact: Optional[Contact] = None
    # Record-level data for the repositories rather than text of a document: three letters ISO 639-3, and the grants of the funders.
    language: Text = None
    grants: list[Grant] = Field(default_factory=list)

    @field_validator("language")
    @classmethod
    def _a_language(cls, value: Optional[str]) -> Optional[str]:
        """The language as three letters."""
        return normalize_language(value) if value else None

    @property
    def is_empty(self) -> bool:
        """Whether no section says anything."""
        return not any(has_content(value) for value in self.model_dump().values())

    @property
    def has_methodology(self) -> bool:
        """Whether there is something for the methodology: how it was acquired, chosen, processed, or what it cannot be used for."""
        return any(has_content(v) for v in (
            self.acquisition.model_dump() if self.acquisition else None, self.inclusion_criteria, self.preprocessing,
            self.limitations, self.intended_use, self.personal_data, self.known_biases, self.split_method,
        ))

    @property
    def has_annotation(self) -> bool:
        """Whether it says how the data was labelled."""
        return self.annotation is not None and has_content(self.annotation.model_dump())


def has_content(value: Any) -> bool:
    """Whether a value, or anything inside it, says something.

    Args:
        value: A text, a list, a mapping or None.

    Returns:
        True if it does.

    Examples:
        >>> has_content({"a": None, "b": {"c": []}}), has_content({"a": [{"b": "x"}]}), has_content("")
        (False, True, False)
    """
    if isinstance(value, dict):
        return any(has_content(v) for v in value.values())
    if isinstance(value, list):
        return any(has_content(v) for v in value)
    return bool(value)


def parse(data: dict) -> Documentation:
    """The sections of a ``data.yaml`` already read; a section that is not valid is left out.

    Args:
        data: The content of data.yaml.

    Returns:
        The sections.
    """
    try:
        return Documentation.model_validate(data)
    except ValidationError:
        # One bad section must not hide the others: they are read one at a time.
        good: dict[str, Any] = {}
        for key in Documentation.model_fields:
            if key not in data:
                continue
            try:
                Documentation.model_validate({key: data[key]})
            except ValidationError:
                continue
            good[key] = data[key]
        return Documentation.model_validate(good)


def problems(data: dict) -> list[str]:
    """What is wrong with the sections of a ``data.yaml``, one line each.

    Args:
        data: The content of data.yaml.

    Returns:
        The problems; empty if all are valid.

    Examples:
        >>> problems({"contact": {"email": "nobody"}})
        ["contact.email: Value error, 'nobody' is not an email address"]
        >>> problems({"limitations": "x"})
        []
    """
    try:
        Documentation.model_validate({k: v for k, v in data.items() if k in Documentation.model_fields})
    except ValidationError as exc:
        return [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
    return []


def filenames(documentation: Documentation) -> list[str]:
    """The documents a dataset gets: the data dictionary, the quality report and the metadata always; the others if there is something to say.

    Args:
        documentation: The sections.

    Returns:
        The names, in the order of the README.

    Examples:
        >>> filenames(parse({}))
        ['data_dictionary.md', 'quality_report.md', 'dataset_metadata.json']
        >>> filenames(parse({"limitations": "x", "annotation": {"tool": "CVAT"}}))
        ['methodology.md', 'annotation_guidelines.md', 'data_dictionary.md', 'quality_report.md', 'dataset_metadata.json']
    """
    names = []
    if documentation.has_methodology:
        names.append(METHODOLOGY_FILENAME)
    if documentation.has_annotation:
        names.append(ANNOTATION_GUIDELINES_FILENAME)
    return [*names, DATA_DICTIONARY_FILENAME, QUALITY_REPORT_FILENAME, DATASET_METADATA_FILENAME]


def acknowledged_work(documentation: Documentation) -> str:
    """What the acknowledgements thank for, from what the dataset declares; empty if it declares nothing.

    Args:
        documentation: The sections.

    Returns:
        For example ``"data collection and annotation"``.

    Examples:
        >>> acknowledged_work(parse({})), acknowledged_work(parse({"annotation": {"tool": "CVAT"}}))
        ('', 'annotation')
        >>> acknowledged_work(parse({"acquisition": {"description": "Cameras"}, "annotation": {"tool": "CVAT"}}))
        'data collection and annotation'
    """
    work = []
    if documentation.acquisition and has_content(documentation.acquisition.model_dump()):
        work.append("data collection")
    if documentation.has_annotation:
        work.append("annotation")
    return " and ".join(work)


def _section(title: str, body: Optional[str]) -> str:
    """A section of Markdown, or nothing if there is no body.

    Args:
        title: Its heading.
        body: Its text.

    Returns:
        The section, ending in a blank line.
    """
    return f"## {title}\n\n{body.strip()}\n\n" if body and body.strip() else ""


def render_methodology(title: str, documentation: Documentation) -> Optional[str]:
    """The methodology: acquisition, inclusion, preprocessing, the splits, the intended use, personal data, biases and limitations.

    Args:
        title: The title of the dataset.
        documentation: The sections.

    Returns:
        The Markdown, or None if there is nothing to say.

    Examples:
        >>> render_methodology("D", parse({}))  is None
        True
        >>> print(render_methodology("D", parse({"limitations": "Only synthetic."})).strip())
        # Methodology of D
        <BLANKLINE>
        ## Limitations
        <BLANKLINE>
        Only synthetic.
    """
    if not documentation.has_methodology:
        return None
    acquisition = documentation.acquisition
    period = acquisition.period if acquisition else None
    when = ""
    if period and (period.start or period.end):
        when = f"Data acquired from {period.start or '(not stated)'} to {period.end or '(not stated)'}."
    text = f"# Methodology of {title}\n\n"
    text += _section("Data acquisition", "\n\n".join(p for p in (acquisition.description if acquisition else None, when) if p))
    text += _section("Inclusion and exclusion criteria", documentation.inclusion_criteria)
    text += _section("Preprocessing", documentation.preprocessing)
    text += _section("How the splits were made", documentation.split_method)
    text += _section("Intended use", documentation.intended_use)
    text += _section("Personal data", documentation.personal_data)
    text += _section("Known biases", documentation.known_biases)
    text += _section("Limitations", documentation.limitations)
    return text


BOX_FORMAT = (
    "Each image has a label file with the same name and the extension `.txt`, in `labels/<split>/`. Each line is one object:\n\n"
    "```\nclass cx cy w h\n```\n\n"
    "- `class` is the number of the class, as in the table above.\n"
    "- `cx`, `cy` are the centre of the box, `w`, `h` its width and height. All four are **normalized**: "
    "x values are divided by the width of the image and y values by its height, so they are between 0 and 1. "
    "To get pixels, multiply `cx` and `w` by the width, `cy` and `h` by the height.\n"
    "- A segmentation label has `class x1 y1 x2 y2 ...` instead: the normalized points of a polygon.\n"
    "- An empty label file is an image with no object (a background image)."
)


def render_annotation_guidelines(title: str, documentation: Documentation) -> Optional[str]:
    """How the data was labelled, and how to read the labels.

    Args:
        title: The title of the dataset.
        documentation: The sections.

    Returns:
        The Markdown, or None if the dataset does not say how it was labelled.

    Examples:
        >>> render_annotation_guidelines("D", parse({})) is None
        True
        >>> "CVAT" in render_annotation_guidelines("D", parse({"annotation": {"tool": "CVAT"}}))
        True
    """
    annotation = documentation.annotation
    if not documentation.has_annotation or annotation is None:
        return None
    text = f"# Annotation guidelines of {title}\n\n"
    text += _section("Tool", annotation.tool)
    text += _section("Criteria", annotation.criteria)
    if annotation.annotators:
        text += _section("Annotators", "\n".join(f"- {person.line()}" for person in annotation.annotators))
    text += _section("Format of the labels", BOX_FORMAT)
    return text


def render_data_dictionary(
    title: str, class_stats: list[dict], splits: list[dict], split_dirs: list[str], *, zipped: bool = True,
) -> str:
    """What each class and each file of the dataset is.

    Args:
        title: The title of the dataset.
        class_stats: ``name`` and ``objects`` of each class, in the order of its number.
        splits: ``split``, ``images``, ``labeled_images`` and ``objects`` of each split.
        split_dirs: The splits there are, such as ``train``.
        zipped: Whether the files are in a zip, or loose as on Hugging Face Hub.

    Returns:
        The Markdown.

    Examples:
        >>> text = render_data_dictionary("D", [{"name": "deer", "objects": 3}], [], ["train"])
        >>> "| 0 | deer | 3 |" in text and "images/train/" in text
        True
    """
    rows = "\n".join(f"| {i} | {c['name']} | {c['objects']:,} |" for i, c in enumerate(class_stats))
    layout = "\n".join(f"- `images/{s}/` and `labels/{s}/`: the {s} split." for s in split_dirs)
    return (
        f"# Data dictionary of {title}\n\n"
        f"## Classes\n\n| Id | Name | Objects |\n|---:|---|---:|\n{rows}\n\n"
        f"## Files\n\n- `data.yaml`: the YOLO configuration: the splits, the number of classes (`nc`) and their names.\n"
        f"{layout}\n\n"
        f"## Labels\n\n{BOX_FORMAT}\n\n"
        "## Where the files are\n\n" + (
            "The images, labels and `data.yaml` are in `yolo.zip`; the README, the documents and the checksums are beside it.\n"
            if zipped else
            "The images, labels and `data.yaml` are loose files; the documents are in `documentation/`.\n"
        )
    )


def _size(pair: Optional[list[int]]) -> str:
    """A size as ``width x height``.

    Args:
        pair: Width and height, or None.

    Returns:
        The text.
    """
    return f"{pair[0]} x {pair[1]}" if pair else "unknown"


def render_quality_report(title: str, stats: dict, checks: list[dict]) -> str:
    """The quality report: the numbers of the dataset and the result of the checks.

    Args:
        title: The title of the dataset.
        stats: What ``yolo_adapter.full_statistics`` gives.
        checks: The structure checks, each with ``label``, ``ok`` and ``message``.

    Returns:
        The Markdown.

    Examples:
        >>> stats = {"total_images": 2, "total_objects": 3, "empty_images": 1, "images_without_labels": 0, "splits": [],
        ...          "classes": [], "objects_per_image": {"mean": 1.5, "max": 2}, "resolution": None, "unreadable_images": 0,
        ...          "duplicates": {"groups": 0, "across_splits": 0, "examples": []}}
        >>> "Total images | 2" in render_quality_report("D", stats, [])
        True
    """
    per_image = stats["objects_per_image"]
    text = f"# Quality report of {title}\n\n## Totals\n\n| | |\n|---|---:|\n"
    text += f"| Total images | {stats['total_images']:,} |\n| Total annotations | {stats['total_objects']:,} |\n"
    text += f"| Images without objects | {stats['empty_images']:,} |\n"
    text += f"| Images without a label file | {stats['images_without_labels']:,} |\n"
    text += f"| Objects per image (mean, max) | {per_image['mean']:.2f}, {per_image['max']} |\n"
    resolution = stats["resolution"]
    if resolution:
        text += (
            f"| Resolution, smallest | {_size(resolution['min'])} |\n| Resolution, largest | {_size(resolution['max'])} |\n"
            f"| Resolution, mean | {_size(resolution['mean'])} |\n"
        )
    if stats["unreadable_images"]:
        text += f"| Images that could not be read | {stats['unreadable_images']:,} |\n"
    text += "\n## Splits\n\n| Split | Images | Share | Labeled images | Objects |\n|---|---:|---:|---:|---:|\n"
    text += "".join(
        f"| {s['split']} | {s['images']:,} | {s['percent_images']:.1f} % | {s['labeled_images']:,} | {s['objects']:,} |\n"
        for s in stats["splits"]
    )
    text += "\n## Classes\n\n| Class | Objects | Share |\n|---|---:|---:|\n"
    text += "".join(f"| {c['name']} | {c['objects']:,} | {c['percent']:.1f} % |\n" for c in stats["classes"])
    duplicates = stats["duplicates"]
    text += "\n## Duplicates\n\n"
    if not duplicates["groups"]:
        text += "No two images have the same content.\n"
    else:
        text += (
            f"{duplicates['groups']:,} image(s) appear more than once by content; "
            f"{duplicates['across_splits']:,} of them in more than one split, which can inflate an evaluation.\n"
        )
        for example in duplicates["examples"]:
            text += f"- {', '.join(f'`{path}`' for path in example)}\n"
    if checks:
        text += "\n## Checks\n\n| Check | Result |\n|---|---|\n"
        text += "".join(f"| {c['label']} | {'passed' if c['ok'] else 'FAILED'}: {c['message']} |\n" for c in checks)
    return text


def build_dataset_metadata(metadata: dict, documentation: Documentation, stats: dict, class_names: list[str]) -> str:
    """The structured metadata of the dataset, as JSON.

    Args:
        metadata: What ``extract_metadata`` gives: title, description, version, license, authors…
        documentation: The sections.
        stats: What ``yolo_adapter.full_statistics`` gives.
        class_names: The classes, in the order of their number.

    Returns:
        The JSON text.

    Examples:
        >>> data = json.loads(build_dataset_metadata({"title": "D"}, parse({"limitations": "x"}), {"total_images": 1}, ["a"]))
        >>> data["title"], data["limitations"], data["classes"], data["statistics"]["total_images"]
        ('D', 'x', ['a'], 1)
    """
    keys = (
        "title", "description", "version", "license", "authors", "publisher", "copyright_holders", "keywords", "homepage",
        "collection_period",
    )
    data: dict[str, Any] = {key: metadata[key] for key in keys if metadata.get(key)}
    data.update(documentation.model_dump(exclude_none=True, exclude_defaults=True))
    data["classes"] = class_names
    data["statistics"] = {k: v for k, v in stats.items() if k != "duplicates"}
    data["format"] = "YOLO"
    return json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n"
