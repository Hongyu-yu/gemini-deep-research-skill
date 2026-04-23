"""Launch many Deep Research jobs concurrently, poll all, write each report.

Usage:
    python run_many.py <prompts_dir> <output_dir> [--interval 30] [--timeout 7200]

Each file matching <prompts_dir>/*.prompt.txt becomes one Deep Research job.
Report is written to <output_dir>/<slug>.md (slug = filename stem without .prompt).
Status log appended to <output_dir>/_jobs.log.
"""
import argparse
import os
import sys
import time
from pathlib import Path

from google import genai

AGENT = "deep-research-pro-preview-12-2025"


def client() -> genai.Client:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        print("ERROR: GEMINI_API_KEY not set", file=sys.stderr)
        sys.exit(2)
    return genai.Client(api_key=key)


def _as_dict(obj):
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump()
        except Exception:
            pass
    if hasattr(obj, "__dict__"):
        return vars(obj)
    return {}


def render(inter) -> tuple[str, list[dict]]:
    outputs = getattr(inter, "outputs", None) or []
    text_parts: list[str] = []
    citations: list[dict] = []
    uri_to_idx: dict[str, int] = {}

    for out in outputs:
        od = _as_dict(out)
        txt = od.get("text", "") or ""
        annos = od.get("annotations", []) or []
        inserts: list[tuple[int, str]] = []
        for a in annos:
            ad = _as_dict(a)
            url = ad.get("url") or ad.get("uri") or ""
            if not url:
                continue
            if url not in uri_to_idx:
                uri_to_idx[url] = len(citations) + 1
                citations.append({"title": ad.get("title") or "", "uri": url})
            n = uri_to_idx[url]
            end = ad.get("end_index")
            if isinstance(end, int) and end >= 0:
                inserts.append((end, f"[{n}]"))
        if txt and inserts:
            inserts.sort(key=lambda x: x[0], reverse=True)
            buf = list(txt)
            for pos, tag in inserts:
                p = min(pos, len(buf))
                buf.insert(p, tag)
            txt = "".join(buf)
        if txt:
            text_parts.append(txt)

    return "\n\n".join(text_parts).strip(), citations


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts_dir")
    ap.add_argument("output_dir")
    ap.add_argument("--interval", type=int, default=30)
    ap.add_argument("--timeout", type=int, default=7200)
    args = ap.parse_args()

    prompts_dir = Path(args.prompts_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "_jobs.log"

    def log(msg: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    prompt_files = sorted(prompts_dir.glob("*.prompt.txt"))
    if not prompt_files:
        log(f"No *.prompt.txt in {prompts_dir}")
        return 1

    c = client()
    jobs: dict[str, dict] = {}
    for pf in prompt_files:
        slug = pf.stem.replace(".prompt", "")
        prompt = pf.read_text(encoding="utf-8").strip()
        out_path = out_dir / f"{slug}.md"
        if out_path.exists() and out_path.stat().st_size > 500:
            log(f"SKIP {slug} (report already exists, >500 bytes)")
            continue
        try:
            inter = c.interactions.create(
                agent=AGENT,
                background=True,
                input=[{"role": "user", "content": prompt}],
            )
            jobs[slug] = {"id": inter.id, "out": out_path, "done": False}
            log(f"STARTED {slug} id={inter.id}")
        except Exception as e:
            log(f"FAILED to start {slug}: {e}")

    if not jobs:
        log("No jobs started.")
        return 1

    deadline = time.time() + args.timeout
    while time.time() < deadline:
        pending = [s for s, j in jobs.items() if not j["done"]]
        if not pending:
            log("All jobs finished.")
            return 0
        for slug in pending:
            j = jobs[slug]
            try:
                inter = c.interactions.get(j["id"])
                status = getattr(inter, "status", None)
                log(f"{slug} status={status}")
                if status in ("completed", "succeeded", "done"):
                    body, cites = render(inter)
                    lines = [body, "", "## Sources", ""]
                    for i, ct in enumerate(cites, 1):
                        lines.append(f"{i}. [{ct['title'] or ct['uri']}]({ct['uri']})")
                    j["out"].write_text("\n".join(lines), encoding="utf-8")
                    log(f"WROTE {j['out']} ({len(cites)} sources)")
                    j["done"] = True
                elif status in ("failed", "cancelled", "canceled", "error"):
                    log(f"{slug} ended with status={status}")
                    j["done"] = True
            except Exception as e:
                log(f"{slug} poll error: {e}")
        time.sleep(args.interval)

    log("Timeout reached.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
