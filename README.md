<p align="center">
  <img src="docs/banner.png" alt="ReproLens: what would reproducing this paper take?" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Prakyatp/ReproLens/actions/workflows/tests.yml"><img src="https://github.com/Prakyatp/ReproLens/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0b6e6e" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.11-0b6e6e" alt="Python 3.11">
  <img src="https://img.shields.io/badge/docker-ready-0b6e6e" alt="Docker ready">
  <img src="https://img.shields.io/badge/tests-479-0b6e6e" alt="479 tests">
</p>

<p align="center">
  <b>Drop in a scientific paper.</b> ReproLens reads its text, scanned pages, figures, tables and
  supplements, the code repository it points at and the data archives it cites. It reports what a
  reproduction needs, what the paper never says, and where it said each thing.
</p>

<p align="center">
  <a href="https://prakyatp.github.io/ReproLens/example/"><b>Try the example audit in your browser →</b></a><br>
  <sub>The real result page for one paper, nothing to install. To audit your own, see the <a href="#quickstart">quickstart</a>.</sub>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="Dropping in a paper, running the audit, and reading the result" width="90%">
</p>

It scores what is *documented*, not whether the code runs: nothing in a paper,
or in any repository it points at, is ever executed.

## A look around

<table>
  <tr>
    <td width="50%"><img src="docs/landing.png" alt="The landing page"><br><sub><b>One question, one drop zone.</b> PDF or JATS XML, plus any supplementary files.</sub></td>
    <td width="50%"><img src="docs/running.png" alt="The audit in progress"><br><sub><b>Every channel reports as it runs.</b> Figures are read by a local vision model.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/result.png" alt="The result page for MATES"><br><sub><b>A score, never without its coverage.</b> Problems by severity, each channel's status.</sub></td>
    <td width="50%"><img src="docs/figures.png" alt="The figures tab"><br><sub><b>Figures, checked against the text.</b> What the model read, and how much the text confirms.</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/result-dark.png" alt="The result page in dark mode"><br><sub><b>Light and dark,</b> from the same page. The example throughout is MATES (Nat Commun 2024).</sub></td>
  </tr>
</table>

## Quickstart

ReproLens runs on your own machine. The paper never leaves it, and you choose
which model reads the figures.

```bash
uv tool install git+https://github.com/Prakyatp/ReproLens
reprolens                       # opens http://localhost:8765
```

No [uv](https://docs.astral.sh/uv/) yet? `curl -LsSf https://astral.sh/uv/install.sh | sh`.
For scanned pages, install Tesseract too (`brew install tesseract`, or
`apt install tesseract-ocr`); without it those pages are reported as unread.

**Choose who reads the figures**

| | command |
|---|---|
| A local model through [Ollama](https://ollama.com) (the default) | `ollama pull qwen2.5vl:7b`, then `reprolens` |
| Another Ollama model | `reprolens --vlm-model llava:13b` |
| Claude | `ANTHROPIC_API_KEY=… reprolens --vlm anthropic` |
| OpenAI | `OPENAI_API_KEY=… reprolens --vlm openai --vlm-model gpt-4o` |
| Any OpenAI-compatible server (LM Studio, vLLM, llama.cpp, OpenRouter, Groq) | `OPENAI_BASE_URL=http://localhost:1234/v1 reprolens --vlm openai --vlm-model <model>` |

The page shows which model is reading the figures. If none can, it says so,
and the rest of the audit still runs. For Ollama, keep the default backend
rather than Ollama's OpenAI endpoint: only the native one lets ReproLens raise
the context window, and a large figure needs it. Caches and repository clones
live in `~/.reprolens`.

**Command line**

```bash
reprolens-audit paper.pdf --supplement S1_Table.xlsx --out output/
# output/<paper>/report.md        the report
# output/<paper>/links.json       every finding, with provenance
# output/<paper>/assessment.json  score, coverage, issues
```

**Docker**

```bash
docker build -t reprolens .
docker run --rm -p 8765:8765 -e OLLAMA_HOST=http://host.docker.internal:11434 reprolens
```

**From a checkout**

```bash
uv sync
uv run reprolens
```

## What it reads

| Channel | How | What it finds |
|---|---|---|
| Text | PyMuPDF text layer, or JATS XML | accessions, repositories, DOIs, tools, versions, parameters, section by section |
| Scanned pages | Tesseract OCR, run for pages with no text layer | the same, from page images |
| Figures | cropped from the page, read by a vision model of your choice (Qwen2.5-VL via Ollama by default) | tools and identifiers visible only in a figure; each one checked against the text |
| Tables | row and cell extraction | values that appear only in tables |
| Supplements | PDF, XLSX, CSV/TSV, DOCX, TXT dropped beside the paper | version tables and Methods detail moved to the supplement |
| Repository | cloned, then parsed with `ast` and manifest readers, never run | declared dependencies, commands, which script makes which figure |
| Archives | NCBI E-utilities (GEO, SRA, BioProject) | whether each dataset actually exists |

## How it works

```mermaid
flowchart LR
    P[Paper PDF / XML] --> T[Text layer] & O[OCR] & F[Figures → VLM] & TB[Tables]
    S[Supplements] --> T
    T & O & TB --> X[Findings<br/>with provenance]
    F -- corroborated against text --> X
    X --> R[Repository<br/>parsed, not run] & A[Archives<br/>NCBI]
    X & R & A --> C[Checklist] --> SC[Rubric:<br/>score + coverage + issues]
    SC --> V[view.py] --> W[Web page] & M[report.md]
```

- **`audit.py`** runs the pipeline. **`app/server.py`** (FastAPI) runs it as a
  subprocess per upload, streams its progress to the browser over server-sent
  events, and deletes every upload when the job ends.
- **`reprolens/reporting/pdf.py`** typesets `report.md` as the PDF the page
  downloads, from that file and nothing else.
- **`reprolens/reporting/view.py`** is the one place presentation rules live,
  so the web page and the Markdown report cannot disagree about an audit.

## Design rules

- **Fail closed.** A channel that did not run is reported as not run, never
  as "found nothing". A scanned paper with OCR missing says *not read*, not
  *no datasets*. Every channel's status is on the result page.
- **One number, never without its coverage.** The score is the share of what
  could be settled that the paper documents. Below 50% coverage there is no
  score at all, because it would describe the audit rather than the paper.
- **Trust nothing the model can't back up.** An identifier the vision model
  reads off a figure counts only when the text names it too. Otherwise it is
  flagged as unverified.
- **Provenance on everything.** Each finding carries its document, page,
  section and quote.
- **Nothing is executed and nothing is kept.** Repositories are parsed, not
  run. Uploads live in a temporary directory. Figures are read locally by
  default, by a model you choose. No user identity is sent to NCBI. Archive bot gates are respected,
  not evaded.

## Results

Graded by `check.py` against Tier-1 ground truth: two papers the author's lab
spent months actually reproducing (LocusMasterTE, MATES). The app never sees
these records; `tests/test_no_benchmark_leak.py` enforces that.

| | LocusMasterTE | MATES |
|---|---|---|
| Ground-truth accessions and repositories found | 3 / 3 | 5 / 5 |
| Rubric criteria inside the app's band | 7 / 7 | 6 / 7 |
| Hard blockers (app / annotators) | 1 / 1 | 0 / 0 |
| Major problems (app / annotators) | 5 / 1 | 6 / 3 |

The app reports more major problems than the annotators, by design and partly
by limitation. The annotators recorded the blockers that cost them time; the
app reports every documented gap, including tools that are only named as
comparators. Two papers is a small benchmark. Three more (ALIGNN, ASPEN,
atomate2) have worksheets in `benchmark/worksheets/` awaiting annotation.

Also measured:

- **OCR:** on rasterised pages, 3.7k–4.7k characters per page at 0.88–0.94
  confidence.
- **Vision cache:** a SQLite cache keyed by model, prompt and image hash takes
  a 7-figure paper from about 3 minutes to about 7 seconds on a repeat run.
- **Tests:** 479 tests, run in CI with OCR installed.

## Limitations

- The software vocabulary is a curated list. A tool the list doesn't know is
  not checked for a version.
- Tables are read as cells. The app can tell a value appears in Table 3 but
  not which column heading governs it.
- PDFs carry no supplement manifest, so the supplements have to be supplied by
  hand. The publishers' bot gates are not bypassed.
- Whether the Methods describe every preprocessing choice is left undetermined
  rather than guessed.

## Project layout

```
audit.py                 the pipeline (CLI)
check.py                 the grader -- the only code that reads benchmark/
app/                     FastAPI server and the web page
reprolens/documents/     PDF, JATS, OCR, figures, tables, supplements, sections
reprolens/discovery/     identifier patterns, roles, archive resolution
reprolens/extraction/    tool/version checklist, vision models (Ollama, Claude, OpenAI-compatible)
reprolens/prompts/       the figure prompt
reprolens/repository/    fetch, inventory, manifests, static analysis
reprolens/graph/         script -> data -> figure dependency graph
reprolens/scoring/       the rubric
reprolens/reporting/     view model and Markdown report
benchmark/               ground truth (Tier 1) and worksheets (Tier 2)
docs/design-notes.md     why each rule is the way it is
docs/blueprint.md        the original plan
docs/example/            the online example, built by scripts/build_example.py
```

## Development

```bash
uv sync --extra dev
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run python check.py                    # grade against the benchmark
```

The journal PDFs are not redistributable, so `data/papers/` is gitignored; the
tests that need them skip without them. [`docs/design-notes.md`](docs/design-notes.md)
has the full engineering record.

## License

[MIT](LICENSE) © 2026 Prakyat Prakash
