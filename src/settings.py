import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "PriceChangeExplainer"
NAMES = ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL", "EXPORT_DIR", "COMPANY_DIR", "USE_SAMPLE",
         "DAILY_COST_CAP_USD", "PRICE_INPUT_USD_PER_1M", "PRICE_OUTPUT_USD_PER_1M", "PCE_PORT")
DEFAULT_MODEL = "gpt-6-luna"

load_dotenv(ROOT / ".env")


@dataclass
class Settings:
    llm_api_key: str
    llm_model: str
    llm_base_url: str
    export_dir: str
    company_dir: str
    use_sample: bool
    daily_cost_cap_usd: str
    price_input_usd_per_1m: str
    price_output_usd_per_1m: str
    pce_port: str
    data_dir: Path
    ai_timeout_s: float = 30


def data_dir() -> Path:
    override = os.environ.get("PCE_DATA_DIR")
    if override:
        return Path(override)
    return Path(os.environ.get("APPDATA", Path.home())) / APP_NAME


def settings_file() -> Path:
    return data_dir() / "settings.json"


def read_saved() -> dict:
    try:
        return json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_settings() -> Settings:
    saved = read_saved()
    value = lambda name, default="": os.environ.get(name) or saved.get(name) or default
    return Settings(llm_api_key=value("LLM_API_KEY"), llm_model=value("LLM_MODEL", DEFAULT_MODEL),
                    llm_base_url=value("LLM_BASE_URL"), export_dir=value("EXPORT_DIR"),
                    company_dir=value("COMPANY_DIR"), use_sample=value("USE_SAMPLE") in ("1", "true", True),
                    daily_cost_cap_usd=value("DAILY_COST_CAP_USD", "2.00"),
                    price_input_usd_per_1m=value("PRICE_INPUT_USD_PER_1M"),
                    price_output_usd_per_1m=value("PRICE_OUTPUT_USD_PER_1M"),
                    pce_port=value("PCE_PORT"), data_dir=data_dir())


def save_settings(values: dict) -> None:
    merged = {**read_saved(), **{k: str(v) for k, v in values.items() if k in NAMES}}
    target = settings_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(merged, indent=2), encoding="utf-8")


def masked(key: str) -> str:
    return f"••••{key[-4:]}" if key else ""


def is_configured(s: Settings) -> bool:
    has_data = s.use_sample or (s.export_dir and s.company_dir)
    return bool(s.llm_api_key and has_data)


def resource(*parts: str) -> Path:
    """A file shipped with the program, from source or from the installed bundle."""
    base = Path(getattr(sys, "_MEIPASS", ROOT))
    return base.joinpath(*parts)
