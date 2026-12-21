"""What an AI Dataset starts with, from the settings (PRODUCT.yolo)."""
from wildintel_publisher.modules.settings.infrastructure.schema import DEFAULT_YOLO_LICENSE, ProductSettings, Settings


def test_an_ai_dataset_starts_with_the_policy_license_and_no_added_text():
    yolo = ProductSettings().yolo

    assert yolo.default_license == DEFAULT_YOLO_LICENSE == "CC-BY-NC-4.0"
    assert yolo.acknowledgements_suffix is None


def test_blank_values_are_the_defaults():
    yolo = ProductSettings.model_validate({"yolo": {"default_license": "  ", "acknowledgements_suffix": "   "}}).yolo

    assert yolo.default_license == "CC-BY-NC-4.0" and yolo.acknowledgements_suffix is None


def test_the_values_are_read_from_the_file_and_trimmed():
    settings = Settings.model_validate({"PRODUCT": {"yolo": {"default_license": " CC-BY-4.0 ", "acknowledgements_suffix": " Thanks. "}}})

    assert settings.PRODUCT.yolo.default_license == "CC-BY-4.0"
    assert settings.PRODUCT.yolo.acknowledgements_suffix == "Thanks."


def test_the_readme_extras_of_the_wiring_follow_the_settings(monkeypatch):
    from wildintel_publisher.entrypoints.wiring import product_texts

    settings = Settings.model_validate({"PRODUCT": {"yolo": {"acknowledgements_suffix": "Thanks."}}})
    monkeypatch.setattr(product_texts.config, "load_settings", lambda: settings)

    assert product_texts.readme_extras("yolo") == {"acknowledgements_suffix": "Thanks."}
    assert product_texts.readme_extras("camtrapdp") == {}
