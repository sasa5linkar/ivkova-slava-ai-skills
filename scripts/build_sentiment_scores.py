from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    from scripts.build_l2_pack import cyr_to_lat, write_json, write_jsonl
except ModuleNotFoundError:
    from build_l2_pack import cyr_to_lat, write_json, write_jsonl


@dataclass(frozen=True)
class LemmaSentiment:
    lemma: str
    pos: float
    neg: float
    row_count: int


def normalize_lemma(value: str) -> str:
    latin = cyr_to_lat(value or "")
    normalized = latin.strip().casefold()
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def _split_lemmas(value: str) -> list[str]:
    return [lemma for item in (value or "").split(",") if (lemma := normalize_lemma(item))]


def load_lemma_sentiment(path: Path) -> dict[str, LemmaSentiment]:
    accum: dict[str, list[tuple[float, float]]] = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                pos = float(row["POS"])
                neg = float(row["NEG"])
            except (KeyError, TypeError, ValueError):
                continue
            for lemma in _split_lemmas(row.get("Lemme", "")):
                accum[lemma].append((pos, neg))

    return {
        lemma: LemmaSentiment(
            lemma=lemma,
            pos=round(sum(pos for pos, _ in scores) / len(scores), 9),
            neg=round(sum(neg for _, neg in scores) / len(scores), 9),
            row_count=len(scores),
        )
        for lemma, scores in sorted(accum.items())
        if scores
    }


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def classify(pos: float | None, neg: float | None, threshold: float = 0.0) -> str:
    if pos is None or neg is None:
        return "unmatched"
    net = pos - neg
    if net > threshold:
        return "positive"
    if net < -threshold:
        return "negative"
    return "neutral"


def score_sentence(
    sentence: dict[str, Any],
    tokens_by_id: dict[str, dict[str, Any]],
    lemma_index: dict[str, LemmaSentiment],
    threshold: float = 0.0,
) -> dict[str, Any]:
    word_tokens = [
        tokens_by_id[token_id]
        for token_id in sentence.get("token_ids", [])
        if token_id in tokens_by_id and tokens_by_id[token_id].get("kind") == "w"
    ]
    matches: list[tuple[dict[str, Any], str, LemmaSentiment]] = []
    for token in word_tokens:
        lemma = normalize_lemma(token.get("lemma") or token.get("form") or "")
        if not lemma:
            continue
        sentiment = lemma_index.get(lemma)
        if sentiment is not None:
            matches.append((token, lemma, sentiment))

    if matches:
        pos: float | None = round(sum(item.pos for _, _, item in matches) / len(matches), 9)
        neg: float | None = round(sum(item.neg for _, _, item in matches) / len(matches), 9)
        net: float | None = round(pos - neg, 9)
    else:
        pos = None
        neg = None
        net = None

    lemma_counts = Counter(lemma for _, lemma, _ in matches)
    matched_lemmas = [
        {
            "lemma": lemma,
            "token_count": lemma_counts[lemma],
            "pos": lemma_index[lemma].pos,
            "neg": lemma_index[lemma].neg,
            "lexicon_row_count": lemma_index[lemma].row_count,
        }
        for lemma in sorted(lemma_counts)
    ]

    return {
        "sentence_id": sentence["sentence_id"],
        "chapter_id": sentence.get("chapter_id", ""),
        "page": sentence.get("page", ""),
        "text": sentence.get("text", ""),
        "text_lat": cyr_to_lat(sentence.get("text", "")),
        "token_count": len(word_tokens),
        "matched_token_count": len(matches),
        "matched_lemma_count": len(lemma_counts),
        "pos": pos,
        "neg": neg,
        "net": net,
        "label": classify(pos, neg, threshold),
        "matched_lemmas": matched_lemmas,
    }


def score_sentences(
    sentences: list[dict[str, Any]],
    tokens: list[dict[str, Any]],
    lemma_index: dict[str, LemmaSentiment],
    threshold: float = 0.0,
) -> list[dict[str, Any]]:
    tokens_by_id = {token["token_id"]: token for token in tokens}
    return [score_sentence(sentence, tokens_by_id, lemma_index, threshold) for sentence in sentences]


def score_segments(
    segments: list[dict[str, Any]],
    sentence_scores: list[dict[str, Any]],
    threshold: float = 0.0,
) -> list[dict[str, Any]]:
    by_sentence_id = {score["sentence_id"]: score for score in sentence_scores}
    rows: list[dict[str, Any]] = []
    for segment in segments:
        scores = [by_sentence_id[sid] for sid in segment.get("sentence_ids", []) if sid in by_sentence_id]
        matched_scores = [score for score in scores if score["matched_token_count"] > 0]
        weight = sum(score["matched_token_count"] for score in matched_scores)
        if weight:
            pos: float | None = round(
                sum(score["pos"] * score["matched_token_count"] for score in matched_scores) / weight,
                9,
            )
            neg: float | None = round(
                sum(score["neg"] * score["matched_token_count"] for score in matched_scores) / weight,
                9,
            )
            net: float | None = round(pos - neg, 9)
        else:
            pos = None
            neg = None
            net = None

        rows.append(
            {
                "segment_id": segment["id"],
                "chapter_id": segment.get("chapter_id", ""),
                "chapter_title": segment.get("chapter_title", ""),
                "page_refs": segment.get("page_refs", []),
                "sentence_count": len(scores),
                "matched_sentence_count": len(matched_scores),
                "matched_token_count": weight,
                "pos": pos,
                "neg": neg,
                "net": net,
                "label": classify(pos, neg, threshold),
                "text": segment.get("text", ""),
                "text_lat": cyr_to_lat(segment.get("text", "")),
            }
        )
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str], delimiter: str = ",") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter=delimiter)
        writer.writeheader()
        writer.writerows(rows)


def _flat_sentence_rows(sentence_scores: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for score in sentence_scores:
        rows.append(
            {
                "sentence_id": score["sentence_id"],
                "chapter_id": score["chapter_id"],
                "page": score["page"],
                "label": score["label"],
                "pos": score["pos"],
                "neg": score["neg"],
                "net": score["net"],
                "token_count": score["token_count"],
                "matched_token_count": score["matched_token_count"],
                "matched_lemma_count": score["matched_lemma_count"],
                "matched_lemmas": "; ".join(
                    f"{item['lemma']}:{item['token_count']}" for item in score["matched_lemmas"]
                ),
                "text": score["text"],
                "text_lat": score["text_lat"],
            }
        )
    return rows


def _flat_segment_rows(segment_scores: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for score in segment_scores:
        rows.append(
            {
                "segment_id": score["segment_id"],
                "chapter_id": score["chapter_id"],
                "page_refs": ",".join(score["page_refs"]),
                "label": score["label"],
                "pos": score["pos"],
                "neg": score["neg"],
                "net": score["net"],
                "sentence_count": score["sentence_count"],
                "matched_sentence_count": score["matched_sentence_count"],
                "matched_token_count": score["matched_token_count"],
                "text": score["text"],
                "text_lat": score["text_lat"],
            }
        )
    return rows


def _lemma_rows(lemma_index: dict[str, LemmaSentiment]) -> list[dict[str, Any]]:
    return [
        {"lemma": item.lemma, "pos": item.pos, "neg": item.neg, "net": round(item.pos - item.neg, 9), "row_count": item.row_count}
        for item in lemma_index.values()
    ]


def build_outputs(root: Path, lexicon_path: Path, threshold: float = 0.0) -> dict[str, Any]:
    sentiment_dir = root / "data/sentiment"
    lemma_index = load_lemma_sentiment(lexicon_path)
    tokens = read_jsonl(root / "data/linguistic/tokens.jsonl")
    sentences = read_jsonl(root / "data/linguistic/sentences.jsonl")
    segments = read_jsonl(root / "data/reader/segments.cyr.jsonl")

    sentence_scores = score_sentences(sentences, tokens, lemma_index, threshold)
    segment_scores = score_segments(segments, sentence_scores, threshold)

    write_csv(
        sentiment_dir / "lemma-sentiment-a7.csv",
        _lemma_rows(lemma_index),
        ["lemma", "pos", "neg", "net", "row_count"],
    )
    write_jsonl(sentiment_dir / "sentence-sentiment.jsonl", sentence_scores)
    write_jsonl(sentiment_dir / "segment-sentiment.jsonl", segment_scores)
    write_csv(
        sentiment_dir / "sentence-sentiment.tsv",
        _flat_sentence_rows(sentence_scores),
        [
            "sentence_id",
            "chapter_id",
            "page",
            "label",
            "pos",
            "neg",
            "net",
            "token_count",
            "matched_token_count",
            "matched_lemma_count",
            "matched_lemmas",
            "text",
            "text_lat",
        ],
        delimiter="\t",
    )
    write_csv(
        sentiment_dir / "segment-sentiment.tsv",
        _flat_segment_rows(segment_scores),
        [
            "segment_id",
            "chapter_id",
            "page_refs",
            "label",
            "pos",
            "neg",
            "net",
            "sentence_count",
            "matched_sentence_count",
            "matched_token_count",
            "text",
            "text_lat",
        ],
        delimiter="\t",
    )

    summary = {
        "source_lexicon": str(lexicon_path),
        "lemma_count": len(lemma_index),
        "sentence_count": len(sentence_scores),
        "matched_sentence_count": sum(score["matched_token_count"] > 0 for score in sentence_scores),
        "segment_count": len(segment_scores),
        "matched_segment_count": sum(score["matched_token_count"] > 0 for score in segment_scores),
        "sentence_label_counts": dict(Counter(score["label"] for score in sentence_scores)),
        "segment_label_counts": dict(Counter(score["label"] for score in segment_scores)),
        "threshold": threshold,
        "method": (
            "Cyrillic token lemmas are transliterated to Serbian Latin, matched against A7 Lemme literals, "
            "averaged per lemma across all matching lexicon rows, then averaged across matched sentence tokens."
        ),
    }
    write_json(sentiment_dir / "sentiment-summary.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--lexicon", type=Path, default=None)
    parser.add_argument("--threshold", type=float, default=0.0)
    args = parser.parse_args()

    root = args.root
    lexicon = args.lexicon or root / "data/sentiment/srbsentiwordnet_a7.csv"
    summary = build_outputs(root, lexicon, args.threshold)
    print(
        "Built sentiment scores: "
        f"{summary['lemma_count']} lemma literals, "
        f"{summary['matched_sentence_count']}/{summary['sentence_count']} matched sentences, "
        f"{summary['matched_segment_count']}/{summary['segment_count']} matched segments."
    )


if __name__ == "__main__":
    main()
