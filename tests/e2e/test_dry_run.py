"""Every combination goes through the whole pipeline without touching any repository."""
import pytest

from . import dataset
from .conftest import orders, publish, repo_config


@pytest.mark.parametrize("repos", orders(), ids="-".join)
def test_dry_run_of_a_new_dataset_and_of_its_revision(client, tmp_path, repos):
    source = dataset.create(tmp_path / "source")
    for version in ("1.0", "1.1"):
        if version == "1.1":
            dataset.revise(source)
        before = dataset.fingerprint(source, "images", "labels")
        configs = [
            repo_config(r, tmp_path / version, repo_id="nobody/wip-e2e-dry", previous={}, dry_run=True) for r in repos
        ]
        state = publish(client, source, version, configs, dry_run=True)
        assert state["status"] == "done", state
        assert set(state["repos"]) == set(repos)
        assert dataset.fingerprint(source, "images", "labels") == before, "the source was modified"
