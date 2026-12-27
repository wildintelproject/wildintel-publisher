"""The checks before publishing a Camtrap DP: the rules, the use case that asks for addresses, and the command."""
from __future__ import annotations

import csv
import json
from pathlib import Path

from typer.testing import CliRunner

from wildintel_publisher.entrypoints.cli.app import app
from wildintel_publisher.modules.products.application.metadata import MetadataUseCases
from wildintel_publisher.modules.products.domain import camtrapdp_checks as rules
from wildintel_publisher.modules.products.domain.ports import Desktop, MediaProbe
from wildintel_publisher.modules.products.infrastructure.product_store import DiskProductStore

LICENSES = [{"name": "CC0-1.0", "scope": "data"}, {"name": "CC0-1.0", "scope": "media"}]


def codes(found: list[rules.Check]) -> list[str]:
    return [c.code for c in found]


def test_a_clean_package_has_nothing_to_fix() -> None:
    found = rules.check_package(
        {"licenses": LICENSES}, [{"deploymentID": "d1"}],
        [{"mediaID": "m1", "deploymentID": "d1", "filePublic": "true", "filePath": "https://m.org/m1.jpg", "fileMediatype": "image/jpeg"}],
        [{"observationID": "o1", "mediaID": "m1", "deploymentID": "d1"}], public_urls=True,
    )
    assert found == []


def test_a_repeated_identifier_is_an_error_naming_the_table() -> None:
    found = rules.check_package({"licenses": LICENSES}, [], [{"mediaID": "a"}, {"mediaID": "a"}], [])
    assert codes(found) == ["duplicate-id"]
    assert found[0].severity == "error" and "media.csv" in found[0].message and "mediaID" in found[0].message


def test_empty_identifiers_are_not_repeats() -> None:
    assert rules.check_package({"licenses": LICENSES}, [{"deploymentID": ""}, {"deploymentID": ""}], [], []) == []


def test_references_to_what_does_not_exist() -> None:
    found = rules.check_package(
        {"licenses": LICENSES}, [{"deploymentID": "d1"}], [{"mediaID": "m1", "deploymentID": "d2"}],
        [{"observationID": "o1", "mediaID": "m9"}],
    )
    assert codes(found) == ["unknown-deployment", "unknown-media"]


def test_public_images_need_a_media_license_but_private_ones_do_not() -> None:
    public = [{"mediaID": "m1", "filePublic": "true", "fileMediatype": "image/jpeg"}]
    private = [{"mediaID": "m1", "filePublic": "false", "fileMediatype": "image/jpeg"}]
    only_data = {"licenses": [{"name": "CC0-1.0", "scope": "data"}]}
    assert codes(rules.check_package(only_data, [], public, [])) == ["media-license"]
    assert rules.check_package(only_data, [], private, []) == []


def test_a_package_without_a_data_license_is_a_warning() -> None:
    found = rules.check_package({}, [], [], [])
    assert [(c.code, c.severity) for c in found] == [("data-license", "warning")]


def test_public_urls_are_asked_for_only_when_wanted() -> None:
    media = [{"mediaID": "m1", "filePublic": "true", "filePath": "images/a.jpg", "fileMediatype": "image/jpeg"}]
    assert rules.check_package({"licenses": LICENSES}, [], media, []) == []
    assert codes(rules.check_package({"licenses": LICENSES}, [], media, [], public_urls=True)) == ["not-a-url"]


def test_a_signed_address_is_an_error_and_a_plain_query_is_not() -> None:
    row = {"mediaID": "m1", "filePublic": "true", "fileMediatype": "image/jpeg"}
    signed = [{**row, "filePath": "https://m.org/a.jpg?X-Amz-Signature=abc"}, {**row, "mediaID": "m2", "filePath": "https://m.org/b.jpg?v=2"}]
    found = rules.check_package({"licenses": LICENSES}, [], signed, [], public_urls=True)
    assert codes(found) == ["signed-url"] and "m1" in found[0].message and "m2" not in found[0].message


def test_machine_observations_must_say_how_sure_and_which_model() -> None:
    observations = [
        {"observationID": "o1", "classificationMethod": "machine"},
        {"observationID": "o2", "classificationMethod": "machine", "classificationProbability": "0.9", "classifiedBy": "yolo"},
        {"observationID": "o3", "classificationMethod": "human"},
    ]
    found = rules.check_package({"licenses": LICENSES}, [], [], observations)
    assert codes(found) == ["machine-without-probability", "machine-without-model"]
    assert all("o1" in c.message and "o2" not in c.message and "o3" not in c.message for c in found)


def test_the_sample_is_spread_over_the_table_and_only_public() -> None:
    rows = [{"filePublic": "true" if i % 2 == 0 else "false", "filePath": f"https://x.org/{i}.jpg"} for i in range(40)]
    sample = rules.sample_addresses(rows, 5)
    assert len(sample) == 5 and all(int(a.rsplit("/", 1)[1][:-4]) % 2 == 0 for a, _ in sample)
    assert rules.sample_addresses(rows, 0) == []


def test_the_answers_of_the_addresses() -> None:
    answers = {
        "https://x.org/ok": (200, "image/jpeg"), "https://x.org/down": (None, None), "https://x.org/gone": (404, None),
        "https://x.org/page": (200, "text/html; charset=utf-8"), "https://x.org/png": (200, "image/png"),
    }
    found = rules.check_answers([(a, "image/jpeg") for a in answers], answers.__getitem__)
    assert codes(found) == ["unreachable", "http-status", "not-media", "other-type"]
    assert [c.severity for c in found] == ["error", "error", "error", "warning"]


class FakeProbe(MediaProbe):
    def __init__(self) -> None:
        self.asked: list[str] = []

    def head(self, address: str) -> tuple[int | None, str | None]:
        self.asked.append(address)
        return (200, "image/jpeg") if address.endswith(".jpg") else (404, None)


class NoDesktop(Desktop):
    def open_folder(self, path: Path) -> None:
        raise AssertionError("not used")


def write_package(root: Path, media: list[dict], observations: list[dict] | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "datapackage.json").write_text(json.dumps({"licenses": LICENSES}), encoding="utf-8")
    for name, rows, fields in (
        ("deployments.csv", [{"deploymentID": "d1"}], ["deploymentID"]),
        ("media.csv", media, ["mediaID", "deploymentID", "filePath", "filePublic", "fileMediatype"]),
        ("observations.csv", observations or [], ["observationID", "mediaID"]),
    ):
        with (root / name).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    return root


def media_row(i: int, ext: str = "jpg") -> dict:
    return {"mediaID": f"m{i}", "deploymentID": "d1", "filePath": f"https://m.org/{i}.{ext}", "filePublic": "true", "fileMediatype": "image/jpeg"}


def test_the_use_case_asks_the_addresses_only_when_told_to(tmp_path: Path) -> None:
    package = write_package(tmp_path / "p", [media_row(1), media_row(2, "png")])
    probe = FakeProbe()
    use_cases = MetadataUseCases(DiskProductStore(), NoDesktop(), probe)
    assert use_cases.publication_checks(package, public_urls=True) == [] and probe.asked == []
    found = use_cases.publication_checks(package, public_urls=True, check_urls=True)
    assert codes(found) == ["http-status"] and sorted(probe.asked) == ["https://m.org/1.jpg", "https://m.org/2.png"]


def test_errors_come_first(tmp_path: Path) -> None:
    package = write_package(tmp_path / "p", [{**media_row(1), "fileMediatype": ""}], [{"observationID": "o1", "mediaID": "m9"}])
    found = MetadataUseCases(DiskProductStore(), NoDesktop()).publication_checks(package)
    assert [c.severity for c in found] == ["error", "warning"]


def test_the_command_exits_with_an_error_when_something_is_wrong(tmp_path: Path) -> None:
    good = write_package(tmp_path / "good", [media_row(1)])
    bad = write_package(tmp_path / "bad", [media_row(1), media_row(1)])
    runner = CliRunner()
    assert runner.invoke(app, ["product", "publication-checks", "--input-dir", str(good), "--public-urls"]).exit_code == 0
    result = runner.invoke(app, ["product", "publication-checks", "--input-dir", str(bad)])
    assert result.exit_code == 1 and "mediaID" in result.output


def test_the_source_step_offers_the_checks_with_their_levels() -> None:
    offered = MetadataUseCases(DiskProductStore(), NoDesktop()).source_checks("camtrapdp")
    levels = {c["id"]: c["default"] for c in offered}
    # What stops a good publication must pass, the advice is a warning, and what goes to the network is not run unless asked.
    assert levels["identifiers_unique"] == levels["media_license"] == "must"
    assert levels["data_license"] == levels["public_addresses"] == levels["media_types"] == "warn"
    assert levels["addresses_answer"] == levels["addresses_type"] == "skip"
    assert all({"id", "label", "description", "unit", "default"} == set(c) for c in offered)


def test_the_source_checks_answer_one_by_one_and_ask_the_network_only_for_its_own(tmp_path: Path) -> None:
    package = write_package(tmp_path / "p", [media_row(1), media_row(1)])
    probe = FakeProbe()
    use_cases = MetadataUseCases(DiskProductStore(), NoDesktop(), probe)
    answers = {a["check"]: a for a in use_cases.run_source_checks("camtrapdp", package, ["identifiers_unique", "media_exist", "data_license", "nonsense"])}
    assert list(answers) == ["identifiers_unique", "media_exist", "data_license"]  # an id that is not one is left out
    assert answers["identifiers_unique"]["ok"] is False and "mediaID" in answers["identifiers_unique"]["failures"][0]
    assert answers["media_exist"]["ok"] is True and answers["media_exist"]["failures"] == []
    assert probe.asked == []  # none of them is about the addresses

    asked = use_cases.run_source_checks("camtrapdp", package, ["addresses_answer", "addresses_type"])
    assert [a["check"] for a in asked] == ["addresses_answer", "addresses_type"] and sorted(set(probe.asked)) == ["https://m.org/1.jpg"]
    assert [a["ok"] for a in asked] == [True, True]

    # An address that does not answer 200 fails the first of them (the fake probe does so for a png).
    broken = write_package(tmp_path / "q", [media_row(2, "png")])
    failed = {a["check"]: a for a in use_cases.run_source_checks("camtrapdp", broken, ["addresses_answer", "addresses_type"])}
    assert failed["addresses_answer"]["ok"] is False and "did not answer 200" in failed["addresses_answer"]["failures"][0]


def test_every_finding_the_checks_can_give_belongs_to_one_of_the_source_checks():
    """A finding whose code is in no group would be left out of every answer, and a check set to Must pass would let a package through."""
    import inspect
    import re

    from wildintel_publisher.modules.products.domain import camtrapdp_checks as module

    grouped = set().union(*(set(check[4]) for check in module.SOURCE_CHECKS.values()))
    source = inspect.getsource(module.check_package) + inspect.getsource(module.check_answers)
    # Every quoted word with a hyphen in the two functions is a code: they give them as literals or from a table. (`unreachable` has no
    # hyphen, and is not found, but it is in the table the others are in.)
    literal = set(re.findall(r'"([a-z]+(?:-[a-z]+)+)"', source))
    assert literal, "the codes were not found: the pattern needs to follow the way the checks give them"
    assert literal <= grouped, f"findings in no source check: {sorted(literal - grouped)}"
