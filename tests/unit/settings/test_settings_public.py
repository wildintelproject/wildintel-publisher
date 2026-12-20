"""What the web app gets of the settings: each secret said as saved or not, and the welcome page's tick."""
from pathlib import Path

from wildintel_publisher.modules.settings.infrastructure.app_log import FileAppLog
from wildintel_publisher.modules.settings.application.use_cases import SettingsUseCases
from wildintel_publisher.modules.settings.infrastructure.schema import S3Remote, Settings
from wildintel_publisher.modules.settings.infrastructure.toml_files import TomlSettingsFiles


def _service(tmp_path: Path) -> SettingsUseCases:
    files = TomlSettingsFiles(lambda: tmp_path / "settings.toml", lambda: tmp_path / "configs", lambda: tmp_path / "active-config")
    return SettingsUseCases(
        files, default_reports_dir=lambda: tmp_path / "reports", default_sessions_dir=lambda: tmp_path / "sessions",
        log_file=lambda: tmp_path / "log" / "app.log", log_level_override=lambda: "DEBUG", log=FileAppLog(),
    )


def test_public_says_each_secret_as_saved_or_not_and_adds_what_is_read_only(tmp_path):
    service = _service(tmp_path)
    settings = service.load()
    settings.HFH.token = "hf_secret"
    settings.S3.remotes = [S3Remote(id="r1", secret_key="s3_secret"), S3Remote(id="r2")]
    service.save(settings)

    data = service.public()

    assert data["HFH"]["has_token"] is True and "token" not in data["HFH"]
    assert [(r["id"], r["has_secret_key"]) for r in data["S3"]["remotes"]] == [("r1", True), ("r2", False)]
    assert all("secret_key" not in r for r in data["S3"]["remotes"])
    assert "hf_secret" not in str(data) and "s3_secret" not in str(data)
    assert data["GENERAL"]["log_file"] == str(tmp_path / "log" / "app.log")
    assert data["GENERAL"]["log_level_override"] == "DEBUG"
    assert data["GENERAL"]["config_file"] == str(tmp_path / "settings.toml")
    assert data["GENERAL"]["default_reports_dir"] == str(tmp_path / "reports")
    assert data["GENERAL"]["default_sessions_dir"] == str(tmp_path / "sessions")


def test_public_of_settings_given_does_not_read_the_saved_ones(tmp_path):
    service = _service(tmp_path)
    sent = Settings()
    sent.HFH.token = "from_the_form"
    assert service.public(sent)["HFH"]["has_token"] is True
    assert service.public()["HFH"]["has_token"] is False


def test_set_show_welcome_changes_only_that(tmp_path):
    service = _service(tmp_path)
    settings = service.load()
    settings.HFH.repo_id = "org/dataset"
    service.save(settings)

    service.set_show_welcome(False)

    saved = service.load()
    assert saved.GENERAL.show_welcome is False and saved.HFH.repo_id == "org/dataset"


def test_the_mode_is_normal_until_expert_is_chosen_and_nothing_else_is_accepted(tmp_path):
    import pytest
    from pydantic import ValidationError

    service = _service(tmp_path)
    settings = service.load()
    assert settings.GENERAL.mode == "normal"
    settings.GENERAL.mode = "expert"
    service.save(settings)
    assert service.load().GENERAL.mode == "expert"
    with pytest.raises(ValidationError):
        Settings.model_validate({"GENERAL": {"mode": "wizard"}})


def test_every_product_is_on_until_one_is_turned_off_and_one_must_stay(tmp_path):
    import pytest
    from pydantic import ValidationError

    service = _service(tmp_path)
    settings = service.load()
    assert settings.PRODUCT.enabled_products == ["camtrapdp", "yolo", "software", "ai_model", "image_gallery"]
    settings.PRODUCT.enabled_products = ["ai_model", "yolo"]
    service.save(settings)
    assert service.load().PRODUCT.enabled_products == ["yolo", "ai_model"]  # in the order of the products
    with pytest.raises(ValidationError):
        Settings.model_validate({"PRODUCT": {"enabled_products": []}})
    with pytest.raises(ValidationError):
        Settings.model_validate({"PRODUCT": {"enabled_products": ["camtrapdp", "wizard"]}})


def test_sources_are_on_by_default_and_remembered_when_turned_off(tmp_path):
    service = _service(tmp_path)
    settings = service.load()
    assert settings.TRAPPER.enabled is True and settings.AGOUTI.enabled is True
    settings.TRAPPER.enabled = False
    service.save(settings)
    assert service.load().TRAPPER.enabled is False and service.load().AGOUTI.enabled is True
