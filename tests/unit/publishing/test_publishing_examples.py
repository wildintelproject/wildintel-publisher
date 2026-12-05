"""The examples in the docstrings of publishing hold: what each repository takes, the DOIs and the identifiers."""
import doctest

import pytest

from wildintel_publisher.modules.publishing.application import previous_version
from wildintel_publisher.modules.publishing.domain import doi, plan, previous
from wildintel_publisher.modules.publishing.infrastructure import published


@pytest.mark.parametrize(
    "module", [plan, doi, previous, previous_version, published], ids=lambda m: m.__name__.rsplit(".", 1)[-1],
)
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
