import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_generated_core_files_exist():
    required = [
        "source/SRP18950_StevanS_IvakovaSlava-L2.xml",
        "data/index/work-overview.md",
        "data/reader/segments.cyr.jsonl",
        "data/reader/segments.lat.jsonl",
        "data/linguistic/tokens.jsonl",
        "data/linguistic/sentences.jsonl",
        "data/linguistic/entities.jsonl",
        "data/morphology/token-morphology.jsonl",
        "data/morphology/unitex-candidates.jsonl",
        "data/morphology/morphology-summary.json",
        "data/morphology/review-decisions.jsonl",
        "data/morphology/review-audit.jsonl",
        "data/nel/entity-registry.json",
        "data/nel/entity-segments.json",
        "data/geo/locations-review.tsv",
        "data/geo/map-points.json",
        "data/stats/lemma-frequency.csv",
    ]
    for relative in required:
        path = ROOT / relative
        assert path.exists(), relative
        assert path.stat().st_size > 0, relative


def test_generated_pack_preserves_serbian_text():
    cyr = (ROOT / "data/reader/ivkova-slava.cyr.md").read_text(encoding="utf-8")
    lat = (ROOT / "data/reader/ivkova-slava.lat.md").read_text(encoding="utf-8")

    assert "Ивкова слава" in cyr
    assert "Ђурђев-дан" in cyr
    assert "Ivkova slava" in lat
    assert "Đurđev-dan" in lat
    assert "�" not in cyr


def test_entities_and_registry_are_connected():
    entities = read_jsonl(ROOT / "data/linguistic/entities.jsonl")
    registry = json.loads((ROOT / "data/nel/entity-registry.json").read_text(encoding="utf-8"))
    entity_segments = json.loads((ROOT / "data/nel/entity-segments.json").read_text(encoding="utf-8"))

    assert any(item["type"] == "PERS" and "Ивко" in item["text"] for item in entities)
    assert "pers-ивко" in registry["entities"]
    assert registry["entities"]["pers-ивко"]["mention_count"] > 1
    assert entity_segments["entities"]["pers-ивко"]["segment_count"] > 1
    assert entity_segments["entities"]["pers-ивко"]["segments"][0]["segment_id"].startswith("SRP18950_")


def test_geo_outputs_include_confirmed_and_review_locations():
    with (ROOT / "data/geo/locations-review.tsv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    points = json.loads((ROOT / "data/geo/map-points.json").read_text(encoding="utf-8"))

    assert any(row["canonical_label"] == "Ниш" and row["status"] == "confirmed" for row in rows)
    assert any(row["canonical_label"] == "Србија" and row["status"] == "confirmed_reference_point" for row in rows)
    assert any(row["canonical_label"] == "Дунав" and row["category"] == "river_reference_point" for row in rows)
    assert any(row["canonical_label"] == "Морава" and row["category"] == "river_reference_point" for row in rows)
    assert any(row["canonical_label"] == "Бања" and row["resolved_label"] == "Нишка Бања" for row in rows)
    assert any(row["canonical_label"] == "Кула" and row["resolved_label"] == "Ћеле-кула" for row in rows)
    assert any(row["canonical_label"] == "Аман" and row["status"] == "rejected" for row in rows)
    assert any(point["label"] == "Ниш" for point in points)
    assert any(point["label"] == "Србија" and point["status"] == "confirmed_reference_point" for point in points)
    assert any(point["label"] == "Бања" and point["resolved_label"] == "Нишка Бања" for point in points)


def test_all_skill_files_have_frontmatter():
    for skill in (ROOT / "skills").iterdir():
        if skill.is_dir():
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            assert text.startswith("---\n")
            assert "description:" in text
            assert "[TODO" not in text


def test_morphology_pack_is_complete_and_utf8_clean():
    token_rows = read_jsonl(ROOT / "data/morphology/token-morphology.jsonl")
    summary = json.loads((ROOT / "data/morphology/morphology-summary.json").read_text(encoding="utf-8"))
    word_tokens = [row for row in read_jsonl(ROOT / "data/linguistic/tokens.jsonl") if row["kind"] == "w"]

    assert len(token_rows) == len(word_tokens)
    assert summary["word_tokens"] == len(word_tokens)
    assert summary["review_needed_tokens"] == 0
    assert summary["reviewed_tokens"] == len(word_tokens)
    assert all(row["token_id"].startswith("w_") for row in token_rows[:100])
    assert all(row["segment_id"].startswith("SRP18950_") for row in token_rows[:100])
    assert all(row["reviewed"] is True for row in token_rows[:100])
    assert "\ufffd" not in (ROOT / "data/morphology/token-morphology.jsonl").read_text(encoding="utf-8")
    assert "\ufffd" not in (ROOT / "data/morphology/unitex-candidates.jsonl").read_text(encoding="utf-8")
    assert "\ufffd" not in (ROOT / "data/morphology/review-decisions.jsonl").read_text(encoding="utf-8")
    assert "\ufffd" not in (ROOT / "data/morphology/review-audit.jsonl").read_text(encoding="utf-8")


def test_morphology_skill_has_expected_triggers():
    text = (ROOT / "skills/ivkova-slava-morfologija/SKILL.md").read_text(encoding="utf-8")

    for trigger in ["morfologija", "padež", "rod", "broj", "lice", "vreme", "Unitex", "flektivni"]:
        assert trigger in text


def test_encoding_guidance_is_documented():
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    ner = (ROOT / "skills/ivkova-slava-ner-nel/SKILL.md").read_text(encoding="utf-8")
    mapa = (ROOT / "skills/ivkova-slava-mapa/SKILL.md").read_text(encoding="utf-8")

    assert "Do not warn the user every time PowerShell displays Serbian text as mojibake" in agents
    assert "Unicode escapes" in agents
    assert "Do not preface routine answers with warnings about PowerShell encoding" in ner
    assert "Read `locations-review.tsv` as UTF-8-SIG" in mapa
