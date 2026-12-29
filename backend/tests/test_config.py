from pathlib import Path

from app.config import Settings


def test_HYG_02_settings_env_file_is_absolute_and_cwd_independent(
    tmp_path: Path, monkeypatch
) -> None:
    expected_env_file = Path(__file__).resolve().parents[1] / ".env"

    assert Settings.model_config["env_file"] == expected_env_file
    assert expected_env_file.is_absolute()

    monkeypatch.chdir(tmp_path)
    assert Settings.model_config["env_file"] == expected_env_file


def test_SEC_03_preserves_existing_limits_and_configures_pdf_page_limit() -> None:
    settings = Settings(_env_file=None)

    assert settings.max_request_bytes == 120 * 1024 * 1024
    assert settings.max_file_bytes == 20 * 1024 * 1024
    assert settings.max_batch_uncompressed_bytes == 100 * 1024 * 1024
    assert settings.max_zip_raw_entries == 200
    assert settings.max_files_per_batch == 50
    assert settings.gemini_timeout_seconds == 30.0
    assert settings.gemini_max_retries == 2
    assert settings.max_pdf_pages == 20
