import csv
from pathlib import Path

from scripts import build_sentiment_scores


def write_lexicon(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["ID", "POS", "NEG", "Lemme", "Definicija", "Vrsta"])
        writer.writeheader()
        writer.writerows(rows)


def test_lemma_index_splits_literals_and_averages_repeated_lemmas(tmp_path):
    lexicon = tmp_path / "a7.csv"
    write_lexicon(
        lexicon,
        [
            {"ID": "ENG30-1-n", "POS": "0.8", "NEG": "0.1", "Lemme": "lep,dobar", "Definicija": "", "Vrsta": "a"},
            {"ID": "ENG30-2-n", "POS": "0.2", "NEG": "0.5", "Lemme": "lep", "Definicija": "", "Vrsta": "a"},
        ],
    )

    index = build_sentiment_scores.load_lemma_sentiment(lexicon)

    assert index["lep"].row_count == 2
    assert index["lep"].pos == 0.5
    assert index["lep"].neg == 0.3
    assert index["dobar"].row_count == 1
    assert index["dobar"].pos == 0.8


def test_normalize_lemma_transliterates_cyrillic_to_lexicon_latin():
    assert build_sentiment_scores.normalize_lemma("\u043b\u0435\u043f") == "lep"
    assert build_sentiment_scores.normalize_lemma("\u0402\u0443\u0440\u0452\u0435\u0432-\u0434\u0430\u043d") == "đurđev-dan"


def test_score_sentence_uses_cyrillic_token_lemmas_and_token_weighted_average(tmp_path):
    lexicon = tmp_path / "a7.csv"
    write_lexicon(
        lexicon,
        [
            {"ID": "ENG30-1-a", "POS": "0.8", "NEG": "0.1", "Lemme": "lep", "Definicija": "", "Vrsta": "a"},
            {"ID": "ENG30-2-a", "POS": "0.1", "NEG": "0.7", "Lemme": "zao", "Definicija": "", "Vrsta": "a"},
        ],
    )
    index = build_sentiment_scores.load_lemma_sentiment(lexicon)
    sentence = {"sentence_id": "s1", "chapter_id": "C1", "page": "1", "text": "dummy", "token_ids": ["w1", "w2", "w3", "p1"]}
    tokens_by_id = {
        "w1": {"token_id": "w1", "kind": "w", "form": "x", "lemma": "\u043b\u0435\u043f", "pos": "ADJ"},
        "w2": {"token_id": "w2", "kind": "w", "form": "x", "lemma": "\u0437\u0430\u043e", "pos": "ADJ"},
        "w3": {"token_id": "w3", "kind": "w", "form": "x", "lemma": "\u043b\u0435\u043f", "pos": "ADJ"},
        "p1": {"token_id": "p1", "kind": "pc", "form": ".", "lemma": "", "pos": "PUNCT"},
    }

    score = build_sentiment_scores.score_sentence(sentence, tokens_by_id, index)

    assert score["matched_token_count"] == 3
    assert score["matched_lemma_count"] == 2
    assert score["pos"] == 0.566666667
    assert score["neg"] == 0.3
    assert score["label"] == "positive"
    assert score["matched_lemmas"][0]["lemma"] == "lep"
    assert score["matched_lemmas"][0]["token_count"] == 2
