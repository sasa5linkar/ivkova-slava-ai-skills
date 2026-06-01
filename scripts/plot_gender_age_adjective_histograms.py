from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.font_manager import FontProperties


CATEGORIES = {
    "female_young": {
        "title": "\u043c\u043b\u0430\u0434\u0435 \u0436\u0435\u043d\u0441\u043a\u0435 \u043e\u0441\u043e\u0431\u0435",
        "color": "#be185d",
        "anchors": {
            "\u0434\u0435\u0432\u043e\u0458\u043a\u0430",
            "\u0434\u0435\u0432\u043e\u0458\u0447\u0435",
            "\u0434\u0435\u0432\u043e\u0458\u0447\u0435\u043d\u0446\u0435",
            "\u0434\u0435\u0432\u043e\u0458\u0447\u0438\u0446\u0430",
            "\u043a\u0435\u0440\u043a\u0430",
            "\u043a\u045b\u0435\u0440",
            "\u045b\u0435\u0440\u043a\u0430",
            "\u043c\u0430\u0440\u0438\u0458\u043e\u043b\u0430",
            "\u043c\u0430\u0440\u0438\u0458\u043e\u043b\u043e",
            "\u0441\u0438\u043a\u0430",
            "\u0458\u043e\u043b\u0430",
            "\u0458\u043e\u043b\u0447\u0435",
        },
    },
    "female_old": {
        "title": "\u0441\u0442\u0430\u0440\u0438\u0458\u0435 \u0436\u0435\u043d\u0441\u043a\u0435 \u043e\u0441\u043e\u0431\u0435",
        "color": "#9333ea",
        "anchors": {
            "\u0431\u0430\u0431\u0430",
            "\u0434\u043e\u043c\u0430\u045b\u0438\u0446\u0430",
            "\u0433\u043e\u0441\u043f\u043e\u0458\u0430",
            "\u0433\u043e\u0441\u043f\u043e\u0452\u0430",
            "\u0436\u0435\u043d\u0430",
            "\u0436\u0435\u043d\u0438\u0446\u0430",
            "\u043a\u0435\u0432\u0430",
            "\u043d\u0430\u0447\u0435\u043b\u043d\u0438\u043a\u043e\u0432\u0438\u0446\u0430",
            "\u0443\u0434\u043e\u0432\u0438\u0446\u0430",
            "\u0432\u0435\u0442\u0435\u0440\u0438\u043d\u0430\u0440\u043a\u0430",
            "\u0446\u0430\u0458\u0430",
        },
    },
    "male_young": {
        "title": "\u043c\u043b\u0430\u0434\u0435 \u043c\u0443\u0448\u043a\u0435 \u043e\u0441\u043e\u0431\u0435",
        "color": "#2563eb",
        "anchors": {
            "\u0434\u0435\u0447\u0430\u043a",
            "\u0434\u0435\u0440\u0430\u043d",
            "\u043c\u0438\u0440\u043a\u043e",
            "\u043c\u043b\u0430\u0434\u0435\u043d\u0430\u0446",
            "\u043c\u043b\u0430\u0434\u043e\u0436\u0435\u045a\u0430",
            "\u043c\u043e\u043c\u0430\u043a",
            "\u0441\u0432\u0435\u0442\u0438\u0441\u043b\u0430\u0432",
            "\u0441\u0432\u0435\u0442\u0438\u0441\u043b\u0430\u0432\u0430",
            "\u0441\u0432\u0435\u0442\u043b\u0438\u0441\u043b\u0430\u0432",
            "\u0448\u0435\u0433\u0440\u0442",
            "\u0448\u0435\u0433\u0440\u0447\u0435",
        },
    },
    "male_old": {
        "title": "\u0441\u0442\u0430\u0440\u0438\u0458\u0435 \u043c\u0443\u0448\u043a\u0435 \u043e\u0441\u043e\u0431\u0435",
        "color": "#ea580c",
        "anchors": {
            "\u0433\u0430\u0437\u0434\u0430",
            "\u0434\u043e\u043c\u0430\u045b\u0438\u043d",
            "\u0438\u0432\u043a\u043e",
            "\u043a\u0430\u043b\u0447\u0430",
            "\u043a\u0443\u0440\u0458\u0430\u043a",
            "\u0441\u043c\u0443\u043a",
            "\u0441\u0442\u0430\u0440\u0430\u0446",
            "\u0441\u0442\u0430\u0440\u043e\u0458\u043a\u043e",
            "\u0443\u0434\u043e\u0432\u0430\u0446",
            "\u0447\u0430\u043f\u0430",
            "\u043f\u0440\u0435\u0434\u0441\u0435\u0434\u043d\u0438\u043a",
            "\u043f\u0440\u0438\u0441\u0435\u0434\u043d\u0438\u043a",
        },
    },
}

STOP_ADJECTIVES = {
    "",
    "\u0430",
    "\u0433",
    "\u0433-\u0452\u0430",
    "\u0433-\u0452\u0438\u0446\u0430",
    "\u0438\u0432\u043a\u043e\u0432",
    "\u043a\u0430\u043b\u0447\u0438\u043d",
    "\u043c\u0430\u0440\u0438\u0458\u043e\u043b\u0438\u043d",
    "\u043c\u043b\u0430\u0434",
    "\u043c\u043b\u0430\u0452\u0438",
    "\u0441\u0442\u0430\u0440",
    "\u0441\u0442\u0430\u0440\u0435\u0458\u0438",
    "\u043f\u043e\u0441\u0442\u0430\u0440",
    "\u0436\u0435\u043d\u0441\u043a\u0438",
    "\u043c\u0443\u0448\u043a\u0438",
    "\u045a\u0435\u0433",
    "\u043e\u0432\u0430\u0458",
    "\u0442\u0430\u0458",
    "\u0438\u0441\u0442\u0438",
    "\u0441\u0430\u043c",
    "\u0441\u0432\u0430\u043a\u0438",
    "\u043d\u0438\u0458\u0435\u0434\u0430\u043d",
    "\u043f\u0440\u0432\u0438",
    "\u0434\u0440\u0443\u0433\u0438",
    "\u0442\u0440\u0435\u045b\u0438",
    "\u0458\u0443\u0447\u0435\u0440\u0430\u0448\u045a\u0438",
    "\u0441\u0430\u0433\u0430\u0448\u045a\u0438",
    "\u0431\u0435\u0433\u0435\u043d\u0438\u0441\u0430\u0458\u0430",
    "\u0431\u0435\u043e\u0448\u0435",
    "\u0431\u0438\u0434\u043d\u0435",
    "\u0431\u0443\u045b\u043c\u0435\u045f\u0438\u0458\u0441\u043a\u0438",
    "\u0434\u0432\u0435\u0441\u0442\u0435",
    "\u0434\u043e\u0448\u043b\u0430",
    "\u0438\u0437\u0432\u043e\u043b'\u0442\u0435",
    "\u043e\u0434\u0440\u0435\u0452\u0435\u043d\u043e\u043c",
    "\u043f\u0438\u0458\u0430",
    "\u043f\u043e\u0431\u0435\u0436\u0435",
    "\u0441\u0432\u0438\u043b\u0435\u043d",
    "\u0441\u043b\u0443\u0448\u0430",
    "\u0441\u0442\u0430\u0440\u0430\u0442\u0435\u0459\u0441\u043a\u0438",
    "\u0442\u0440\u0447\u0435",
    "\u0443\u0434\u043e\u0432\u0438\u0447\u043a\u0438",
    "\u0444\u0438\u043b\u045f\u0430\u043d\u0430",
}

ORDER = ["female_young", "female_old", "male_young", "male_old"]
TOP_N = 10
WINDOW = 4


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def token_terms(token: dict) -> set[str]:
    return {
        (token.get("lemma") or "").casefold(),
        (token.get("form") or "").casefold(),
    }


def clean_adjective(token: dict) -> str:
    value = (token.get("lemma") or token.get("form") or "").strip().casefold()
    return value


def collect_adjectives(tokens: list[dict]) -> tuple[dict[str, Counter[str]], dict[tuple[str, str], list[str]]]:
    by_sentence: dict[str, list[dict]] = defaultdict(list)
    for token in tokens:
        by_sentence[token["sentence_id"]].append(token)

    counts: dict[str, Counter[str]] = {category: Counter() for category in CATEGORIES}
    examples: dict[tuple[str, str], list[str]] = defaultdict(list)

    for sentence_id, sentence_tokens in by_sentence.items():
        for category, config in CATEGORIES.items():
            anchors = config["anchors"]
            found: dict[str, str] = {}
            anchor_forms: list[str] = []
            for index, token in enumerate(sentence_tokens):
                if not (token_terms(token) & anchors):
                    continue
                anchor_forms.append(token.get("form") or token.get("lemma") or "")
                start = max(0, index - WINDOW)
                end = min(len(sentence_tokens), index + WINDOW + 1)
                for neighbor in sentence_tokens[start:end]:
                    if neighbor.get("pos") != "ADJ":
                        continue
                    adjective = clean_adjective(neighbor)
                    if adjective in STOP_ADJECTIVES:
                        continue
                    found.setdefault(adjective, neighbor.get("form") or adjective)

            for adjective in found:
                counts[category][adjective] += 1
                key = (category, adjective)
                if len(examples[key]) < 5:
                    examples[key].append(f"{sentence_id}:{', '.join(anchor_forms[:3])}")

    return counts, examples


def write_table(path: Path, counts: dict[str, Counter[str]], examples: dict[tuple[str, str], list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("category\tadjective\tcount\texamples\n")
        for category in ORDER:
            for adjective, count in counts[category].most_common():
                handle.write(
                    f"{CATEGORIES[category]['title']}\t{adjective}\t{count}\t"
                    f"{'; '.join(examples[(category, adjective)])}\n"
                )


def plot_histograms(path: Path, counts: dict[str, Counter[str]], font: FontProperties) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(17, 10), facecolor="white")
    fig.subplots_adjust(left=0.08, right=0.985, top=0.86, bottom=0.12, wspace=0.22, hspace=0.42)

    for ax, category in zip(axes.flat, ORDER):
        config = CATEGORIES[category]
        items = counts[category].most_common(TOP_N)
        labels = [adjective for adjective, _ in items][::-1]
        values = [count for _, count in items][::-1]
        ax.barh(labels, values, color=config["color"], alpha=0.88)
        ax.set_title(config["title"], fontproperties=font, fontsize=15, color="#111827", pad=10)
        ax.set_xlabel("broj re\u010deni\u010dnih konteksta", fontproperties=font, fontsize=10, color="#475569")
        ax.tick_params(axis="x", colors="#475569")
        ax.tick_params(axis="y", labelsize=11, colors="#111827")
        for tick in ax.get_yticklabels():
            tick.set_fontproperties(font)
        ax.grid(axis="x", color="#cbd5e1", linewidth=0.8, alpha=0.55)
        ax.set_axisbelow(True)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#cbd5e1")
        ax.spines["bottom"].set_color("#cbd5e1")
        if values:
            ax.set_xlim(0, max(values) * 1.22)
            for value, label in zip(values, labels):
                ax.text(
                    value + max(values) * 0.03,
                    label,
                    str(value),
                    va="center",
                    fontsize=9.5,
                    color="#475569",
                    fontproperties=font,
                )
        else:
            ax.text(0.5, 0.5, "nema dovoljno podataka", ha="center", va="center", fontproperties=font)

    title = "Ivkova slava: pridevi uz mlade/starije \u017eenske i mu\u0161ke osobe"
    subtitle = (
        "Heuristi\u010dki pregled: broje se pridevi u blizini oznaka za osobu; "
        "same oznake star/mlad su izostavljene iz stubaca."
    )
    footer = "UTF-8 provera: \u010d \u0107 \u0161 \u0111 \u017e | \u0402\u0452 \u040b\u045b \u0409\u0459 \u040a\u045a \u040f\u045f"
    fig.text(0.5, 0.965, title, ha="center", va="top", fontsize=19, color="#111827", fontproperties=font)
    fig.text(0.5, 0.925, subtitle, ha="center", va="top", fontsize=10.5, color="#475569", fontproperties=font)
    fig.text(0.5, 0.035, footer, ha="center", va="bottom", fontsize=9.2, color="#475569", fontproperties=font)
    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()

    root = args.root
    output_dir = root / "outputs"
    output_dir.mkdir(exist_ok=True)
    font = FontProperties(fname=font_manager.findfont("DejaVu Sans"))

    tokens = read_jsonl(root / "data/linguistic/tokens.jsonl")
    counts, examples = collect_adjectives(tokens)
    image_path = output_dir / "gender_age_adjective_histograms.png"
    table_path = output_dir / "gender_age_adjective_histograms.tsv"
    plot_histograms(image_path, counts, font)
    write_table(table_path, counts, examples)

    for category in ORDER:
        top = ", ".join(f"{adj}:{count}" for adj, count in counts[category].most_common(5))
        print(f"{category}: {top.encode('unicode_escape').decode('ascii')}")
    print(image_path)
    print(table_path)


if __name__ == "__main__":
    main()
