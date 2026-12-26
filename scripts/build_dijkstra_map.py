"""Render a crisp dark-navy PNG of a random simulated road map solved by Dijkstra."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from echonet_x.routing import generate_random_road_map, dijkstra_shortest_path  # noqa: E402

OUT = ROOT / "docs" / "visuals" / "09_dijkstra_random_map.png"

BG = "#0F172A"
CARD = "#162033"
GRID = "#1E293B"
WHITE = "#F8FAFC"
MUTED = "#94A3B8"
SKY = "#38BDF8"
AMBER = "#F59E0B"
EMERALD = "#10B981"
CRIMSON = "#EF4444"
PURPLE = "#A855F7"


def main() -> None:
    rmap = generate_random_road_map(seed=42, num_junctions=18, num_hospitals=4, area_km=16.0, blocked_edges=2)
    res_any = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="rain_fog", prefer_trauma=False)
    res_trauma = dijkstra_shortest_path(rmap, rmap.crash_node_id, weather="rain_fog", prefer_trauma=True)

    primary = res_any["primary_route"]
    trauma = res_trauma["primary_route"]
    primary_edges = set(primary["path_edges"]) if primary else set()
    trauma_edges = set(trauma["path_edges"]) if trauma else set()

    fig = plt.figure(figsize=(15.5, 8.8), dpi=120, facecolor=BG)
    ax = fig.add_axes([0.04, 0.08, 0.65, 0.77], facecolor=CARD)
    for sp in ax.spines.values():
        sp.set_edgecolor("#334155")
        sp.set_linewidth(1.1)

    # Header
    fig.text(0.04, 0.94, "KESTREL — Dijkstra Shortest-Path Hospital Routing Simulation", color=WHITE, fontsize=19, fontweight="bold", va="center")
    fig.text(0.04, 0.903, "Random Offline Road Graph (Seed 42 • 16 × 16 km • Weather: Rain/Fog 0.58× Speed • Flooded Edges Blocked)", color=SKY, fontsize=10, va="center")
    fig.lines.append(Line2D([0.04, 0.96], [0.88, 0.88], transform=fig.transFigure, color=AMBER, lw=2.2))

    # Grid
    ax.set_xlim(0, 16.0)
    ax.set_ylim(0, 16.0)
    ax.grid(color=GRID, lw=0.7, ls="-", zorder=0)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.set_xlabel("East–West Distance (km)", color=MUTED, fontsize=9)
    ax.set_ylabel("North–South Distance (km)", color=MUTED, fontsize=9)

    # Draw edges
    for e in rmap.edges:
        u = rmap.nodes[e.u]
        v = rmap.nodes[e.v]
        if e.blocked:
            ax.plot([u.x_km, v.x_km], [u.y_km, v.y_km], color=CRIMSON, lw=2.6, ls="--", zorder=2, alpha=0.9)
            mx, my = (u.x_km + v.x_km) / 2, (u.y_km + v.y_km) / 2
            ax.text(mx, my, "✕", color=CRIMSON, fontsize=11, ha="center", va="center", fontweight="bold", zorder=5)
        elif e.id in primary_edges:
            ax.plot([u.x_km, v.x_km], [u.y_km, v.y_km], color=EMERALD, lw=4.8, zorder=4, alpha=0.95)
        elif e.id in trauma_edges:
            ax.plot([u.x_km, v.x_km], [u.y_km, v.y_km], color=SKY, lw=3.8, ls="-.", zorder=3, alpha=0.9)
        else:
            lw = 2.0 if e.road_class == "NH" else (1.5 if e.road_class == "SH" else 1.0)
            col = "#475569" if e.road_class == "NH" else ("#3B4C66" if e.road_class == "SH" else "#2B3A50")
            ax.plot([u.x_km, v.x_km], [u.y_km, v.y_km], color=col, lw=lw, zorder=1)

    # Draw nodes
    for n in rmap.nodes.values():
        if n.kind == "crash":
            ax.scatter([n.x_km], [n.y_km], s=290, c=CRIMSON, edgecolors=WHITE, linewidths=2.0, zorder=7)
            ax.text(n.x_km, n.y_km, "!", color=WHITE, fontsize=12, ha="center", va="center", fontweight="bold", zorder=8)
            ax.text(n.x_km, n.y_km + 0.65, "CRASH SITE", color=CRIMSON, fontsize=7.8, ha="center", fontweight="bold", zorder=8)
        elif n.kind == "hospital":
            is_t = n.facility_type == "TRAUMA_CENTER"
            col = SKY if is_t else EMERALD
            ax.scatter([n.x_km], [n.y_km], s=260, c=col, marker="s", edgecolors=WHITE, linewidths=1.8, zorder=6)
            ax.text(n.x_km, n.y_km, "H", color=BG, fontsize=10.5, ha="center", va="center", fontweight="bold", zorder=8)
            tag = "Trauma L" + str(n.tier_rank) if is_t else "PHC/CHC"
            ax.text(n.x_km, n.y_km - 0.68, tag, color=col, fontsize=7.3, ha="center", va="top", fontweight="bold", zorder=8)
        else:
            ax.scatter([n.x_km], [n.y_km], s=48, c="#64748B", edgecolors="#0F172A", linewidths=0.8, zorder=5)

    # Right summary panel
    ax_p = fig.add_axes([0.715, 0.08, 0.245, 0.77], facecolor=CARD)
    for sp in ax_p.spines.values():
        sp.set_edgecolor("#334155")
        sp.set_linewidth(1.1)
    ax_p.set_xticks([])
    ax_p.set_yticks([])
    ax_p.set_xlim(0, 1)
    ax_p.set_ylim(0, 1)

    ax_p.text(0.06, 0.94, "DIJKSTRA RESULTS", color=AMBER, fontsize=10.5, fontweight="bold")
    ax_p.text(0.06, 0.895, f"Explored: {res_any['nodes_explored']} nodes  •  Min-Heap", color=MUTED, fontsize=8.1)

    # Nearest PHC/Hospital card
    y = 0.81
    ax_p.add_patch(plt.Rectangle((0.05, y - 0.16), 0.90, 0.18, fc="#0D2B24", ec=EMERALD, lw=1.3))
    ax_p.text(0.08, y - 0.015, "FASTEST STABILIZATION (GREEN)", color=EMERALD, fontsize=7.4, fontweight="bold")
    if primary:
        ax_p.text(0.08, y - 0.055, primary["hospital_name"], color=WHITE, fontsize=8.4, fontweight="bold")
        ax_p.text(0.08, y - 0.095, f"ETA: {primary['eta_min']} min  |  Dist: {primary['distance_km']} km", color=WHITE, fontsize=8.0)
        ax_p.text(0.08, y - 0.132, f"Golden-Hr Left: {primary['golden_hour_remaining_min']} min", color=EMERALD, fontsize=7.8, fontweight="bold")

    # Nearest Trauma Center card
    y = 0.58
    ax_p.add_patch(plt.Rectangle((0.05, y - 0.16), 0.90, 0.18, fc="#0C2A3E", ec=SKY, lw=1.3))
    ax_p.text(0.08, y - 0.015, "NEAREST TRAUMA CENTER (BLUE)", color=SKY, fontsize=7.4, fontweight="bold")
    if trauma:
        ax_p.text(0.08, y - 0.055, trauma["hospital_name"], color=WHITE, fontsize=8.4, fontweight="bold")
        ax_p.text(0.08, y - 0.095, f"ETA: {trauma['eta_min']} min  |  Dist: {trauma['distance_km']} km", color=WHITE, fontsize=8.0)
        ax_p.text(0.08, y - 0.132, f"Golden-Hr Left: {trauma['golden_hour_remaining_min']} min", color=SKY, fontsize=7.8, fontweight="bold")

    # Legend
    ax_p.text(0.06, 0.35, "MAP LEGEND", color=WHITE, fontsize=8.8, fontweight="bold")
    legend_items = [
        (EMERALD, "-", "Shortest Path (Nearest Hospital)"),
        (SKY, "-.", "Shortest Path (Trauma Center)"),
        (CRIMSON, "--", "Flooded / Blocked Road (Avoided)"),
        ("#475569", "-", "NH / SH / Rural Road Edges"),
    ]
    ly = 0.30
    for col, ls, txt in legend_items:
        ax_p.plot([0.07, 0.18], [ly, ly], color=col, lw=2.6, ls=ls)
        ax_p.text(0.21, ly, txt, color="#CBD5E1", fontsize=7.6, va="center")
        ly -= 0.055

    ax_p.text(0.06, 0.06, "SIMULATED_OFFLINE_MAP\nNot live traffic or hospital bed data.\nVerify dispatch live via 108 / 112.", color=MUTED, fontsize=7.0, va="bottom")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=120, facecolor=BG)
    plt.close(fig)
    print(f"Saved {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
