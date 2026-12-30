# Footnote

Ask a question about public documents and get a short answer in which **every statement quotes its
source**. If the documents do not answer the question, Footnote says so.

**Live:** [footnote.agespinoza.com](https://footnote.agespinoza.com/)

It covers four U.S. federal rules: airline refunds, lost baggage, small drones and national parks.
You can ask in English, Spanish, French, Italian, Portuguese, Japanese or Chinese.

## The problem

A language model can write a convincing answer that its source does not support, or that has no
source at all. Asking it for citations is not enough, because it can invent those too. Footnote
treats the model's answer as a proposal, and checks it before anyone sees it.

## How it works

1. **Search.** The model reads the list of section headings, picks up to three, and suggests English
   search words. Keyword search then selects six passages.
2. **Propose.** The model writes up to three statements, each with a quote copied from the passages.
3. **Check the quote.** Plain code looks for the exact words in the passages. If they are not there,
   the statement is dropped.
4. **Check the meaning.** The model sees only the question, the statements and their quotes, and
   rejects the ones that do not follow or do not answer the question.

If no statement is left, the answer is "not found".

| File | What it does |
|---|---|
| `src/footnote/answer.py` | The four steps above, with the prompts. Start here. |
| `src/footnote/search.py` | Keyword search (BM25) |
| `src/footnote/documents.py` | Splits the rules into passages |
| `src/footnote/model.py` | Calls the language model |
| `src/footnote/app.py` | Web server |
| `src/footnote/limit.py` | Daily limit of questions |
| `src/worker.py` | Runs the same app on Cloudflare |
| `web/` | The page, in seven languages, without a framework |
| `evals/` | Questions with known sources, and the script that scores the answers |

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/).

```sh
ollama pull qwen3.5:9b-q4_K_M
uv run uvicorn --factory footnote.app:create_app
```

Open <http://localhost:8000>. To use another service with an OpenAI-compatible chat API, set
`MODEL_URL`, `MODEL_NAME`, `MODEL_KEY` and `MODEL_EFFORT` (how long it reasons). The model must support JSON schema replies.

## Tests and evaluation

```sh
uv run pytest                             # the code, with a fake model; takes a second
uv run python -m evals.run                # the answers, with the real model; takes minutes
uv run python -m evals.run --set held_out
```

Results with `qwen3.5:9b-q4_K_M` on December 30, 2026, one run each:

| Version | Question set | Answerable | Unanswerable |
|---|---|---|---|
| Quote check only | `questions` | 10 of 15 | 2 of 8 |
| + meaning check, flexible quotes, headings in the search prompt | `questions` | 12 of 15 | 8 of 8 |
| + sections chosen by heading | `questions` | 15 of 15 | 8 of 8 |
| Same version | `held_out` | 7 of 7 | 4 of 4 |

The prompts were tuned on `questions`, so `held_out`, written afterwards, is the fairer score. Both
sets are small. One correct source was also added to a question in `questions` after the first run,
because the rock-collecting rule appears in two sections.

### The live version

It uses `gpt-oss-20b` on Cloudflare Workers AI, the only one of the models tried
that answered correctly and fast enough with these prompts. It is weaker than the local model on this task:

| Reasoning | Question set | Answerable | Unanswerable | Unusable replies |
|---|---|---|---|---|
| Default | `held_out` | 3 of 7 | 3 of 4 | 5 |
| Low | `held_out` | 5 of 7 | 4 of 4 | 0 |

With the default, the model sometimes repeated its reasoning until it was cut off. Low reasoning
fixed that. In both remaining failures it answered "not found". After this run, two
things changed: a line in the prompt, because a Spanish question got an English answer, and the quote
check, because it rejected quotes copied with special hyphens.

An answerable question passes when one statement cites the right section and quotes the key fact.
The score does not check every other statement in the answer.

## Decisions

- **Keyword search instead of embeddings.** There are only 112 sections, and every result can be
  explained. The model bridges the gap between everyday words and legal ones. For thousands of
  documents I would add embeddings.
- **The code finds the source, not the model.** At first the model also gave a passage number, and it
  was sometimes wrong even when the quote was right. Now the quote itself decides the citation.
- **A quote may skip words only if it shows the gap** with "...", and the pieces must be in order.
- **The limit does not store addresses.** It counts a salted hash that changes every day.
- **The page shows the whole passage** with the quote highlighted, so the reader can judge.

## Known limits

- A real quote can still be misread. In one run the model said that guide dogs are exempt from the
  leash rule, but the exemption it quoted belongs to a different paragraph.
- A statement can leave out where a rule applies, for example only inside national parks.
- Each question needs up to three model calls, so an answer takes several seconds.
- The live version has a daily limit: 8 questions per visitor and 40 for everyone.

## Deploy

The live version is a Cloudflare Python Worker. `wrangler.toml` holds its settings.

```sh
uv run --group cloudflare pywrangler deploy
npx wrangler secret put SALT      # once: a long random text for the visitor hash
```

To deploy your own copy, change the address and the key-value namespace in `wrangler.toml`.

## Documents

The text comes from the [eCFR](https://www.ecfr.gov/), the U.S. government's online edition of its
regulations, as of December 28, 2026. To refresh it, run `uv run python scripts/fetch_documents.py`.
Footnote is not affiliated with the U.S. government, and its answers are not legal advice.

## License

The code is under GPL-3.0-or-later. U.S. federal regulations are in the public domain.
