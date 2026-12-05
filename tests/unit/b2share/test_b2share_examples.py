"""The examples in the docstrings of B2SHARE hold: what a record is told and answers."""
import doctest

from wildintel_publisher.modules.repositories.b2share.domain import record


def test_the_examples_hold():
    result = doctest.testmod(record)
    assert result.attempted > 0 and result.failed == 0
