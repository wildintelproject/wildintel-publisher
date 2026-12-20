"""A record of the sandbox is not taken for one of production."""
import json

import pytest

from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.modules.repositories.b2share.application.use_cases import B2ShareUseCases
from wildintel_publisher.modules.repositories.zenodo.application.use_cases import ZenodoUseCases
from wildintel_publisher.shared.errors import InvalidRequest


class _Anything:
    def metadata(self, folder):
        return {"title": "t", "description": "d", "authors": [{"name": "A"}], "license": {"id": "cc-by-4.0"}, "version": "1.0"}

    def __getattr__(self, name):
        raise AssertionError(f"the repository must not be called: {name}")


@pytest.mark.parametrize("repo", ["zenodo", "b2share"])
def test_the_record_of_the_other_environment_is_refused(repo, tmp_path):
    record = {"environment": "sandbox", "deposition_id": 1, "record_id": "r"}
    (tmp_path / f"{repo}_record.json").write_text(json.dumps(record), encoding="utf-8")
    if repo == "zenodo":
        real, cls, extra = wiring.build_zenodo(), ZenodoUseCases, {"communities": None}
    else:
        real, cls, extra = wiring.build_b2share(), B2ShareUseCases, {"community_id": "c"}
    service = cls(real._config, _Anything(), real._files, _Anything(), None, {}, lambda message: None)

    with pytest.raises(InvalidRequest, match="sandbox"):
        service.upload(tmp_path, token="x", environment="production", hfh_repo_id=None, **extra)
