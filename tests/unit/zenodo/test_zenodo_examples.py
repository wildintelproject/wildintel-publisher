"""The examples in the docstrings of Zenodo hold: what a deposition is told and answers."""
import doctest

from wildintel_publisher.modules.repositories.zenodo.domain import deposit


def test_the_examples_hold():
    result = doctest.testmod(deposit)
    assert result.attempted > 0 and result.failed == 0
