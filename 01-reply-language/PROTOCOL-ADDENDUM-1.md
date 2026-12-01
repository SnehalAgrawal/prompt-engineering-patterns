# Protocol addendum 1: design (d)

Written on 2026-12-01, **after** r1–r3 and their blind labels, and before any code for design (d). `data/PROTOCOL-ADDENDUM-1.sha256` holds this file's SHA-256, recorded before the code change. Nothing in PROTOCOL.md changes: P1–P14 and the r1–r3 results stand as reported.

## Why

In r1–r3, every design answered the customer's switch back to English in the conversation's earlier language: `switch_to_english` was 0/6 for (a), (b) and (c).
- C05 started in Hindi; all 9 replies are in Devanagari.
- C06 started in Hinglish; all 9 replies are in Hinglish.

In (c), the detector decided "english" for both cases, and the system prompt said "5. Reply in English." The model followed the earlier turns instead. Card 01 needs a fix that is tested against this failure, not suggested.

## Design (d): `d_code_in_turn`

The same as (c), plus the same instruction repeated at the end of the latest user message, after `</question>`:
- The system prompt is identical to (c)'s.
- The language is decided by the same frozen `detect.py`.
- The latest user message becomes `<documents>…</documents>\n\n<question>…</question>\n\nReply in English.` (or the Hindi or Hinglish instruction, word for word as in (c)).

This is one change, the position of the instruction, on top of (c). It is a common technique (putting the instruction nearest the end of the request); its effect is not known for this model, which is why it's measured here.

## Runs

| Run | Cases | Design | Seed |
|---|---|---|---|
| `d1` | test | d | 1 |
| `d2` | test | d | 2 |
| `d3` | test | d | 3 |

The same procedure as PROTOCOL.md: lock, 60 s quiet, AC power, unload before and after, server-log count. That's 108 calls.

**Code changes, all before d1:**
- `prompts.py` gains design (d). Designs (a)–(c) must send byte-identical requests: `report.py` recomputes every r1–r3 request and compares its SHA-256 with the saved one.
- `labels.py` adds a third worksheet part holding only the replies not already labelled, under new neutral ids, shuffled with seed 102.
- `report.py` adds the (d) column and the predictions below. P1–P14 are computed from r1–r3 only, as before.
- `freeze.py` writes `data/FROZEN-2.json`, and `run.py` checks the latest freeze.

## Labels

A new blind labeller, with the same LABELLING.md, labels part 3 only. It doesn't see parts 1–2, their labels, or anything about designs.

## Predictions (over d1–d3)

- **PA1:** (d) is right on at least 4 of 6 `switch_to_english` replies; (c) was 0/6.
- **PA2:** (d) is right on at least 17 of 18 single messages each in English, Hindi and Hinglish.
- **PA3:** (d) is right on at least 7 of 9 `switch_to_hinglish` replies; (c) was 7/9.
- **PA4:** (d) is right on at least 13 of 15 short replies.
- **PA5:** (d) addresses no more than 5 of 9 `switch_to_hinglish` requests ((c) 4/9, (a) 8/9): replying in Hinglish still costs the request.
- **PA6:** (d) has no more than 15 garbled replies of 108 ((c) 12).

The decision rule from PROTOCOL.md applies to (d) unchanged (against (a)). Every failed prediction is reported.
