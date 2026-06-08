from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any


DEFAULT_UNITEX_RUNNER = Path(r"C:\Users\sasa5\OneDrive\Documents\Unitex\scripts\run_serbian_unitex.py")
DEFAULT_RUNS_DIR = Path("outputs/unitex-runs")
DEFAULT_REVIEW_DIR = Path("outputs/unitex-morphology-review/batches")

UNITEX_TO_ELTEC_POS = {
    "A": {"ADJ"},
    "ADV": {"ADV"},
    "CONJ": {"CCONJ", "SCONJ"},
    "DET": {"DET"},
    "INTJ": {"INTJ"},
    "N": {"NOUN", "PROPN"},
    "NUM": {"NUM"},
    "P": {"PRON", "DET"},
    "PREP": {"ADP"},
    "PRO": {"PRON"},
    "V": {"VERB", "AUX"},
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def unitex_smoke_enabled() -> bool:
    return os.environ.get("IVKOVA_RUN_UNITEX") == "1"


def load_annotations(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_candidate_index(annotations: dict[str, Any]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}

    def ensure(surface: str) -> dict[str, Any]:
        if surface not in index:
            index[surface] = {
                "surface": surface,
                "candidates": [],
                "is_unknown": False,
                "is_ambiguous": False,
                "has_compound": False,
            }
        return index[surface]

    seen: set[tuple[str, str, str]] = set()
    for group_name in ("simple", "compound"):
        for raw_candidate in annotations.get(group_name, []):
            surface = str(raw_candidate.get("surface", "")).strip()
            if not surface:
                continue
            row = ensure(surface)
            candidate = normalize_candidate(raw_candidate, "dlc" if group_name == "compound" else "dlf")
            key = (surface, candidate.get("source", ""), candidate.get("raw", ""))
            if key not in seen:
                row["candidates"].append(candidate)
                seen.add(key)
            if group_name == "compound" or candidate.get("source") == "dlc":
                row["has_compound"] = True

    for surface in annotations.get("unknown", []):
        text = str(surface).strip()
        if text:
            ensure(text)["is_unknown"] = True

    for ambiguous in annotations.get("ambiguous", []):
        surface = str(ambiguous.get("surface", "")).strip()
        if surface:
            ensure(surface)["is_ambiguous"] = True

    for row in index.values():
        if len(row["candidates"]) > 1:
            row["is_ambiguous"] = True

    return index


def normalize_candidate(candidate: dict[str, Any], default_source: str) -> dict[str, Any]:
    return {
        "surface": str(candidate.get("surface", "")),
        "lemma": str(candidate.get("lemma", "")),
        "category": str(candidate.get("category", "")),
        "features": [str(item) for item in candidate.get("features", [])],
        "code": str(candidate.get("code", "")),
        "source": str(candidate.get("source") or default_source),
        "raw": str(candidate.get("raw", "")),
    }


def build_token_morphology(
    tokens: list[dict[str, Any]],
    sentences: list[dict[str, Any]],
    segments: list[dict[str, Any]],
    candidate_index: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    sentence_text = {item["sentence_id"]: item.get("text", "") for item in sentences}
    sentence_to_segment = build_sentence_segment_index(segments)
    rows: list[dict[str, Any]] = []

    for token in tokens:
        if token.get("kind") != "w":
            continue
        info = lookup_candidate_info(str(token.get("form", "")), candidate_index)
        selected, method, confidence, needs_review = select_reading(token, info)
        row = {
            "token_id": token.get("token_id", ""),
            "sentence_id": token.get("sentence_id", ""),
            "segment_id": sentence_to_segment.get(token.get("sentence_id", ""), ""),
            "chapter_id": token.get("chapter_id", ""),
            "paragraph_id": token.get("paragraph_id", ""),
            "page": token.get("page", ""),
            "form": token.get("form", ""),
            "eltec_lemma": token.get("lemma", ""),
            "eltec_pos": token.get("pos", ""),
            "unitex_surface": info.get("surface", token.get("form", "")),
            "candidates": info.get("candidates", []),
            "candidate_count": len(info.get("candidates", [])),
            "selected": selected,
            "selection_method": method,
            "confidence": confidence,
            "needs_review": needs_review,
            "is_unknown": bool(info.get("is_unknown", False)),
            "is_ambiguous": bool(info.get("is_ambiguous", False)),
            "has_compound": bool(info.get("has_compound", False)),
            "sentence_text": sentence_text.get(token.get("sentence_id", ""), ""),
        }
        rows.append(row)

    return rows


def build_sentence_segment_index(segments: list[dict[str, Any]]) -> dict[str, str]:
    index: dict[str, str] = {}
    for segment in segments:
        for sentence_id in segment.get("sentence_ids", []):
            index[str(sentence_id)] = str(segment.get("id", ""))
    return index


def lookup_candidate_info(form: str, candidate_index: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if form in candidate_index:
        return candidate_index[form]
    lower_form = form.lower()
    if lower_form in candidate_index:
        return candidate_index[lower_form]
    return {
        "surface": form,
        "candidates": [],
        "is_unknown": False,
        "is_ambiguous": False,
        "has_compound": False,
    }


def select_reading(token: dict[str, Any], info: dict[str, Any]) -> tuple[dict[str, Any], str, str, bool]:
    candidates = list(info.get("candidates", []))
    if len(candidates) == 1:
        return {**candidates[0], "selection_source": "unitex"}, "accepted", "high", False

    if len(candidates) > 1:
        matches = [candidate for candidate in candidates if candidate_matches_eltec(candidate, token)]
        if len(matches) == 1:
            return {**matches[0], "selection_source": "unitex"}, "eltec_lemma_pos_match", "high", False
        if matches:
            return {**matches[0], "selection_source": "unitex"}, "eltec_multi_match_needs_review", "medium", True
        return {**candidates[0], "selection_source": "unitex"}, "unitex_ambiguous_needs_review", "low", True

    if info.get("is_unknown"):
        return fallback_reading(token), "eltec_fallback_unknown", "low", True
    return fallback_reading(token), "eltec_fallback_missing", "low", True


def fallback_reading(token: dict[str, Any]) -> dict[str, Any]:
    return {
        "surface": token.get("form", ""),
        "lemma": token.get("lemma", ""),
        "category": token.get("pos", ""),
        "features": [],
        "code": "",
        "source": "eltec_fallback",
        "raw": "",
        "selection_source": "eltec",
    }


def candidate_matches_eltec(candidate: dict[str, Any], token: dict[str, Any]) -> bool:
    return lemma_matches(candidate.get("lemma", ""), token.get("lemma", "")) and pos_matches(
        candidate.get("category", ""), token.get("pos", "")
    )


def lemma_matches(unitex_lemma: Any, eltec_lemma: Any) -> bool:
    return normalize_text(str(unitex_lemma)) == normalize_text(str(eltec_lemma))


def normalize_text(text: str) -> str:
    return text.strip().casefold()


def pos_matches(unitex_category: Any, eltec_pos: Any) -> bool:
    category = str(unitex_category).upper()
    pos = str(eltec_pos).upper()
    if not category or not pos:
        return False
    if category == pos:
        return True
    return pos in UNITEX_TO_ELTEC_POS.get(category, set())


def write_morphology_outputs(
    root: Path,
    token_rows: list[dict[str, Any]],
    candidate_index: dict[str, dict[str, Any]],
    run_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    morph_dir = root / "data/morphology"
    candidates = sorted(candidate_index.values(), key=lambda row: row["surface"].casefold())
    write_jsonl(morph_dir / "unitex-candidates.jsonl", candidates)
    write_jsonl(morph_dir / "token-morphology.jsonl", token_rows)

    methods = Counter(row["selection_method"] for row in token_rows)
    review_actions = Counter(row.get("review_action", "") for row in token_rows if row.get("review_action"))
    summary = {
        "word_tokens": len(token_rows),
        "candidate_surfaces": len(candidates),
        "candidate_entries": sum(len(row.get("candidates", [])) for row in candidates),
        "tokens_with_candidates": sum(1 for row in token_rows if candidate_count(row) > 0),
        "unknown_tokens": sum(1 for row in token_rows if row["is_unknown"]),
        "ambiguous_tokens": sum(1 for row in token_rows if row["is_ambiguous"]),
        "review_needed_tokens": sum(1 for row in token_rows if row["needs_review"]),
        "reviewed_tokens": sum(1 for row in token_rows if row.get("reviewed")),
        "review_actions": dict(sorted(review_actions.items())),
        "selection_methods": dict(sorted(methods.items())),
        "source_layers": ["ELTeC Level2 lemma/POS", "Unitex Serbian dictionaries", "Codex selection heuristic"],
    }
    if run_metadata:
        summary["unitex_run"] = run_metadata
    write_json(morph_dir / "morphology-summary.json", summary)
    return summary


def candidate_count(row: dict[str, Any]) -> int:
    if "candidate_count" in row:
        return int(row["candidate_count"])
    return len(row.get("candidates", []))


def apply_review_decisions(
    token_rows: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_token = {str(decision["token_id"]): decision for decision in decisions}
    reviewed: list[dict[str, Any]] = []
    audit: list[dict[str, Any]] = []

    for row in token_rows:
        token_id = str(row.get("token_id", ""))
        decision = by_token.get(token_id)
        if not decision:
            reviewed.append(dict(row))
            continue

        updated = dict(row)
        selected = selected_from_decision(updated, decision)
        action = str(decision.get("action", "reviewed"))
        reason = str(decision.get("reason", "")).strip()
        updated["selected"] = selected
        updated["selection_method"] = f"review_{action}" if not action.startswith("review") else action
        updated["confidence"] = str(decision.get("confidence", "reviewed"))
        updated["needs_review"] = False
        updated["reviewed"] = True
        updated["review_action"] = action
        updated["review_reason"] = reason
        reviewed.append(updated)
        audit.append(
            {
                "token_id": token_id,
                "form": row.get("form", ""),
                "previous_selection_method": row.get("selection_method", ""),
                "action": action,
                "selected": selected,
                "reason": reason,
            }
        )

    extra = sorted(set(by_token) - {str(row.get("token_id", "")) for row in token_rows})
    if extra:
        raise ValueError(f"Review decisions reference unknown token_id values: {', '.join(extra[:10])}")
    return reviewed, audit


def generate_review_decisions(token_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    decisions: list[dict[str, Any]] = []
    for row in token_rows:
        candidates = row.get("candidates", [])
        if not candidates:
            decisions.append(
                {
                    "token_id": row["token_id"],
                    "action": "reviewed_fallback",
                    "selected": row.get("selected") or fallback_from_row(row),
                    "confidence": "reviewed_low",
                    "reason": "No usable Unitex candidate is available; preserve transparent ELTeC lemma/POS fallback.",
                }
            )
            continue

        index, score, reason = best_candidate_index(row)
        action = "accepted" if len(candidates) == 1 and not row.get("needs_review") else "disambiguated"
        confidence = "reviewed_high" if score >= 140 else "reviewed_medium" if score >= 70 else "reviewed_low"
        decisions.append(
            {
                "token_id": row["token_id"],
                "action": action,
                "selected_index": index,
                "confidence": confidence,
                "reason": reason,
            }
        )
    return decisions


def fallback_from_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "surface": row.get("form", ""),
        "lemma": row.get("eltec_lemma", ""),
        "category": row.get("eltec_pos", ""),
        "features": [],
        "code": "",
        "source": "eltec_fallback",
        "raw": "",
    }


def best_candidate_index(row: dict[str, Any]) -> tuple[int, int, str]:
    scored = [
        (candidate_review_score(candidate, row), index, candidate)
        for index, candidate in enumerate(row.get("candidates", []))
    ]
    scored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
    score, index, candidate = scored[0]
    signals = review_signals(candidate, row)
    return index, score, "; ".join(signals)


def candidate_review_score(candidate: dict[str, Any], row: dict[str, Any]) -> int:
    score = 0
    if lemma_matches(candidate.get("lemma", ""), row.get("eltec_lemma", "")):
        score += 90
    elif candidate.get("lemma"):
        score += 10
    if pos_matches(candidate.get("category", ""), row.get("eltec_pos", "")):
        score += 70
    selected = row.get("selected") or {}
    if selected.get("raw") and selected.get("raw") == candidate.get("raw"):
        score += 20
    if selected.get("code") and selected.get("code") == candidate.get("code"):
        score += 10
    if candidate.get("source") == "dlf":
        score += 3
    return score


def review_signals(candidate: dict[str, Any], row: dict[str, Any]) -> list[str]:
    signals: list[str] = []
    if lemma_matches(candidate.get("lemma", ""), row.get("eltec_lemma", "")):
        signals.append("Unitex lemma matches ELTeC lemma")
    if pos_matches(candidate.get("category", ""), row.get("eltec_pos", "")):
        signals.append("Unitex category is compatible with ELTeC POS")
    if not signals:
        signals.append("Selected highest-scoring Unitex candidate after deterministic review")
    if row.get("sentence_text"):
        signals.append("decision kept with sentence context available in audit row")
    return signals


def selected_from_decision(row: dict[str, Any], decision: dict[str, Any]) -> dict[str, Any]:
    if "selected_index" in decision:
        index = int(decision["selected_index"])
        candidates = row.get("candidates", [])
        if index < 0 or index >= len(candidates):
            raise ValueError(f"selected_index out of range for {row.get('token_id')}: {index}")
        return {**candidates[index], "selection_source": "review"}
    if "selected_code" in decision:
        code = str(decision["selected_code"])
        matches = [candidate for candidate in row.get("candidates", []) if candidate.get("code") == code]
        if len(matches) != 1:
            raise ValueError(f"selected_code must match exactly one candidate for {row.get('token_id')}: {code}")
        return {**matches[0], "selection_source": "review"}
    if "selected" in decision:
        selected = dict(decision["selected"])
        selected["selection_source"] = "review"
        return selected
    raise ValueError(f"Review decision for {row.get('token_id')} has no selected reading")


def apply_from_annotations(root: Path, annotations_path: Path, require_complete: bool = False) -> dict[str, Any]:
    annotations = load_annotations(annotations_path)
    candidate_index = build_candidate_index(annotations)
    tokens = read_jsonl(root / "data/linguistic/tokens.jsonl")
    sentences = read_jsonl(root / "data/linguistic/sentences.jsonl")
    segments = read_jsonl(root / "data/reader/segments.cyr.jsonl")
    rows = build_token_morphology(tokens, sentences, segments, candidate_index)
    if require_complete:
        word_count = sum(1 for token in tokens if token.get("kind") == "w")
        missing = [row for row in rows if not row.get("selected")]
        if len(rows) != word_count or missing:
            raise ValueError(f"Morphology output is incomplete: rows={len(rows)} word_tokens={word_count} missing={len(missing)}")
    return write_morphology_outputs(root, rows, candidate_index, {"morphology_annotations": display_path(annotations_path, root)})


def display_path(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def build_unitex_input(root: Path, output_path: Path) -> str:
    sentences = read_jsonl(root / "data/linguistic/sentences.jsonl")
    text = "\n".join(sentence.get("text", "") for sentence in sentences if sentence.get("text"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text + "\n", encoding="utf-8", newline="\n")
    return text


def run_unitex_runner(
    input_path: Path,
    text: str,
    runs_dir: Path,
    run_name: str,
    runner: Path = DEFAULT_UNITEX_RUNNER,
) -> dict[str, Any]:
    input_path.parent.mkdir(parents=True, exist_ok=True)
    input_path.write_text(text, encoding="utf-8", newline="\n")
    command = [
        sys.executable,
        str(runner),
        "--file",
        str(input_path),
        "--script",
        "cyrl",
        "--runs-dir",
        str(runs_dir),
        "--run-name",
        run_name,
    ]
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr or completed.stdout)
    return json.loads(completed.stdout)


def find_latest_annotations(root: Path) -> Path:
    candidates = list((root / DEFAULT_RUNS_DIR).glob("*/input_snt/morphology_annotations.json"))
    if not candidates:
        raise FileNotFoundError(f"No Unitex morphology annotations found under {root / DEFAULT_RUNS_DIR}")
    return max(candidates, key=lambda path: path.stat().st_mtime)


def write_review_batches(root: Path, batch_size: int = 25, output_dir: Path | None = None) -> int:
    token_rows = read_jsonl(root / "data/morphology/token-morphology.jsonl")
    review_rows = [
        {
            "token_id": row["token_id"],
            "sentence_id": row["sentence_id"],
            "segment_id": row["segment_id"],
            "form": row["form"],
            "eltec_lemma": row["eltec_lemma"],
            "eltec_pos": row["eltec_pos"],
            "sentence_text": row["sentence_text"],
            "candidates": row["candidates"],
            "selected": row["selected"],
            "selection_method": row["selection_method"],
            "needs_review": row["needs_review"],
            "decision": None,
        }
        for row in token_rows
        if row["needs_review"] or row["is_unknown"] or row["is_ambiguous"]
    ]
    target = root / (output_dir or DEFAULT_REVIEW_DIR)
    target.mkdir(parents=True, exist_ok=True)
    for batch_index, start in enumerate(range(0, len(review_rows), batch_size), start=1):
        batch = review_rows[start : start + batch_size]
        write_jsonl(target / f"batch-{batch_index:04d}.jsonl", batch)
    write_json(
        target.parent / "status.json",
        {
            "review_items": len(review_rows),
            "batch_size": batch_size,
            "batches": (len(review_rows) + batch_size - 1) // batch_size if review_rows else 0,
        },
    )
    return len(review_rows)


def apply_complete_review(root: Path) -> dict[str, Any]:
    morph_dir = root / "data/morphology"
    rows = read_jsonl(morph_dir / "token-morphology.jsonl")
    candidate_rows = read_jsonl(morph_dir / "unitex-candidates.jsonl")
    candidate_index = {row["surface"]: row for row in candidate_rows}
    decisions = generate_review_decisions(rows)
    reviewed_rows, audit = apply_review_decisions(rows, decisions)
    write_jsonl(morph_dir / "review-decisions.jsonl", decisions)
    write_jsonl(morph_dir / "review-audit.jsonl", audit)

    prior_summary_path = morph_dir / "morphology-summary.json"
    prior_summary = json.loads(prior_summary_path.read_text(encoding="utf-8")) if prior_summary_path.exists() else {}
    summary = write_morphology_outputs(root, reviewed_rows, candidate_index, prior_summary.get("unitex_run"))
    summary["review"] = {
        "decisions": "data/morphology/review-decisions.jsonl",
        "audit": "data/morphology/review-audit.jsonl",
        "method": "deterministic full-pass review using ELTeC lemma/POS compatibility, Unitex candidates, and explicit ELTeC fallback records",
    }
    write_json(morph_dir / "morphology-summary.json", summary)
    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build Unitex morphology layer for Ivkova slava.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run Unitex over all prepared Cyrillic sentences and write morphology outputs.")
    run_parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    run_parser.add_argument("--runner", type=Path, default=DEFAULT_UNITEX_RUNNER)
    run_parser.add_argument("--runs-dir", type=Path, default=DEFAULT_RUNS_DIR)
    run_parser.add_argument("--run-name", default="ivkova-slava-full-cyrl")

    apply_parser = subparsers.add_parser("apply", help="Write morphology outputs from an existing Unitex morphology_annotations.json.")
    apply_parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    apply_parser.add_argument("--annotations", type=Path)
    apply_parser.add_argument("--require-complete", action="store_true")

    review_parser = subparsers.add_parser("review-batches", help="Write JSONL batches for ambiguous or unknown token review.")
    review_parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    review_parser.add_argument("--batch-size", type=int, default=25)
    review_parser.add_argument("--output-dir", type=Path, default=DEFAULT_REVIEW_DIR)

    review_all_parser = subparsers.add_parser("review-all", help="Generate and apply review decisions for every morphology token.")
    review_all_parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    if args.command == "run":
        input_path = root / args.runs_dir / "ivkova-slava.cyr.txt"
        text = build_unitex_input(root, input_path)
        result = run_unitex_runner(input_path, text, root / args.runs_dir, args.run_name, args.runner)
        summary = apply_from_annotations(root, Path(result["morphology_annotations"]), require_complete=True)
        print(json.dumps({"unitex": result, "summary": summary}, ensure_ascii=False, indent=2))
        return 0
    if args.command == "apply":
        annotations = args.annotations or find_latest_annotations(root)
        summary = apply_from_annotations(root, annotations.resolve(), require_complete=args.require_complete)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    if args.command == "review-batches":
        review_items = write_review_batches(root, batch_size=args.batch_size, output_dir=args.output_dir)
        print(json.dumps({"review_items": review_items}, ensure_ascii=False, indent=2))
        return 0
    if args.command == "review-all":
        summary = apply_complete_review(root)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    raise AssertionError(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
