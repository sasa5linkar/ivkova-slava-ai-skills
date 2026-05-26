from __future__ import annotations

import argparse
import csv
import json
import re
import ssl
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NS = {"tei": TEI_NS}
SOURCE_URL = "https://raw.githubusercontent.com/COST-ELTeC/ELTeC-srp/master/level2/SRP18950_StevanS_IvakovaSlava-L2.xml"

STOP_LEMMAS = {
    "и",
    "у",
    "се",
    "је",
    "да",
    "а",
    "на",
    "он",
    "она",
    "оно",
    "тај",
    "то",
    "па",
    "за",
    "са",
    "од",
    "као",
    "што",
    "не",
    "сам",
    "бити",
}

CYR_TO_LAT = {
    "А": "A",
    "Б": "B",
    "В": "V",
    "Г": "G",
    "Д": "D",
    "Ђ": "Đ",
    "Е": "E",
    "Ж": "Ž",
    "З": "Z",
    "И": "I",
    "Ј": "J",
    "К": "K",
    "Л": "L",
    "Љ": "Lj",
    "М": "M",
    "Н": "N",
    "Њ": "Nj",
    "О": "O",
    "П": "P",
    "Р": "R",
    "С": "S",
    "Т": "T",
    "Ћ": "Ć",
    "У": "U",
    "Ф": "F",
    "Х": "H",
    "Ц": "C",
    "Ч": "Č",
    "Џ": "Dž",
    "Ш": "Š",
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "ђ": "đ",
    "е": "e",
    "ж": "ž",
    "з": "z",
    "и": "i",
    "ј": "j",
    "к": "k",
    "л": "l",
    "љ": "lj",
    "м": "m",
    "н": "n",
    "њ": "nj",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "ћ": "ć",
    "у": "u",
    "ф": "f",
    "х": "h",
    "ц": "c",
    "ч": "č",
    "џ": "dž",
    "ш": "š",
}


def xml_id(element: ET.Element, default: str = "") -> str:
    return element.attrib.get(f"{{{XML_NS}}}id", default)


def cyr_to_lat(text: str) -> str:
    return "".join(CYR_TO_LAT.get(char, char) for char in text)


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def iter_token_elements(element: ET.Element) -> list[ET.Element]:
    return [child for child in element.iter() if local_name(child.tag) in {"w", "pc"}]


def token_text(token: ET.Element) -> str:
    return token.text or ""


def reconstruct_text(tokens: list[ET.Element]) -> str:
    pieces: list[str] = []
    prev_join_right = False
    for token in tokens:
        text = token_text(token)
        if not text:
            continue
        is_punct = local_name(token.tag) == "pc" or token.attrib.get("pos") == "PUNCT"
        no_space_before = prev_join_right or is_punct or text in {".", ",", "!", "?", ";", ":", ")", "]", "}", "”", "“", "»"}
        if pieces and not no_space_before:
            pieces.append(" ")
        pieces.append(text)
        prev_join_right = token.attrib.get("join") == "right"
    return "".join(pieces).strip()


def parent_map(root: ET.Element) -> dict[ET.Element, ET.Element]:
    return {child: parent for parent in root.iter() for child in parent}


def nearest_ancestor(
    element: ET.Element, parents: dict[ET.Element, ET.Element], names: set[str]
) -> ET.Element | None:
    current = parents.get(element)
    while current is not None:
        if local_name(current.tag) in names:
            return current
        current = parents.get(current)
    return None


def current_page_for(element: ET.Element, page_by_element: dict[ET.Element, str]) -> str:
    return page_by_element.get(element, "")


def build_page_index(root: ET.Element) -> dict[ET.Element, str]:
    pages: dict[ET.Element, str] = {}
    current = ""
    for element in root.iter():
        if local_name(element.tag) == "pb":
            current = element.attrib.get("n", current)
        pages[element] = current
    return pages


def parse_tei(source: Path) -> dict[str, Any]:
    root = ET.parse(source).getroot()
    parents = parent_map(root)
    pages = build_page_index(root)

    chapters: list[dict[str, Any]] = []
    tokens: list[dict[str, Any]] = []
    sentences: list[dict[str, Any]] = []
    entities: list[dict[str, Any]] = []

    for chapter_index, chapter in enumerate(root.findall(".//tei:body/tei:div", NS), start=1):
        chapter_id = xml_id(chapter, f"chapter-{chapter_index}")
        heads = [reconstruct_text(iter_token_elements(head)) for head in chapter.findall("tei:head", NS)]
        title = " ".join(part for part in heads if part).strip() or chapter_id
        chapter_record = {
            "id": chapter_id,
            "type": chapter.attrib.get("type", ""),
            "title": title,
            "index": chapter_index,
        }
        chapters.append(chapter_record)

        for sentence in chapter.findall(".//tei:s", NS):
            sentence_id = xml_id(sentence, f"s_{len(sentences) + 1}")
            container = nearest_ancestor(sentence, parents, {"p", "head", "l"})
            paragraph_id = xml_id(container, "") if container is not None else ""
            token_elements = iter_token_elements(sentence)
            token_ids: list[str] = []
            page = current_page_for(sentence, pages)
            for token in token_elements:
                tid = xml_id(token, f"tok_{len(tokens) + 1}")
                token_ids.append(tid)
                record = {
                    "token_id": tid,
                    "sentence_id": sentence_id,
                    "paragraph_id": paragraph_id,
                    "chapter_id": chapter_id,
                    "form": token_text(token),
                    "lemma": token.attrib.get("lemma", ""),
                    "pos": token.attrib.get("pos", ""),
                    "join": token.attrib.get("join", ""),
                    "page": current_page_for(token, pages) or page,
                    "kind": local_name(token.tag),
                }
                tokens.append(record)
            sentences.append(
                {
                    "sentence_id": sentence_id,
                    "chapter_id": chapter_id,
                    "paragraph_id": paragraph_id,
                    "text": reconstruct_text(token_elements),
                    "token_ids": token_ids,
                    "page": page,
                }
            )
            for rs in sentence.findall(".//tei:rs", NS):
                rs_tokens = iter_token_elements(rs)
                rs_w = [tok for tok in rs_tokens if local_name(tok.tag) == "w"]
                mention_id = f"m_{len(entities) + 1:05d}"
                entities.append(
                    {
                        "entity_mention_id": mention_id,
                        "type": rs.attrib.get("type", ""),
                        "text": reconstruct_text(rs_tokens),
                        "lemma_text": " ".join(
                            tok.attrib.get("lemma") or token_text(tok) for tok in rs_w
                        ).strip(),
                        "chapter_id": chapter_id,
                        "sentence_id": sentence_id,
                        "paragraph_id": paragraph_id,
                        "token_ids": [xml_id(tok) for tok in rs_tokens if xml_id(tok)],
                        "page": page,
                    }
                )

    segments = build_segments(chapters, sentences)
    return {
        "chapters": chapters,
        "tokens": tokens,
        "sentences": sentences,
        "entities": entities,
        "segments": segments,
    }


def build_segments(chapters: list[dict[str, Any]], sentences: list[dict[str, Any]], size: int = 12) -> list[dict[str, Any]]:
    by_chapter: dict[str, list[dict[str, Any]]] = defaultdict(list)
    titles = {chapter["id"]: chapter["title"] for chapter in chapters}
    for sentence in sentences:
        by_chapter[sentence["chapter_id"]].append(sentence)

    segments: list[dict[str, Any]] = []
    for chapter in chapters:
        chapter_sentences = by_chapter[chapter["id"]]
        for index in range(0, len(chapter_sentences), size):
            chunk = chapter_sentences[index : index + size]
            segment_no = index // size + 1
            pages = sorted({item["page"] for item in chunk if item["page"]}, key=_page_sort_key)
            text = " ".join(item["text"] for item in chunk if item["text"]).strip()
            segments.append(
                {
                    "id": f"{chapter['id']}_S{segment_no:03d}",
                    "chapter_id": chapter["id"],
                    "chapter_title": titles.get(chapter["id"], ""),
                    "sentence_ids": [item["sentence_id"] for item in chunk],
                    "page_refs": pages,
                    "text": text,
                }
            )
    return segments


def _page_sort_key(page: str) -> tuple[int, str]:
    return (int(page), "") if page.isdigit() else (10_000, page)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(path: Path, title: str, segments: list[dict[str, Any]], latin: bool = False) -> None:
    lines = [f"# {cyr_to_lat(title) if latin else title}", ""]
    last_chapter = ""
    for segment in segments:
        chapter_title = cyr_to_lat(segment["chapter_title"]) if latin else segment["chapter_title"]
        text = cyr_to_lat(segment["text"]) if latin else segment["text"]
        if segment["chapter_id"] != last_chapter:
            lines.extend([f"## {chapter_title}", ""])
            last_chapter = segment["chapter_id"]
        pages = ", ".join(segment["page_refs"]) if segment["page_refs"] else "n/a"
        lines.extend([f"### {segment['id']} (str. {pages})", "", text, ""])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def stats(parsed: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    word_tokens = [tok for tok in parsed["tokens"] if tok["kind"] == "w"]
    lemma_counter = Counter(
        (tok["lemma"] or tok["form"]).lower()
        for tok in word_tokens
        if (tok["lemma"] or tok["form"]).lower() not in STOP_LEMMAS
    )
    pos_counter = Counter(tok["pos"] for tok in parsed["tokens"] if tok["pos"])
    entity_counter = Counter((ent["type"], ent["lemma_text"] or ent["text"]) for ent in parsed["entities"])

    words_by_sentence: dict[str, list[str]] = defaultdict(list)
    for tok in word_tokens:
        lemma = (tok["lemma"] or tok["form"]).lower()
        if lemma and lemma not in STOP_LEMMAS:
            words_by_sentence[tok["sentence_id"]].append(lemma)
    bigrams = Counter()
    for lemmas in words_by_sentence.values():
        bigrams.update(zip(lemmas, lemmas[1:]))

    return {
        "lemma_frequency": [
            {"lemma": lemma, "count": count} for lemma, count in lemma_counter.most_common(200)
        ],
        "pos_frequency": [{"pos": pos, "count": count} for pos, count in pos_counter.most_common()],
        "entity_frequency": [
            {"type": typ, "label": label, "count": count}
            for (typ, label), count in entity_counter.most_common(200)
        ],
        "top_collocations": [
            {"bigram": f"{left} {right}", "count": count}
            for (left, right), count in bigrams.most_common(200)
        ],
    }


def download_source(path: Path) -> None:
    if path.exists() and path.stat().st_size > 0:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    context = ssl._create_unverified_context()
    with urllib.request.urlopen(SOURCE_URL, context=context, timeout=60) as response:
        path.write_bytes(response.read())


def write_outputs(root: Path, parsed: dict[str, Any]) -> None:
    write_json(root / "data/index/chapters.json", parsed["chapters"])
    write_jsonl(root / "data/linguistic/tokens.jsonl", parsed["tokens"])
    write_jsonl(root / "data/linguistic/sentences.jsonl", parsed["sentences"])
    write_jsonl(root / "data/linguistic/entities.jsonl", parsed["entities"])
    write_jsonl(root / "data/reader/segments.cyr.jsonl", parsed["segments"])
    latin_segments = [{**segment, "text": cyr_to_lat(segment["text"]), "chapter_title": cyr_to_lat(segment["chapter_title"])} for segment in parsed["segments"]]
    write_jsonl(root / "data/reader/segments.lat.jsonl", latin_segments)
    write_markdown(root / "data/reader/ivkova-slava.cyr.md", "Ивкова слава", parsed["segments"])
    write_markdown(root / "data/reader/ivkova-slava.lat.md", "Ивкова слава", parsed["segments"], latin=True)

    overview = [
        "# Ивкова слава: agent overview",
        "",
        f"- Chapters: {len(parsed['chapters'])}",
        f"- Sentences: {len(parsed['sentences'])}",
        f"- Tokens: {len(parsed['tokens'])}",
        f"- Entity mentions: {len(parsed['entities'])}",
        "",
        "Use `data/reader/segments.cyr.jsonl` for grounded answers and `data/linguistic/` for POS, lemma, NER and NEL workflows.",
    ]
    (root / "data/index").mkdir(parents=True, exist_ok=True)
    (root / "data/index/work-overview.md").write_text("\n".join(overview) + "\n", encoding="utf-8")

    stat_rows = stats(parsed)
    write_csv(root / "data/stats/lemma-frequency.csv", stat_rows["lemma_frequency"], ["lemma", "count"])
    write_csv(root / "data/stats/pos-frequency.csv", stat_rows["pos_frequency"], ["pos", "count"])
    write_csv(root / "data/stats/entity-frequency.csv", stat_rows["entity_frequency"], ["type", "label", "count"])
    write_csv(root / "data/stats/top-collocations.csv", stat_rows["top_collocations"], ["bigram", "count"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--source", type=Path, default=None)
    args = parser.parse_args()

    root = args.root
    source = args.source or root / "source/SRP18950_StevanS_IvakovaSlava-L2.xml"
    download_source(source)
    parsed = parse_tei(source)
    write_outputs(root, parsed)
    print(
        f"Built pack: {len(parsed['chapters'])} chapters, "
        f"{len(parsed['sentences'])} sentences, {len(parsed['tokens'])} tokens, "
        f"{len(parsed['entities'])} entity mentions."
    )


if __name__ == "__main__":
    main()
