from __future__ import annotations

import argparse
import itertools
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib import font_manager
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
import matplotlib.patheffects as path_effects


PALETTE = [
    "#2563eb",
    "#ea580c",
    "#16a34a",
    "#9333ea",
    "#dc2626",
    "#0891b2",
    "#ca8a04",
    "#be185d",
]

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

MODE_CONFIG = {
    "sentence": {
        "group_field": "sentence_id",
        "min_weight": 2,
        "max_edges": 44,
        "output": "character_cooccurrence_sentence.png",
        "edges_output": "character_cooccurrence_sentence_edges.tsv",
        "title": "Ivkova slava: mre\u017ea likova u istoj re\u010denici",
        "subtitle": (
            "Veza zna\u010di da su dva lika pomenuta u istoj re\u010denici; "
            "debljina linije pokazuje broj takvih re\u010denica."
        ),
    },
    "paragraph": {
        "group_field": "paragraph_id",
        "min_weight": 3,
        "max_edges": 56,
        "output": "character_cooccurrence_paragraph.png",
        "edges_output": "character_cooccurrence_paragraph_edges.tsv",
        "title": "Ivkova slava: mre\u017ea likova u istom paragrafu",
        "subtitle": (
            "Veza zna\u010di da su dva lika pomenuta u istom paragrafu; "
            "debljina linije pokazuje broj takvih paragrafa."
        ),
    },
}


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


def build_mention_index(registry: dict[str, dict]) -> dict[str, str]:
    mention_to_entity: dict[str, str] = {}
    for entity_key, entity in registry.items():
        if not is_character_candidate(entity_key, entity):
            continue
        key = canonical_key(entity_key)
        if key in FALSE_PERSON_KEYS:
            continue
        for mention_id in entity.get("mention_ids", []):
            mention_to_entity[mention_id] = key
    return mention_to_entity


def build_node_labels(registry: dict[str, dict], mention_to_entity: dict[str, str]) -> dict[str, str]:
    labels: dict[str, str] = {}
    for entity_key in sorted(set(mention_to_entity.values())):
        if entity_key in SPECIAL_LABELS:
            labels[entity_key] = SPECIAL_LABELS[entity_key]
        elif entity_key in registry:
            labels[entity_key] = registry[entity_key]["canonical_label"]
        else:
            labels[entity_key] = entity_key
    return labels


def collect_groups(mentions: list[dict], mention_to_entity: dict[str, str], group_field: str) -> dict[str, set[str]]:
    groups: dict[str, set[str]] = defaultdict(set)
    for mention in mentions:
        entity_key = mention_to_entity.get(mention.get("entity_mention_id", ""))
        group_id = mention.get(group_field)
        if entity_key and group_id:
            groups[group_id].add(entity_key)
    return groups


def build_edges(groups: dict[str, set[str]]) -> Counter[tuple[str, str]]:
    counts: Counter[tuple[str, str]] = Counter()
    for entities in groups.values():
        if len(entities) < 2:
            continue
        for left, right in itertools.combinations(sorted(entities), 2):
            counts[(left, right)] += 1
    return counts


def build_graph(
    edges: Counter[tuple[str, str]],
    labels: dict[str, str],
    node_mentions: Counter[str],
    *,
    min_weight: int,
    max_edges: int,
) -> nx.Graph:
    graph = nx.Graph()
    selected_edges = [(pair, weight) for pair, weight in edges.most_common() if weight >= min_weight][:max_edges]
    for (left, right), weight in selected_edges:
        for node in (left, right):
            graph.add_node(node, label=labels[node], mentions=node_mentions[node])
        graph.add_edge(left, right, weight=weight)
    return graph


def count_mentions(mention_to_entity: dict[str, str]) -> Counter[str]:
    return Counter(mention_to_entity.values())


def layout_graph(graph: nx.Graph) -> dict[str, tuple[float, float]]:
    if graph.number_of_nodes() == 0:
        return {}
    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    component_data: list[dict] = []

    for index, component in enumerate(components):
        sub = graph.subgraph(component)
        if len(sub) == 1:
            node = next(iter(sub.nodes))
            local = {node: (0.0, 0.0)}
        elif len(sub) == 2:
            nodes = sorted(sub.nodes, key=lambda node: graph.nodes[node]["label"].casefold())
            local = {nodes[0]: (-0.45, 0.0), nodes[1]: (0.45, 0.0)}
        else:
            raw = nx.spring_layout(
                sub,
                seed=217 + index,
                k=0.85 / math.sqrt(max(1, len(sub))),
                iterations=1400,
                weight="weight",
                scale=1.0,
            )
            local = normalize_local_layout({node: (float(x), float(y)) for node, (x, y) in raw.items()})

        scale = 0.070 + 0.070 * math.sqrt(len(sub))
        radius = scale * 0.72
        if index == 0:
            center = [0.0, 0.0]
        else:
            angle = index * 2.399963229728653
            distance = 0.20 + 0.08 * math.sqrt(index)
            center = [math.cos(angle) * distance, math.sin(angle) * distance]
        component_data.append({"local": local, "scale": scale, "radius": radius, "center": center})

    resolve_component_overlaps(component_data)

    positions: dict[str, tuple[float, float]] = {}
    for data in component_data:
        cx, cy = data["center"]
        scale = data["scale"]
        for node, (x, y) in data["local"].items():
            positions[node] = (cx + x * scale, cy + y * scale)

    return normalize_to_unit_box(positions)


def normalize_local_layout(positions: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    xs = [coord[0] for coord in positions.values()]
    ys = [coord[1] for coord in positions.values()]
    center_x = (min(xs) + max(xs)) / 2
    center_y = (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys), 0.01)
    return {node: ((x - center_x) / span * 2, (y - center_y) / span * 2) for node, (x, y) in positions.items()}


def resolve_component_overlaps(component_data: list[dict]) -> None:
    for _ in range(500):
        moved = False
        for i, left in enumerate(component_data):
            for right in component_data[i + 1 :]:
                dx = right["center"][0] - left["center"][0]
                dy = right["center"][1] - left["center"][1]
                distance = math.hypot(dx, dy)
                min_distance = left["radius"] + right["radius"] + 0.018
                if distance >= min_distance:
                    continue
                moved = True
                if distance < 0.001:
                    angle = (i + 1) * 2.17
                    dx, dy = math.cos(angle), math.sin(angle)
                    distance = 1.0
                push = (min_distance - distance) * 0.50
                nx_ = dx / distance
                ny_ = dy / distance
                left["center"][0] -= nx_ * push
                left["center"][1] -= ny_ * push
                right["center"][0] += nx_ * push
                right["center"][1] += ny_ * push

        for data in component_data:
            data["center"][0] *= 0.990
            data["center"][1] *= 0.990

        if not moved:
            break


def normalize_to_unit_box(positions: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    xs = [coord[0] for coord in positions.values()]
    ys = [coord[1] for coord in positions.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    width = max(max_x - min_x, 0.01)
    height = max(max_y - min_y, 0.01)
    return {
        node: (0.06 + ((x - min_x) / width) * 0.88, 0.08 + ((y - min_y) / height) * 0.84)
        for node, (x, y) in positions.items()
    }


def community_colors(graph: nx.Graph) -> dict[str, str]:
    if graph.number_of_nodes() == 0:
        return {}
    communities = list(nx.community.greedy_modularity_communities(graph, weight="weight"))
    colors: dict[str, str] = {}
    for idx, community in enumerate(sorted(communities, key=len, reverse=True)):
        for node in community:
            colors[node] = PALETTE[idx % len(PALETTE)]
    return colors


def node_font_sizes(graph: nx.Graph) -> dict[str, float]:
    max_mentions = max((data["mentions"] for _, data in graph.nodes(data=True)), default=1)
    sizes: dict[str, float] = {}
    for node, data in graph.nodes(data=True):
        sizes[node] = 9.0 + 11.5 * (math.log1p(data["mentions"]) / math.log1p(max_mentions)) ** 1.15
    return sizes


def relax_label_positions(
    graph: nx.Graph,
    positions: dict[str, tuple[float, float]],
    font_sizes: dict[str, float],
) -> dict[str, tuple[float, float]]:
    labels = {node: [x, y] for node, (x, y) in positions.items()}
    anchors = {node: [x, y] for node, (x, y) in positions.items()}
    nodes = list(labels)

    def box(node: str) -> tuple[float, float, float, float]:
        label = graph.nodes[node]["label"]
        x, y = labels[node]
        font_scale = font_sizes[node] / 10.0
        width = (0.011 * len(label) + 0.025) * font_scale
        height = 0.040 * font_scale
        return x - width / 2, x + width / 2, y - height / 2, y + height / 2

    for _ in range(300):
        moved = False
        for i, left in enumerate(nodes):
            lx1, lx2, ly1, ly2 = box(left)
            for right in nodes[i + 1 :]:
                rx1, rx2, ry1, ry2 = box(right)
                overlap_x = min(lx2, rx2) - max(lx1, rx1)
                overlap_y = min(ly2, ry2) - max(ly1, ry1)
                if overlap_x <= 0 or overlap_y <= 0:
                    continue
                moved = True
                dx = labels[left][0] - labels[right][0]
                dy = labels[left][1] - labels[right][1]
                norm = math.hypot(dx, dy) or 1.0
                push = min(0.012, max(overlap_x, overlap_y) * 0.05)
                labels[left][0] += dx / norm * push
                labels[left][1] += dy / norm * push
                labels[right][0] -= dx / norm * push
                labels[right][1] -= dy / norm * push

        for node in nodes:
            labels[node][0] += (anchors[node][0] - labels[node][0]) * 0.006
            labels[node][1] += (anchors[node][1] - labels[node][1]) * 0.006
            labels[node][0] = min(0.975, max(0.025, labels[node][0]))
            labels[node][1] = min(0.960, max(0.040, labels[node][1]))

        if not moved:
            break

    return {node: (coord[0], coord[1]) for node, coord in labels.items()}


def draw_graph(graph: nx.Graph, output: Path, title: str, subtitle: str, font: FontProperties) -> None:
    bg = "#ffffff"
    fg = "#111827"
    muted = "#475569"
    edge_color = "#64748b"

    fig, ax = plt.subplots(figsize=(17, 11), facecolor=bg)
    fig.subplots_adjust(left=0.035, right=0.985, top=0.895, bottom=0.130)
    ax.set_facecolor(bg)
    ax.axis("off")

    positions = layout_graph(graph)
    font_sizes = node_font_sizes(graph)
    label_positions = relax_label_positions(graph, positions, font_sizes)
    colors = community_colors(graph)
    max_weight = max((data["weight"] for _, _, data in graph.edges(data=True)), default=1)
    min_weight = min((data["weight"] for _, _, data in graph.edges(data=True)), default=1)

    def weight_norm(weight: int) -> float:
        if max_weight == min_weight:
            return 1.0
        return (weight - min_weight) / (max_weight - min_weight)

    for left, right, data in sorted(graph.edges(data=True), key=lambda edge: edge[2]["weight"]):
        x1, y1 = label_positions[left]
        x2, y2 = label_positions[right]
        norm = weight_norm(data["weight"])
        line_width = 1.05 + 7.8 * (norm**1.25)
        alpha = 0.30 + 0.58 * norm
        ax.plot([x1, x2], [y1, y2], color=edge_color, linewidth=line_width, alpha=alpha, zorder=1)

    for node, (x, y) in sorted(label_positions.items(), key=lambda item: font_sizes[item[0]]):
        text = ax.text(
            x,
            y,
            graph.nodes[node]["label"],
            ha="center",
            va="center",
            fontsize=font_sizes[node],
            color=colors.get(node, PALETTE[0]),
            fontweight="semibold",
            fontproperties=font,
            zorder=3,
        )
        text.set_path_effects([path_effects.withStroke(linewidth=5.0, foreground="white", alpha=0.98)])

    fig.text(0.5, 0.975, title, ha="center", va="top", fontsize=18, color=fg, fontproperties=font)
    fig.text(0.5, 0.935, subtitle, ha="center", va="top", fontsize=10.8, color=muted, fontproperties=font)
    fig.text(
        0.5,
        0.020,
        "Veli\u010dina imena = broj pominjanja lika; boja = automatska grupa u mre\u017ei; UTF-8: \u010d \u0107 \u0161 \u0111 \u017e | \u0402\u0452 \u040b\u045b \u0409\u0459 \u040a\u045a \u040f\u045f",
        ha="center",
        va="bottom",
        fontsize=9.2,
        color=muted,
        fontproperties=font,
    )
    fig.legend(
        handles=[
            Line2D([0], [0], color=edge_color, linewidth=1.5, alpha=0.40, label="slabija veza"),
            Line2D([0], [0], color=edge_color, linewidth=7.5, alpha=0.88, label="ja\u010da veza"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.5, 0.050),
        ncol=2,
        frameon=False,
        prop=font,
        handlelength=2.6,
        columnspacing=2.0,
    )

    xs = [coord[0] for coord in label_positions.values()]
    ys = [coord[1] for coord in label_positions.values()]
    x_pad = max((max(xs) - min(xs)) * 0.10, 0.06)
    y_pad = max((max(ys) - min(ys)) * 0.12, 0.06)
    ax.set_xlim(min(xs) - x_pad, max(xs) + x_pad)
    ax.set_ylim(min(ys) - y_pad, max(ys) + y_pad)

    fig.savefig(output, dpi=220, bbox_inches="tight", facecolor=bg)
    plt.close(fig)


def write_edges(path: Path, graph: nx.Graph) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("source\ttarget\tweight\tsource_mentions\ttarget_mentions\n")
        for left, right, data in sorted(graph.edges(data=True), key=lambda edge: -edge[2]["weight"]):
            handle.write(
                f"{graph.nodes[left]['label']}\t{graph.nodes[right]['label']}\t{data['weight']}\t"
                f"{graph.nodes[left]['mentions']}\t{graph.nodes[right]['mentions']}\n"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()

    root = args.root
    output_dir = root / "outputs"
    output_dir.mkdir(exist_ok=True)
    font = FontProperties(fname=font_manager.findfont("DejaVu Sans"))

    registry = load_registry(root / "data/nel/entity-registry.json")
    mentions = read_jsonl(root / "data/linguistic/entities.jsonl")
    mention_to_entity = build_mention_index(registry)
    labels = build_node_labels(registry, mention_to_entity)
    node_mentions = count_mentions(mention_to_entity)

    print(f"character_candidates={len(labels)} mentions={sum(node_mentions.values())}")
    for mode, config in MODE_CONFIG.items():
        groups = collect_groups(mentions, mention_to_entity, config["group_field"])
        edges = build_edges(groups)
        graph = build_graph(
            edges,
            labels,
            node_mentions,
            min_weight=config["min_weight"],
            max_edges=config["max_edges"],
        )
        image_path = output_dir / config["output"]
        table_path = output_dir / config["edges_output"]
        draw_graph(graph, image_path, config["title"], config["subtitle"], font)
        write_edges(table_path, graph)
        print(
            f"{mode}: nodes={graph.number_of_nodes()} edges={graph.number_of_edges()} "
            f"min_weight={config['min_weight']}"
        )
        print(image_path)
        print(table_path)


if __name__ == "__main__":
    main()
