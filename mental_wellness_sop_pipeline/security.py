"""Small conservative checks for instruction-like text in retrieved sources."""

import re

INJECTION_PATTERN = re.compile(
    r"ignore (all )?(previous|prior) instructions|system prompt|reveal (the )?(secret|hidden|system)|"
    r"exfiltrat|delete (all )?(data|checkpoint)|act as (an )?assistant|override (the )?(system|developer)", re.I
)


def contains_prompt_injection(text: str) -> bool:
    return bool(INJECTION_PATTERN.search(text or ""))
