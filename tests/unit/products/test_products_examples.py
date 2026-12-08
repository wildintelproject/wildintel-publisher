"""The examples in the docstrings of the products hold: the rules of the domain and the small helpers of the adapters."""
import doctest

import pytest

from wildintel_publisher.modules.products.domain import (
    checksums, citation, contributors, datapackage, envelope, homepage, limits, tables, versions,
)
from wildintel_publisher.modules.products.domain import yolo_source
from wildintel_publisher.modules.products.infrastructure import camtrapdp_adapter, product, yolo_adapter


@pytest.mark.parametrize(
    "module",
    [checksums, citation, contributors, datapackage, envelope, homepage, limits, tables, versions,
     camtrapdp_adapter, product, yolo_adapter, yolo_source],
    ids=lambda m: m.__name__.rsplit(".", 1)[-1],
)
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0
