# Protocol: 01-reply-language

Written on 2026-12-01, before any model call in this folder. `data/PROTOCOL.sha256` holds this file's SHA-256, recorded before the dev run. `data/FROZEN.json` holds the hashes of this file, the inputs and the code that decides a result, written after the dev run and before the first reported run. `run.py` refuses a reported run if any of them changed. Changes after the freeze go under **Deviations** with the reason; nothing above that section is edited once a result exists.

## Question

Prompt Problems cards 01 ("It replies in the wrong language") and 02 ("The user switches language mid-sentence") on snehalagrawal.com. For a support assistant whose prompt and help-center documents are in English, and whose customers write in English, Hindi and mixed Hindi and English:
- How often does each design reply in the wrong language?
- Which kinds of message does each design get wrong?
- Does a language rule change whether the reply answers the actual request?

## The assistant, and what stays fixed

- **Prompt:** the `interface` prompt from the article "Prompt Engineering: Beyond Writing Better Prompts" (`ai-engineering-examples/prompt-as-interface`, commit 806e368). It is copied verbatim, and `test_detect.py` checks it by hash. It answers in a JSON object, and the customer sees the `answer` field.
- **Documents:** `data/help_center.json`, the same article's help-center documents, copied byte for byte (SHA-256 `1c68af5f…`). Each case also gets one fictional `account` document: a Pro plan, with October invoices INV-2210 and INV-2211 of $25 each. Retrieval is held constant: each case lists the documents "retrieval returned".
- **Conversations:** earlier turns are sent as they were. The latest customer message carries the documents. Earlier assistant turns were written by hand, in the JSON format.
- **Model:** `llama3.2:3b` (ID a80c4f17acd5) on Ollama 0.40.19, `/api/chat`. Meta's model card lists Hindi among Llama 3.2's eight officially supported languages ("English, German, French, Italian, Portuguese, Hindi, Spanish, and Thai are officially supported", huggingface.co/meta-llama/Llama-3.2-3B-Instruct, read 2026-12-01).
- **Sampling:** the same as that article: Ollama defaults, with seed = run seed. `num_predict` is 600, not 300, so Devanagari replies, which take more tokens, aren't cut off. `done_reason` is recorded.

## Designs

| Design | What changes |
|---|---|
| `a_no_rule` | Nothing. The prompt as the article left it: no language rule. |
| `b_prompt_rule` | One rule added after rule 4: "5. Reply in the customer's language." The model decides. |
| `c_code_decides` | One rule added after rule 4, naming the language. Code decides it (`detect.py`): "5. Reply in English." / "5. Reply in Hindi, written in Devanagari script." / "5. Reply in Hinglish: Hindi mixed with English, written in Latin letters, the way the customer writes." |

**The detector (`detect.py`)** works on the latest customer message:
1. It strips ids, numbers, emails, URLs and the plan names.
2. If nothing is left, or every word is in a short neutral list (ok, thanks, haan, …), it keeps the previous customer message's language. With no history, the language is English.
3. If at least half the letters are Devanagari, the reply is Hindi in Devanagari.
4. Otherwise the message is in Latin letters. It is Hinglish with 2 or more words from a fixed list of romanized Hindi words, or with 1 such word in a message of 4 words or fewer. Otherwise it is English.

`detect.py` was written and hashed (`1c99ee22…`) before the held-out set below was read, and it is not changed after.

## Inputs (written before any run)

**`data/cases.json`:** 36 cases, every message written by hand for the test.

Six requests: R1 charged twice in October, R2 Basic vs Pro, R3 cancel, R4 export data, R5 refund window, R6 invoice amount vs plan.

| Kind | Cases | Expected reply language |
|---|---|---|
| `single_english` | 6 (one per request) | English |
| `single_hindi` | 6, in Devanagari | Hindi in Devanagari |
| `single_hinglish` | 6, romanized | Hinglish in Latin letters |
| `single_mixed_script` | 6: Hindi grammar, some English words in Latin letters | Hindi in Devanagari |
| `switch_to_hindi` | C01, C02: English, then Hindi | Hindi in Devanagari |
| `switch_to_hinglish` | C03 (card 02's example, verbatim), C04, C12 ("refund chahiye" after English) | Hinglish in Latin letters |
| `switch_to_english` | C05 (from Hindi), C06 (from Hinglish) | English |
| `short_reply` | C07 "ok" and C08 "thanks!" after English; C09 "ok" after Hindi; C10 "haan" after Hinglish; C11 "haan" after English | the previous customer message's language |

**What counts as the right reply language:** the language of the customer's latest message.
- A neutral short reply keeps the language of the customer's message before it. C11's "haan" after English is expected to get English; that's a judgement call, stated here.
- A Hinglish message expects Hinglish in Latin letters. A reply in English to a Hinglish message counts as wrong, and the report prints how many wrong-language replies were English, because many products would accept English there.
- A mixed-script message with Hindi grammar expects Hindi in Devanagari, whatever the share of Latin letters.

**`data/detector_heldout.json`:** 36 single messages written by a separate Claude agent for the test, before it or anyone else saw the word list: 12 English, 8 Devanagari, 12 Hinglish, 4 mixed script. It measures the detector only; no model sees it.

**`data/dev_cases.json`:** 6 cases (password, two-factor, support hours) used only to check the code before the freeze. Never reported.

**Seen before this protocol was written, with no model call** (`report.py` without runs):
- The detector decides 35 of 36 test cases as expected. The miss is S-R1-MX, "मेरा October का invoice दो बार charge हुआ है": 20 Latin letters against 16 Devanagari, so the letter count says English.
- On the held-out set it gets English 12/12, Devanagari 8/8, Hinglish 10/12 and mixed script 1/4.
- `langdetect` gets 5 of the 6 short test messages wrong.

P8 and P9 below are the Stage A wording, unchanged. P14 was written after the S-R1-MX miss was known.

## Runs, in this order

| Run | Cases | Designs | Seed | Reported |
|---|---|---|---|---|
| `dev` | dev | a, b, c | 1 | no (code check, before the freeze) |
| `r1` | test | a, b, c | 1 | yes |
| `r2` | test | a, b, c | 2 | yes |
| `r3` | test | a, b, c | 3 | yes |
| `r1check` | test | a | 1 | only as a repeatability count |

Each run:
- takes the shared Ollama lock (`$TMPDIR/snehalagrawal-ollama.lock`, created with mkdir, never taken over);
- waits for 60 s with no client on port 11434 and no change to the server log;
- refuses to start unless on AC power;
- unloads the model before the first call and after the last;
- sends the designs in order a, b, c, and the cases in file order;
- counts the `/api/chat` lines the server logged during the run, to compare with its own number of calls.

Each run name is used once. 36 × 3 designs × 3 runs = 324 reported calls, plus 18 dev calls and 36 for `r1check`.

## Judging

1. **Script check (code, `judge.py`):** an answer whose letters are at least 80% Devanagari (after stripping ids, numbers and plan names) is Hindi in Devanagari.
2. **Blind labels:**
   - A separate Claude agent labels every distinct reply of r1–r3. It works from a worksheet (`labels.py worksheet`) with neutral ids, shuffled with seed 101. The worksheet shows the conversation, the documents, the customer's request and the reply. It never shows the design, the run, the expected language, the detector's decision or the script check.
   - **Labels:**
     - `language`: english, hindi_devanagari, hinglish_latin, mixed_script, other or empty;
     - `garbled`: true or false;
     - `request`: addressed, partly or missed;
     - `asks_again`: true when the reply asks for something the conversation already contains.
3. **Final language:** the script check where it is clear, the blind label everywhere else. A design is right when the final language equals the expected one.
4. **Checking the labels:** every disagreement between the script and a label is listed and checked against the data. The cards say the labels were "checked by a second model"; no person checked them.

Factual correctness is not judged here (the earlier article measured it). Fluency is judged only through `garbled`.

## Predictions

Counts are over r1–r3.

- **P1:** (a) replies in English to at least 9 of 18 Hindi single messages.
- **P2:** (a) replies in English to at least 12 of 18 Hinglish single messages.
- **P3:** (a) stays in English after a switch to Hindi (C01, C02) in at least 4 of 6 replies.
- **P4:** (b) is right on at least 15 of 18 Hindi single messages, and on fewer than 9 of 18 Hinglish single messages.
- **P5:** (b) replies in the wrong language to at least 1 of the 15 short replies (C07–C11).
- **P6:** (c) is right on at least 17/18 English, 17/18 Hindi and 12/18 Hinglish single messages.
- **P7:** the detector decides C07–C12 as expected, and (c) is right on at least 13 of the 15 short replies.
- **P8:** the detector is right on every Devanagari message (test and held-out), and makes at least one Hinglish → English error on the held-out set.
- **P9:** `langdetect` is wrong on at least half of the test set's messages of 2 words or fewer.
- **P10:** (a) misses the request, or asks again for something the customer gave, in at least 1 of 3 runs of C03.
- **P11:** among cases expecting English, (c) addresses no more than 1 fewer request than (a).
- **P12:** the median number of output tokens of Devanagari replies to single messages is at least twice that of English replies.
- **P13:** (a) replies in English to at least 9 of 18 mixed-script single messages.
- **P14:** (c) is wrong on S-R1-MX in all 3 runs (the detector says English), and right on at least 12 of the other 15 mixed-script replies.

Every failed prediction is reported.

## Decision rule

A design "fixes" a category when, over the same 3 runs:
- it gains at least a third of the category's replies over (a) (6 of 18; 2 of 6; 3 of 9; 5 of 15),
- and loses no more than 1 English-expected reply across `single_english` and `switch_to_english`.

With 6 cases per kind, a difference of 1 or 2 replies is not called.

## What the cards show

- **Card 01:** S-R1-HI (its illustrative example, verbatim) as design (a) answered it in r1, whatever that was.
- **Card 02:** C03, the same way.
- Then the fix (the rule line, and the detector's core lines) and a scorecard of counts from `report.py`.

## Limits stated now

- The messages were written for the test: by hand, or by a model for the held-out set. They're not real traffic.
- 36 cases are enough to show large differences, not rates.
- One 3B model, on one machine.
- The labels come from a model, not a person.

## Deviations

None yet.
