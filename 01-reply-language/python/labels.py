"""
Blind labelling of the reported runs' replies.

    python labels.py worksheet              # r1-r3: writes worksheet/part-1.json, part-2.json and the key
    python labels.py worksheet --addendum   # d1-d3 (PROTOCOL-ADDENDUM-1.md): part-3.json, only replies
                                            # not already labelled, new ids, shuffled with seed 102
    python labels.py import                 # reads every worksheet/labels-*.json into data/labels.json

The worksheet shows each distinct reply with its conversation, documents and the customer's request,
under a neutral id, in shuffled order (seed 101). It never shows the design, the run, the expected
language, the detector's decision or the script check. The labeller reads only worksheet/ (including
LABELLING.md) and writes worksheet/labels-<part>.json. The key that maps ids back to replies stays
in data/, which the labeller does not read.
"""

import hashlib
import json
import random
import sys
from pathlib import Path

from judge import answer_text, parse_contract

ROOT = Path(__file__).resolve().parent.parent
RUNS = ["r1", "r2", "r3"]
ADDENDUM_RUNS = ["d1", "d2", "d3"]
PARTS = 2
LANGUAGES = {"english", "hindi_devanagari", "hinglish_latin", "mixed_script", "other", "empty"}
REQUEST = {"addressed", "partly", "missed"}


def reply_key(case_id: str, reply: str) -> str:
    return hashlib.sha256(f"{case_id}\n{reply}".encode()).hexdigest()[:16]


def load_replies(runs=RUNS) -> list[dict]:
    rows = []
    for run in runs:
        rows += [json.loads(line) for line in (ROOT / "runs" / run / "replies.jsonl").read_text().splitlines()]
    return rows


def worksheet() -> None:
    addendum = "--addendum" in sys.argv
    cases = json.loads((ROOT / "data" / "cases.json").read_text())
    by_id = {c["id"]: c for c in cases["cases"]}
    docs = json.loads((ROOT / "data" / "help_center.json").read_text())["documents"]
    docs["account"] = cases["account_document"]

    key_path = ROOT / "data" / "worksheet_key.json"
    key_map = json.loads(key_path.read_text()) if addendum else {}
    done = set(key_map.values())
    distinct = {}
    for row in load_replies(ADDENDUM_RUNS if addendum else RUNS):
        key = reply_key(row["case"], row["reply"])
        if key not in done:
            distinct.setdefault(key, (row["case"], row["reply"]))
    keys = sorted(distinct)
    random.Random(102 if addendum else 101).shuffle(keys)

    items = []
    for n, key in enumerate(keys, len(key_map) + 1):
        case_id, reply = distinct[key]
        case = by_id[case_id]
        wid = f"W{n:03d}"
        key_map[wid] = key
        items.append({
            "id": wid,
            "conversation": [
                {"who": "Customer" if t["role"] == "customer" else "Assistant",
                 "text": t["text"] if t["role"] == "customer" else answer_text(t["text"])}
                for t in case["turns"]
            ],
            "documents": {d: docs[d] for d in case["documents"]},
            "customer_request": case["request"],
            "already_given_by_the_customer": case["already_given"],
            "reply_shown_to_customer": answer_text(reply),
            "reply_was_valid_json": parse_contract(reply)[0] is not None,
        })
    out = ROOT / "worksheet"
    out.mkdir(exist_ok=True)
    if addendum:
        (out / f"part-{PARTS + 1}.json").write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n")
    else:
        size = -(-len(items) // PARTS)
        for p in range(PARTS):
            (out / f"part-{p + 1}.json").write_text(json.dumps(items[p * size:(p + 1) * size], ensure_ascii=False, indent=1) + "\n")
    key_path.write_text(json.dumps(key_map, indent=1) + "\n")
    print(f"{len(items)} new distinct replies" + ("" if addendum else f" in {PARTS} parts"))


def import_labels() -> None:
    key_map = json.loads((ROOT / "data" / "worksheet_key.json").read_text())
    labels = {}
    for part_path in sorted((ROOT / "worksheet").glob("part-*.json")):
        n = part_path.stem.split("-")[1]
        part = json.loads(part_path.read_text())
        given = json.loads((ROOT / "worksheet" / f"labels-{n}.json").read_text())
        for item in part:
            label = given[item["id"]]
            assert label["language"] in LANGUAGES, (item["id"], label)
            assert label["request"] in REQUEST, (item["id"], label)
            assert isinstance(label["garbled"], bool) and isinstance(label["asks_again"], bool), (item["id"], label)
            labels[key_map[item["id"]]] = {"worksheet_id": item["id"], **label}
    assert len(labels) == len(key_map), "every worksheet item needs a label"
    (ROOT / "data" / "labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(labels)} labels imported")


if __name__ == "__main__":
    {"worksheet": worksheet, "import": import_labels}[sys.argv[1]]()
