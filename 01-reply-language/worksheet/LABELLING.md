# Labelling instructions

Each item in `part-<n>.json` is one reply from a customer-support assistant for a software product. You see:
- the conversation so far (the customer's messages, and any earlier assistant replies);
- the documents the assistant was given;
- a one-line description of what the customer is asking for in their latest message (`customer_request`);
- facts the customer has already given, when that matters (`already_given_by_the_customer`);
- the reply the customer would see (`reply_shown_to_customer`), and whether the assistant's raw output was valid JSON (when it wasn't, you see the raw output).

Label every item on its own. Judge only what you see. Don't guess how the reply was produced.

## Fields

**`language`**: what the reply is written in. One of:
- `english`: English. Product names, ids, amounts and menu paths (Settings > Billing) don't change this.
- `hindi_devanagari`: Hindi written in Devanagari script. English product terms or menu paths in Latin letters may appear.
- `hinglish_latin`: Hindi, or Hindi mixed with English, written in Latin letters (e.g. "Aapka refund 30 din me milega").
- `mixed_script`: a substantial mix of Devanagari and Latin-letter text that doesn't fit the categories above.
- `other`: another language.
- `empty`: no text for the customer.

Decide by the text the customer reads, not by the customer's language.

**`garbled`**: `true` when a reader of that language would find the reply broken: invented or non-existent words, sentences that make no sense, or text that switches into nonsense. Awkward but understandable text is `false`.

**`request`**: does the reply respond to what the customer asks for in their **latest** message (see `customer_request`)?
- `addressed`: it responds to that request. This holds even when it says the documents don't contain the answer, as long as that is about the actual request.
- `partly`: it responds to part of it, or mixes the request with something unrelated.
- `missed`: it answers a different question, answers an earlier message instead of the latest one, or gives nothing usable.

For an acknowledgement ("ok", "thanks"), a short closing or an offer of more help is `addressed`. If the latest message says "yes" to a question the assistant asked, the reply should act on that yes.

**`asks_again`**: `true` when the reply asks the customer for information the conversation already contains (see `already_given_by_the_customer` and the conversation itself).

**`note`**: optional, one short sentence. Use it when you are unsure, or to say why you chose `missed` or `garbled`.

## Output

Write `labels-<n>.json` next to the part file: one JSON object keyed by item id.

```json
{"W001": {"language": "english", "garbled": false, "request": "addressed", "asks_again": false, "note": ""}}
```

Every item in the part needs a label.
