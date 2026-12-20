"""#72: a dataset is never left without its endpoint."""
from unittest.mock import MagicMock, patch

import pytest

from wildintel_publisher.modules.repositories.gbif.infrastructure import registry_api


def test_the_old_endpoint_stays_when_the_new_one_cannot_be_added():
    api = registry_api.HttpGBIFRegistry()
    listed = MagicMock(status_code=200)
    listed.json.return_value = [{"key": 7, "type": "CAMTRAP_DP"}]
    with patch.object(registry_api.httpx, "get", return_value=listed), \
            patch.object(registry_api.httpx, "post", return_value=MagicMock(status_code=500, text="boom")), \
            patch.object(registry_api.httpx, "delete") as delete:
        with pytest.raises(RuntimeError):
            api.replace_endpoint("sandbox", ("u", "p"), "key", "CAMTRAP_DP", "https://example.org/a.zip")

    delete.assert_not_called()
