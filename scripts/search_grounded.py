"""Synchronous Gemini call with Google Search grounding. Outputs cited markdown.

Defaults to `gemini-flash-latest` (currently resolves to the latest Gemini 3.x flash),
falling back across flash variants if the first choice is overloaded.
"""
import argparse
import os
import sys
import time

from google import genai
from google.genai import types

DEFAULT_MODEL = "gemini-flash-latest"
FALLBACK_MODELS = ("gemini-3-flash-preview", "gemini-pro-latest", "gemini-2.5-flash")


def _client() -> genai.Client:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        print("ERROR: neither GEMINI_API_KEY nor GOOGLE_API_KEY is set", file=sys.stderr)
        sys.exit(2)
    return genai.Client(api_key=api_key)


def _generate(model: str, query: str):
    client = _client()
    return client.models.generate_content(
        model=model,
        contents=query,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=1.0,
        ),
    )


def _render(resp) -> str:
    md = [resp.text or "", "", "## Sources", ""]
    cand = resp.candidates[0] if resp.candidates else None
    gm = getattr(cand, "grounding_metadata", None) if cand else None
    chunks = getattr(gm, "grounding_chunks", None) or []
    seen = set()
    idx = 0
    for ch in chunks:
        web = getattr(ch, "web", None)
        if not web:
            continue
        uri = getattr(web, "uri", "") or ""
        if not uri or uri in seen:
            continue
        seen.add(uri)
        idx += 1
        title = getattr(web, "title", "") or uri
        md.append(f"{idx}. [{title}]({uri})")
    if idx == 0:
        md.append("_(No grounding sources returned.)_")
    return "\n".join(md)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--out", default=None, help="Write markdown to file")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()

    models_to_try = [args.model] + [m for m in FALLBACK_MODELS if m != args.model]
    last_err: Exception | None = None
    for m in models_to_try:
        for attempt in range(args.retries):
            try:
                print(f"[fast] model={m} attempt={attempt + 1}", file=sys.stderr)
                resp = _generate(m, args.query)
                output = _render(resp)
                if args.out:
                    with open(args.out, "w", encoding="utf-8") as f:
                        f.write(output)
                    print(f"Wrote {args.out}", file=sys.stderr)
                else:
                    print(output)
                return 0
            except Exception as e:  # noqa: BLE001
                last_err = e
                msg = str(e)[:160]
                print(f"[fast] {m} failed: {msg}", file=sys.stderr)
                if "503" in msg or "UNAVAILABLE" in msg or "RESOURCE_EXHAUSTED" in msg:
                    time.sleep(3 * (attempt + 1))
                    continue
                break
    print(f"ERROR: all models failed. Last error: {last_err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
