"""The examples in the docstrings of the entry points hold: those of the API's problems, the CLI and wpcli."""
import doctest

import pytest

from wildintel_publisher import wpcli
from wildintel_publisher.entrypoints.api import problems
from wildintel_publisher.entrypoints.cli import config_commands


@pytest.mark.parametrize("module", [problems, config_commands, wpcli], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
