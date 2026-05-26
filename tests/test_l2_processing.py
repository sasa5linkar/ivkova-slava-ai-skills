import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import build_geo_index, build_l2_pack, build_nel_registry


SAMPLE_TEI = """<?xml version="1.0" encoding="utf-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0" xml:id="SRP18950" xml:lang="sr">
  <text>
    <body>
      <div xml:id="SRP18950_C1" type="chapter">
        <pb n="1" />
        <head>
          <s xml:id="s_1"><w pos="NOUN" lemma="глава" xml:id="w_1">ГЛАВА</w></s>
        </head>
        <p xml:id="p_1">
          <s xml:id="s_2">
            <rs type="PERS"><w pos="PROPN" lemma="Ивко" xml:id="w_2">Ивко</w></rs>
            <w pos="VERB" lemma="ићи" xml:id="w_3">иде</w>
            <w pos="ADP" lemma="у" xml:id="w_4">у</w>
            <rs type="LOC"><w pos="PROPN" lemma="Ниш" xml:id="w_5">Ниш</w></rs>
            <pc pos="PUNCT" xml:id="w_6">.</pc>
          </s>
          <s xml:id="s_3">
            <rs type="LOC"><w pos="PROPN" lemma="Аман" xml:id="w_7">Аман</w></rs>
            <pc pos="PUNCT" xml:id="w_8">!</pc>
          </s>
        </p>
      </div>
    </body>
  </text>
</TEI>
"""


def test_parse_l2_extracts_tokens_sentences_entities(tmp_path):
    source = tmp_path / "sample.xml"
    source.write_text(SAMPLE_TEI, encoding="utf-8")

    parsed = build_l2_pack.parse_tei(source)

    assert parsed["chapters"][0]["id"] == "SRP18950_C1"
    assert parsed["tokens"][1]["form"] == "Ивко"
    assert parsed["tokens"][1]["lemma"] == "Ивко"
    assert parsed["tokens"][1]["pos"] == "PROPN"
    assert parsed["sentences"][1]["text"] == "Ивко иде у Ниш."
    assert parsed["entities"][0]["type"] == "PERS"
    assert parsed["entities"][1]["text"] == "Ниш"
    assert parsed["entities"][1]["sentence_id"] == "s_2"


def test_transliteration_preserves_serbian_letters():
    assert build_l2_pack.cyr_to_lat("Ивкова слава, Ђурђев-дан, Стеван Сремац") == (
        "Ivkova slava, Đurđev-dan, Stevan Sremac"
    )


def test_nel_registry_groups_variants():
    entities = [
        {"type": "PERS", "text": "Ивко", "lemma_text": "Ивко", "chapter_id": "C1", "sentence_id": "s1"},
        {"type": "PERS", "text": "Ивка", "lemma_text": "Ивко", "chapter_id": "C1", "sentence_id": "s2"},
    ]

    registry = build_nel_registry.build_registry(entities)

    ivko = registry["entities"]["pers-ивко"]
    assert ivko["canonical_label"] == "Ивко"
    assert sorted(ivko["variants"]) == ["Ивка", "Ивко"]
    assert ivko["mention_count"] == 2


def test_entity_segment_index_uses_mentions_not_wildcards():
    entities = [
        {"entity_mention_id": "m1", "type": "PERS", "text": "Ивко", "lemma_text": "Ивка", "chapter_id": "C1", "sentence_id": "s1"},
        {"entity_mention_id": "m2", "type": "PERS", "text": "Ивка", "lemma_text": "Ивка", "chapter_id": "C1", "sentence_id": "s2"},
    ]
    segments = [
        {"id": "C1_S001", "chapter_id": "C1", "chapter_title": "Глава", "sentence_ids": ["s1"], "page_refs": ["1"]},
        {"id": "C1_S002", "chapter_id": "C1", "chapter_title": "Глава", "sentence_ids": ["s2"], "page_refs": ["2"]},
        {"id": "C1_S003", "chapter_id": "C1", "chapter_title": "Глава", "sentence_ids": ["s3"], "page_refs": ["3"]},
    ]
    registry = build_nel_registry.build_registry(entities)

    index = build_nel_registry.build_entity_segment_index(registry, entities, segments)

    ivko_segments = index["entities"]["pers-ивко"]["segments"]
    assert [item["segment_id"] for item in ivko_segments] == ["C1_S001", "C1_S002"]
    assert index["entities"]["pers-ивко"]["segment_count"] == 2


def test_geo_review_marks_false_positive_and_known_location():
    locs = [
        {"text": "Ниш", "lemma_text": "Ниш", "type": "LOC", "chapter_id": "C1", "sentence_id": "s1"},
        {"text": "Аман", "lemma_text": "Аман", "type": "LOC", "chapter_id": "C1", "sentence_id": "s2"},
        {"text": "Србија", "lemma_text": "Србија", "type": "LOC", "chapter_id": "C1", "sentence_id": "s3"},
        {"text": "Морава", "lemma_text": "Морава", "type": "LOC", "chapter_id": "C1", "sentence_id": "s4"},
        {"text": "Дунав", "lemma_text": "Дунав", "type": "LOC", "chapter_id": "C1", "sentence_id": "s5"},
        {"text": "Бању", "lemma_text": "Бања", "type": "LOC", "chapter_id": "C1", "sentence_id": "s6"},
        {"text": "Кулу", "lemma_text": "Кула", "type": "LOC", "chapter_id": "C1", "sentence_id": "s7"},
        {"text": "Љубиш", "lemma_text": "Љубиш", "type": "LOC", "chapter_id": "C1", "sentence_id": "s8"},
    ]

    rows, points = build_geo_index.build_geo_index(locs, nel_links=[])

    by_label = {row["canonical_label"]: row for row in rows}
    assert by_label["Ниш"]["status"] == "confirmed"
    assert by_label["Аман"]["status"] == "rejected"
    assert by_label["Србија"]["status"] == "confirmed_reference_point"
    assert by_label["Морава"]["category"] == "river_reference_point"
    assert by_label["Дунав"]["wikidata_qid"] == "Q1653"
    assert by_label["Бања"]["resolved_label"] == "Нишка Бања"
    assert by_label["Кула"]["resolved_label"] == "Ћеле-кула"
    assert by_label["Љубиш"]["status"] == "rejected"
    point_by_label = {point["label"]: point for point in points}
    assert point_by_label["Ниш"]["coordinates"] == [21.8958, 43.3209]
    assert point_by_label["Србија"]["status"] == "confirmed_reference_point"
    assert point_by_label["Кула"]["resolved_label"] == "Ћеле-кула"


def test_jsonl_writer_uses_utf8(tmp_path):
    out = tmp_path / "items.jsonl"
    build_l2_pack.write_jsonl(out, [{"text": "Ђурђев-дан", "latin": "Đurđev-dan"}])

    item = json.loads(out.read_text(encoding="utf-8").strip())
    assert item["text"] == "Ђурђев-дан"
    assert item["latin"] == "Đurđev-dan"
