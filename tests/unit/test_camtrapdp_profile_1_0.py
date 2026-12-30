"""The published Camtrap DP 1.0 profile has a reference no validator can follow: it is mended as it is downloaded."""
import json
from unittest.mock import patch

import requests

from wildintel_publisher.modules.products.infrastructure.common import _RepairedProfileSession

_BROKEN = b'{"$ref": "#$defs/version", "$defs": {"version": {}}}'


def _get(url, body):
    response = requests.Response()
    response.status_code, response._content = 200, body
    with patch.object(requests.Session, "request", return_value=response):
        got = _RepairedProfileSession().get(url, stream=True)
    got.raw.decode_content = True
    return got.raw.read()


def test_the_profile_is_mended():
    body = _get("https://raw.githubusercontent.com/tdwg/camtrap-dp/1.0/camtrap-dp-profile.json", _BROKEN)

    assert json.loads(body)["$ref"] == "#/$defs/version"


def test_nothing_else_is_touched():
    response = requests.Response()
    response.status_code, response._content = 200, _BROKEN
    with patch.object(requests.Session, "request", return_value=response):
        assert _RepairedProfileSession().get("https://example.org/media.csv").content == _BROKEN
