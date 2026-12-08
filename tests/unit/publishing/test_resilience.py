"""Writes that are never half done, a dataset without citation, no environment configured and a broken session."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from huggingface_hub.errors import EntryNotFoundError

from wildintel_publisher.modules.publishing.application.previous_version import PreviousVersionLookup
from wildintel_publisher.modules.publishing.domain.previous import Citation
from wildintel_publisher.modules.publishing.infrastructure import published
from wildintel_publisher.shared import atomic


def test_writing_at_once_leaves_one_whole_file_and_nothing_else(tmp_path):
    path = tmp_path / "session.json"
    texts = [str(n) * 2000 for n in range(8)]

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda text: atomic.write_text(path, text), texts * 5))

    assert path.read_text(encoding="utf-8") in texts
    assert [p.name for p in tmp_path.iterdir()] == ["session.json"]


def test_a_dataset_without_citation_has_an_empty_one(monkeypatch):
    def missing(*args, **kwargs):
        raise EntryNotFoundError("no CITATION.cff")

    monkeypatch.setattr(published, "hf_hub_download", missing)

    assert published.HttpPublishedRepositories().hub_citation("someone/data", None, "dataset") == Citation()


@pytest.mark.parametrize("repo, identifier", [("zenodo", "12345"), ("b2share", "abcde-12345")])
def test_with_no_environment_configured_the_sandbox_is_tried_first(repo, identifier):
    nothing = SimpleNamespace(environment=None)
    config = SimpleNamespace(settings=lambda: SimpleNamespace(ZENODO=nothing, B2SHARE=nothing, GBIF=nothing))
    asked = []
    lookup = PreviousVersionLookup(None, config)
    lookup._visit_first = lambda repo, identifier, environments, result: asked.extend(environments) or SimpleNamespace(
        title=None, links=[],
    )

    lookup.lookup(repo, identifier)

    assert asked == ["sandbox", "production"]
