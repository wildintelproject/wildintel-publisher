"""The examples in the docstrings of the flows hold."""
import doctest

from wildintel_publisher.modules.flows.domain import flow


def test_the_examples_hold():
    result = doctest.testmod(flow)
    assert result.attempted > 0 and result.failed == 0
