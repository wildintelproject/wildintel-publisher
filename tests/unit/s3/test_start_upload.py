"""An upload that cannot be started leaves no task behind."""
from pathlib import Path

from unittest.mock import patch

import pytest

from wildintel_publisher.shared import background
from wildintel_publisher.modules.s3.application.use_cases import S3UseCases


class WithMedia:
    def has_media_table(self, input_dir):
        return True


def test_an_upload_that_cannot_start_leaves_no_task():
    tasks: dict = {}
    s3 = S3UseCases(None, None, WithMedia(), tasks)

    # No thread can be started, so there is nowhere to run it.
    with patch.object(background.threading.Thread, "start", side_effect=RuntimeError("no thread")), pytest.raises(RuntimeError):
        s3.start_upload(input_dir=Path("/package"), config={})

    assert tasks == {}
