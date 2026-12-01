"""
Post-hoc views of the same runs and labels, added after the review. Not frozen, not predicted.

    python post_hoc.py        # prints and writes runs/post_hoc.txt

The frozen scoring (report.py) is unchanged. This adds what the review showed the frozen numbers hide:
1. "Right language" counts a garbled reply as right when its script is right. Here it doesn't.
2. "Addressed" includes replies that only say there is no information. Here they are split out, using
   the reply's own "answered" field (#5's JSON contract): false means the model said it couldn't answer.
3. Totals per design.
4. Language labels that look inconsistent with similar replies (mixed_script on a mostly Devanagari reply).
The labels themselves are not changed.
"""

import io
from contextlib import redirect_stdout
from pathlib import Path

from judge import parse_contract
from report import CATEGORIES, DESIGNS, load

ROOT = Path(__file__).resolve().parent.parent


def declined(reply: str) -> bool:
    contract, _ = parse_contract(reply)
    return contract is not None and contract["answered"] is False


def main():
    cases, rows, _ = load()
    rows = [r for r in rows if r["label"]]
    print("== 1. Right language, and not garbled (blind 'garbled' label) ==\n")
    print(f"  {'':38}" + "".join(f"{d:>18}" for d in DESIGNS))
    for kind, name in CATEGORIES:
        cells = []
        for d in DESIGNS:
            mine = [r for r in rows if r["design"] == d and r["kind"] == kind]
            right = sum(r["right"] for r in mine)
            clean = sum(r["right"] and not r["label"]["garbled"] for r in mine)
            cells.append(f"{clean}/{len(mine)}" + (f" ({right})" if clean != right else ""))
        print(f"  {name:38}" + "".join(f"{c:>18}" for c in cells))
    print("  (in brackets: the frozen count, where a garbled reply was counted as right)")

    print("\n== 2. 'Addressed', split by the reply's own answered field ==\n")
    for kind in ["switch_to_hinglish", "switch_to_english", "switch_to_hindi"]:
        for d in DESIGNS:
            mine = [r for r in rows if r["design"] == d and r["kind"] == kind]
            addressed = [r for r in mine if r["label"]["request"] == "addressed"]
            no_info = [r for r in addressed if declined(r["reply"])]
            print(f"  {kind:20} {d:16} addressed {len(addressed)}/{len(mine)}: "
                  f"{len(addressed) - len(no_info)} with an answer, {len(no_info)} saying there is no information")

    print("\n== 3. Totals over all 36 cases x 3 runs ==\n")
    for d in DESIGNS:
        mine = [r for r in rows if r["design"] == d]
        print(f"  {d:16} right language {sum(r['right'] for r in mine)}/{len(mine)}, "
              f"right and not garbled {sum(r['right'] and not r['label']['garbled'] for r in mine)}, "
              f"addressed {sum(r['label']['request'] == 'addressed' for r in mine)}, "
              f"garbled {sum(r['label']['garbled'] for r in mine)}")

    print("\n== 4. Language labels to read with care (not changed) ==\n")
    for r in rows:
        if r["label"]["language"] == "mixed_script" and r["share"] >= 0.5:
            print(f"  {r['run']} {r['design']} {r['case']} ({r['label']['worksheet_id']}): labelled mixed_script, "
                  f"Devanagari share {r['share']:.2f}; similar replies were labelled hindi_devanagari")
    for r in rows:
        if r["label"]["language"] == "empty":
            print(f"  {r['run']} {r['design']} {r['case']}: empty answer, counted as the wrong language")


if __name__ == "__main__":
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        main()
    print(buffer.getvalue())
    (ROOT / "runs" / "post_hoc.txt").write_text(buffer.getvalue())
