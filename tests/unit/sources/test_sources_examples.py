"""The examples in the docstrings of the sources hold: the folder each source is kept in and the paths of Agouti."""
import doctest

import pytest

from wildintel_publisher.modules.sources.domain import naming
from wildintel_publisher.modules.sources.infrastructure import agouti_api


@pytest.mark.parametrize("module", [naming, agouti_api], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
