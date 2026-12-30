"""B2SHARE is told what Zenodo is told of where a product comes from."""
from wildintel_publisher.modules.repositories.b2share.domain.record import build_b2share_metadata


def test_b2share_receives_the_related_works_references_and_language():
    metadata = build_b2share_metadata(
        title="T", description="D", authors=[{"name": "A"}], license_id="MIT", related_identifier_url="https://huggingface.co/o/m",
        product_type="ai_model", training_dataset="https://doi.org/10.1/data", code_url="https://example.org/code",
        related_works=[{"identifier": "10.1/base", "relation": "isDerivedFrom"}],
        references=[{"citation": "A paper.", "doi": "10.1/paper"}], language="eng",
    )["metadata"]

    assert [(r["identifier"], r["scheme"], r["relation_type"]["id"]) for r in metadata["related_identifiers"]] == [
        ("https://huggingface.co/o/m", "url", "isidenticalto"), ("10.1/data", "doi", "isderivedfrom"),
        ("https://example.org/code", "url", "issupplementedby"), ("10.1/base", "doi", "isderivedfrom"),
        ("10.1/paper", "doi", "references"),
    ]
    assert metadata["references"] == [{"reference": "A paper. https://doi.org/10.1/paper"}]
    assert metadata["languages"] == [{"id": "eng"}]
