"""Dump the raw interaction payload so we can discover where text lives."""
import json
import os
import sys

from google import genai


def to_jsonable(obj, depth=0):
    if depth > 8:
        return "<MAX_DEPTH>"
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v, depth + 1) for v in obj]
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v, depth + 1) for k, v in obj.items()}
    # Pydantic v2
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump()
        except Exception:
            pass
    if hasattr(obj, "__dict__"):
        return {k: to_jsonable(v, depth + 1) for k, v in vars(obj).items() if not k.startswith("_")}
    return str(obj)


def main() -> int:
    iid = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    c = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    inter = c.interactions.get(iid)
    data = to_jsonable(inter)
    text = json.dumps(data, indent=2, ensure_ascii=False, default=str)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {out} ({len(text)} chars)", file=sys.stderr)
    else:
        print(text[:20000])
    # Also show top-level attribute names
    attrs = [a for a in dir(inter) if not a.startswith("_")]
    print("\n# top-level attrs:", attrs, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
