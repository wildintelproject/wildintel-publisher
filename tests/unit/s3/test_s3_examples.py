"""The examples in the docstrings of the S3 image hosting hold: the keys, where an object goes, and how a task starts."""
import doctest

import pytest

from wildintel_publisher.modules.s3.application import use_cases
from wildintel_publisher.modules.s3.domain import objects, ports


@pytest.mark.parametrize("module", [objects, ports, use_cases], ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
