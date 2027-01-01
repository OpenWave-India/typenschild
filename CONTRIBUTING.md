# Contributing to Typenschild

Thanks for helping. You need Python 3.11+, [uv](https://docs.astral.sh/uv/) and Git. You need Node 22 only if you change the interface. You do **not** need an AI model: the "simple rules" reader and all tests run without one.

```bash
git clone https://github.com/OpenWave-India/typenschild.git
cd typenschild
uv run typenschild        # opens the app
uv run pytest             # all tests, a few seconds, offline
uv run ruff check src tests tools
```

To change the interface:

```bash
uv run typenschild --no-browser     # terminal 1
cd web && npm ci && npm run dev     # terminal 2, reloads as you edit
npm run build                       # before you commit: updates src/typenschild/web
```

## Where things are

| File | What it does |
| --- | --- |
| `src/typenschild/fields.py` | The list of values we look for, their names in English and German, and their limits |
| `src/typenschild/pdf.py` | PDF to rows of words with positions; drops hidden text |
| `src/typenschild/extract.py` | The question to the local model and its answer |
| `src/typenschild/evidence.py` | Finds each value in the PDF and decides its mark |
| `src/typenschild/units.py` | Numbers, units and plausibility |
| `src/typenschild/export.py` | Builds and checks the `.aasx` |
| `src/typenschild/bench.py`, `benchmark/labels.json` | Accuracy on real datasheets |
| `web/src/` | The interface; `text.ts` holds every word in both languages |

## Rules for changes

- **Never show a value as fact without a place in the PDF.** This is the point of the project.
- Every fix comes with a test that fails without it. Tests run offline and without a model.
- If you change how values are read, run `uv run python -m typenschild.bench rules` before and after, and put both numbers in the pull request.
- Do not add manufacturers' PDFs or copied ECLASS text. Store a link, a hash and your own labels.
- Keep it small. A new dependency needs a reason.

## Picking up an issue

1. Comment on the issue and wait until it is assigned to you.
2. One issue at a time. `good first issue` is for people making their first contribution here.
3. If there is no update for 7 days, someone else may take it. Need longer? Just say so.
4. Branch from `main`, keep one change per pull request, and write `Closes #12` in it.
