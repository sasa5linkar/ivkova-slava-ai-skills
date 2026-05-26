from __future__ import annotations

import argparse
import json
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Optionally run te-sla/sr_nel_all over prepared segments.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--limit", type=int, default=0, help="Optional segment limit for smoke tests.")
    args = parser.parse_args()

    try:
        import sr_nel_all  # type: ignore
    except ImportError as exc:
        raise SystemExit(
            "sr_nel_all is not installed in this environment. Install the optional NEL dependencies in a local "
            "environment first, for example with the package URL from pyproject.toml."
        ) from exc

    nlp = sr_nel_all.load()
    root = args.root
    segments = read_jsonl(root / "data/reader/segments.cyr.jsonl")
    if args.limit:
        segments = segments[: args.limit]

    out = root / "data/nel/wikidata-links.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as handle:
        for segment in segments:
            doc = nlp(segment["text"])
            for ent in doc.ents:
                row = {
                    "segment_id": segment["id"],
                    "text": ent.text,
                    "label": ent.label_,
                    "wikidata_qid": ent.kb_id_,
                    "status": "suggested" if ent.kb_id_ else "nil_or_unresolved",
                }
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"Wrote optional NEL suggestions to {out}.")


if __name__ == "__main__":
    main()
