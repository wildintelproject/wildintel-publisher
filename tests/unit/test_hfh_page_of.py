"""The address given after writing a DOI is that of the repository: a model is not under datasets/."""
from wildintel_publisher.modules.products.domain.hub import DATASET, MODEL
from wildintel_publisher.modules.repositories.hfh.application.use_cases import HFHUseCases


def test_the_page_of_a_model_and_of_a_dataset(monkeypatch):
    hfh = object.__new__(HFHUseCases)
    monkeypatch.setattr(HFHUseCases, "_kind_of", lambda self, repo_id, token: MODEL if repo_id == "o/model" else DATASET)

    assert hfh.page_of("o/model", "t") == "https://huggingface.co/o/model"
    assert hfh.page_of("o/data", "t") == "https://huggingface.co/datasets/o/data"
