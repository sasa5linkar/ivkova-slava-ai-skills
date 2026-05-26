from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

CANONICAL_ALIASES = {
    "Ивка": "Ивко",
    "Ивко": "Ивко",
    "Кеве": "Кева",
    "Кева": "Кева",
    "Калча": "Калча",
    "Калче": "Калча",
    "Маријола": "Маријола",
    "Маријоле": "Маријола",
}


def slugify(text: str) -> str:
    normalized = re.sub(r"\s+", "-", text.strip().lower())
    normalized = re.sub(r"[^\w\-а-шА-ШђЂјЈљЉњЊћЋџЏčćžšđČĆŽŠĐ]+", "", normalized)
    return normalized or "unknown"


def canonical_key(entity: dict[str, Any]) -> str:
    label = entity.get("lemma_text") or entity.get("text") or "unknown"
    if entity.get("type") == "PERS":
        label = CANONICAL_ALIASES.get(label, label)
    return f"{entity.get('type', 'ENT').lower()}-{slugify(label)}"


def build_registry(entities: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entity in entities:
        grouped[canonical_key(entity)].append(entity)

    registry: dict[str, Any] = {
        "source": "ELTeC Level2 rs annotations plus optional local review",
        "entities": {},
    }
    for key, mentions in sorted(grouped.items()):
        first = mentions[0]
        raw_label = first.get("lemma_text") or first.get("text") or key
        canonical_label = CANONICAL_ALIASES.get(raw_label, raw_label) if first.get("type") == "PERS" else raw_label
        variants = sorted({mention.get("text", "") for mention in mentions if mention.get("text")})
        chapters = sorted({mention.get("chapter_id", "") for mention in mentions if mention.get("chapter_id")})
        registry["entities"][key] = {
            "canonical_label": canonical_label,
            "type": first.get("type", ""),
            "variants": variants,
            "mention_count": len(mentions),
            "chapters": chapters,
            "wikidata_qid": "",
            "wikidata_status": "not_linked",
            "mention_ids": [mention.get("entity_mention_id", "") for mention in mentions],
        }
    return registry


def build_segment_lookup(segments: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    lookup: dict[str, dict[str, Any]] = {}
    for segment in segments:
        for sentence_id in segment.get("sentence_ids", []):
            lookup[sentence_id] = segment
    return lookup


def build_entity_segment_index(
    registry: dict[str, Any], entities: list[dict[str, Any]], segments: list[dict[str, Any]]
) -> dict[str, Any]:
    mentions_by_id = {
        entity.get("entity_mention_id"): entity
        for entity in entities
        if entity.get("entity_mention_id")
    }
    segment_by_sentence = build_segment_lookup(segments)
    index: dict[str, Any] = {
        "source": "Derived from entity-registry.json, entities.jsonl and segments.cyr.jsonl",
        "entities": {},
    }
    for entity_id, record in registry.get("entities", {}).items():
        by_segment: dict[str, dict[str, Any]] = {}
        for mention_id in record.get("mention_ids", []):
            mention = mentions_by_id.get(mention_id)
            if not mention:
                continue
            segment = segment_by_sentence.get(mention.get("sentence_id"))
            if not segment:
                continue
            segment_id = segment["id"]
            bucket = by_segment.setdefault(
                segment_id,
                {
                    "segment_id": segment_id,
                    "chapter_id": segment.get("chapter_id", ""),
                    "chapter_title": segment.get("chapter_title", ""),
                    "page_refs": segment.get("page_refs", []),
                    "mention_count": 0,
                    "mention_ids": [],
                    "forms": [],
                },
            )
            bucket["mention_count"] += 1
            bucket["mention_ids"].append(mention_id)
            if mention.get("text") and mention["text"] not in bucket["forms"]:
                bucket["forms"].append(mention["text"])
        segments_for_entity = sorted(
            by_segment.values(), key=lambda item: (item["chapter_id"], item["segment_id"])
        )
        index["entities"][entity_id] = {
            "canonical_label": record.get("canonical_label", ""),
            "type": record.get("type", ""),
            "mention_count": record.get("mention_count", 0),
            "segment_count": len(segments_for_entity),
            "segments": segments_for_entity,
        }
    return index


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root
    entities = read_jsonl(root / "data/linguistic/entities.jsonl")
    segments = read_jsonl(root / "data/reader/segments.cyr.jsonl")
    registry = build_registry(entities)
    out = root / "data/nel/entity-registry.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    segment_index = build_entity_segment_index(registry, entities, segments)
    segment_out = root / "data/nel/entity-segments.json"
    segment_out.write_text(
        json.dumps(segment_index, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        f"Built NEL registry with {len(registry['entities'])} canonical entities "
        f"and segment index."
    )


if __name__ == "__main__":
    main()
