# 01: Reply language

The recorded runs behind two Prompt Problems cards on snehalagrawal.com:
- [01 It replies in the wrong language](https://snehalagrawal.com/prompt-problems/replies-in-the-wrong-language/)
- [02 The user switches language mid-sentence](https://snehalagrawal.com/prompt-problems/user-switches-language-mid-sentence/)

**The assistant:** the support assistant from the article [Prompt Engineering: Beyond Writing Better Prompts](https://snehalagrawal.com/articles/prompt-engineering-beyond-better-prompts/), with its `interface` prompt and help-center documents, both in English, and unchanged. It answers customers who write in English, in Hindi (Devanagari), and in mixed Hindi and English: romanized Hinglish, and Hindi grammar with English words in Latin letters.

**The question:** when does it reply in the wrong language, and what does each fix change?

## What it compares

| Design | What changes |
|---|---|
| (a) `a_no_rule` | Nothing: the prompt as the article left it, with no language rule |
| (b) `b_prompt_rule` | One rule in the prompt: "5. Reply in the customer's language." The model decides. |
| (c) `c_code_decides` | Code decides the language from the latest message (`detect.py`), and the rule names it: "5. Reply in Hindi, written in Devanagari script." |
| (d) `d_code_in_turn` | (c), plus the same sentence at the end of the latest user message. **Added after r1–r3**, by a hashed addendum ([PROTOCOL-ADDENDUM-1.md](PROTOCOL-ADDENDUM-1.md)), because (c) lost to the conversation history. |

**Test cases** (`data/cases.json`, 36 cases, written for the test by the coding agent (Claude) that built this folder; not by the model under test):
- 24 single messages: six requests (a double charge, Basic vs Pro, cancelling, exporting data, the refund window, an invoice amount), each written in English, in Hindi, in Hinglish, and in mixed script.
- 12 short conversations: switches into Hindi, into Hinglish and back to English, plus short replies ("ok", "thanks!", "haan").

Each design ran every case 3 times (seeds 1, 2, 3).

## Results

Counts are over 3 runs. "Right language" means the reply is in the language of the customer's latest message. A short reply ("ok") keeps the language of the message before it.

**Right reply language:**

| Customer's latest message | (a) | (b) | (c) | (d) |
|---|---|---|---|---|
| English, single message | 18/18 | 18/18 | 18/18 | 18/18 |
| Hindi (Devanagari), single message | 18/18 | 18/18 | 18/18 | 18/18 |
| Hinglish (Latin letters), single message | 16/18 | 18/18 | 18/18 | 18/18 |
| Mixed script, single message | 15/18 | 18/18 | 16/18 | 15/18 |
| Switch from English to Hindi | 4/6 | 4/6 | 6/6 | 6/6 |
| Hindi or Hinglish, then English | **0/6** | **0/6** | **0/6** | **1/6** |
| Switch from English to Hinglish | **0/9** | 4/9 | 7/9 | 9/9 |
| Short reply (ok, thanks!, haan) | 14/15 | 14/15 | 14/15 | 15/15 |
| **All 36 cases** | 85/108 | 94/108 | 97/108 | 100/108 |

The one short-reply miss in (a), (b) and (c) is the same empty reply to "thanks!" in r1. "Right language" is the frozen measure: a garbled reply in the right script counts as right (see the post-hoc views below).

**Request** (blind labels from a second model; the split by the reply's own `answered` field is post-hoc):

| Customer's latest message | (a) | (b) | (c) | (d) |
|---|---|---|---|---|
| English, then Hinglish: request addressed | 8/9 | 8/9 | 4/9 | 5/9 |
| ...of which the reply gave an answer (not `"answered": false`) | 2 | 5 | 3 | 4 |
| All 36 cases: request addressed | 84/108 | 88/108 | 85/108 | 85/108 |

"Addressed" includes a reply that only says the documents don't have the answer, as long as it is about the actual request (`worksheet/LABELLING.md`).

**Post-hoc views** (`python/post_hoc.py`, `runs/post_hoc.txt`; added after the review, not predicted):

| | (a) | (b) | (c) | (d) |
|---|---|---|---|---|
| Garbled replies, all 36 cases | 9/108 | 17/108 | 12/108 | 10/108 |
| Right language and not garbled, all 36 cases | 77/108 | 79/108 | 85/108 | 91/108 |
| Hinglish single messages, right language and not garbled | 12/18 | 10/18 | 13/18 | 15/18 |

What the runs show, on this model:
- **A single message mostly got a reply in its own language without any rule.** (a) answered 18 of 18 Hindi messages in Hindi.
- **The failures are in conversations.**
  - In the two conversations that started in Hindi or Hinglish (C05, C06), every design kept that language when the customer wrote in English. That includes (c), whose prompt said "Reply in English.", and (d), which said it again at the end of the latest message: 1/6. In both, the earlier assistant turn (written for the test) was in Hindi or Hinglish; two conversations can't tell whether the model follows its own earlier reply or the conversation as a whole.
  - When the customer switched from English to Hinglish, (a) answered in English 9 of 9 times.
- **Deciding in code fixed the language, not the help.** (c) and (d) fixed the switch into Hinglish (7/9 and 9/9). Whether the request was handled is unclear on this model: (a)'s English replies were labelled addressed 8/9, but 6 of those only said there was no information; an actual answer came in 2, 5, 3 and 4 of 9 for (a) to (d).
- **The switch into Hindi is a small difference:** (a) answered in English twice, both in C02; (b) missed twice with an empty and a broken reply; (c) and (d) none. With 6 replies, that is below what PROTOCOL.md calls a difference worth naming, although its decision rule counts 2 of 6 as a fix (the two lines contradict each other; the cards report counts, not "fixed").
- **The detector is the weak point for mixed script** (see below). Mixed-script messages that are mostly Latin letters are decided as English.

The full output, including every prediction, is in [runs/report.txt](runs/report.txt). The report as it stood before (d) existed (r1 to r3 only) is [runs/report-freeze1.txt](runs/report-freeze1.txt).

## The detector (design c and d)

`python/detect.py` works on the latest customer message:
1. It strips ids, numbers, emails, URLs and the plan names.
2. If nothing is left, or every word is in a 33-word neutral list ("ok", "thanks", "haan", …), it keeps the previous message's language. With no history, the language is English.
3. If at least half the letters are Devanagari, the language is Hindi.
4. Otherwise it counts words from a 148-word list of romanized Hindi. With 2 or more hits, or 1 hit in a message of 4 words or fewer, the language is Hinglish. Otherwise it is English.

It was written and hashed before the held-out messages were read, and it was not changed afterwards. The hash was recorded at 03:57:18 UTC in a scratch file (copied to `data/detect.sha256`), before the held-out set was copied in at 03:57:59 and read; PROTOCOL.md and `data/FROZEN.json` record the same hash later.

| Messages | Detector | `langdetect` 1.0.9 (seeded) |
|---|---|---|
| Held-out, written by a separate Claude agent that never saw the word list: English | 12/12 | 11/12 |
| Held-out: Hindi (Devanagari) | 8/8 | 8/8 |
| Held-out: Hinglish | 10/12 | 0/12 ("hi" counted as right; it has no Hinglish label) |
| Held-out: mixed script | **1/4** | 2/4 |
| Test set: reply language decided per case | 35/36 | not applicable |
| Test set: messages of 2 words or fewer | 6/6 (five by the fallback rule, "refund chahiye" by the word list) | 1/6 ("ok" → Slovak, "haan" → Somali, "refund chahiye" → Welsh) |

**What it gets wrong:**
- **Hinglish with too few listed words for its length:** "I think there is some issue with my billing, please check karo" (1 hit in 12 words) and "2fa band krna h, otp nahi aa rha" (1 hit in 8) are decided as English.
- **Mixed script with as many or more Latin letters as Devanagari:** "मेरा invoice download नहीं हो रहा, error आ रहा है" (20 Latin, 19 Devanagari) is decided as English, and so is the test case "मेरा October का invoice दो बार charge हुआ है" (20 Latin letters to 16 Devanagari).

A rule that treats any Devanagari letter as Hindi would have decided all four mixed-script misses (the three held-out ones and S-R1-MX) correctly. That was written *after* seeing these errors, so it is not a measured result. Test it on new messages before trusting it.

## Setup that produced these numbers

| Setting | Value |
|---|---|
| Machine | Apple M4 Pro, 24 GB, macOS 26.7.3, on AC power |
| Runtime | Ollama 0.40.19, `/api/chat` |
| Model | `llama3.2:3b`, digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72` (Q4_K_M). Meta's model card lists Hindi among Llama 3.2's eight officially supported languages. |
| Sampling | Ollama defaults; seed = run number; `num_predict` 600 |
| Code | Python 3.12.13, requests 2.32.3, langdetect 1.0.9 |
| Dates | 2026-12-01: r1–r3 at 04:04–04:11 UTC, d1–d3 at 04:20–04:23 UTC |

Every run:
- took the shared Ollama lock;
- waited for 60 s with no other client and no server-log change;
- unloaded the model before and after;
- matched its call count against the server log: 108/108 for r1–r3, 36/36 for d1–d3.

`r1check` re-ran design (a) with seed 1 after an unload, and matched r1 byte for byte on 36 of 36 cases. That held in this setup; it's not a guarantee. On another machine, Ollama version or model build, expect the same *kind* of result, not the same digits.

## Run it

```bash
cd python
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
ollama pull llama3.2:3b

python test_detect.py        # detector, prompt and judge checks; no model
python report.py             # re-computes every frozen number from the saved runs and labels; no model
python post_hoc.py           # the post-hoc views (added after review); no model
python run.py --run mine --seed 1 --designs a_no_rule,c_code_decides   # a new run (requires on AC power)
```

`run.py` refuses a run when a frozen file has changed (`data/FROZEN-2.json`), and refuses a run name that already exists. It uses the Ollama lock at `$TMPDIR/snehalagrawal-ollama.lock`, so two runs never share the model.

## How the replies were judged

1. **Script (code, `judge.py`):** a reply whose letters are at least 80% Devanagari is Hindi.
2. **Blind labels (`labels.py`, `worksheet/`):** separate Claude agents labelled every distinct reply. Each saw only `worksheet/LABELLING.md` and one shuffled part with neutral ids: the conversation, the documents, the customer's request and the reply, with no design, run or expected language. Labels:
   - the reply's language;
   - garbled or not;
   - request addressed, partly or missed;
   - whether it asks again for something the customer gave.
3. **Final language:** the script check where it is clear, the label otherwise. One label contradicted the script check (a Hindi reply full of Latin-letter words). The coding agent that built this folder checked it against the text and kept it.

**Label caveats** found by the review (labels not changed):
- r1 (a) S-R3-MX (W152) is labelled `mixed_script` and counted wrong, while near-identical replies (Devanagari with words like "सUBSCRIPTION") are labelled Hindi. Counted like them, (a)'s mixed-script row would be 16/18. `judge.disagrees()` doesn't flag `mixed_script` labels, so the frozen check missed it; `post_hoc.py` lists it.
- Request labels differ on near-equivalent replies: C12 r2 (c) in English (W130) is `addressed`, C12 r3 (c) in Hinglish (W149) is `partly`; a bare "no information" reply (W071) is `addressed`, a Hinglish pointer to the documents (W166) is `missed`. (c)'s request count for the switch into Hinglish could be 5/9, not 4/9.
- Part 3's labeller marked replies to "ok" that repeat the earlier answer as `missed` (W306, W339); parts 1 and 2 marked a similar one `addressed` (W267).

The labels were checked by a second model, not by a person. Factual correctness is not judged here; the article above measures it.

## Predictions

[PROTOCOL.md](PROTOCOL.md) and the addendum list them, written before the runs they predict.

**PROTOCOL.md, 14 predictions: 7 held and 7 failed.** Most failed predictions expected the model to do worse without a language rule than it did:
- P1–P3 expected (a) to answer Hindi and Hinglish in English. It did so in 0 of 18, 2 of 18, and 2 of 6 switches.
- P4 expected (b) to fail on Hinglish. It got 18 of 18.
- P12 expected Devanagari replies to take twice the tokens of English replies. The medians were 78 and 42: 1.9 times.
- P13 expected (a) to answer mixed-script messages in English. It did so in 2 of 18.
- P14 expected (c) to answer S-R1-MX in English in all 3 runs. In r1 the model ignored "Reply in English" and answered in Hindi.

P8 was read as "every message written in Devanagari": the `-HI` test cases and the held-out `hindi_devanagari` messages. Mixed-script messages are reported separately (the detector got 1 of 4 held-out ones).

**Addendum, 6 predictions: 5 held and PA1 failed.** PA1 expected (d) to fix the switch back to English. It got 1 of 6.

## Deviations from PROTOCOL.md

1. **Design (d)** was added after r1–r3, by [PROTOCOL-ADDENDUM-1.md](PROTOCOL-ADDENDUM-1.md), hashed (`data/PROTOCOL-ADDENDUM-1.sha256`) before any code changed.
   - It changed `prompts.py`, `labels.py`, `report.py` and `freeze.py`.
   - All 324 r1–r3 requests rebuild byte for byte with the new `prompts.py`, which `report.py` checks.
   - The freeze is `data/FROZEN-2.json`; the first freeze is `data/FROZEN.json`.
2. **Three labelling agents, not one.** r1–r3 were split into two parts, labelled in parallel by two agents. (d)'s new replies were labelled later by a third, with the same instructions.
   - Labellers can differ on judgement calls. The clearest case: a reply to "ok" that repeats the earlier answer. Part 3's labeller marked those as missed.
   - So compare (d)'s "request answered" counts with (a)–(c)'s with that in mind. The language labels are less exposed, because the script check settles every Devanagari reply.
3. **`worksheet/LABELLING.md` was written after r1–r3** (04:13:30 UTC), before any label existed, and after the coding agent had read about 20 replies (the cards' example cases and the malformed ones). It is not in either freeze. Its SHA-256 (`ea3265fe…`) was recorded in `data/LABELLING.sha256` only after the review.
4. **"Written by hand"** in PROTOCOL.md means written for the test by the coding agent (Claude) that built this folder: not by a person, and not by the model under test.
5. **Post-hoc views** (`python/post_hoc.py`) were added after the delegated review: garbled replies counted as wrong, "addressed" split by the reply's own `answered` field, totals, and label caveats. The frozen numbers are unchanged.

## Files

| Path | What it is |
|---|---|
| `PROTOCOL.md`, `PROTOCOL-ADDENDUM-1.md` | Question, designs, inputs, judging, predictions, written before the runs |
| `data/cases.json` | The 36 test cases and their expected languages, written by hand for the test |
| `data/detector_heldout.json` | 36 messages written by a separate Claude agent, for the detector only |
| `data/dev_cases.json` | 6 cases used to check the code before the freeze; never reported |
| `data/help_center.json` | The article's help-center documents, copied byte for byte |
| `data/FROZEN.json`, `data/FROZEN-2.json`, `data/*.sha256` | Hashes of the protocol, the addendum, the detector, inputs and code, and when they were taken |
| `data/labels.json`, `data/worksheet_key.json` | Imported labels, and the key from worksheet ids to replies |
| `python/detect.py` | The reply-language detector (designs c and d) |
| `python/prompts.py` | The four designs |
| `python/run.py` | Runs the cases under the Ollama lock and saves every reply |
| `python/judge.py` | JSON parsing and the script check |
| `python/labels.py` | Builds the blind worksheet and imports the labels |
| `python/report.py` | Every frozen number above, from the saved files |
| `python/post_hoc.py`, `runs/post_hoc.txt` | Post-hoc views added after the review |
| `python/test_detect.py` | Checks that need no model |
| `runs/r1`–`r3`, `d1`–`d3`, `r1check`, `dev` | Every request's reply and the run's setup (`run.json`) |
| `worksheet/` | What the labellers saw, and the labels they wrote |

## Limitations

- **One 3B model, on one machine.** Larger models may follow the instruction over the history; that wasn't tested here.
- **The test messages are not real traffic.** They were written by the coding agent, and the held-out set by a separate model; both are probably cleaner than real customers' messages.
- **36 cases show large differences, not rates.** With 6 cases per kind, a difference of 1 or 2 replies means little.
- **The labels come from models, not from a person who reads Hindi.**
- **Retrieval was held fixed.** The documents are English, and nothing here measures searching English documents with a Hindi or Hinglish query.
