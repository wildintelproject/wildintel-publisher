"""An upload that cannot be started leaves no task behind."""
from pathlib import Path

import pytest

from wildintel_publisher.modules.s3.application.use_cases import S3UseCases


class WithMedia:
    def has_media_table(self, input_dir):
        return True


def test_an_upload_that_cannot_start_leaves_no_task():
    tasks: dict = {}
    s3 = S3UseCases(None, None, WithMedia(), tasks)

    # No event loop is running, so there is nowhere to start it.
    with pytest.raises(RuntimeError):
        s3.start_upload(input_dir=Path("/package"), config={})

    assert tasks == {}
