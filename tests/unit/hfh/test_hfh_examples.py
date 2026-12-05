"""The examples in the docstrings of Hugging Face Hub hold: what the repository of a dataset holds."""
import doctest

from wildintel_publisher.modules.repositories.hfh.domain import repository


def test_the_examples_hold():
    result = doctest.testmod(repository)
    assert result.attempted > 0 and result.failed == 0
