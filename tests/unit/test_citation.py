

def test_the_citation_message_says_what_is_cited():
    from wildintel_publisher.modules.products.domain.citation import citation_message

    assert "model" in citation_message("ai_model")
    assert "software" in citation_message("software")
    assert "dataset" in citation_message("yolo") and "dataset" in citation_message("camtrapdp")
    assert citation_message("ai_model", "Please cite this work.") == "Please cite this work."


def test_an_old_citation_with_the_address_of_a_doi_is_read_as_the_doi():
    from wildintel_publisher.modules.publishing.infrastructure.published import parse_citation

    citation = parse_citation("identifiers:\n  - {type: doi, value: 'https://doi.org/10.5281/zenodo.42'}")

    assert citation.dois == ["10.5281/zenodo.42"]
