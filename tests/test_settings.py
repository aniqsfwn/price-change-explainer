import json

from src import settings


def test_env_overrides_json(tmp_path, monkeypatch):
    monkeypatch.setenv("PCE_DATA_DIR", str(tmp_path))
    (tmp_path / "settings.json").write_text(json.dumps({"LLM_MODEL": "from-json", "EXPORT_DIR": "C:/x"}))
    monkeypatch.setenv("LLM_MODEL", "from-env")
    monkeypatch.delenv("EXPORT_DIR", raising=False)
    found = settings.load_settings()
    assert found.llm_model == "from-env"
    assert found.export_dir == "C:/x"


def test_masked_key():
    assert settings.masked("sk-abcd1234") == "••••1234"
    assert settings.masked("") == ""


def test_save_writes_only_settings_file(tmp_path, monkeypatch):
    monkeypatch.setenv("PCE_DATA_DIR", str(tmp_path))
    settings.save_settings({"LLM_API_KEY": "sk-test", "NOT_A_SETTING": "x"})
    assert [p.name for p in tmp_path.iterdir()] == ["settings.json"]
    saved = json.loads((tmp_path / "settings.json").read_text())
    assert saved == {"LLM_API_KEY": "sk-test"}


def test_is_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("PCE_DATA_DIR", str(tmp_path))
    for name in ("LLM_API_KEY", "EXPORT_DIR", "COMPANY_DIR", "USE_SAMPLE"):
        monkeypatch.delenv(name, raising=False)
    assert not settings.is_configured(settings.load_settings())
    settings.save_settings({"LLM_API_KEY": "sk-1", "USE_SAMPLE": "1"})
    assert settings.is_configured(settings.load_settings())
