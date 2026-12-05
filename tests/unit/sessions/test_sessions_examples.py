"""The examples in the docstrings of the sessions hold: what a session's manifest says."""
import doctest

from wildintel_publisher.modules.sessions.domain import manifest


def test_the_examples_hold():
    result = doctest.testmod(manifest)
    assert result.attempted > 0 and result.failed == 0
