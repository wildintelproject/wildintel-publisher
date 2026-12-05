"""The examples in the docstrings of GBIF hold: what its Registry is told about a dataset."""
import doctest

from wildintel_publisher.modules.repositories.gbif.domain import registry


def test_the_examples_hold():
    result = doctest.testmod(registry)
    assert result.attempted > 0 and result.failed == 0
