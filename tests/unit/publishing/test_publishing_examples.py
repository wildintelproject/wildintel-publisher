"""The examples in the docstrings of publishing hold: what each repository takes, the DOIs and the identifiers."""
import doctest

import pytest

from wildintel_publisher.modules.publishing.application import previous_version
from wildintel_publisher.modules.publishing.domain import doi, plan, previous
from wildintel_publisher.modules.publishing.infrastructure import published


@pytest.mark.parametrize(
    "module", [plan, doi, previous, previous_version, published], ids=lambda m: m.__name__.rsplit(".", 1)[-1],
)
def test_the_examples_hold(module):
    result = doctest.testmod(module)
    assert result.attempted > 0 and result.failed == 0


def test_a_zenodo_doi_says_which_zenodo_it_is_from():
    from wildintel_publisher.modules.publishing.domain.previous import Citation, links_from, normalize

    assert normalize("zenodo", "10.5072/zenodo.42") == ("42", "sandbox")
    assert normalize("zenodo", "https://doi.org/10.5281/zenodo.42") == ("42", "production")
    assert links_from(Citation(dois=["10.5072/zenodo.42"]), []) == [("zenodo", "42", "sandbox")]
