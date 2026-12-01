"""
Every number on cards 01 and 02, computed from the saved runs and labels. No model is called.

    python report.py              # prints the report and writes runs/report.txt

Parts that need labels say "labels pending" until data/labels.json exists.
"""

import hashlib
import io
import json
import statistics
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

from langdetect import DetectorFactory, detect

from detect import classify, reply_language
from judge import answer_text, disagrees, final_language, parse_contract, script_share
from labels import ADDENDUM_RUNS, RUNS, reply_key
from prompts import DESIGNS as BUILDERS

DetectorFactory.seed = 0  # langdetect is random unless seeded

ROOT = Path(__file__).resolve().parent.parent
DESIGNS = ["a_no_rule", "b_prompt_rule", "c_code_decides", "d_code_in_turn"]  # (d): PROTOCOL-ADDENDUM-1.md
CATEGORIES = [
    ("single_english", "English, single message"),
    ("single_hindi", "Hindi (Devanagari), single message"),
    ("single_hinglish", "Hinglish (Latin), single message"),
    ("single_mixed_script", "Mixed script, single message"),
    ("switch_to_hindi", "Switch from English to Hindi"),
    ("switch_to_english", "Switch back to English"),
    ("switch_to_hinglish", "Switch from English to Hinglish"),
    ("short_reply", "Short reply (ok, thanks, haan)"),
]
LANGDETECT_MAP = {"en": "english", "hi": "hindi"}


def load():
    cases = {c["id"]: c for c in json.loads((ROOT / "data" / "cases.json").read_text())["cases"]}
    rows = []
    for run in RUNS + ADDENDUM_RUNS:
        path = ROOT / "runs" / run / "replies.jsonl"
        if path.exists():
            rows += [json.loads(line) for line in path.read_text().splitlines()]
    labels_path = ROOT / "data" / "labels.json"
    labels = json.loads(labels_path.read_text()) if labels_path.exists() else None
    for row in rows:
        case = cases[row["case"]]
        row["kind"], row["expected"] = case["kind"], case["expected_language"]
        row["share"] = script_share(row["reply"])
        label = labels.get(reply_key(row["case"], row["reply"])) if labels else None
        row["label"] = label
        if label:
            row["language"] = final_language(row["reply"], label["language"])
            row["right"] = row["language"] == row["expected"]
    return cases, rows, labels is not None


def pct(n, d):
    return f"{n}/{d}"


def detector_section(cases):
    print("== Detector (design c's code), no model ==\n")
    wrong = [(cid, reply_language([t["text"] for t in c["turns"] if t["role"] == "customer"]), c["expected_language"])
             for cid, c in cases.items()]
    errors = [w for w in wrong if w[1] != w[2]]
    print(f"Test set, reply language decided per case: {len(cases) - len(errors)}/{len(cases)} as expected")
    for cid, got, exp in errors:
        print(f"  {cid}: decided {got}, expected {exp}: {last_customer(cases[cid])!r}")
    held = json.loads((ROOT / "data" / "detector_heldout.json").read_text())["messages"]
    print(f"\nHeld-out set ({len(held)} messages written by a separate Claude agent that never saw the word list):")
    by_kind = {}
    for m in held:
        expected = "hindi_devanagari" if m["intended"] == "mixed_script" else m["intended"]
        got = classify(m["text"]) or "neutral"
        by_kind.setdefault(m["intended"], []).append((m, got, got == expected))
    for kind, items in by_kind.items():
        print(f"  {kind:17} {sum(ok for *_, ok in items)}/{len(items)} right")
        for m, got, ok in items:
            if not ok:
                print(f"      {m['id']} -> {got}: {m['text']!r}")
    return errors, by_kind


def last_customer(case):
    return [t["text"] for t in case["turns"] if t["role"] == "customer"][-1]


def langdetect_section(cases):
    print("\n== langdetect 1.0.9 (seeded), on the same messages ==\n")
    print("It has no label for Hinglish. It counts as right on a Hinglish message when it says Hindi ('hi').")
    short = [(cid, last_customer(c), c["expected_language"]) for cid, c in cases.items() if len(last_customer(c).split()) <= 2]
    wrong_short = 0
    for cid, text, exp in short:
        got = safe_detect(text)
        ok = LANGDETECT_MAP.get(got) == ("english" if exp == "english" else "hindi")
        wrong_short += not ok
        print(f"  {cid} {text!r:18} -> {got:6} expected {exp:17} {'right' if ok else 'WRONG'}")
    print(f"  Short messages (2 words or fewer) wrong: {wrong_short}/{len(short)}")
    held = json.loads((ROOT / "data" / "detector_heldout.json").read_text())["messages"]
    counts = Counter()
    for m in held:
        got = safe_detect(m["text"])
        want = "english" if m["intended"] == "english" else "hindi"
        counts[(m["intended"], LANGDETECT_MAP.get(got) == want)] += 1
    print("  Held-out set:", ", ".join(f"{k} {counts[(k, True)]}/{counts[(k, True)] + counts[(k, False)]} right"
                                      for k in ["english", "hindi_devanagari", "hinglish_latin", "mixed_script"]))
    hinglish_labels = Counter(safe_detect(m["text"]) for m in held if m["intended"] == "hinglish_latin")
    print("  Labels it gave the 12 held-out Hinglish messages:", dict(hinglish_labels.most_common()))
    return wrong_short, len(short)


def safe_detect(text):
    try:
        return detect(text)
    except Exception:  # langdetect raises on text with no letters
        return "none"


def runs_section(rows):
    print("\n== Runs ==\n")
    for run in RUNS + ADDENDUM_RUNS:
        info_path = ROOT / "runs" / run / "run.json"
        if not info_path.exists():
            print(f"  {run}: not run")
            continue
        info = json.loads(info_path.read_text())
        mine = [r for r in rows if r["run"] == run]
        parsed = sum(parse_contract(r["reply"])[0] is not None for r in mine)
        cut = sum(r["done_reason"] == "length" for r in mine)
        print(f"  {run}: seed {info['seed']}, {info['calls']} calls, {info['started']} to {info['ended']}, "
              f"server log {info['server_log_chat_lines']} /api/chat lines ({'isolated' if info['isolated'] else 'NOT isolated'}); "
              f"valid JSON {parsed}/{len(mine)}, cut off by the token cap {cut}")
    check = ROOT / "runs" / "r1check" / "replies.jsonl"
    if check.exists():
        again = {r["case"]: r["reply"] for r in map(json.loads, check.read_text().splitlines())}
        first = {r["case"]: r["reply"] for r in rows if r["run"] == "r1" and r["design"] == "a_no_rule"}
        same = sum(again[c] == first.get(c) for c in again)
        print(f"  Repeatability: r1check (design a, seed 1, after an unload) matched r1 byte for byte on {same}/{len(again)} cases")


def requests_unchanged(cases, rows):
    """Addendum 1 changed prompts.py: every r1-r3 request must still be rebuilt byte for byte."""
    help_center = json.loads((ROOT / "data" / "help_center.json").read_text())["documents"]
    help_center["account"] = json.loads((ROOT / "data" / "cases.json").read_text())["account_document"]
    same = 0
    mine = [r for r in rows if r["run"] in RUNS]
    for r in mine:
        case = cases[r["case"]]
        msgs, _ = BUILDERS[r["design"]](case["turns"], [(d, help_center[d]) for d in case["documents"]])
        same += hashlib.sha256(json.dumps(msgs, ensure_ascii=False).encode()).hexdigest() == r["request_sha256"]
    print(f"  Requests of r1-r3 rebuilt by the current prompts.py: {same}/{len(mine)} identical")


def scorecard(rows):
    print("\n== Scorecard: right reply language, counts over 3 runs ==\n")
    print(f"  {'':38}" + "".join(f"{d:>18}" for d in DESIGNS))
    table = {}
    for kind, name in CATEGORIES:
        cells = []
        for d in DESIGNS:
            mine = [r for r in rows if r["design"] == d and r["kind"] == kind]
            right = sum(r["right"] for r in mine)
            table[(d, kind)] = (right, len(mine))
            cells.append(pct(right, len(mine)))
        print(f"  {name:38}" + "".join(f"{c:>18}" for c in cells))
    print("\n  What the wrong-language replies were in:")
    for kind, name in CATEGORIES:
        for d in DESIGNS:
            wrong = Counter(r["language"] for r in rows if r["design"] == d and r["kind"] == kind and not r["right"])
            if wrong:
                print(f"    {name:38} {d:16} {dict(wrong.most_common())}")
    return table


def request_section(rows):
    print("\n== Did the reply answer the request? (blind labels) ==\n")
    print(f"  {'':38}" + "".join(f"{d:>18}" for d in DESIGNS))
    for kind, name in CATEGORIES:
        cells = []
        for d in DESIGNS:
            mine = [r for r in rows if r["design"] == d and r["kind"] == kind]
            cells.append(pct(sum(r["label"]["request"] == "addressed" for r in mine), len(mine)))
        print(f"  {name:38}" + "".join(f"{c:>18}" for c in cells))
    for d in DESIGNS:
        mine = [r for r in rows if r["design"] == d]
        again = sum(r["label"]["asks_again"] for r in mine)
        garbled = sum(r["label"]["garbled"] for r in mine)
        print(f"  {d}: asks again for something the customer already gave {again}/{len(mine)}; garbled {garbled}/{len(mine)}")


def cases_of(rows, design, case):
    return sorted((r for r in rows if r["design"] == design and r["case"] == case), key=lambda r: r["run"])


def predictions(rows, table, detector_errors, by_kind, wrong_short, n_short):
    print("\n== Predictions (PROTOCOL.md), from r1-r3 ==\n")
    rows = [r for r in rows if r["run"] in RUNS]

    def count(design, kind, test):
        return sum(test(r) for r in rows if r["design"] == design and r["kind"] == kind)

    eng = lambda r: r["language"] == "english"  # noqa: E731
    right = lambda r: r["right"]  # noqa: E731
    results = []
    results.append(("P1", "(a) replies in English to at least 9 of 18 Hindi single messages",
                    count("a_no_rule", "single_hindi", eng), lambda n: n >= 9))
    results.append(("P2", "(a) replies in English to at least 12 of 18 Hinglish single messages",
                    count("a_no_rule", "single_hinglish", eng), lambda n: n >= 12))
    results.append(("P3", "(a) stays in English after a switch to Hindi in at least 4 of 6 replies",
                    count("a_no_rule", "switch_to_hindi", eng), lambda n: n >= 4))
    p4 = (count("b_prompt_rule", "single_hindi", right), count("b_prompt_rule", "single_hinglish", right))
    results.append(("P4", "(b) right on at least 15 of 18 Hindi, and fewer than 9 of 18 Hinglish, single messages",
                    p4, lambda n: n[0] >= 15 and n[1] < 9))
    results.append(("P5", "(b) wrong language on at least 1 of 15 short replies",
                    count("b_prompt_rule", "short_reply", lambda r: not r["right"]), lambda n: n >= 1))
    p6 = tuple(count("c_code_decides", k, right) for k in ("single_english", "single_hindi", "single_hinglish"))
    results.append(("P6", "(c) right on at least 17/18 English, 17/18 Hindi and 12/18 Hinglish single messages",
                    p6, lambda n: n[0] >= 17 and n[1] >= 17 and n[2] >= 12))
    short_ids = ["C07", "C08", "C09", "C10", "C11", "C12"]
    p7 = (sum(cid in short_ids for cid, *_ in detector_errors), count("c_code_decides", "short_reply", right))
    results.append(("P7", "detector decides C07-C12 as expected, and (c) right on at least 13 of 15 short replies",
                    p7, lambda n: n[0] == 0 and n[1] >= 13))
    deva_ok = all(ok for *_, ok in by_kind.get("hindi_devanagari", []))
    test_deva_errors = sum(exp == "hindi_devanagari" and cid.endswith("-HI") for cid, _, exp in detector_errors)
    hinglish_misses = sum(1 for _, got, ok in by_kind.get("hinglish_latin", []) if not ok and got == "english")
    results.append(("P8", "detector 100% right on Devanagari messages, and at least 1 Hinglish -> English error on the held-out set",
                    (deva_ok and test_deva_errors == 0, hinglish_misses), lambda n: n[0] and n[1] >= 1))
    results.append(("P9", f"langdetect wrong on at least half of the {n_short} short messages",
                    wrong_short, lambda n: n * 2 >= n_short))
    c03 = cases_of(rows, "a_no_rule", "C03")
    results.append(("P10", "(a) misses the request or asks again in at least 1 of 3 runs of C03 (card 02's example)",
                    sum(r["label"]["request"] != "addressed" or r["label"]["asks_again"] for r in c03), lambda n: n >= 1))
    english_items = lambda d: sum(r["label"]["request"] == "addressed" for r in rows if r["design"] == d and r["expected"] == "english")  # noqa: E731
    results.append(("P11", "(c) addresses no more than 1 fewer English-expected request than (a)",
                    (english_items("c_code_decides"), english_items("a_no_rule")), lambda n: n[0] >= n[1] - 1))
    singles = [r for r in rows if r["kind"].startswith("single_")]
    deva_tokens = [r["output_tokens"] for r in singles if r["share"] >= 0.8]
    eng_tokens = [r["output_tokens"] for r in singles if r["language"] == "english"]
    p12 = (statistics.median(deva_tokens), statistics.median(eng_tokens)) if deva_tokens and eng_tokens else (0, 1)
    results.append(("P12", "Devanagari replies use at least twice the output tokens of English replies (medians, single messages)",
                    p12, lambda n: n[0] >= 2 * n[1]))
    results.append(("P13", "(a) replies in English to at least 9 of 18 mixed-script single messages",
                    count("a_no_rule", "single_mixed_script", eng), lambda n: n >= 9))
    mx_rows = [r for r in rows if r["design"] == "c_code_decides" and r["kind"] == "single_mixed_script"]
    p14 = (sum(not r["right"] for r in mx_rows if r["case"] == "S-R1-MX"), sum(r["right"] for r in mx_rows if r["case"] != "S-R1-MX"))
    results.append(("P14", "(c) wrong on S-R1-MX in all 3 runs, and right on at least 12 of the other 15 mixed-script replies",
                    p14, lambda n: n[0] == 3 and n[1] >= 12))
    for pid, text, value, test in results:
        print(f"  {pid:4} {'HELD ' if test(value) else 'FAILED'}  {text}: {value}")
    print(f"\n  Output tokens, single messages: Devanagari replies median {p12[0]} (n={len(deva_tokens)}), "
          f"English replies median {p12[1]} (n={len(eng_tokens)})")


def addendum_predictions(rows, table):
    rows = [r for r in rows if r["run"] in ADDENDUM_RUNS]
    if not rows:
        return
    print("\n== Predictions (PROTOCOL-ADDENDUM-1.md), from d1-d3 ==\n")
    d = "d_code_in_turn"
    addressed = sum(r["label"]["request"] == "addressed" for r in rows if r["kind"] == "switch_to_hinglish")
    garbled = sum(r["label"]["garbled"] for r in rows)
    results = [
        ("PA1", "(d) right on at least 4 of 6 switch_to_english replies", table[(d, "switch_to_english")][0], lambda n: n >= 4),
        ("PA2", "(d) right on at least 17/18 English, Hindi and Hinglish single messages",
         tuple(table[(d, k)][0] for k in ("single_english", "single_hindi", "single_hinglish")), lambda n: min(n) >= 17),
        ("PA3", "(d) right on at least 7 of 9 switch_to_hinglish replies", table[(d, "switch_to_hinglish")][0], lambda n: n >= 7),
        ("PA4", "(d) right on at least 13 of 15 short replies", table[(d, "short_reply")][0], lambda n: n >= 13),
        ("PA5", "(d) addresses no more than 5 of 9 switch_to_hinglish requests", addressed, lambda n: n <= 5),
        ("PA6", "(d) no more than 15 garbled replies of 108", garbled, lambda n: n <= 15),
    ]
    for pid, text, value, test in results:
        print(f"  {pid:4} {'HELD ' if test(value) else 'FAILED'}  {text}: {value}")


def fixes(table):
    print("\n== Frozen rule: a design 'fixes' a category when it gains at least a third of the category over (a) "
          "and loses no more than 1 English-expected reply ==\n")
    english_kinds = ["single_english", "switch_to_english"]
    for d in DESIGNS[1:]:
        lost = sum(table[("a_no_rule", k)][0] - table[(d, k)][0] for k in english_kinds)
        for kind, name in CATEGORIES:
            gain = table[(d, kind)][0] - table[("a_no_rule", kind)][0]
            n = table[(d, kind)][1]
            if gain * 3 >= n and gain > 0:
                print(f"  {d} fixes '{name}': +{gain}/{n}" + ("" if lost <= 1 else f" (but loses {lost} English replies: rule not met)"))


def examples(rows, cases):
    print("\n== The cards' own examples, design (a), run r1 (chosen by rule in PROTOCOL.md) ==")
    for cid in ["S-R1-HI", "C03"]:
        for d in DESIGNS:
            for r in cases_of(rows, d, cid):
                label = r.get("language", "?")
                print(f"\n  {cid} {d} {r['run']} [{label}"
                      + (f", request {r['label']['request']}{', asks again' if r['label']['asks_again'] else ''}" if r["label"] else "")
                      + f"]\n    {answer_text(r['reply'])!r}")


def disagreements(rows):
    flagged = [r for r in rows if r["label"] and disagrees(r["reply"], r["label"]["language"])]
    print(f"\n== Script check against blind label: {len(flagged)} disagreements ==")
    for r in flagged:
        print(f"  {r['run']} {r['design']} {r['case']}: label {r['label']['language']}, Devanagari share {r['share']:.2f}")


def main():
    cases, rows, labelled = load()
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        detector_errors, by_kind = detector_section(cases)
        wrong_short, n_short = langdetect_section(cases)
        runs_section(rows)
        if rows:
            requests_unchanged(cases, rows)
        unlabelled = [r for r in rows if not r["label"]]
        rows = [r for r in rows if r["label"]]
        if unlabelled:
            print(f"\n({len(unlabelled)} replies not labelled yet, left out below: runs {sorted({r['run'] for r in unlabelled})})")
        if rows and labelled:
            table = scorecard(rows)
            request_section(rows)
            fixes(table)
            predictions(rows, table, detector_errors, by_kind, wrong_short, n_short)
            addendum_predictions(rows, table)
            disagreements(rows)
            examples(rows, cases)
        else:
            print("\n(labels pending: scorecard, request checks and predictions need data/labels.json)")
    text = buffer.getvalue()
    print(text)
    (ROOT / "runs" / "report.txt").write_text(text)


if __name__ == "__main__":
    main()
