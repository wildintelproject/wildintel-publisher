"""The examples in the docstrings of the backups hold."""
import doctest

from wildintel_publisher.modules.backup.domain import archive


def test_the_examples_hold():
    result = doctest.testmod(archive)
    assert result.attempted > 0 and result.failed == 0
