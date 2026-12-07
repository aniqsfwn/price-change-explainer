import re

INJECTION = re.compile(
    r"(?i)\b(ignore|disregard|forget|override)\b.{0,30}\b(previous|prior|above|earlier|all|your)\b.{0,30}"
    r"\b(instructions?|rules?|prompts?|messages?)\b"
    r"|\b(system prompt|developer message|you are now|act as|pretend to be|jailbreak|new instructions?"
    r"|respond with|you must|the assistant)\b"
    r"|\babaikan\b.{0,40}\b(arahan|peraturan)\b"
    r"|\b(lupakan|langgar)\b.{0,30}\b(arahan|peraturan)\b")


def looks_like_instruction(text: str) -> bool:
    return bool(INJECTION.search(text or ""))
