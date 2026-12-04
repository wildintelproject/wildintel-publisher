"""The check of what a repository takes is not skipped when metadata.json cannot be read."""
import asyncio

import pytest

from wildintel_publisher.modules.publishing.application.uploading import Uploading
from wildintel_publisher.shared.errors import InvalidProduct, NotAccepted, NotPrepared


class Export:
    def __init__(self, answer):
        self.answer = answer

    def metadata(self, directory):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def _check(answer, repo="hfh"):
    uploading = Uploading(files=None, export=Export(answer), session=None, copies=None, steps={})
    asyncio.run(uploading._require_allowed("/product", repo))


def test_without_metadata_there_is_no_type_to_check():
    _check(NotPrepared("no metadata.json"))


@pytest.mark.parametrize("error", [InvalidProduct("not valid JSON"), PermissionError("denied"), KeyError("bug")])
def test_any_other_failure_to_read_it_stops_the_upload(error):
    with pytest.raises(type(error)):
        _check(error)


def test_a_type_the_repository_does_not_take_stops_it():
    with pytest.raises(NotAccepted):
        _check({"product_type": "software"})
