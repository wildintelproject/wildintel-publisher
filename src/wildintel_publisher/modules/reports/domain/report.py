"""The reports: a record of what a validation or a publication found and did — what the screen
shows of it and what can be downloaded to look at it in detail afterwards.

A report is:

    {"id", "kind": "validation" | "publication", "title", "created_at", "source_dir", "product_type",
     "parameters", "checked",
     "checks": {check: {"label", "ok", "failed", "warnings"}},
     "totals": {"entries", "ok", "failed", "warnings"},
     "entries": [{"identifier", "check", "status": "ok" | "failed" | "warning", "message"}]}

An entry is one check of one thing: the dataset itself (validation) or one repository (publication).
A "warning" is a non-blocking problem worth knowing about. The same report gives the CSV."""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Iterable

KINDS = ("validation", "publication")
DATASET = "(dataset)"
CSV_COLUMNS = ("identifier", "check", "status", "message")

_ID = re.compile(r"^\d{8}-\d{6}_(validation|publication)_[0-9A-Za-z_.-]*$")

LABELS = {
    "validation": "Dataset validation", "warnings": "Warnings",
    "publication": "Publication", "doi": "DOI",
}


SUMMARY_KEYS = ("id", "kind", "title", "created_at", "source_dir", "product_type", "checked", "totals")


# ── building ─────────────────────────────────────────────────────────────────

def _build(kind: str, title: str, entries: list[dict], *, created_at: str, source_dir: str | None, product_type: str | None, parameters: dict) -> dict:
    """A report from its entries, with the counts of each check and of the whole.

    Args:
        kind: ``validation`` or ``publication``.
        title: Its title.
        entries: One for each check of one thing.
        created_at: When, in ISO 8601.
        source_dir: The folder of the product, if known.
        product_type: The type of the product, if known.
        parameters: What the run was asked.

    Returns:
        The report, still without an id.
    """
    checks: dict[str, dict] = {}
    for entry in entries:
        info = checks.setdefault(entry["check"], {"label": LABELS.get(entry["check"], entry["check"]), "ok": 0, "failed": 0, "warnings": 0})
        info[{"ok": "ok", "failed": "failed", "warning": "warnings"}[entry["status"]]] += 1
    count = lambda status: sum(1 for e in entries if e["status"] == status)
    return {
        "kind": kind, "title": title, "created_at": created_at,
        "source_dir": source_dir, "product_type": product_type, "parameters": parameters, "checked": len({e["identifier"] for e in entries}),
        "checks": checks, "totals": {"entries": len(entries), "ok": count("ok"), "failed": count("failed"), "warnings": count("warning")},
        "entries": entries,
    }


def checks_report(source: Path, product_type: str, structure: list[dict], deep: list[dict], *, created_at: str) -> dict:
    """The report of the checks of a YOLO dataset.

    One entry for each structural requirement, then, for each deeper check, one for each image that failed it, or a single one saying it passed.

    Args:
        source: The folder of the dataset.
        product_type: The type of the product.
        structure: The structural checks: ``check``, ``label``, ``ok``, ``message``.
        deep: The deeper checks: ``check``, ``label``, ``ok``, ``message``, ``failure_message``, ``failures``, ``truncated``, ``total``.
        created_at: When.

    Returns:
        The report.
    """
    entries = [
        {"identifier": DATASET, "check": c["check"], "status": "ok" if c["ok"] else "failed", "message": c["message"]}
        for c in structure
    ]
    labels = {c["check"]: c["label"] for c in structure}
    for result in deep:
        labels[result["check"]] = result["label"]
        if result["ok"]:
            entries.append({"identifier": DATASET, "check": result["check"], "status": "ok", "message": result["message"]})
            continue
        entries += [
            {"identifier": item, "check": result["check"], "status": "failed", "message": result["failure_message"]}
            for item in result["failures"]
        ]
        if result["truncated"]:
            entries.append({
                "identifier": DATASET, "check": result["check"], "status": "failed",
                "message": f"{result['total']:,} failed in all; only the first {len(result['failures']):,} are listed.",
            })
    report = _build(
        "validation", f"Validation of {source.name}", entries, created_at=created_at, source_dir=str(source), product_type=product_type,
        parameters={"checks": [*labels]},
    )
    for check, info in report["checks"].items():
        info["label"] = labels.get(check, info["label"])
    return report


def validation_report(source: Path, product_type: str, *, created_at: str, error: str | None, warnings: Iterable[str] = ()) -> dict:
    """The report of validating a product: whether it passed, or why not, and its warnings.

    Args:
        source: The folder of the product.
        product_type: The type of the product.
        created_at: When.
        error: Why it failed; None if it passed.
        warnings: What does not block but is worth knowing.

    Returns:
        The report.

    Examples:
        >>> report = validation_report(Path("data/dona"), "camtrapdp", created_at="2026-12-01T09:00:00", error=None, warnings=["No DOI."])
        >>> report["title"], report["totals"]
        ('Validation of dona', {'entries': 2, 'ok': 1, 'failed': 0, 'warnings': 1})
    """
    entries = [{
        "identifier": DATASET, "check": "validation", "status": "failed" if error else "ok",
        "message": error or "The dataset is valid.",
    }]
    entries += [{"identifier": DATASET, "check": "warnings", "status": "warning", "message": w} for w in warnings]
    return _build(
        "validation", f"Validation of {source.name}", entries, created_at=created_at, source_dir=str(source),
        product_type=product_type, parameters={},
    )


def publication_report(
    title: str, repos: dict[str, dict], *, created_at: str, source_dir: str | None, product_type: str | None, dry_run: bool,
    error: str | None = None,
) -> dict:
    """The report of one publication: where each repository ended up, or why it did not.

    Args:
        title: Its title.
        repos: The status of each repository: ``status``, ``error``, ``repo_url``, ``doi``, ``pid``.
        created_at: When.
        source_dir: The folder of the product.
        product_type: The type of the product.
        dry_run: Whether nothing was uploaded.
        error: What stopped the run, for a repository with no error of its own.

    Returns:
        The report.

    Examples:
        >>> report = publication_report("P", {"zenodo": {"status": "done", "doi": "10.5281/z.1"}}, created_at="2026-12-01T09:00:00",
        ...                             source_dir=None, product_type=None, dry_run=False)
        >>> [(e["check"], e["message"]) for e in report["entries"]]
        [('publication', 'Published.'), ('doi', '10.5281/z.1')]
    """
    entries: list[dict] = []
    for repo, st in repos.items():
        where = st.get("repo_url") or st.get("pid")
        if st.get("status") == "done":
            entries.append({
                "identifier": repo, "check": "publication", "status": "ok",
                "message": ("Dry run — nothing was uploaded." if dry_run else f"Published{f' at {where}' if where else ''}."),
            })
            if st.get("doi"):
                entries.append({"identifier": repo, "check": "doi", "status": "ok", "message": st["doi"]})
        else:
            entries.append({
                "identifier": repo, "check": "publication", "status": "failed",
                "message": st.get("error") or error or f"Not finished ({st.get('status', 'unknown')}).",
            })
    return _build(
        "publication", title, entries, created_at=created_at, source_dir=source_dir, product_type=product_type,
        parameters={"dry_run": dry_run, "repositories": list(repos)},
    )


# ── reading ──────────────────────────────────────────────────────────────────

def is_report_id(report_id: str) -> bool:
    """Whether a text is the id of a report, and so never a path.

    Args:
        report_id: The id asked for.

    Returns:
        True if it is.

    Examples:
        >>> is_report_id("20261201-090000_validation_dona"), is_report_id("../settings")
        (True, False)
    """
    return bool(_ID.match(report_id))


def report_name(report: dict) -> str:
    """What the id of a report ends with: the name of its folder, or its kind.

    Args:
        report: The report.

    Returns:
        A name safe for a file, of 60 characters at most.

    Examples:
        >>> report_name({"source_dir": "/data/my dataset", "kind": "validation"}), report_name({"kind": "publication"})
        ('my-dataset', 'publication')
    """
    name = Path(report.get("source_dir") or "").name or report["kind"]
    return re.sub(r"[^0-9A-Za-z_.-]+", "-", name).strip("-")[:60] or "report"


def summary(report: dict) -> dict:
    """What a report says of itself, without its entries.

    Args:
        report: The report.

    Returns:
        The keys of ``SUMMARY_KEYS``; None for those it lacks.

    Examples:
        >>> summary({"id": "x", "entries": []})["id"], "entries" in summary({"entries": []})
        ('x', False)
    """
    return {k: report.get(k) for k in SUMMARY_KEYS}


def to_csv(report: dict) -> str:
    """A report as a CSV: a row for each entry.

    Args:
        report: The report.

    Returns:
        The CSV, with its header.

    Examples:
        >>> to_csv({"entries": [{"identifier": "zenodo", "check": "doi", "status": "ok", "message": "10.1/x"}]}).splitlines()
        ['identifier,check,status,message', 'zenodo,doi,ok,10.1/x']
    """
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    for entry in report["entries"]:
        writer.writerow([entry[c] for c in CSV_COLUMNS])
    return out.getvalue()
