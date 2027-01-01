# Typenschild

Typenschild reads the datasheet of an inductive sensor (PDF) and makes an **Asset Administration Shell** (AAS) from it. The AI model runs on your own computer. Every value shows the place in the PDF it came from, and a person decides what goes into the file.

*Typenschild* is the German word for the nameplate on a machine.

![The start page: 16 of 18 values found, and a 3D sensor](docs/home.jpg)

## Start

You need [uv](https://docs.astral.sh/uv/) and Git.

```bash
git clone https://github.com/OpenWave-India/typenschild.git
cd typenschild
uv run typenschild
```

Your browser opens `http://127.0.0.1:8710`. Press **Try the sample**: it shows an invented sensor and needs no AI model.

To read your own PDFs with a model, install [Ollama](https://ollama.com) and get a small one (2.5 GB):

```bash
ollama pull qwen3:4b
```

Without a model, the app reads PDFs with simple rules. Other models: pick one in the app, or set `TYPENSCHILD_MODEL`.

## How it works

1. **Read.** The PDF becomes numbered lines with positions. Hidden text and lines that look like orders to an AI are left out.
2. **Ask.** The local model gives a line number and an exact quote for each of 18 values.
3. **Check.** Our code looks for the quote on the page. The model's word alone is never enough.
4. **Review.** You see each value next to the marked place in the PDF, and accept, change or reject it.
5. **Export.** You get `.aasx` and `.json`, built on the IDTA templates *Digital Nameplate 4.0* and *Technical Data 2.0*. Page, quote and PDF hash stay with each value from the sheet. Two tools then check the file: the Eclipse BaSyx SDK and aas-test-engines.

| Mark | Meaning |
| --- | --- |
| In the PDF | The text is on the page, next to a fitting name |
| Check this | Unusual, contradicted in the same PDF, or not next to a fitting name |
| Not in the PDF | The model wrote it, but the page does not contain it |
| Not stated | Nothing found |

![The review page: the value and its place in the PDF](docs/review.jpg)

## How often is it right?

Measured on 20 public datasheets from 7 makers, in English and German.

| Reader | Right, all sheets | New sheets | Wrong | Missed | Invented | "In the PDF" values that are right |
| --- | --- | --- | --- | --- | --- | --- |
| `qwen3:4b`, local model | **92.9%** (288 of 310) | 92.5% | 7 | 15 | 8 | 97.9% |
| Simple rules (no AI) | 83.2% (258 of 310) | 82.3% | 31 | 21 | 0 | 89.2% |

None of the 8 invented values had the mark "In the PDF". All were marked "Check this": mostly a type code in place of a missing article number. The model is weakest at the maker's name, which is often only a logo.

One datasheet takes about 58 seconds with the model on a laptop with a GTX 1650 (4 GB) and 16 GB of memory, and about 1 second with the rules.

Please read these numbers with care:

- One person wrote the expected values. **Nobody has checked them a second time yet.**
- 5 of the 20 sheets were used while building. The column "New sheets" counts only the other 15.
- The first full run of the model gave only 51.6%, because it gave up on 11 sheets and answered "nothing" for every value. We then changed the answer format and ran all 20 again. So the 15 new sheets are not a fully blind test for the model.
- A text counts as right when it contains the expected text. `SICK.COM` counts as right for `SICK`, and a type code with the product name in front of it counts too. A person still has to tidy these.
- This is one run. Another run or another computer can give slightly different answers.
- "In the PDF" means the text is there. It can still be the wrong number from the right page. That is why a person reviews it.

Run it yourself with `uv run python -m typenschild.bench rules qwen3:4b`. It downloads the PDFs from the makers and distributors, because we do not copy them into this repository. All mistakes are listed in [benchmark/results.json](benchmark/results.json).

## What it cannot do

- Only inductive proximity sensors, and one product for each PDF.
- No scans: the PDF needs real text. Only the first 12 pages are read.
- It does not know ECLASS codes. ECLASS content is licensed, so we use our own short definitions.
- It tests the file format. It does not promise that the file meets a law, a standard or the rules for a digital product passport.
- Tried on Windows 11. Tests also run on Linux.

Many of these are [open issues](https://github.com/OpenWave-India/typenschild/issues). See [CONTRIBUTING.md](CONTRIBUTING.md) to start.

## Your data

The server answers only on your own computer. It keeps PDFs in memory and does not save them. The PDF parser runs in its own process with limits for size, pages and time. If you set `OLLAMA_URL` to another computer, the text of the PDF goes there.

## Other work on this

This is not the first tool of its kind. [Xia et al.](https://arxiv.org/abs/2403.17209) (University of Stuttgart) and [AAS-RAIL](https://arxiv.org/abs/2609.07334) make AAS files with language models, Fraunhofer IESE works on it too, and there are commercial products. Typenschild is small, and its focus is narrow: the source of each value, a human review, and a benchmark that anybody can repeat.

## Licences

The code is [MIT](LICENSE). The IDTA templates in `src/typenschild/templates` are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) from the [Industrial Digital Twin Association](https://github.com/admin-shell-io/submodel-templates). Photo: Jeferson Argueta on Unsplash (Unsplash licence). Font: Archivo (OFL). The 3D sensor and the sample datasheet are our own.

Typenschild is not connected to the makers named in the benchmark.
