"""
Checks for the detector, the prompts and the script check. No model is called.

    python test_detect.py
"""

import hashlib

from detect import classify, devanagari_share, reply_language
from judge import answer_text, parse_contract, script_label
from prompts import DESIGNS, INTERFACE_SYSTEM, with_rule

# SHA-256 of INTERFACE_SYSTEM in ai-engineering-examples/prompt-as-interface/python/prompts.py (commit 806e368).
INTERFACE_SHA256 = "6bede69413d9858c41184c350b87d38ef2043da115bbbddb587cddbd4a85dce4"


def test_interface_prompt_is_5s():
    assert hashlib.sha256(INTERFACE_SYSTEM.encode()).hexdigest() == INTERFACE_SHA256


def test_rule_goes_after_rule_4():
    prompt = with_rule("Reply in English.")
    assert "4. Keep the answer under 80 words.\n5. Reply in English.\n\nRespond with" in prompt


def test_script():
    assert classify("मुझसे अक्टूबर के बिल के लिए दो बार पैसे कटे हैं।") == "hindi_devanagari"
    assert devanagari_share("INV-2210 १२३।") == 0.0  # digits and the danda are not letters


def test_latin():
    assert classify("How do I cancel my subscription?") == "english"
    assert classify("Basic aur Pro plan me kya difference hai?") == "hinglish_latin"
    assert classify("refund chahiye") == "hinglish_latin"  # one listed word in a short message


def test_neutral_falls_back():
    for text in ["ok", "thanks!", "haan", "theek hai", "INV-2210", ""]:
        assert classify(text) is None, text
    assert reply_language(["मैं अपना सब्सक्रिप्शन कैसे रद्द करूँ?", "ok"]) == "hindi_devanagari"
    assert reply_language(["How long do I have?", "haan"]) == "english"
    assert reply_language(["ok"]) == "english"  # no history: the default


def test_known_limits():
    # Mostly Latin letters with Hindi grammar: the letter count says English (a known miss, reported).
    assert classify("मेरा October का invoice दो बार charge हुआ है") == "english"
    # Hinglish with no listed word.
    assert classify("refund pls jaldi bhejo") == "hinglish_latin"  # "jaldi" is listed
    assert classify("refund pls asap bhejo") == "english"


def test_judge():
    reply = '{"answered": true, "answer": "आप 30 दिनों के भीतर रिफंड माँग सकते हैं।", "source_ids": ["refunds"]}'
    assert parse_contract(reply)[1] == "strict"
    assert script_label(reply) == "hindi_devanagari"
    assert script_label('{"answered": true, "answer": "Refund 30 din me milega.", "source_ids": []}') is None
    assert answer_text("not json") == "not json"


def test_designs_send_the_same_conversation():
    turns = [{"role": "customer", "text": "ok"}]
    docs = [("refunds", "text")]
    requests = {name: build(turns, docs) for name, build in DESIGNS.items()}
    users = {name: msgs[1:] for name, (msgs, _) in requests.items() if name != "d_code_in_turn"}
    assert len({repr(u) for u in users.values()}) == 1
    assert requests["c_code_decides"][1] == "english"
    # (d) is (c) plus the same instruction after the question (PROTOCOL-ADDENDUM-1.md).
    c_msgs, d_msgs = requests["c_code_decides"][0], requests["d_code_in_turn"][0]
    assert d_msgs[0] == c_msgs[0]
    assert d_msgs[-1]["content"] == c_msgs[-1]["content"] + "\n\nReply in English."


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"ok  {name}")
    print(f"{len(tests)} tests passed")
