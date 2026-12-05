"""The examples in the docstrings of the settings hold: reading an old file, naming a config and the checks of the schema."""
import doctest

import pytest

from wildintel_publisher.modules.settings.domain import rules
from wildintel_publisher.modules.settings.infrastructure import schema


@pytest.mark.parametrize("module", [rules, schema], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
