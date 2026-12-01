"""
The automatic part of judging a reply: parse #5's JSON contract and measure the reply's script.

The script check settles the clear case only: an answer whose letters are at least 80% Devanagari
is labelled Hindi in Devanagari. Everything else (Latin or mixed script) is labelled by the blind
labeller, because a script check can't tell English from Hinglish. Whether the language was right
is decided by final_language() against the case's frozen expected_language.
"""

import json
import re

from detect import STRIP, devanagari_share

DEVANAGARI_CLEAR = 0.8


def parse_contract(reply: str):
    """#5's parser: (contract, how), where how is "strict", "fenced" or None."""
    for how, text in (("strict", reply.strip()), ("fenced", _inside_fence(reply))):
        if not text:
            continue
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            continue
        if (
            isinstance(data, dict)
            and isinstance(data.get("answered"), bool)
            and isinstance(data.get("answer"), str)
            and isinstance(data.get("source_ids"), list)
        ):
            return data, how
    return None, None


def _inside_fence(reply: str):
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", reply, re.DOTALL)
    return match.group(1) if match else None


def answer_text(reply: str) -> str:
    """The text the customer would see: the "answer" field, or the whole reply if it isn't valid JSON."""
    contract, _ = parse_contract(reply)
    return contract["answer"] if contract else reply


def script_share(reply: str) -> float:
    return devanagari_share(STRIP.sub(" ", answer_text(reply)))


def script_label(reply: str):
    """'hindi_devanagari' when the script settles it, otherwise None (the labeller decides)."""
    return "hindi_devanagari" if script_share(reply) >= DEVANAGARI_CLEAR else None


def final_language(reply: str, labelled: str) -> str:
    """The script check where it is clear, the blind label everywhere else."""
    return script_label(reply) or labelled


def disagrees(reply: str, labelled: str) -> bool:
    """A label that contradicts the script: listed for checking against the data."""
    share = script_share(reply)
    return (labelled == "hindi_devanagari" and share < 0.5) or (labelled in ("english", "hinglish_latin") and share >= DEVANAGARI_CLEAR)
