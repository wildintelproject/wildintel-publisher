"""The examples in the docstrings of the reports hold: what a report is, and how each kind is built."""
import doctest

from wildintel_publisher.modules.reports.domain import report


def test_the_examples_hold():
    result = doctest.testmod(report)
    assert result.attempted > 0 and result.failed == 0
