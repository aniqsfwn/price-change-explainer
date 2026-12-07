import json
import re
import time
from decimal import Decimal, InvalidOperation

from src import compare, evidence, harness, themes
from src.answer import Answer, Theme, plain
from src.settings import Settings, resource

PROMPT_VERSION = "explain_v1"
ATTEMPTS = 2
RETRY_WAIT = 1.0
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
QUOTED = re.compile(r"[\"“”]([^\"“”]+)[\"“”]|(?<!\w)['‘]([^'‘’]{3,})['’](?!\w)")
PERCENT = re.compile(r"(?i)%|\bper ?cent\b")
NUMERIC_KEYS = {"old_total", "new_total", "change", "old_value", "new_value", "share_of_change",
                "supplier_price_effect", "exchange_rate_effect", "supplier_mix_effect", "unexplained", "old", "new",
                "description", "product", "material", "item"}


def load_prompt() -> tuple[str, str]:
    text = resource("prompts", f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")
    system = text.split("## System", 1)[1].split("## User", 1)[0].strip()
    user = text.split("## User", 1)[1].strip()
    return system, user


def build_input(base: Answer) -> dict:
    cmp, ev = base.comparison, base.evidence
    items = [{"material": i.material, "description": i.description, "status": i.status, "old_value": i.old_value,
              "new_value": i.new_value, "change": i.change, "share_of_change": i.share,
              "supplier_price_effect": i.price_effect, "exchange_rate_effect": i.fx_effect,
              "supplier_mix_effect": i.mix_effect,
              "unexplained": ev.items[i.material].unexplained if i.material in ev.items else Decimal(0)}
             for i in cmp.items if i.status != "unchanged"]
    reasons = [{"id": r.id, "item": r.material, "supplier": r.vendor_name, "date": r.effective, "old": r.old_price,
                "new": r.new_price, "currency": r.currency, "direction": r.direction, "quality": r.quality,
                "text": "" if r.quality == "suspicious" else (r.remark or "")}
               for it in ev.items.values() for r in it.reasons]
    flags = [{"kind": f.kind, "item": f.material} for f in ev.flags + [f for it in ev.items.values() for f in it.flags]]
    return plain({"product": f"{cmp.product} {cmp.name}", "old_total": cmp.old_total, "new_total": cmp.new_total,
                  "change": cmp.change, "items": items, "reasons": reasons, "flags": flags,
                  "themes": list(themes.THEMES) + ["other"]})


def numbers_in(text: str) -> set[Decimal]:
    found = set()
    for raw in NUMBER.findall(text):
        try:
            found.add(Decimal(raw.replace(",", "")).normalize())
        except InvalidOperation:
            continue
    return found


def numeric_values(payload) -> set[Decimal]:
    """Numbers the AI may repeat: amounts, material codes and numbers inside names; never evidence IDs or dates."""
    found = set()
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key in NUMERIC_KEYS and isinstance(value, str):
                found |= numbers_in(value)
            elif isinstance(value, (dict, list)):
                found |= numeric_values(value)
    elif isinstance(payload, list):
        for value in payload:
            found |= numeric_values(value)
    return found


def check_text(text: str, allowed: set[Decimal], remarks: set[str]) -> str | None:
    """Why a sentence fails the checks, or None when it passes."""
    for pair in QUOTED.findall(text):
        quote = (pair[0] or pair[1]).strip()
        if quote not in remarks:
            return f"quote not found in the source: \"{quote}\""
    if PERCENT.search(text):
        return "percentages are not allowed; the page shows every number"
    invented = numbers_in(text) - allowed
    if invented:
        return f"number not in the data: {', '.join(sorted(map(str, invented)))}"
    return None


def validate(raw: str, payload: dict) -> tuple[list[Theme] | None, list[str], list[str], list[str]]:
    problems = []
    try:
        data = json.loads(raw)
        assert isinstance(data, dict) and isinstance(data.get("themes"), list)
    except (ValueError, AssertionError):
        return None, [], [], ["the AI reply was not the expected JSON"]
    usable = {r["id"]: r for r in payload["reasons"] if r["quality"] == "usable"}
    known = {r["id"] for r in payload["reasons"]}
    remarks = {r["text"].strip() for r in payload["reasons"] if r["quality"] == "usable"}
    allowed = numeric_values(payload) | numbers_in(" ".join(remarks))
    found = []
    for t in data["themes"]:
        if not isinstance(t, dict):
            problems.append("a theme was not an object and was dropped")
            continue
        evidence_ids = t.get("evidence") if isinstance(t.get("evidence"), list) else []
        ids = [str(i) for i in evidence_ids if isinstance(i, (str, int))]
        summary = str(t.get("summary") or "")
        wrong = [i for i in ids if i not in usable]
        failure = (f"cites unknown evidence {', '.join(wrong)}" if any(i not in known for i in wrong)
                   else f"cites evidence that is not usable ({', '.join(wrong)})" if wrong
                   else "cites no evidence" if not ids
                   else "unknown theme" if t.get("theme") not in payload["themes"]
                   else check_text(summary, allowed, remarks))
        if failure:
            problems.append(f"theme '{t.get('theme')}' dropped: {failure}")
        else:
            found.append(Theme(t["theme"], summary, ids))
    items = {i["material"] for i in payload["items"]}
    listed = lambda key: data.get(key) if isinstance(data.get(key), list) else []
    unexplained = [m for m in listed("unexplained") if isinstance(m, str) and m in items]
    caveats = [c for c in listed("caveats") if isinstance(c, str) and not check_text(c, allowed, remarks)
               and not QUOTED.search(c)]
    cited_items = {usable[i]["item"] for t in found for i in t.evidence}
    for item in payload["items"]:
        if item["material"] not in cited_items and item["material"] not in unexplained and item["change"] != "0":
            if any(r["item"] == item["material"] and r["quality"] == "usable" for r in payload["reasons"]) \
                    or item["unexplained"] != "0":
                unexplained.append(item["material"])
                problems.append(f"item {item['material']} was not explained by the AI")
    return (found or None), unexplained, caveats, problems


def explain(ds, product: str, settings: Settings, model: harness.Model | None = None,
            log: harness.RunLog | None = None) -> Answer:
    cmp = compare.compare_product(ds, product)
    base = themes.fallback_answer(cmp, evidence.build_evidence(ds, cmp))
    if model is None and not settings.llm_api_key:
        base.notes.append("No AI key is set, so this answer was written by the rule-based fallback.")
        return base
    log = log or harness.default_log(settings)
    cap = harness.to_decimal(settings.daily_cost_cap_usd)
    if cap is not None and log.spent_today() >= cap:
        base.notes.append("Today's AI spending limit is reached, so this answer was written by the fallback.")
        return base
    model = model or harness.OpenAIModel(settings)
    payload = build_input(base)
    system, user = load_prompt()
    # "<" is escaped so no supplier text can close the <data> block.
    message = user.replace("{payload}", json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c"))
    record = {"time": harness.now_iso(), "product": product, "model": settings.llm_model,
              "prompt_version": PROMPT_VERSION, "input": payload, "output": None, "input_tokens": 0,
              "output_tokens": 0, "seconds": 0, "cost_usd": None, "valid": False, "problems": [],
              "written_by": "fallback"}
    started = time.perf_counter()
    try:
        reply = harness.with_retry(lambda: model.complete(system, message), ATTEMPTS, RETRY_WAIT)
    except harness.KeyRejected:
        record.update(seconds=round(time.perf_counter() - started, 2), problems=["key rejected"])
        log.append(record)
        raise
    except Exception as error:
        record.update(seconds=round(time.perf_counter() - started, 2), problems=[type(error).__name__])
        log.append(record)
        base.notes.append(f"The AI did not answer ({type(error).__name__}); the fallback answer is shown.")
        return base
    try:
        found, unexplained, caveats, problems = validate(reply.text, payload)
    except Exception as error:
        found, unexplained, caveats, problems = None, [], [], [f"the AI reply could not be checked ({type(error).__name__})"]
    cost = harness.cost_usd(reply, *harness.prices_for(settings))
    record.update(output=reply.text, input_tokens=reply.input_tokens, output_tokens=reply.output_tokens,
                  seconds=round(time.perf_counter() - started, 2), cost_usd=cost and format(cost, "f"),
                  valid=found is not None, problems=problems, written_by="ai" if found else "fallback")
    log.append(record)
    if found is None:
        base.notes.append("The AI answer failed the checks, so the fallback answer is shown: " + "; ".join(problems))
        return base
    return Answer(product, cmp.name, cmp, base.evidence, found, sorted(set(unexplained) | set(base.unexplained)),
                  caveats + base.caveats, "ai", settings.llm_model, PROMPT_VERSION, list(cmp.notes) + problems)
