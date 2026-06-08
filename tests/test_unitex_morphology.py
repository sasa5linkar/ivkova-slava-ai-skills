import json
from pathlib import Path

import pytest

from scripts import build_unitex_morphology


def test_candidate_index_preserves_simple_compound_unknown_and_ambiguous():
    annotations = {
        "simple": [
            {
                "surface": "Ивко",
                "lemma": "Ивко",
                "category": "N",
                "features": ["ms1v"],
                "code": "N+ms1v",
                "source": "dlf",
                "raw": "Ивко,Ивко.N+ms1v",
            },
            {
                "surface": "иде",
                "lemma": "ићи",
                "category": "V",
                "features": ["P3s"],
                "code": "V+P3s",
                "source": "dlf",
                "raw": "иде,ићи.V+P3s",
            },
            {
                "surface": "иде",
                "lemma": "ид",
                "category": "N",
                "features": ["fs2v"],
                "code": "N+fs2v",
                "source": "dlf",
                "raw": "иде,ид.N+fs2v",
            },
        ],
        "compound": [
            {
                "surface": "Ђурђев-дан",
                "lemma": "Ђурђев-дан",
                "category": "N",
                "features": ["ms1v"],
                "code": "N+ms1v",
                "source": "dlc",
                "raw": "Ђурђев-дан,Ђурђев-дан.N+ms1v",
            }
        ],
        "unknown": ["чудноречје"],
        "ambiguous": [{"surface": "иде", "candidates": []}],
    }

    index = build_unitex_morphology.build_candidate_index(annotations)

    assert index["Ивко"]["is_unknown"] is False
    assert index["Ивко"]["is_ambiguous"] is False
    assert index["Ђурђев-дан"]["has_compound"] is True
    assert index["иде"]["is_ambiguous"] is True
    assert [candidate["lemma"] for candidate in index["иде"]["candidates"]] == ["ићи", "ид"]
    assert index["чудноречје"]["is_unknown"] is True
    assert index["чудноречје"]["candidates"] == []


def test_build_token_morphology_aligns_words_to_segments_and_selects_readings():
    tokens = [
        {
            "token_id": "w_1",
            "sentence_id": "s_1",
            "chapter_id": "C1",
            "paragraph_id": "p_1",
            "form": "Ивко",
            "lemma": "Ивко",
            "pos": "PROPN",
            "kind": "w",
            "page": "1",
        },
        {
            "token_id": "w_2",
            "sentence_id": "s_1",
            "chapter_id": "C1",
            "paragraph_id": "p_1",
            "form": "иде",
            "lemma": "ићи",
            "pos": "VERB",
            "kind": "w",
            "page": "1",
        },
        {
            "token_id": "w_3",
            "sentence_id": "s_1",
            "chapter_id": "C1",
            "paragraph_id": "p_1",
            "form": ".",
            "lemma": ".",
            "pos": "PUNCT",
            "kind": "pc",
            "page": "1",
        },
        {
            "token_id": "w_4",
            "sentence_id": "s_2",
            "chapter_id": "C1",
            "paragraph_id": "p_1",
            "form": "чудноречје",
            "lemma": "чудноречје",
            "pos": "NOUN",
            "kind": "w",
            "page": "1",
        },
    ]
    sentences = [
        {"sentence_id": "s_1", "text": "Ивко иде.", "token_ids": ["w_1", "w_2", "w_3"]},
        {"sentence_id": "s_2", "text": "чудноречје", "token_ids": ["w_4"]},
    ]
    segments = [{"id": "C1_S001", "sentence_ids": ["s_1", "s_2"], "page_refs": ["1"]}]
    candidate_index = {
        "Ивко": {
            "surface": "Ивко",
            "candidates": [
                {
                    "surface": "Ивко",
                    "lemma": "Ивко",
                    "category": "N",
                    "features": ["ms1v"],
                    "code": "N+ms1v",
                    "source": "dlf",
                    "raw": "Ивко,Ивко.N+ms1v",
                }
            ],
            "is_unknown": False,
            "is_ambiguous": False,
            "has_compound": False,
        },
        "иде": {
            "surface": "иде",
            "candidates": [
                {
                    "surface": "иде",
                    "lemma": "ићи",
                    "category": "V",
                    "features": ["P3s"],
                    "code": "V+P3s",
                    "source": "dlf",
                    "raw": "иде,ићи.V+P3s",
                },
                {
                    "surface": "иде",
                    "lemma": "ид",
                    "category": "N",
                    "features": ["fs2v"],
                    "code": "N+fs2v",
                    "source": "dlf",
                    "raw": "иде,ид.N+fs2v",
                },
            ],
            "is_unknown": False,
            "is_ambiguous": True,
            "has_compound": False,
        },
        "чудноречје": {
            "surface": "чудноречје",
            "candidates": [],
            "is_unknown": True,
            "is_ambiguous": False,
            "has_compound": False,
        },
    }

    rows = build_unitex_morphology.build_token_morphology(tokens, sentences, segments, candidate_index)

    assert [row["token_id"] for row in rows] == ["w_1", "w_2", "w_4"]
    assert all(row["segment_id"] == "C1_S001" for row in rows)
    assert rows[0]["selection_method"] == "accepted"
    assert rows[0]["needs_review"] is False
    assert rows[1]["selection_method"] == "eltec_lemma_pos_match"
    assert rows[1]["selected"]["lemma"] == "ићи"
    assert rows[1]["needs_review"] is False
    assert rows[2]["selection_method"] == "eltec_fallback_unknown"
    assert rows[2]["selected"]["source"] == "eltec_fallback"
    assert rows[2]["needs_review"] is True


def test_write_morphology_outputs_creates_summary_and_jsonl(tmp_path):
    rows = [
        {
            "token_id": "w_1",
            "form": "Ивко",
            "candidates": [{"code": "N+ms1v"}],
            "selected": {"source": "dlf"},
            "selection_method": "accepted",
            "needs_review": False,
            "is_unknown": False,
            "is_ambiguous": False,
        },
        {
            "token_id": "w_2",
            "form": "чудноречје",
            "candidates": [],
            "selected": {"source": "eltec_fallback"},
            "selection_method": "eltec_fallback_unknown",
            "needs_review": True,
            "is_unknown": True,
            "is_ambiguous": False,
        },
    ]
    candidates = {
        "Ивко": {
            "surface": "Ивко",
            "candidates": [{"code": "N+ms1v"}],
            "is_unknown": False,
            "is_ambiguous": False,
            "has_compound": False,
        }
    }

    build_unitex_morphology.write_morphology_outputs(tmp_path, rows, candidates)

    token_rows = [
        json.loads(line)
        for line in (tmp_path / "data/morphology/token-morphology.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    summary = json.loads((tmp_path / "data/morphology/morphology-summary.json").read_text(encoding="utf-8"))

    assert token_rows[0]["token_id"] == "w_1"
    assert summary["word_tokens"] == 2
    assert summary["unknown_tokens"] == 1
    assert summary["review_needed_tokens"] == 1


def test_apply_review_decisions_marks_reviewed_and_updates_summary(tmp_path):
    rows = [
        {
            "token_id": "w_1",
            "form": "иде",
            "eltec_lemma": "ићи",
            "eltec_pos": "VERB",
            "candidates": [
                {
                    "surface": "иде",
                    "lemma": "ићи",
                    "category": "V",
                    "features": ["P3s"],
                    "code": "V+P3s",
                    "source": "dlf",
                    "raw": "иде,ићи.V+P3s",
                },
                {
                    "surface": "иде",
                    "lemma": "ид",
                    "category": "N",
                    "features": ["fs2v"],
                    "code": "N+fs2v",
                    "source": "dlf",
                    "raw": "иде,ид.N+fs2v",
                },
            ],
            "selected": {},
            "selection_method": "unitex_ambiguous_needs_review",
            "confidence": "low",
            "needs_review": True,
            "is_unknown": False,
            "is_ambiguous": True,
            "has_compound": False,
        },
        {
            "token_id": "w_2",
            "form": "чудноречје",
            "eltec_lemma": "чудноречје",
            "eltec_pos": "NOUN",
            "candidates": [],
            "selected": {
                "surface": "чудноречје",
                "lemma": "чудноречје",
                "category": "NOUN",
                "features": [],
                "code": "",
                "source": "eltec_fallback",
                "raw": "",
            },
            "selection_method": "eltec_fallback_unknown",
            "confidence": "low",
            "needs_review": True,
            "is_unknown": True,
            "is_ambiguous": False,
            "has_compound": False,
        },
    ]
    decisions = [
        {
            "token_id": "w_1",
            "action": "disambiguated",
            "selected_index": 0,
            "reason": "Verb reading matches local predicate context.",
        },
        {
            "token_id": "w_2",
            "action": "reviewed_fallback",
            "selected": rows[1]["selected"],
            "reason": "No Unitex candidate; preserve transparent ELTeC fallback.",
        },
    ]

    reviewed, audit = build_unitex_morphology.apply_review_decisions(rows, decisions)

    assert [row["needs_review"] for row in reviewed] == [False, False]
    assert reviewed[0]["selected"]["lemma"] == "ићи"
    assert reviewed[0]["selection_method"] == "review_disambiguated"
    assert reviewed[1]["selection_method"] == "reviewed_fallback"
    assert reviewed[1]["review_reason"].startswith("No Unitex candidate")
    assert [item["action"] for item in audit] == ["disambiguated", "reviewed_fallback"]


def test_generate_review_decisions_covers_every_token_with_reason():
    rows = [
        {
            "token_id": "w_1",
            "form": "Ивко",
            "eltec_lemma": "Ивко",
            "eltec_pos": "PROPN",
            "candidates": [
                {
                    "surface": "Ивко",
                    "lemma": "Ивко",
                    "category": "N",
                    "features": ["ms1v"],
                    "code": "N+ms1v",
                    "source": "dlf",
                    "raw": "Ивко,Ивко.N+ms1v",
                }
            ],
            "selected": {},
            "selection_method": "accepted",
            "confidence": "high",
            "needs_review": False,
            "is_unknown": False,
            "is_ambiguous": False,
        },
        {
            "token_id": "w_2",
            "form": "иде",
            "eltec_lemma": "ићи",
            "eltec_pos": "VERB",
            "candidates": [
                {
                    "surface": "иде",
                    "lemma": "ићи",
                    "category": "V",
                    "features": ["P3s"],
                    "code": "V+P3s",
                    "source": "dlf",
                    "raw": "иде,ићи.V+P3s",
                },
                {
                    "surface": "иде",
                    "lemma": "ид",
                    "category": "N",
                    "features": ["fs2v"],
                    "code": "N+fs2v",
                    "source": "dlf",
                    "raw": "иде,ид.N+fs2v",
                },
            ],
            "selected": {},
            "selection_method": "unitex_ambiguous_needs_review",
            "confidence": "low",
            "needs_review": True,
            "is_unknown": False,
            "is_ambiguous": True,
        },
        {
            "token_id": "w_3",
            "form": "чудноречје",
            "eltec_lemma": "чудноречје",
            "eltec_pos": "NOUN",
            "candidates": [],
            "selected": {
                "surface": "чудноречје",
                "lemma": "чудноречје",
                "category": "NOUN",
                "features": [],
                "code": "",
                "source": "eltec_fallback",
                "raw": "",
            },
            "selection_method": "eltec_fallback_unknown",
            "confidence": "low",
            "needs_review": True,
            "is_unknown": True,
            "is_ambiguous": False,
        },
    ]

    decisions = build_unitex_morphology.generate_review_decisions(rows)

    assert [decision["token_id"] for decision in decisions] == ["w_1", "w_2", "w_3"]
    assert decisions[0]["action"] == "accepted"
    assert decisions[1]["selected_index"] == 0
    assert decisions[1]["action"] == "disambiguated"
    assert decisions[2]["action"] == "reviewed_fallback"
    assert all(decision["reason"] for decision in decisions)


@pytest.mark.skipif(not build_unitex_morphology.unitex_smoke_enabled(), reason="set IVKOVA_RUN_UNITEX=1")
def test_unitex_smoke_runner_can_analyze_cyrillic_sentence(tmp_path):
    result = build_unitex_morphology.run_unitex_runner(
        input_path=tmp_path / "sample.txt",
        text="Ивко иде у Ниш.",
        runs_dir=tmp_path / "runs",
        run_name="smoke",
    )

    assert Path(result["morphology_annotations"]).exists()
