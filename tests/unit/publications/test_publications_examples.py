"""The examples in the docstrings of the record of publications hold."""
import doctest

from wildintel_publisher.modules.publications.domain import record


def test_the_examples_hold():
    result = doctest.testmod(record)
    assert result.attempted > 0 and result.failed == 0
