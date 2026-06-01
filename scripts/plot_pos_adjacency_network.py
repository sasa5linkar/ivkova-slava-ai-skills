from __future__ import annotations

import argparse
import json
import math
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
from matplotlib import font_manager
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import matplotlib.patheffects as path_effects


POS_KEEP = {"NOUN", "VERB", "ADJ", "ADP"}
POS_LABELS = {
    "NOUN": "imenica",
    "VERB": "glagol",
    "ADJ": "pridev",
    "ADP": "predlog",
}
COLORS = {
    "NOUN": "#2563eb",
    "VERB": "#ea580c",
    "ADJ": "#16a34a",
    "ADP": "#9333ea",
}
LIGHT_BG = "#f8fafc"
DARK_BG = "#111827"
BAD_LEMMAS = {"", "-", "\u2014", "\u201c", "\u201d", "\u201e", "...", "a", "e", "o", "\u0430", "\u0435", "\u043e"}


def clean_label(text: str) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    return text[:30]


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_edges(tokens: list[dict]) -> tuple[list[tuple[str, str, int]], dict[str, str], Counter[str]]:
    node_pos_votes: dict[str, Counter[str]] = defaultdict(Counter)
    node_freq: Counter[str] = Counter()
    edge_counts: Counter[tuple[str, str]] = Counter()

    by_sentence: dict[str, list[dict]] = defaultdict(list)
    for row in tokens:
        by_sentence[row["sentence_id"]].append(row)

    for toks in by_sentence.values():
        for token in toks:
            pos = token.get("pos")
            lemma = clean_label(token.get("lemma") or token.get("form") or "")
            if pos in POS_KEEP and lemma.lower() not in BAD_LEMMAS:
                node_pos_votes[lemma][pos] += 1
                node_freq[lemma] += 1

        for left_token, right_token in zip(toks, toks[1:]):
            left_pos = left_token.get("pos")
            right_pos = right_token.get("pos")
            if left_pos not in POS_KEEP or right_pos not in POS_KEEP:
                continue
            left = clean_label(left_token.get("lemma") or left_token.get("form") or "")
            right = clean_label(right_token.get("lemma") or right_token.get("form") or "")
            if left.lower() in BAD_LEMMAS or right.lower() in BAD_LEMMAS or left == right:
                continue
            a, b = sorted((left, right), key=str.casefold)
            edge_counts[(a, b)] += 1

    node_pos = {node: votes.most_common(1)[0][0] for node, votes in node_pos_votes.items()}
    selected = select_balanced_edges(edge_counts, node_pos)
    return selected, node_pos, node_freq


def select_balanced_edges(edge_counts: Counter[tuple[str, str]], node_pos: dict[str, str]) -> list[tuple[str, str, int]]:
    limits = {
        ("ADP", "NOUN"): 14,
        ("ADJ", "NOUN"): 14,
        ("NOUN", "VERB"): 12,
        ("ADP", "VERB"): 8,
        ("ADJ", "VERB"): 6,
        ("ADJ", "ADP"): 4,
        ("NOUN", "NOUN"): 4,
        ("VERB", "VERB"): 4,
    }
    selected: list[tuple[str, str, int]] = []
    type_counts: Counter[tuple[str, str]] = Counter()
    node_degree: Counter[str] = Counter()

    for (a, b), weight in edge_counts.most_common():
        if weight < 3:
            break
        pair_type = tuple(sorted((node_pos.get(a, ""), node_pos.get(b, ""))))
        if pair_type not in limits:
            continue
        if type_counts[pair_type] >= limits[pair_type]:
            continue
        if node_degree[a] >= 8 or node_degree[b] >= 8:
            continue
        selected.append((a, b, weight))
        type_counts[pair_type] += 1
        node_degree[a] += 1
        node_degree[b] += 1
        if len(selected) >= 52:
            break

    return selected


def build_graph(edges: list[tuple[str, str, int]], node_pos: dict[str, str], node_freq: Counter[str]) -> nx.Graph:
    graph = nx.Graph()
    for a, b, weight in edges:
        for node in (a, b):
            graph.add_node(node, pos=node_pos[node], freq=node_freq[node])
        graph.add_edge(a, b, weight=weight)
    return graph


def ordered_columns(graph: nx.Graph) -> dict[str, list[str]]:
    columns = {
        pos: sorted(
            [node for node, data in graph.nodes(data=True) if data["pos"] == pos],
            key=lambda node: (-graph.degree(node, weight="weight"), node.casefold()),
        )
        for pos in ["ADP", "VERB", "ADJ", "NOUN"]
    }
    y_positions = {
        node: 1.0 - (idx + 1) / (len(nodes) + 1)
        for nodes in columns.values()
        for idx, node in enumerate(nodes)
    }

    for _ in range(8):
        for pos, nodes in columns.items():
            def barycenter(node: str) -> tuple[float, str]:
                neighbors = list(graph.neighbors(node))
                if not neighbors:
                    return y_positions.get(node, 0.5), node.casefold()
                weights = [graph[node][neighbor]["weight"] for neighbor in neighbors]
                total = sum(weights)
                value = sum(y_positions.get(neighbor, 0.5) * weight for neighbor, weight in zip(neighbors, weights)) / total
                return value, node.casefold()

            columns[pos] = sorted(nodes, key=barycenter, reverse=True)
            for idx, node in enumerate(columns[pos]):
                y_positions[node] = 1.0 - (idx + 1) / (len(columns[pos]) + 1)

    return columns


def draw_lane_graph(
    graph: nx.Graph,
    output: Path,
    font: FontProperties,
    *,
    dark: bool = False,
) -> None:
    bg = DARK_BG if dark else LIGHT_BG
    fg = "#f9fafb" if dark else "#111827"
    muted = "#cbd5e1" if dark else "#475569"
    edge_base = "#94a3b8" if dark else "#64748b"

    columns = ordered_columns(graph)
    x_lanes_for_pos = {
        "ADP": [0.08],
        "VERB": [0.32],
        "ADJ": [0.55],
        "NOUN": [0.78, 0.93] if len(columns["NOUN"]) > 18 else [0.86],
    }
    node_xy: dict[str, tuple[float, float]] = {}
    for pos, nodes in columns.items():
        lanes = x_lanes_for_pos[pos]
        for lane_index, x in enumerate(lanes):
            lane_nodes = nodes[lane_index::len(lanes)]
            for idx, node in enumerate(lane_nodes):
                y = 0.94 - idx * (0.86 / max(1, len(lane_nodes) - 1)) if len(lane_nodes) > 1 else 0.5
                node_xy[node] = (x, y)

    fig, ax = plt.subplots(figsize=(23, 16), facecolor=bg)
    ax.set_facecolor(bg)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    max_weight = max((data["weight"] for _, _, data in graph.edges(data=True)), default=1)
    for left, right, data in sorted(graph.edges(data=True), key=lambda item: item[2]["weight"]):
        x1, y1 = node_xy[left]
        x2, y2 = node_xy[right]
        rad = 0.12 if y2 >= y1 else -0.12
        width = 0.8 + 5.2 * math.log1p(data["weight"]) / math.log1p(max_weight)
        alpha = 0.20 + 0.42 * data["weight"] / max_weight
        patch = FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            connectionstyle=f"arc3,rad={rad}",
            arrowstyle="-",
            linewidth=width,
            color=edge_base,
            alpha=alpha,
            zorder=1,
        )
        ax.add_patch(patch)

    for pos, lanes in x_lanes_for_pos.items():
        x = sum(lanes) / len(lanes)
        ax.text(
            x,
            0.985,
            f"{POS_LABELS[pos]} ({pos})",
            ha="center",
            va="top",
            fontsize=15,
            color=fg,
            fontproperties=font,
            weight="bold",
        )

    for node, (x, y) in node_xy.items():
        node_pos = graph.nodes[node]["pos"]
        color = COLORS[node_pos]
        text_color = "white"
        ax.text(
            x,
            y,
            node,
            ha="center",
            va="center",
            fontsize=13,
            color=text_color,
            fontproperties=font,
            weight="bold",
            bbox={
                "boxstyle": "round,pad=0.32,rounding_size=0.14",
                "facecolor": color,
                "edgecolor": "#ffffff",
                "linewidth": 1.2,
                "alpha": 0.96,
            },
            zorder=3,
        )

    title = "Ivkova slava: mre\u017ea direktno susednih re\u010di"
    subtitle = "\u010cvorovi su imenice, glagoli, pridevi i predlozi; veza zna\u010di susedne tokene, a debljina linije u\u010destalost."
    footer = "UTF-8 provera: \u010d \u0107 \u0161 \u0111 \u017e | \u0402\u0452 \u040b\u045b \u0409\u0459 \u040a\u045a \u040f\u045f"
    ax.text(0.5, 1.045, title, ha="center", va="bottom", fontsize=25, color=fg, fontproperties=font, weight="bold")
    ax.text(0.5, 1.012, subtitle, ha="center", va="bottom", fontsize=13, color=muted, fontproperties=font)
    ax.text(0.5, -0.035, footer, ha="center", va="top", fontsize=11, color=muted, fontproperties=font)

    fig.savefig(output, dpi=180, bbox_inches="tight", facecolor=bg)
    plt.close(fig)


def draw_component_graph(graph: nx.Graph, output: Path, font: FontProperties) -> None:
    fig, ax = plt.subplots(figsize=(18, 13), facecolor=LIGHT_BG)
    ax.set_facecolor(LIGHT_BG)
    ax.axis("off")

    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    packed_pos: dict[str, tuple[float, float]] = {}
    centers = [
        (0.50, 0.56),
        (0.20, 0.76),
        (0.78, 0.78),
        (0.20, 0.32),
        (0.78, 0.32),
        (0.50, 0.18),
    ]
    scales = [0.26, 0.16, 0.16, 0.16, 0.16, 0.13]
    for idx, comp in enumerate(components[: len(centers)]):
        sub = graph.subgraph(comp)
        local = nx.spring_layout(sub, seed=31 + idx, k=1.8, iterations=250, weight="weight")
        xs = [value[0] for value in local.values()]
        ys = [value[1] for value in local.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        span = max(max_x - min_x, max_y - min_y, 0.01)
        cx, cy = centers[idx]
        scale = scales[idx]
        for node, (x, y) in local.items():
            packed_pos[node] = (cx + ((x - min_x) / span - 0.5) * scale * 2, cy + ((y - min_y) / span - 0.5) * scale * 2)

    max_weight = max((data["weight"] for _, _, data in graph.edges(data=True)), default=1)
    for left, right, data in graph.edges(data=True):
        if left not in packed_pos or right not in packed_pos:
            continue
        x1, y1 = packed_pos[left]
        x2, y2 = packed_pos[right]
        width = 0.8 + 5.2 * math.log1p(data["weight"]) / math.log1p(max_weight)
        ax.plot([x1, x2], [y1, y2], color="#64748b", alpha=0.42, linewidth=width, zorder=1)

    for node, (x, y) in packed_pos.items():
        node_pos = graph.nodes[node]["pos"]
        ax.text(
            x,
            y,
            node,
            ha="center",
            va="center",
            fontsize=12,
            color="white",
            fontproperties=font,
            weight="bold",
            bbox={
                "boxstyle": "round,pad=0.29,rounding_size=0.13",
                "facecolor": COLORS[node_pos],
                "edgecolor": "#ffffff",
                "linewidth": 1.1,
                "alpha": 0.95,
            },
            zorder=3,
        )

    ax.text(
        0.5,
        1.02,
        "Ivkova slava: mre\u017ea susednih lema",
        ha="center",
        va="bottom",
        fontsize=24,
        color="#111827",
        fontproperties=font,
        weight="bold",
    )
    ax.text(
        0.5,
        0.985,
        "Varijanta sa odvojenim komponentama; srpski karakteri: \u010d\u0107\u0161\u0111\u017e \u0402\u0452\u040b\u045b\u0409\u0459\u040a\u045a\u040f\u045f",
        ha="center",
        va="bottom",
        fontsize=12,
        color="#475569",
        fontproperties=font,
    )
    fig.savefig(output, dpi=180, bbox_inches="tight", facecolor=LIGHT_BG)
    plt.close(fig)


def draw_organic_cluster_graph(graph: nx.Graph, output: Path, font: FontProperties) -> None:
    bg = "#ffffff"
    fg = "#111827"
    muted = "#475569"
    edge_color = "#64748b"

    fig, ax = plt.subplots(figsize=(18, 12), facecolor=bg)
    fig.subplots_adjust(left=0.035, right=0.985, top=0.905, bottom=0.125)
    ax.set_facecolor(bg)
    ax.axis("off")

    positions = organic_component_positions(graph)
    max_weight = max((data["weight"] for _, _, data in graph.edges(data=True)), default=1)
    min_weight = min((data["weight"] for _, _, data in graph.edges(data=True)), default=1)
    max_frequency = max((data["freq"] for _, data in graph.nodes(data=True)), default=1)

    def weight_norm(weight: int) -> float:
        if max_weight == min_weight:
            return 1.0
        return (weight - min_weight) / (max_weight - min_weight)

    def node_font_size(node: str) -> float:
        frequency = graph.nodes[node]["freq"]
        if max_frequency <= 0:
            return 10.0
        return 8.5 + 10.5 * (math.log1p(frequency) / math.log1p(max_frequency)) ** 1.20

    font_sizes = {node: node_font_size(node) for node in graph.nodes}
    label_positions = compute_collision_free_label_positions(
        graph,
        positions,
        font_sizes=font_sizes,
        use_offsets=False,
    )

    for left, right, data in sorted(graph.edges(data=True), key=lambda edge: edge[2]["weight"]):
        x1, y1 = label_positions[left]
        x2, y2 = label_positions[right]
        norm = weight_norm(data["weight"])
        line_width = 1.10 + 7.30 * (norm**1.35)
        alpha = 0.32 + 0.58 * norm
        ax.plot([x1, x2], [y1, y2], color=edge_color, linewidth=line_width, alpha=alpha, zorder=1)

    for node, (label_x, label_y) in sorted(label_positions.items(), key=lambda item: font_sizes[item[0]]):
        pos = graph.nodes[node]["pos"]
        text = ax.text(
            label_x,
            label_y,
            node,
            ha="center",
            va="center",
            fontsize=font_sizes[node],
            color=COLORS[pos],
            fontweight="semibold",
            fontproperties=font,
            zorder=4,
        )
        text.set_path_effects([path_effects.withStroke(linewidth=4.8, foreground="white", alpha=0.98)])

    title = "Ivkova slava: mre\u017ea direktno susednih lema (NOUN, VERB, ADJ, ADP)"
    subtitle = (
        "Boja re\u010di ozna\u010dava vrstu re\u010di; veli\u010dina slova u\u010destalost leme; "
        "debljina linije u\u010destalost susednog para."
    )
    footer = "UTF-8 provera: \u010d \u0107 \u0161 \u0111 \u017e | \u0402\u0452 \u040b\u045b \u0409\u0459 \u040a\u045a \u040f\u045f"
    fig.text(0.5, 0.975, title, ha="center", va="top", fontsize=18, color=fg, fontproperties=font)
    fig.text(0.5, 0.935, subtitle, ha="center", va="top", fontsize=10.5, color=muted, fontproperties=font)
    fig.text(0.5, 0.020, footer, ha="center", va="bottom", fontsize=9.5, color=muted, fontproperties=font)

    legend_handles = [
        Line2D(
            [0],
            [0],
            color=COLORS[pos],
            linewidth=4,
            label=f"{POS_LABELS[pos]} ({pos})",
        )
        for pos in ["NOUN", "VERB", "ADJ", "ADP"]
    ]
    fig.legend(
        handles=legend_handles,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.045),
        ncol=4,
        frameon=False,
        prop=font,
        handletextpad=0.45,
        columnspacing=1.6,
    )

    xs = [coord[0] for coord in label_positions.values()]
    ys = [coord[1] for coord in label_positions.values()]
    x_pad = (max(xs) - min(xs)) * 0.09
    y_pad = (max(ys) - min(ys)) * 0.10
    ax.set_xlim(min(xs) - x_pad, max(xs) + x_pad)
    ax.set_ylim(min(ys) - y_pad, max(ys) + y_pad)

    fig.savefig(output, dpi=220, bbox_inches="tight", facecolor=bg)
    plt.close(fig)


def organic_component_positions(graph: nx.Graph) -> dict[str, tuple[float, float]]:
    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    component_data: list[dict] = []

    for index, comp in enumerate(components):
        sub = graph.subgraph(comp)
        if len(sub) == 2:
            nodes = sorted(sub.nodes, key=str.casefold)
            local = {nodes[0]: (-0.45, 0.0), nodes[1]: (0.45, 0.0)}
        else:
            layout = nx.spring_layout(
                sub,
                seed=101 + index,
                k=3.1 / math.sqrt(max(1, len(sub))),
                iterations=800,
                weight="weight",
                scale=1.0,
            )
            local = normalize_layout(layout)

        scale = 0.034 + 0.044 * math.sqrt(len(sub))
        if index == 0:
            scale *= 1.10
        radius = scale * 1.03
        angle = index * 2.399963229728653
        distance = 0.105 * math.sqrt(index)
        center = [
            math.cos(angle) * distance + 0.007 * math.sin(index * 3.1),
            math.sin(angle) * distance + 0.007 * math.cos(index * 2.7),
        ]
        component_data.append({"local": local, "scale": scale, "radius": radius, "center": center})

    resolve_component_overlaps(component_data)

    raw_positions: dict[str, tuple[float, float]] = {}
    for data in component_data:
        cx, cy = data["center"]
        scale = data["scale"]
        for node, (x, y) in data["local"].items():
            raw_positions[node] = (cx + x * scale, cy + y * scale)

    return normalize_to_unit_box(raw_positions, x_margin=0.060, y_margin=0.070)


def resolve_component_overlaps(component_data: list[dict]) -> None:
    for _ in range(900):
        moved = False
        for i, left in enumerate(component_data):
            for right in component_data[i + 1 :]:
                dx = right["center"][0] - left["center"][0]
                dy = right["center"][1] - left["center"][1]
                distance = math.hypot(dx, dy)
                min_distance = left["radius"] + right["radius"] + 0.014
                if distance >= min_distance:
                    continue
                moved = True
                if distance < 0.001:
                    angle = (i + 1) * 2.17
                    dx, dy = math.cos(angle), math.sin(angle)
                    distance = 1.0
                push = (min_distance - distance) * 0.52
                nx_ = dx / distance
                ny_ = dy / distance
                left["center"][0] -= nx_ * push
                left["center"][1] -= ny_ * push
                right["center"][0] += nx_ * push
                right["center"][1] += ny_ * push

        # Soft gravity keeps the packed cloud compact without imposing rows/columns.
        for data in component_data:
            data["center"][0] *= 0.985
            data["center"][1] *= 0.985

        if not moved:
            break


def normalize_to_unit_box(
    positions: dict[str, tuple[float, float]], *, x_margin: float, y_margin: float
) -> dict[str, tuple[float, float]]:
    xs = [coord[0] for coord in positions.values()]
    ys = [coord[1] for coord in positions.values()]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    width = max(max_x - min_x, 0.01)
    height = max(max_y - min_y, 0.01)
    return {
        node: (
            x_margin + ((x - min_x) / width) * (1 - 2 * x_margin),
            y_margin + ((y - min_y) / height) * (1 - 2 * y_margin),
        )
        for node, (x, y) in positions.items()
    }


def normalize_layout(layout: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    xs = [coord[0] for coord in layout.values()]
    ys = [coord[1] for coord in layout.values()]
    center_x = (min(xs) + max(xs)) / 2
    center_y = (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys), 0.01)
    return {node: ((x - center_x) / span * 2, (y - center_y) / span * 2) for node, (x, y) in layout.items()}


def compute_label_offsets(graph: nx.Graph, positions: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float]]:
    offsets: dict[str, tuple[float, float]] = {}
    for node, (x, y) in positions.items():
        neighbors = list(graph.neighbors(node))
        if not neighbors:
            offsets[node] = (0.0, 0.0)
            continue
        vx = sum(x - positions[neighbor][0] for neighbor in neighbors)
        vy = sum(y - positions[neighbor][1] for neighbor in neighbors)
        norm = math.hypot(vx, vy)
        if norm < 0.001:
            angle = (hash(node) % 360) * math.pi / 180
            vx, vy = math.cos(angle), math.sin(angle)
            norm = 1.0
        distance = 0.020 if graph.degree(node) <= 2 else 0.014
        offsets[node] = (vx / norm * distance, vy / norm * distance)
    return offsets


def compute_collision_free_label_positions(
    graph: nx.Graph,
    positions: dict[str, tuple[float, float]],
    *,
    font_sizes: dict[str, float] | None = None,
    use_offsets: bool = True,
) -> dict[str, tuple[float, float]]:
    base_offsets = compute_label_offsets(graph, positions) if use_offsets else {node: (0.0, 0.0) for node in positions}
    labels = {
        node: [positions[node][0] + offset[0], positions[node][1] + offset[1]]
        for node, offset in base_offsets.items()
    }
    anchors = {node: labels[node][:] for node in labels}
    nodes = list(labels)

    def box(node: str) -> tuple[float, float, float, float]:
        x, y = labels[node]
        font_scale = (font_sizes or {}).get(node, 9.8) / 9.8
        width = (0.0105 * len(node) + 0.018) * font_scale
        height = 0.035 * font_scale
        return x - width / 2, x + width / 2, y - height / 2, y + height / 2

    for _ in range(240):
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
                push = min(0.010, max(overlap_x, overlap_y) * 0.030)
                labels[left][0] += dx / norm * push
                labels[left][1] += dy / norm * push
                labels[right][0] -= dx / norm * push
                labels[right][1] -= dy / norm * push

        for node in nodes:
            # Keep labels close to their natural offsets, but allow enough drift to avoid collisions.
            labels[node][0] += (anchors[node][0] - labels[node][0]) * 0.010
            labels[node][1] += (anchors[node][1] - labels[node][1]) * 0.010
            labels[node][0] = min(0.985, max(0.015, labels[node][0]))
            labels[node][1] = min(0.965, max(0.035, labels[node][1]))

        if not moved:
            break

    return {node: (coord[0], coord[1]) for node, coord in labels.items()}


def draw_clustered_panel_graph(graph: nx.Graph, output: Path, font: FontProperties) -> None:
    bg = "#0f172a"
    panel_bg = "#172033"
    panel_edge = "#334155"
    fg = "#f8fafc"
    muted = "#cbd5e1"
    edge_color = "#94a3b8"

    fig, ax = plt.subplots(figsize=(24, 16), facecolor=bg)
    ax.set_facecolor(bg)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    large_panels = [
        (0.035, 0.385, 0.585, 0.520),
        (0.650, 0.650, 0.315, 0.255),
        (0.650, 0.405, 0.315, 0.205),
        (0.035, 0.185, 0.275, 0.150),
        (0.335, 0.185, 0.285, 0.150),
    ]

    max_weight = max((data["weight"] for _, _, data in graph.edges(data=True)), default=1)
    for index, comp in enumerate(components[: len(large_panels)], start=1):
        draw_cluster_panel(
            ax,
            graph,
            comp,
            large_panels[index - 1],
            font,
            f"grupa {index} · {len(comp)} \u010dvorova",
            max_weight,
            fg,
            muted,
            panel_bg,
            panel_edge,
            edge_color,
        )

    pair_components = components[len(large_panels) :]
    draw_pair_strip(
        ax,
        graph,
        pair_components,
        (0.035, 0.040, 0.930, 0.125),
        font,
        max_weight,
        fg,
        muted,
        panel_bg,
        panel_edge,
        edge_color,
    )

    title = "Ivkova slava: grupisana mre\u017ea susednih re\u010di"
    subtitle = (
        "Svaka grupa je povezana komponenta; boja ozna\u010dava vrstu re\u010di, "
        "a debljina linije u\u010destalost direktnog susedstva."
    )
    footer = "UTF-8 provera: \u010d \u0107 \u0161 \u0111 \u017e | \u0402\u0452 \u040b\u045b \u0409\u0459 \u040a\u045a \u040f\u045f"
    ax.text(0.5, 0.982, title, ha="center", va="top", fontsize=25, color=fg, fontproperties=font, weight="bold")
    ax.text(0.5, 0.943, subtitle, ha="center", va="top", fontsize=12.5, color=muted, fontproperties=font)
    ax.text(0.5, 0.006, footer, ha="center", va="bottom", fontsize=10.5, color=muted, fontproperties=font)

    fig.savefig(output, dpi=180, bbox_inches="tight", facecolor=bg)
    plt.close(fig)


def draw_cluster_panel(
    ax,
    graph: nx.Graph,
    component: set[str],
    rect: tuple[float, float, float, float],
    font: FontProperties,
    title: str,
    max_weight: int,
    fg: str,
    muted: str,
    panel_bg: str,
    panel_edge: str,
    edge_color: str,
) -> None:
    x, y, width, height = rect
    panel = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        facecolor=panel_bg,
        edgecolor=panel_edge,
        linewidth=1.0,
        alpha=0.82,
        zorder=0,
    )
    ax.add_patch(panel)
    ax.text(x + 0.012, y + height - 0.018, title, ha="left", va="top", fontsize=11, color=muted, fontproperties=font)

    sub = graph.subgraph(component)
    lanes = [pos for pos in ["ADP", "VERB", "ADJ", "NOUN"] if any(sub.nodes[node]["pos"] == pos for node in sub.nodes)]
    x_positions = {
        pos: x + width * (0.10 + idx * (0.80 / max(1, len(lanes) - 1)))
        for idx, pos in enumerate(lanes)
    }
    if len(lanes) == 1:
        only = lanes[0]
        x_positions[only] = x + width / 2

    node_xy: dict[str, tuple[float, float]] = {}
    for pos in lanes:
        nodes = sorted(
            [node for node in sub.nodes if sub.nodes[node]["pos"] == pos],
            key=lambda node: (-sub.degree(node, weight="weight"), node.casefold()),
        )
        usable_top = y + height - 0.070
        usable_bottom = y + 0.035
        for idx, node in enumerate(nodes):
            node_y = usable_top - idx * ((usable_top - usable_bottom) / max(1, len(nodes) - 1)) if len(nodes) > 1 else (usable_top + usable_bottom) / 2
            node_xy[node] = (x_positions[pos], node_y)

        ax.text(
            x_positions[pos],
            y + 0.018,
            POS_LABELS[pos],
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=muted,
            fontproperties=font,
        )

    for left, right, data in sorted(sub.edges(data=True), key=lambda edge: edge[2]["weight"]):
        x1, y1 = node_xy[left]
        x2, y2 = node_xy[right]
        rad = 0.10 if y2 >= y1 else -0.10
        line_width = 0.65 + 2.45 * math.log1p(data["weight"]) / math.log1p(max_weight)
        alpha = 0.18 + 0.35 * data["weight"] / max_weight
        patch = FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            connectionstyle=f"arc3,rad={rad}",
            arrowstyle="-",
            linewidth=line_width,
            color=edge_color,
            alpha=alpha,
            zorder=1,
        )
        ax.add_patch(patch)

    font_size = 10.6 if len(component) > 12 else 11.4
    for node, (node_x, node_y) in node_xy.items():
        pos = sub.nodes[node]["pos"]
        ax.text(
            node_x,
            node_y,
            node,
            ha="center",
            va="center",
            fontsize=font_size,
            color="white",
            fontproperties=font,
            weight="bold",
            bbox={
                "boxstyle": "round,pad=0.24,rounding_size=0.10",
                "facecolor": COLORS[pos],
                "edgecolor": "#e2e8f0",
                "linewidth": 0.8,
                "alpha": 0.98,
            },
            zorder=3,
        )


def draw_pair_strip(
    ax,
    graph: nx.Graph,
    pair_components: list[set[str]],
    rect: tuple[float, float, float, float],
    font: FontProperties,
    max_weight: int,
    fg: str,
    muted: str,
    panel_bg: str,
    panel_edge: str,
    edge_color: str,
) -> None:
    x, y, width, height = rect
    panel = FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        facecolor=panel_bg,
        edgecolor=panel_edge,
        linewidth=1.0,
        alpha=0.82,
        zorder=0,
    )
    ax.add_patch(panel)
    ax.text(x + 0.012, y + height - 0.018, f"manje grupe · {len(pair_components)} komponenti", ha="left", va="top", fontsize=10.5, color=muted, fontproperties=font)

    if not pair_components:
        return

    cols = min(5, len(pair_components))
    rows = math.ceil(len(pair_components) / cols)
    cell_w = width / cols
    content_top = y + height - 0.052
    content_bottom = y + 0.024

    for idx, comp in enumerate(pair_components):
        row = idx // cols
        col = idx % cols
        cx = x + cell_w * (col + 0.5)
        if rows > 1:
            cy = content_top - row * ((content_top - content_bottom) / (rows - 1))
        else:
            cy = (content_top + content_bottom) / 2
        sub = graph.subgraph(comp)
        nodes = sorted(sub.nodes, key=lambda node: (sub.nodes[node]["pos"], node.casefold()))
        if len(nodes) != 2:
            continue
        left, right = nodes
        x1, x2 = cx - cell_w * 0.23, cx + cell_w * 0.23
        y1 = y2 = cy
        weight = next(iter(sub.edges(data=True)))[2]["weight"]
        line_width = 0.55 + 1.8 * math.log1p(weight) / math.log1p(max_weight)
        ax.plot([x1, x2], [y1, y2], color=edge_color, alpha=0.40, linewidth=line_width, zorder=1)
        for node, node_x in [(left, x1), (right, x2)]:
            pos = sub.nodes[node]["pos"]
            ax.text(
                node_x,
                cy,
                node,
                ha="center",
                va="center",
                fontsize=10.0,
                color="white",
                fontproperties=font,
                weight="bold",
                bbox={
                    "boxstyle": "round,pad=0.20,rounding_size=0.09",
                    "facecolor": COLORS[pos],
                    "edgecolor": "#e2e8f0",
                    "linewidth": 0.7,
                    "alpha": 0.98,
                },
                zorder=3,
            )


def write_edge_table(path: Path, graph: nx.Graph) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("source\tsource_pos\ttarget\ttarget_pos\tweight\n")
        for left, right, data in sorted(graph.edges(data=True), key=lambda edge: -edge[2]["weight"]):
            handle.write(
                f"{left}\t{graph.nodes[left]['pos']}\t{right}\t{graph.nodes[right]['pos']}\t{data['weight']}\n"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument(
        "--variants",
        action="store_true",
        help="Write exploratory lane/panel layouts as separate variants.",
    )
    args = parser.parse_args()

    root = args.root
    output_dir = root / "outputs"
    output_dir.mkdir(exist_ok=True)
    font = FontProperties(fname=font_manager.findfont("DejaVu Sans"))

    tokens = read_jsonl(root / "data/linguistic/tokens.jsonl")
    edges, node_pos, node_freq = build_edges(tokens)
    graph = build_graph(edges, node_pos, node_freq)

    organic_path = output_dir / "pos_adjacency_network_organic.png"
    final_path = output_dir / "pos_adjacency_network_final.png"
    draw_organic_cluster_graph(graph, organic_path, font)
    shutil.copyfile(organic_path, final_path)

    variant_paths: list[Path] = []
    if args.variants:
        variants_dir = output_dir / "variants"
        variants_dir.mkdir(exist_ok=True)
        variant_paths = [
            variants_dir / "pos_adjacency_network_lanes_light.png",
            variants_dir / "pos_adjacency_network_lanes_dark.png",
            variants_dir / "pos_adjacency_network_components.png",
            variants_dir / "pos_adjacency_network_clustered_panels.png",
        ]
        draw_lane_graph(graph, variant_paths[0], font, dark=False)
        draw_lane_graph(graph, variant_paths[1], font, dark=True)
        draw_component_graph(graph, variant_paths[2], font)
        draw_clustered_panel_graph(graph, variant_paths[3], font)

    write_edge_table(output_dir / "pos_adjacency_edges_readable.tsv", graph)

    print(f"nodes={graph.number_of_nodes()} edges={graph.number_of_edges()}")
    for path in [
        final_path,
        organic_path,
        output_dir / "pos_adjacency_edges_readable.tsv",
        *variant_paths,
    ]:
        print(path)


if __name__ == "__main__":
    main()
