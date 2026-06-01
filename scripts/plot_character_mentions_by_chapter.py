from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.font_manager import FontProperties


ROLE_CHARACTER_KEYS = {
    "role-\u043f\u0440\u0435\u0434\u0441\u0435\u0434\u043d\u0438\u043a",
    "role-\u043f\u0440\u0438\u0441\u0435\u0434\u043d\u0438\u043a",
}

ALIAS_TO_CANONICAL = {
    "pers-\u043a\u0430\u043b\u0430\u0446": "pers-\u043a\u0430\u043b\u0447\u0430",
    "pers-\u0441\u0432\u0435\u0442\u0438\u0441\u043b\u0430\u0432\u0430": "pers-\u0441\u0432\u0435\u0442\u0438\u0441\u043b\u0430\u0432",
    "pers-\u0441\u0432\u0435\u0442\u043b\u0438\u0441\u043b\u0430\u0432": "pers-\u0441\u0432\u0435\u0442\u0438\u0441\u043b\u0430\u0432",
    "role-\u043f\u0440\u0438\u0441\u0435\u0434\u043d\u0438\u043a": "role-\u043f\u0440\u0435\u0434\u0441\u0435\u0434\u043d\u0438\u043a",
}

FALSE_PERSON_KEYS = {
    "pers-\u0431\u043e\u0436\u0430",
    "pers-\u043a\u0440\u0438\u0441\u0442\u0438\u0458\u0430\u043d\u0430",
    "pers-\u043c\u0430\u0440\u043a\u0430",
    "pers-\u043d\u0438\u043a\u043e\u043b\u0430",
    "pers-\u043f\u0430\u043d\u0442\u0435\u043b\u0435\u0458",
    "pers-\u0441\u0440\u0431\u0430",
    "pers-\u0445\u0430\u0458\u0434",
    "pers-\u0445\u043e",
}

SPECIAL_LABELS = {
    "role-\u043f\u0440\u0435\u0434\u0441\u0435\u0434\u043d\u0438\u043a": "\u043f\u0440\u0435\u0434\u0441\u0435\u0434\u043d\u0438\u043a",
}

CHAPTER_ORDER = [f"SRP18950_C{index}" for index in range(1, 6)]
CHAPTER_LABELS = ["Glava 1", "Glava 2", "Glava 3", "Glava 4", "Glava 5"]
TOP_N = 20


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_registry(path: Path) -> dict[str, dict]:
    return json.loads(path.read_text(encoding="utf-8"))["entities"]


def canonical_key(entity_key: str) -> str:
    return ALIAS_TO_CANONICAL.get(entity_key, entity_key)


def is_character_candidate(entity_key: str, entity: dict) -> bool:
    if entity_key in FALSE_PERSON_KEYS:
        return False
    return entity.get("type") == "PERS" or entity_key in ROLE_CHARACTER_KEYS


def build_mention_index(registry: dict[str, dict]) -> tuple[dict[str, str], dict[str, str]]:
    mention_to_entity: dict[str, str] = {}
    labels: dict[str, str] = {}

    for entity_key, entity in registry.items():
        if not is_character_candidate(entity_key, entity):
            continue
        key = canonical_key(entity_key)
        if key in FALSE_PERSON_KEYS:
            continue
        for mention_id in entity.get("mention_ids", []):
            mention_to_entity[mention_id] = key
        if key in SPECIAL_LABELS:
            labels[key] = SPECIAL_LABELS[key]
        elif key in registry:
            labels[key] = registry[key]["canonical_label"]
        else:
            labels[key] = entity.get("canonical_label", key)

    return mention_to_entity, labels


def count_mentions_by_chapter(
    mentions: list[dict], mention_to_entity: dict[str, str]
) -> dict[str, Counter[str]]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for mention in mentions:
        entity_key = mention_to_entity.get(mention.get("entity_mention_id", ""))
        chapter_id = mention.get("chapter_id")
        if entity_key and chapter_id:
            counts[entity_key][chapter_id] += 1
    return counts


def top_characters(counts: dict[str, Counter[str]], limit: int) -> list[str]:
    totals = Counter({entity_key: sum(chapter_counts.values()) for entity_key, chapter_counts in counts.items()})
    return [entity_key for entity_key, _ in totals.most_common(limit)]


def write_table(path: Path, counts: dict[str, Counter[str]], labels: dict[str, str], characters: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("character\ttotal\t" + "\t".join(CHAPTER_LABELS) + "\n")
        for entity_key in characters:
            values = [counts[entity_key][chapter_id] for chapter_id in CHAPTER_ORDER]
            handle.write(f"{labels[entity_key]}\t{sum(values)}\t" + "\t".join(str(value) for value in values) + "\n")


def draw_heatmap(
    path: Path,
    counts: dict[str, Counter[str]],
    labels: dict[str, str],
    characters: list[str],
    font: FontProperties,
) -> None:
    matrix = np.array(
        [[counts[entity_key][chapter_id] for chapter_id in CHAPTER_ORDER] for entity_key in characters],
        dtype=float,
    )
    totals = matrix.sum(axis=1)

    fig_height = max(8.5, 0.39 * len(characters) + 3.0)
    fig, ax = plt.subplots(figsize=(13.5, fig_height), facecolor="white")
    fig.subplots_adjust(left=0.22, right=0.92, top=0.88, bottom=0.10)

    image = ax.imshow(matrix, cmap="YlGnBu", aspect="auto")

    ax.set_xticks(range(len(CHAPTER_LABELS)), labels=CHAPTER_LABELS, fontproperties=font, fontsize=11)
    ax.set_yticks(
        range(len(characters)),
        labels=[f"{labels[entity_key]} ({int(total)})" for entity_key, total in zip(characters, totals)],
        fontproperties=font,
        fontsize=10.5,
    )
    ax.tick_params(axis="both", length=0, colors="#111827")

    max_value = matrix.max() if matrix.size else 0
    for row_index in range(matrix.shape[0]):
        for col_index in range(matrix.shape[1]):
            value = int(matrix[row_index, col_index])
            if value == 0:
                continue
            color = "white" if value >= max_value * 0.45 else "#111827"
            ax.text(
                col_index,
                row_index,
                str(value),
                ha="center",
                va="center",
                color=color,
                fontsize=9.5,
                fontproperties=font,
                fontweight="semibold",
            )

    ax.set_xticks(np.arange(-0.5, len(CHAPTER_LABELS), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(characters), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.6)
    ax.tick_params(which="minor", bottom=False, left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)

    colorbar = fig.colorbar(image, ax=ax, fraction=0.032, pad=0.025)
    colorbar.set_label("broj pomena", fontproperties=font, color="#475569")
    colorbar.ax.tick_params(colors="#475569")

    title = "Ivkova slava: broj pomena likova po glavama"
    subtitle = (
        "Redovi su naj\u010de\u0161\u0107e pomenuti likovi; broj u zagradi je ukupan broj pomena; "
        "\u0107elija pokazuje broj pomena u glavi."
    )
    footer = "UTF-8 provera: \u010d \u0107 \u0161 \u0111 \u017e | \u0402\u0452 \u040b\u045b \u0409\u0459 \u040a\u045a \u040f\u045f"
    fig.text(0.5, 0.965, title, ha="center", va="top", fontsize=19, color="#111827", fontproperties=font)
    fig.text(0.5, 0.925, subtitle, ha="center", va="top", fontsize=10.5, color="#475569", fontproperties=font)
    fig.text(0.5, 0.030, footer, ha="center", va="bottom", fontsize=9.2, color="#475569", fontproperties=font)
    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--top", type=int, default=TOP_N)
    args = parser.parse_args()

    root = args.root
    output_dir = root / "outputs"
    output_dir.mkdir(exist_ok=True)
    font = FontProperties(fname=font_manager.findfont("DejaVu Sans"))

    registry = load_registry(root / "data/nel/entity-registry.json")
    mentions = read_jsonl(root / "data/linguistic/entities.jsonl")
    mention_to_entity, labels = build_mention_index(registry)
    counts = count_mentions_by_chapter(mentions, mention_to_entity)
    characters = top_characters(counts, args.top)

    image_path = output_dir / "character_mentions_by_chapter_heatmap.png"
    table_path = output_dir / "character_mentions_by_chapter.tsv"
    draw_heatmap(image_path, counts, labels, characters, font)
    write_table(table_path, counts, labels, characters)

    print(f"characters={len(characters)}")
    print(image_path)
    print(table_path)


if __name__ == "__main__":
    main()
