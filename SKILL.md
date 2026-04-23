---
name: gemini-deep-research
description: Query Google Gemini for literature research. Use whenever the user wants Gemini / Google Deep Research / Search-grounded literature exploration, e.g. 让 Gemini 查文献、Deep Research、综述调研、grounded search。Two modes — fast (latest Gemini Flash + Search Grounding, seconds, synchronous) and deep (official Deep Research agent `deep-research-preview-04-2026`, asynchronous background job, minutes). Outputs markdown with citation URLs suitable for feeding into citation-assistant to produce BibTeX.
---

# Gemini Deep Research Skill

## When to use

- User wants literature coverage / state-of-the-art survey on a topic.
- User has `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and wants grounded, cited answers rather than unguided LLM output.
- User has started a review/thesis and needs a first pass of citations before running `citation-assistant` on each claim.

## Two modes

| Mode | Backend | Default model / agent | Latency | Use when |
|---|---|---|---|---|
| `fast` | `models.generate_content` + `google_search` tool | `gemini-flash-latest` (resolves to 3.x Flash) | seconds | single-question lookup, quick survey of a narrow topic |
| `deep` | **Interactions REST API** `POST /v1beta/interactions` with `background=true` | `deep-research-preview-04-2026` (or `--max` for `deep-research-max-preview-04-2026`) | 1–20 min (standard) / up to 60 min (max) | comprehensive literature review, broad topic, allow async wait |

The `deep` mode now uses the **official Gemini Deep Research agent API** released April 2026. It runs a long-horizon research pipeline (~80–160 web searches, multi-step planning, native citations) and returns a structured report with inline `[n]` citations.

Both modes read the API key from `GEMINI_API_KEY` first, then fall back to `GOOGLE_API_KEY`.

## Prerequisites

- Python 3.9+ with `google-genai` installed (tested on 1.47.0). `deep` mode uses only the stdlib `urllib`, so even without an SDK upgrade you can talk to the Interactions REST endpoint.
- `GEMINI_API_KEY` or `GOOGLE_API_KEY` exported. The `.bashrc` on this machine already exports `GOOGLE_API_KEY`, so no extra setup is needed.
- Deep Research is billed only on paid tiers. Budget: ~900k input / ~80k output tokens per `max` run.

## Scripts

All scripts live under `${CLAUDE_SKILL_ROOT}/scripts/`:

### 1. `search_grounded.py` — fast mode

```
python3 scripts/search_grounded.py "<query>" [--out report.md] [--model gemini-flash-latest]
```

Synchronous. Returns a markdown file with the answer followed by a numbered `## Sources` section (title + URL per citation). Falls back across flash/pro preview names if the primary model is overloaded.

### 2. `deep_research.py` — deep mode (Deep Research agent)

```
# Blocking run (start + poll until completion):
python3 scripts/deep_research.py run "<research prompt>" --out report.md [--max] [--interval 20] [--timeout 3600] [--collaborative-planning]

# Or split the two steps:
python3 scripts/deep_research.py start "<research prompt>"                 # prints interaction_id
python3 scripts/deep_research.py poll  <interaction_id> --out report.md
```

Flags:
- `--max` selects `deep-research-max-preview-04-2026` for enterprise-scale comprehensiveness.
- `--collaborative-planning` returns the agent's research plan first instead of executing immediately (multi-turn continuation supported).
- Default agent: `deep-research-preview-04-2026`.

### 3. `extract_urls.py` — bridge to citation-assistant

```
python3 scripts/extract_urls.py report.md > urls.txt
```

Pulls every unique URL from the report. Pipe each URL (or its DOI / arXiv id) into `citation-assistant`'s `doi2bibtex.sh` / `s2_search.sh` to produce clean `ref.bib` entries.

## Recommended workflow

1. Broad topic → `deep_research.py run` with a detailed prompt ("Survey recent work on X in period Y, emphasize methods / datasets / open problems"). Result: `report.md` with inline `[n]` citations and a numbered sources list.
2. For each `[CITE]` placeholder or claim in your `main_draft.tex`, re-run `search_grounded.py` with a focused query — faster and cheaper.
3. `extract_urls.py report.md` → feed URLs into `citation-assistant` to get BibTeX, merge into `ref.bib`.
4. Let `academic-writing-review` / `bibliography-auditor` agents verify references before committing.

## Cost notes

- `fast` mode: one grounded `generate_content` call on Gemini Flash; may fan out into several Google Search queries internally.
- `deep` mode (`deep-research-preview-04-2026`): ~80 search queries, under 20 min typical.
- `deep` mode (`--max`): up to 160 sources, up to 60 min, built on Gemini 3.1 Pro.

## API key safety

- Never hard-code the key in scripts or commit it to git.
- Scripts exit with a clear error if both `GEMINI_API_KEY` and `GOOGLE_API_KEY` are unset.
