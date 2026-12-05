"""The highest version of a product, whatever order its tags come in."""
from itertools import permutations

import pytest

from wildintel_publisher.modules.products.domain.versions import highest_version


@pytest.mark.parametrize("tags, highest", [
    (["1.0", "1.0-beta"], "1.0"),
    (["abc", "1.0"], "1.0"),
    (["1.9", "v1.10", "1.2"], "v1.10"),
    (["1.0-rc.2", "1.0-rc.10", "1.0-beta"], "1.0-rc.10"),
    (["1.0", "1.1-alpha"], "1.1-alpha"),
    (["1.0.1", "1.0+build.5"], "1.0.1"),
    (["latest", "main"], "main"),
    (["2.0", "1.a", "1.5"], "2.0"),
])
def test_the_highest_does_not_depend_on_the_order(tags, highest):
    assert {highest_version(list(order)) for order in permutations(tags)} == {highest}


@pytest.mark.parametrize("tags", [[], [None], [""]])
def test_with_no_version_there_is_none(tags):
    assert highest_version(tags) is None
