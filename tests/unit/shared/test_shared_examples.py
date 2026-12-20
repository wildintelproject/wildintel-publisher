"""The examples in the docstrings of the shared kernel hold."""
import doctest

import pytest

from wildintel_publisher.modules.files.infrastructure import native_dialog
from wildintel_publisher.modules.updates.domain import rules
from wildintel_publisher.shared import logging_setup


@pytest.mark.parametrize("module", [logging_setup, native_dialog, rules], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
