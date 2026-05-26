from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

KNOWN_LOCATIONS = {
    "Ниш": {"resolved_label": "Ниш", "coordinates": [21.8958, 43.3209], "wikidata_qid": "Q83387", "status": "confirmed"},
    "Београд": {"resolved_label": "Београд", "coordinates": [20.4489, 44.7866], "wikidata_qid": "Q3711", "status": "confirmed"},
    "Лондон": {"resolved_label": "Лондон", "coordinates": [-0.1276, 51.5072], "wikidata_qid": "Q84", "status": "confirmed"},
    "Кутина": {
        "resolved_label": "Еминова/Прва Кутина",
        "coordinates": [21.9897, 43.2791],
        "wikidata_qid": "",
        "status": "confirmed_reference_point",
        "category": "settlement_reference_point",
        "note": "Text says EMINOVA KUTINA; mapped to the Prva Kutina area near Niška Banja for display.",
    },
    "Бања": {
        "resolved_label": "Нишка Бања",
        "coordinates": [22.0061, 43.2933],
        "wikidata_qid": "Q954986",
        "status": "confirmed_reference_point",
        "category": "spa_town_reference_point",
        "note": "In local Niš context, plain Banja is interpreted as Niška Banja.",
    },
    "Кула": {
        "resolved_label": "Ћеле-кула",
        "coordinates": [21.9239, 43.3122],
        "wikidata_qid": "Q336310",
        "status": "confirmed_reference_point",
        "category": "monument_reference_point",
        "note": "Textual mentions are forms of Ćele-kula/Kele-kula.",
    },
    "Србија": {
        "resolved_label": "Србија",
        "coordinates": [20.9114, 44.0165],
        "wikidata_qid": "Q403",
        "status": "confirmed_reference_point",
        "category": "country_reference_point",
    },
    "Дунав": {
        "resolved_label": "Дунав",
        "coordinates": [20.45, 44.82],
        "wikidata_qid": "Q1653",
        "status": "confirmed_reference_point",
        "category": "river_reference_point",
    },
    "Морава": {
        "resolved_label": "Велика Морава",
        "coordinates": [21.41, 44.6],
        "wikidata_qid": "Q213602",
        "status": "confirmed_reference_point",
        "category": "river_reference_point",
        "note": "Ambiguous literary mention; reference point uses Great Morava for map display.",
    },
    "Нишава": {
        "resolved_label": "Нишава",
        "coordinates": [21.9, 43.32],
        "wikidata_qid": "",
        "status": "confirmed_reference_point",
        "category": "river_reference_point",
    },
    "Шумадија": {
        "resolved_label": "Шумадија",
        "coordinates": [20.75, 44.1],
        "wikidata_qid": "Q190711",
        "status": "confirmed_reference_point",
        "category": "region_reference_point",
    },
    "Косово": {
        "resolved_label": "Косово",
        "coordinates": [20.9, 42.6],
        "wikidata_qid": "Q1246",
        "status": "confirmed_reference_point",
        "category": "region_reference_point",
    },
    "Стамбол": {
        "resolved_label": "Истанбул/Стамбол",
        "coordinates": [28.9784, 41.0082],
        "wikidata_qid": "Q406",
        "status": "confirmed_reference_point",
        "category": "city_reference_point",
    },
    "Јерусалим": {
        "resolved_label": "Јерусалим",
        "coordinates": [35.2137, 31.7683],
        "wikidata_qid": "Q1218",
        "status": "confirmed_reference_point",
        "category": "city_reference_point",
    },
    "Сува планина": {
        "resolved_label": "Сува планина",
        "coordinates": [22.1, 43.18],
        "wikidata_qid": "",
        "status": "confirmed_reference_point",
        "category": "mountain_reference_point",
    },
    "Ражањ": {
        "resolved_label": "Ражањ",
        "coordinates": [21.55, 43.67],
        "wikidata_qid": "",
        "status": "confirmed_reference_point",
        "category": "settlement_reference_point",
    },
    "Габровац": {
        "resolved_label": "Габровац",
        "coordinates": [21.91, 43.27],
        "wikidata_qid": "",
        "status": "confirmed_reference_point",
        "category": "settlement_reference_point",
    },
    "Качаник": {
        "resolved_label": "Качаник",
        "coordinates": [21.26, 42.23],
        "wikidata_qid": "",
        "status": "confirmed_reference_point",
        "category": "settlement_reference_point",
    },
    "Ћурлина": {
        "resolved_label": "Ћурлина",
        "coordinates": [21.83, 43.18],
        "wikidata_qid": "",
        "status": "confirmed_reference_point",
        "category": "settlement_reference_point",
        "note": "Village in Doljevac/Nišava; text says the vineyard is in Ćurlina.",
    },
    "Карадаг": {
        "resolved_label": "Црна Гора / Montenegro",
        "coordinates": [19.387, 42.708],
        "wikidata_qid": "Q236",
        "status": "confirmed_reference_point",
        "category": "country_reference_point",
        "note": "Karadag is used in the text as the Turkish/Ottoman name for Montenegro.",
    },
}

LOCAL_SPACE_TERMS = {
    "кућа",
    "авлија",
    "кафана",
    "црква",
    "сокак",
    "дућан",
    "хамам",
    "доксат",
}

FALSE_POSITIVE_LOC = {
    "Аман": "Interjection in dialogue, not a place.",
    "Данас": "Temporal adverb, not a place.",
    "Љубиш": "Verb phrase in 'Ljubiš li me', not the Serbian village.",
    "Исток": "Conceptual direction/cultural East in this sentence, not a concrete map location.",
    "Поћута": "Verb form in dialogue, not a place.",
    "Света Никола": "Saint/holiday mention, not a geographic place.",
    "Скина": "Verb form in dialogue, not a place.",
    "салте": "Dialect word, false positive.",
    "свет Никола": "Saint/holiday mention, not a geographic place.",
    "ти": "Pronoun, false positive.",
}


def build_geo_index(
    loc_entities: list[dict[str, Any]], nel_links: list[dict[str, Any]] | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    del nel_links
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entity in loc_entities:
        label = entity.get("lemma_text") or entity.get("text")
        if label:
            grouped[label].append(entity)

    rows: list[dict[str, Any]] = []
    points: list[dict[str, Any]] = []
    for label, mentions in sorted(grouped.items()):
        known = KNOWN_LOCATIONS.get(label, {})
        lower = label.lower()
        if label in FALSE_POSITIVE_LOC:
            status = "rejected"
            category = "possible_false_positive"
        elif known:
            status = known.get("status", "confirmed")
            category = known.get("category", "real_geographic_location")
        elif lower in LOCAL_SPACE_TERMS:
            status = "local_space"
            category = "literary_space_without_coordinates"
        else:
            status = "needs_review"
            category = "candidate_location"
        row = {
            "canonical_label": label,
            "resolved_label": known.get("resolved_label", label),
            "category": category,
            "status": status,
            "mention_count": len(mentions),
            "chapters": ", ".join(sorted({item.get("chapter_id", "") for item in mentions if item.get("chapter_id")})),
            "wikidata_qid": known.get("wikidata_qid", ""),
            "longitude": known.get("coordinates", ["", ""])[0] if known else "",
            "latitude": known.get("coordinates", ["", ""])[1] if known else "",
            "note": known.get("note", FALSE_POSITIVE_LOC.get(label, "")),
        }
        rows.append(row)
        if known and known.get("coordinates"):
            points.append(
                {
                    "id": f"geo-{len(points) + 1:03d}",
                    "label": label,
                    "resolved_label": known.get("resolved_label", label),
                    "coordinates": known["coordinates"],
                    "wikidata_qid": known["wikidata_qid"],
                    "mention_count": len(mentions),
                    "chapters": row["chapters"].split(", ") if row["chapters"] else [],
                    "status": status,
                    "category": category,
                    "note": known.get("note", ""),
                }
            )
    rows.sort(
        key=lambda item: (
            item["status"] not in {"confirmed", "confirmed_reference_point"},
            item["status"] != "confirmed",
            -int(item["mention_count"]),
            item["canonical_label"],
        )
    )
    return rows, points


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_tsv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "canonical_label",
        "resolved_label",
        "category",
        "status",
        "mention_count",
        "chapters",
        "wikidata_qid",
        "longitude",
        "latitude",
        "note",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def write_geojson(path: Path, points: list[dict[str, Any]]) -> None:
    features = []
    for point in points:
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": point["coordinates"]},
                "properties": {key: value for key, value in point.items() if key != "coordinates"},
            }
        )
    path.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def spatial_terms_from_tokens(tokens: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counter = Counter()
    chapters: dict[str, set[str]] = defaultdict(set)
    for token in tokens:
        lemma = (token.get("lemma") or token.get("form") or "").lower()
        if lemma in LOCAL_SPACE_TERMS:
            counter[lemma] += 1
            chapters[lemma].add(token.get("chapter_id", ""))
    return [
        {
            "term": term,
            "mention_count": count,
            "chapters": sorted(ch for ch in chapters[term] if ch),
            "category": "literary_space_without_coordinates",
        }
        for term, count in counter.most_common()
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root
    entities = read_jsonl(root / "data/linguistic/entities.jsonl")
    tokens = read_jsonl(root / "data/linguistic/tokens.jsonl")
    locs = [entity for entity in entities if entity.get("type") == "LOC"]
    rows, points = build_geo_index(locs)
    out_dir = root / "data/geo"
    out_dir.mkdir(parents=True, exist_ok=True)
    write_tsv(out_dir / "locations-review.tsv", rows)
    (out_dir / "map-points.json").write_text(json.dumps(points, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_geojson(out_dir / "map-points.geojson", points)
    (out_dir / "literary-spaces.json").write_text(
        json.dumps(spatial_terms_from_tokens(tokens), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Built geo index with {len(rows)} location candidates and {len(points)} map points.")


if __name__ == "__main__":
    main()
