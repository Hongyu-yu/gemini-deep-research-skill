# gemini-deep-research

A lightweight command-line toolkit and Claude Code **Skill** for running
Google Gemini's **Deep Research agent** (released April 2026) and
**Gemini Flash + Search Grounding** from Python.

- `fast` mode — one-shot grounded answer via the latest Gemini Flash in seconds.
- `deep` mode — long-horizon autonomous research via the official
  `deep-research-preview-04-2026` / `deep-research-max-preview-04-2026` agent
  (Interactions API), returns a structured markdown report with numbered
  citations.

Both modes emit markdown with a `## Sources` list suitable for downstream
citation pipelines (e.g. DOI / arXiv → BibTeX).

---

## Why

The `google-genai` Python SDK (≤1.47.0) does **not** yet expose
`client.interactions`, so most examples online still use the deprecated
`deep-research-pro-preview-12-2025` agent. This repo hits the REST endpoint
`POST /v1beta/interactions` directly so you get the current agent on any
Python ≥3.9.

## Install

```bash
git clone https://github.com/Hongyu-yu/gemini-deep-research-skill.git
cd gemini-deep-research-skill
pip install google-genai requests
```

Export an API key (the scripts check `GEMINI_API_KEY` first, then fall back
to `GOOGLE_API_KEY`):

```bash
export GEMINI_API_KEY="YOUR_KEY"
# or
export GOOGLE_API_KEY="YOUR_KEY"
```

Deep Research is billed on paid tiers only.

## Usage

### Fast mode — Gemini Flash + Search Grounding

```bash
python scripts/search_grounded.py "What is the 2024 Nobel Prize in Physics awarded for?" \
    --out fast_report.md
```

Options:
- `--model gemini-flash-latest` (default) — any generate_content-capable model.
- `--retries 3` — retries across preview fallbacks on 503 / UNAVAILABLE.

### Deep mode — Deep Research agent (04-2026)

```bash
# Blocking: start and poll until completion
python scripts/deep_research.py run "Survey recent advances in equivariant neural networks" \
    --out deep_report.md --interval 20 --timeout 3600
```

Split the steps if you want to disconnect and reconnect:

```bash
python scripts/deep_research.py start "Survey ..."            # prints interaction_id
python scripts/deep_research.py poll <interaction_id> --out deep_report.md
```

Flags:
- `--max` — use `deep-research-max-preview-04-2026` for enterprise-grade comprehensiveness (~60 min, up to 160 sources).
- `--collaborative-planning` — agent returns a research plan first for multi-turn approval.
- Default agent: `deep-research-preview-04-2026` (~80 searches, under 20 min typical).

### Extract URLs for downstream BibTeX

```bash
python scripts/extract_urls.py deep_report.md > urls.txt
```

## Use as a Claude Code Skill

Symlink or copy the repo into `~/.claude/skills/gemini-deep-research`
(Claude Code will auto-discover `SKILL.md`). Then ask Claude things like:

- “让 Gemini 查一下 [topic] 的文献”
- “run a deep research on [topic]”
- “grounded search for [question]”

and it will invoke the scripts with the right arguments.

## Files

| File | Purpose |
|---|---|
| `scripts/search_grounded.py` | Fast mode (synchronous Flash + google_search). |
| `scripts/deep_research.py` | Deep mode (REST Interactions API, April 2026 agents). |
| `scripts/extract_urls.py` | Pulls unique URLs out of report markdown. |
| `scripts/run_many.py` | Batch runs multiple queries concurrently. |
| `scripts/resolve_redirects.py` | Resolves `vertexaisearch.cloud.google.com` redirect URLs to the real source domain. |
| `scripts/inspect_interaction.py` | Dumps raw interaction JSON for debugging. |
| `SKILL.md` | Claude Code Skill manifest. |

## License

MIT © 2026 Hongyu Yu
