# prompt-engineering-patterns

Recorded runs behind the Prompt Problems cards on snehalagrawal.com ([Writing · Prompt Engineering](https://snehalagrawal.com/writing/prompt-engineering/)): short cards about problems people hit with prompts in chat applications, each with a small example and the fix. A card whose point is how the model behaves gets a folder here: the script, the inputs, every reply, and the labels. Runs use a small local model on [Ollama](https://ollama.com), with no API keys or paid services.

| # | Symptom | Folder | Card |
|---|---|---|---|
| 01 | It replies in the wrong language | [`01-reply-language`](01-reply-language/) | [Card 01 ↗](https://snehalagrawal.com/prompt-problems/replies-in-the-wrong-language/) |
| 02 | The user switches language mid-sentence | [`01-reply-language`](01-reply-language/) (same runs) | [Card 02 ↗](https://snehalagrawal.com/prompt-problems/user-switches-language-mid-sentence/) |

Folders are numbered by the first card they serve, so the numbers match the site. Cards whose point is about code use a hand-written example and have no folder here; the [index](https://snehalagrawal.com/writing/prompt-engineering/) lists all of them.

## Conventions

- Every folder has a README with the exact setup that produced the numbers on its card, and a `PROTOCOL.md` written and hashed before the first run.
- Test inputs are written for the test, and say so. Model output is never edited.
- Saved replies and labels are committed, so the report can be re-computed without calling a model.

## Linting

Python is checked with [Ruff](https://docs.astral.sh/ruff/) from the repository root:

```bash
pip install -r requirements-dev.txt
ruff check .
```
