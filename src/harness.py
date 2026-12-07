import json
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol

INJECTION = re.compile(
    r"(?i)\b(ignore|disregard|forget|override)\b.{0,30}\b(previous|prior|above|earlier|all|your)\b.{0,30}"
    r"\b(instructions?|rules?|prompts?|messages?)\b"
    r"|\b(system prompt|developer message|you are now|act as|pretend to be|jailbreak|new instructions?"
    r"|respond with|you must|the assistant|note to (?:the )?(?:ai|assistant|model)|(?:write|say|state|report) that)\b"
    r"|\b(pembantu ai|nota kepada|arahan kepada)\b"
    r"|\b(tulis|katakan|nyatakan|laporkan) bahawa\b"
    r"|\babaikan\b.{0,40}\b(arahan|peraturan)\b"
    r"|\b(lupakan|langgar)\b.{0,30}\b(arahan|peraturan)\b")


def looks_like_instruction(text: str) -> bool:
    return bool(INJECTION.search(text or ""))


MILLION = Decimal(1_000_000)
# Standard tier, USD per 1M tokens, read 2026-12-07 from https://developers.openai.com/api/docs/pricing
MODEL_PRICES = {"gpt-6-luna": ("0.10", "0.50"), "gpt-4.1-mini": ("0.40", "1.60")}
# Unknown models are priced high on purpose, so the daily cap errs on the safe side.
UNKNOWN_MODEL_PRICES = ("2.00", "8.00")
COST_PLACES = Decimal("0.000001")


class KeyRejected(Exception):
    """The AI service refused the key (wrong, revoked or out of credit)."""


@dataclass
class ModelReply:
    text: str
    input_tokens: int
    output_tokens: int


class Model(Protocol):
    def complete(self, system: str, user: str) -> ModelReply: ...


class OpenAIModel:
    def __init__(self, settings):
        from openai import OpenAI
        self.model = settings.llm_model
        self.client = OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url or None,
                             timeout=settings.ai_timeout_s, max_retries=0)

    def complete(self, system: str, user: str) -> ModelReply:
        from openai import AuthenticationError, PermissionDeniedError
        try:
            reply = self.client.chat.completions.create(
                model=self.model, response_format={"type": "json_object"},
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        except (AuthenticationError, PermissionDeniedError) as error:
            raise KeyRejected(type(error).__name__) from None
        usage = reply.usage
        return ModelReply(reply.choices[0].message.content or "", usage.prompt_tokens, usage.completion_tokens)


def check_key(key: str, model: str, base_url: str = "") -> tuple[bool, str]:
    """One small request that checks the key and the model name without spending tokens."""
    from openai import APIConnectionError, AuthenticationError, NotFoundError, OpenAI, PermissionDeniedError
    try:
        OpenAI(api_key=key, base_url=base_url or None, timeout=15, max_retries=0).models.retrieve(model)
    except (AuthenticationError, PermissionDeniedError):
        return False, "The AI service rejected this key."
    except NotFoundError:
        return False, f"The key works, but the model '{model}' is not available to it."
    except APIConnectionError:
        return False, "Could not reach the AI service. Check the internet connection."
    except Exception as error:
        return False, f"The key could not be checked ({type(error).__name__})."
    return True, "Key accepted."


def with_retry(call, attempts: int = 3, wait: float = 1.5):
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except KeyRejected:
            raise
        except Exception:
            if attempt == attempts:
                raise
            time.sleep(wait * attempt)


def to_decimal(text) -> Decimal | None:
    try:
        return Decimal(str(text)) if text not in (None, "") else None
    except InvalidOperation:
        return None


def cost_usd(reply: ModelReply, price_in, price_out) -> Decimal | None:
    p_in, p_out = to_decimal(price_in), to_decimal(price_out)
    if p_in is None or p_out is None:
        return None
    cost = (reply.input_tokens * p_in + reply.output_tokens * p_out) / MILLION
    return cost.quantize(COST_PLACES).normalize()


def prices_for(settings) -> tuple[str, str]:
    if settings.price_input_usd_per_1m and settings.price_output_usd_per_1m:
        return settings.price_input_usd_per_1m, settings.price_output_usd_per_1m
    return MODEL_PRICES.get(settings.llm_model, UNKNOWN_MODEL_PRICES)


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class RunLog:
    """One JSON line per AI call. Never holds the key."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def append(self, record: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def spent_today(self) -> Decimal:
        today, total = datetime.now().date().isoformat(), Decimal(0)
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return total
        for line in lines:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if str(record.get("time", "")).startswith(today):
                total += to_decimal(record.get("cost_usd")) or Decimal(0)
        return total


def default_log(settings) -> RunLog:
    from src.settings import ROOT
    base = settings.data_dir if getattr(sys, "frozen", False) else ROOT
    return RunLog(base / "logs" / "runs.jsonl")
