"""The documentation of an AI model: the optional sections ``model.yaml`` may give, and the files written from them.

Nothing is invented: a section the user did not give is not written, and a file that has nothing to say is not made. The model
card and the metadata are always made, from what model.yaml says. No source code is published, so the dependencies and the example
of inference are text of ``reproducibility.md``.

The record of Zenodo or B2SHARE keeps loose files, no folders, so these live beside the README; Hugging Face Hub keeps them in
``documentation/``.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from wildintel_publisher.modules.products.infrastructure.yolo_documentation import Text, TextList

MODEL_CARD_FILENAME = "model_card.md"
EVALUATION_REPORT_FILENAME = "evaluation_report.md"
REPRODUCIBILITY_FILENAME = "reproducibility.md"
MODEL_METADATA_FILENAME = "model_metadata.json"
DOCUMENTATION_FILENAMES = frozenset({
    MODEL_CARD_FILENAME, EVALUATION_REPORT_FILENAME, REPRODUCIBILITY_FILENAME, MODEL_METADATA_FILENAME,
})


class ModelOrigin(BaseModel):
    """The model this one was trained from, whose license limits what can be done with the weights."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    name: Text = None
    url: Text = None
    license: Text = None


class ModelTraining(BaseModel):
    """How the model was trained."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    methodology: Text = None
    hyperparameters: dict[str, str] = Field(default_factory=dict)
    epochs: Text = None
    hardware: Text = None


class ModelEvaluation(BaseModel):
    """How it was measured, on data that was not used to train it."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    dataset: Text = None
    # Per class: {"circle": {"precision": "0.9", "recall": "0.8"}}
    per_class: dict[str, dict[str, str]] = Field(default_factory=dict)
    inference_time: Text = None
    hardware: Text = None
    framework_version: Text = None
    notes: Text = None


class ModelUsage(BaseModel):
    """What it takes to run it."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    python: Text = None
    dependencies: TextList = Field(default_factory=list)
    inference_example: Text = None


def _line(label: str, value: Any) -> str:
    """A line of a list, or nothing if there is no value.

    Args:
        label: What it is.
        value: Its value.

    Returns:
        The line, with its break.

    Examples:
        >>> _line("Epochs", "100"), _line("Epochs", None)
        ('- **Epochs:** 100\\n', '')
    """
    return f"- **{label}:** {value}\n" if value else ""


def _section(title: str, body: str) -> str:
    """A section of a document; nothing if it has no body.

    Args:
        title: Its heading.
        body: Its text.

    Returns:
        The section, ending in a blank line.
    """
    return f"## {title}\n\n{body.strip()}\n\n" if body and body.strip() else ""


def _table(rows: list[tuple[str, str]], head: tuple[str, str] = ("Metric", "Value")) -> str:
    """A table of two columns.

    Args:
        rows: Its rows.
        head: Its titles.

    Returns:
        The table.

    Examples:
        >>> _table([("mAP50", "0.9")])
        '| Metric | Value |\\n|--------|-------|\\n| mAP50 | 0.9 |\\n'
    """
    return "".join([f"| {head[0]} | {head[1]} |\n", "|--------|-------|\n", *[f"| {a} | {b} |\n" for a, b in rows]])


def has_evaluation(card: Any) -> bool:
    """Whether there is something to say of how it was measured.

    Args:
        card: The ``ModelCard``.

    Returns:
        Whether it has metrics or an ``evaluation`` section with something in it.
    """
    evaluation = card.evaluation
    return bool(card.metrics) or (evaluation is not None and any(evaluation.model_dump().values()))


def has_reproducibility(card: Any) -> bool:
    """Whether there is something for the reproducibility document.

    Args:
        card: The ``ModelCard``.

    Returns:
        Whether it has a training, a usage or a base model with something in it.
    """
    return any(part is not None and any(part.model_dump().values()) for part in (card.training, card.usage, card.base_model))


def filenames(card: Any) -> list[str]:
    """The documents a card calls for, in the order of the README.

    Args:
        card: The ``ModelCard``.

    Returns:
        Their names: the card always, the others when there is something to say.
    """
    names = [MODEL_CARD_FILENAME]
    if has_evaluation(card):
        names.append(EVALUATION_REPORT_FILENAME)
    if has_reproducibility(card):
        names.append(REPRODUCIBILITY_FILENAME)
    return [*names, MODEL_METADATA_FILENAME]


def license_warning(card: Any) -> Optional[str]:
    """A warning when the license of the model is not the one of the model it comes from.

    A model trained from another may only be published under terms its base allows; this cannot know them, so it only points at
    a difference for the author to look at.

    Args:
        card: The ``ModelCard``.

    Returns:
        The warning, or None.

    Examples:
        >>> from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import ModelCard
        >>> license_warning(ModelCard(license="MIT", base_model={"name": "YOLOv8", "license": "AGPL-3.0"}))
        'The license of this model (MIT) is not the one of its base model YOLOv8 (AGPL-3.0): check that the base model allows publishing the weights under it.'
        >>> license_warning(ModelCard(license="AGPL-3.0", base_model={"license": "AGPL-3.0"})) is None
        True
    """
    base = card.base_model
    if not (base and base.license and card.license) or base.license.strip().lower() == card.license.strip().lower():
        return None
    which = f"base model {base.name}" if base.name else "base model"
    return (
        f"The license of this model ({card.license}) is not the one of its {which} ({base.license}): "
        "check that the base model allows publishing the weights under it."
    )


def render_model_card(card: Any, authors: str) -> str:
    """The model card: what the model is, what it is for, how it was made and measured, and what it cannot do.

    Args:
        card: The ``ModelCard``.
        authors: Who made it, as text.

    Returns:
        The Markdown.
    """
    title = card.title or "Model"
    out = f"# Model card: {title}\n\n"
    if card.description:
        out += f"{card.description.strip()}\n\n"
    overview = "".join([
        _line("Version", card.version), _line("Authors", authors), _line("License", card.license),
        _line("Task", card.task), _line("Architecture", card.architecture), _line("Framework", card.framework),
        _line("Parameters", card.parameters), _line("Input size", card.input_size),
    ])
    if card.base_model:
        base = card.base_model
        name = f"[{base.name}]({base.url})" if base.name and base.url else base.name or base.url
        overview += _line("Base model", name) + _line("License of the base model", base.license)
    out += _section("Overview", overview)
    out += _section("Intended use", card.intended_use or "")
    if card.out_of_scope:
        out += _section("Out-of-scope use", card.out_of_scope)
    if card.classes:
        out += _section("Classes", "".join(f"- `{i}` {name}\n" for i, name in enumerate(card.classes)))
    if card.training_dataset:
        out += _section("ModelTraining data", card.training_dataset)
    training = card.training
    if training and training.methodology:
        out += _section("ModelTraining methodology", training.methodology)
    if card.metrics:
        out += _section("Performance", _table(list(card.metrics.items())))
    out += _section("Limitations", card.limitations or "")
    out += _section("Ethical considerations", card.ethics or "")
    if card.code_url:
        out += _section("Code", f"The code is not part of the record: {card.code_url}")
    if card.related_publications:
        out += _section("References", "".join(
            f"- {p.citation}" + (f" https://doi.org/{p.doi}" if p.doi else "") + "\n" for p in card.related_publications
        ))
    others = [name for name in filenames(card) if name != MODEL_CARD_FILENAME]
    out += _section("More documents", "".join(f"- `{name}`\n" for name in others))
    return out.rstrip() + "\n"


def render_evaluation_report(card: Any) -> Optional[str]:
    """How the model was measured: the data, the metrics, per class, and what it took to run.

    Args:
        card: The ``ModelCard``.

    Returns:
        The Markdown; None if there is nothing to say.
    """
    if not has_evaluation(card):
        return None
    evaluation = card.evaluation
    out = f"# ModelEvaluation report: {card.title or 'the model'}\n\n"
    if evaluation:
        setup = "".join([
            _line("ModelEvaluation data", evaluation.dataset), _line("Hardware", evaluation.hardware),
            _line("Framework version", evaluation.framework_version), _line("Inference time", evaluation.inference_time),
        ])
        out += _section("Setup", setup)
    if card.metrics:
        out += _section("Metrics", _table(list(card.metrics.items())))
    if evaluation and evaluation.per_class:
        columns = sorted({metric for values in evaluation.per_class.values() for metric in values})
        table = "| Class | " + " | ".join(columns) + " |\n|-------|" + "---|" * len(columns) + "\n"
        for name, values in evaluation.per_class.items():
            table += f"| {name} | " + " | ".join(values.get(c, "") for c in columns) + " |\n"
        out += _section("Results by class", table)
    if evaluation and evaluation.notes:
        out += _section("Notes", evaluation.notes)
    return out.rstrip() + "\n"


def render_reproducibility(card: Any) -> Optional[str]:
    """What it takes to train and run the model again.

    Args:
        card: The ``ModelCard``.

    Returns:
        The Markdown; None if there is nothing to say.
    """
    if not has_reproducibility(card):
        return None
    out = f"# Reproducibility: {card.title or 'the model'}\n\n"
    training, usage = card.training, card.usage
    if training:
        out += _section("ModelTraining", _line("Epochs", training.epochs) + _line("Hardware", training.hardware))
        if training.hyperparameters:
            out += _section("Hyperparameters", _table(list(training.hyperparameters.items()), ("Name", "Value")))
    if card.training_dataset:
        out += _section("ModelTraining data", card.training_dataset)
    if card.base_model and (card.base_model.name or card.base_model.url):
        out += _section("Base model", _line("Name", card.base_model.name) + _line("Address", card.base_model.url)
                        + _line("License", card.base_model.license))
    if usage:
        out += _section("Environment", _line("Python", usage.python)
                        + "".join(f"- `{dep}`\n" for dep in usage.dependencies))
        if usage.inference_example:
            out += _section("Inference example", f"```python\n{usage.inference_example.strip()}\n```")
    if card.code_url:
        out += _section("Code", f"The code is not part of the record: {card.code_url}")
    return out.rstrip() + "\n"


def build_model_metadata(card: Any, authors: list[dict]) -> str:
    """The machine-readable summary of the model.

    Args:
        card: The ``ModelCard``.
        authors: Who made it.

    Returns:
        JSON, with only what the card says.
    """
    data = card.model_dump(exclude_none=True)
    data["authors"] = authors
    data = {key: value for key, value in data.items() if value not in ("", [], {})}
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
