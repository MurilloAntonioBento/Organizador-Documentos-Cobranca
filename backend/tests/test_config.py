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
