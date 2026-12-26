"""Generate a true-to-scale Kestrel IP65 enclosure CAD multi-view PNG (1920x1080)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, Polygon

OUT = Path(r"c:\Users\surij\Downloads\IIT_M\docs\visuals\07_kestrel_cad_dimensions.png")

# Palette matching Kestrel slides
BG = "#0F172A"
CARD = "#162033"
GRID = "#1E293B"
BODY_DARK = "#243044"
BODY_MID = "#334155"
BODY_LIGHT = "#475569"
BODY_EDGE = "#94A3B8"
WHITE = "#F8FAFC"
MUTED = "#94A3B8"
SKY = "#38BDF8"
AMBER = "#F59E0B"
EMERALD = "#10B981"
CRIMSON = "#EF4444"


def dim_h(ax, x1, x2, y, text, color=SKY, offset=0.0):
    ax.annotate("", xy=(x1, y), xytext=(x2, y), arrowprops=dict(arrowstyle="<->", color=color, lw=1.3))
    ax.text((x1 + x2) / 2, y + offset, text, color=color, fontsize=8.2, ha="center", va="bottom" if offset >= 0 else "top", fontweight="bold")


def dim_v(ax, x, y1, y2, text, color=SKY, offset=0.0, rot=90):
    ax.annotate("", xy=(x, y1), xytext=(x, y2), arrowprops=dict(arrowstyle="<->", color=color, lw=1.3))
    ax.text(x + offset, (y1 + y2) / 2, text, color=color, fontsize=8.2, ha="left" if offset >= 0 else "right", va="center", rotation=rot, fontweight="bold")


def ext_line(ax, x1, y1, x2, y2, color=MUTED):
    ax.plot([x1, x2], [y1, y2], color=color, lw=0.7, ls="--", alpha=0.65)


def draw_panel(ax, title, subtitle=""):
    ax.set_facecolor(CARD)
    for spine in ax.spines.values():
        spine.set_edgecolor("#334155")
        spine.set_linewidth(1.1)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    ax.text(0.03, 0.94, title, transform=ax.transAxes, color=WHITE, fontsize=10, fontweight="bold", va="top")
    if subtitle:
        ax.text(0.97, 0.94, subtitle, transform=ax.transAxes, color=AMBER, fontsize=8, ha="right", va="top", fontweight="bold")


def main():
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor=BG)

    # Header bar
    fig.text(0.025, 0.945, "KESTREL — Physical IP65 Enclosure & All-Dimensions Sheet", color=WHITE, fontsize=20, fontweight="bold", va="center")
    fig.text(0.025, 0.912, "Outer Polycarbonate Box: 200 mm (W) × 150 mm (H) × 85 mm (D)   •   Pole Clamp Fits 60–110 mm Ø Highway CCTV Poles", color=SKY, fontsize=10.5, va="center")
    fig.lines.append(plt.Line2D([0.025, 0.975], [0.892, 0.892], transform=fig.transFigure, color=AMBER, lw=2.2))

    # Footer bar
    fig.text(0.025, 0.025, "Note: Illustrative mechanical envelope for Stage-1 + optional Stage-2 retrofit build (ESP32-S3 + INMP441 + MPU6050 + HLK-LD2410 + SX1262 IN865 + optional A7670C / Pi Zero 2 W).", color=MUTED, fontsize=8.2, va="center")
    fig.text(0.975, 0.025, "Units: mm  |  Scale: True-to-Ratio Orthographic", color=SKY, fontsize=8.2, ha="right", va="center", fontweight="bold")

    # ── 1. 3/4 ISOMETRIC VIEW (Left, tall) ─────────────────────────────
    ax_iso = fig.add_axes([0.025, 0.06, 0.31, 0.81])
    draw_panel(ax_iso, "3/4 ISOMETRIC VIEW", "IP65 Retrofit Unit")
    ax_iso.set_xlim(-60, 290)
    ax_iso.set_ylim(-95, 345)
    ax_iso.set_aspect("equal")

    # Subtle grid
    for gx in range(-40, 290, 25):
        ax_iso.axvline(gx, color=GRID, lw=0.5, zorder=0)
    for gy in range(-80, 290, 25):
        ax_iso.axhline(gy, color=GRID, lw=0.5, zorder=0)

    # Isometric projection helper (box 200x85x150)
    def iso(x, y, z):
        # x = width, y = depth (back), z = height
        px = x * 0.88 + y * 0.50
        py = z * 0.90 + y * 0.34
        return (px + 15, py + 25)

    W, D, H = 190, 78, 145
    # Faces
    front = [iso(0, 0, 0), iso(W, 0, 0), iso(W, 0, H), iso(0, 0, H)]
    right = [iso(W, 0, 0), iso(W, D, 0), iso(W, D, H), iso(W, 0, H)]
    top = [iso(0, 0, H), iso(W, 0, H), iso(W, D, H), iso(0, D, H)]

    # Pole stub behind box
    ax_iso.add_patch(Polygon([iso(W * 0.42, D, -75), iso(W * 0.58, D, -75), iso(W * 0.58, D, 210), iso(W * 0.42, D, 210)], closed=True, fc="#1E293B", ec="#475569", lw=1.1, zorder=1))

    # Draw Antennas on top (LoRa IN865 + optional 4G LTE)
    for ax_x, lbl, col in [(42, "LoRa IN865\n(~95 mm)", EMERALD), (148, "4G LTE (Opt.)\n(~75 mm)", AMBER)]:
        bx, by = iso(ax_x, D * 0.5, H)
        ax_iso.plot([bx, bx], [by, by + (76 if ax_x == 42 else 60)], color="#0B1120", lw=7, solid_capstyle="round", zorder=4)
        ax_iso.plot([bx, bx], [by, by + (76 if ax_x == 42 else 60)], color=col, lw=1.2, alpha=0.85, zorder=5)
        ax_iso.add_patch(patches.Rectangle((bx - 6, by - 2), 12, 8, fc="#64748B", ec=BODY_EDGE, lw=0.7, zorder=5))
        ax_iso.text(bx, by + (86 if ax_x == 42 else 70), lbl, color=col, fontsize=7.2, ha="center", va="bottom", fontweight="bold")

    # Box faces
    ax_iso.add_patch(Polygon(front, closed=True, fc=BODY_DARK, ec=BODY_EDGE, lw=1.6, zorder=2))
    ax_iso.add_patch(Polygon(right, closed=True, fc="#1B2538", ec=BODY_EDGE, lw=1.4, zorder=2))
    ax_iso.add_patch(Polygon(top, closed=True, fc=BODY_MID, ec=BODY_EDGE, lw=1.4, zorder=3))

    # Front bezel recessed frame
    bezel = [iso(12, 0, 12), iso(W - 12, 0, 12), iso(W - 12, 0, H - 12), iso(12, 0, H - 12)]
    ax_iso.add_patch(Polygon(bezel, closed=True, fc="#1A2436", ec="#475569", lw=1.0, zorder=3))

    # Radar window (HLK-LD2410)
    rad = [iso(36, 0, 52), iso(114, 0, 52), iso(114, 0, 108), iso(36, 0, 108)]
    ax_iso.add_patch(Polygon(rad, closed=True, fc="#0F172A", ec=SKY, lw=1.1, zorder=4))
    cx, cy = iso(75, 0, 80)
    ax_iso.text(cx, cy, "24 GHz\nRadar", color=SKY, fontsize=7.2, ha="center", va="center", fontweight="bold", zorder=5)

    # KESTREL Amber badge + status LED
    bx, by = iso(145, 0, 118)
    ax_iso.text(bx, by, "KESTREL", color=AMBER, fontsize=8.2, ha="center", va="center", fontweight="bold", zorder=5)
    lx, ly = iso(145, 0, 82)
    ax_iso.add_patch(patches.Circle((lx, ly), 3.6, fc=EMERALD, ec=WHITE, lw=0.6, zorder=5))
    ax_iso.text(lx, ly - 10, "LED", color=MUTED, fontsize=6.4, ha="center", zorder=5)

    # Corner screws
    for sx, sz in [(18, 18), (W - 18, 18), (18, H - 18), (W - 18, H - 18)]:
        px, py = iso(sx, 0, sz)
        ax_iso.add_patch(patches.Circle((px, py), 2.8, fc="#64748B", ec=WHITE, lw=0.4, zorder=5))

    # Bottom cable glands + mic windscreen
    for gx, col, lbl in [(46, AMBER, "Mic Port\n(Windscreen)"), (102, SKY, "PG9 Power\n(12V)"), (152, EMERALD, "PG9 DVR\n(HDMI/USB)")]:
        px, py = iso(gx, D * 0.45, 0)
        ax_iso.add_patch(patches.Rectangle((px - 7, py - 24), 14, 24, fc="#0B1120", ec=col, lw=1.1, zorder=1))
        ax_iso.text(px, py - 32, lbl, color=col, fontsize=6.4, ha="center", va="top", fontweight="bold")

    # Dimension arrows on Isometric
    p00, pW0 = iso(0, 0, 0), iso(W, 0, 0)
    ax_iso.annotate("", xy=(p00[0], p00[1] - 58), xytext=(pW0[0], pW0[1] - 58), arrowprops=dict(arrowstyle="<->", color=SKY, lw=1.3))
    ax_iso.text((p00[0] + pW0[0]) / 2, p00[1] - 64, "W = 200 mm", color=SKY, fontsize=8.2, ha="center", va="top", fontweight="bold")

    p0H = iso(0, 0, H)
    ax_iso.annotate("", xy=(p00[0] - 24, p00[1]), xytext=(p0H[0] - 24, p0H[1]), arrowprops=dict(arrowstyle="<->", color=SKY, lw=1.3))
    ax_iso.text(p00[0] - 32, (p00[1] + p0H[1]) / 2, "H = 150 mm", color=SKY, fontsize=8.2, ha="right", va="center", rotation=90, fontweight="bold")

    pWD = iso(W, D, 0)
    ax_iso.annotate("", xy=(pW0[0] + 10, pW0[1] - 12), xytext=(pWD[0] + 10, pWD[1] - 12), arrowprops=dict(arrowstyle="<->", color=AMBER, lw=1.3))
    ax_iso.text((pW0[0] + pWD[0]) / 2 + 28, (pW0[1] + pWD[1]) / 2 - 20, "D = 85 mm", color=AMBER, fontsize=7.8, ha="left", va="center", fontweight="bold")

    # ── 2. FRONT VIEW (Top-Center) ─────────────────────────────────────
    ax_f = fig.add_axes([0.355, 0.485, 0.295, 0.385])
    draw_panel(ax_f, "FRONT VIEW", "200 × 150 mm")
    ax_f.set_xlim(-48, 255)
    ax_f.set_ylim(-55, 245)
    ax_f.set_aspect("equal")

    # Antennas
    ax_f.add_patch(patches.Rectangle((34, 150), 12, 42, fc="#0B1120", ec=EMERALD, lw=1.1))
    ax_f.add_patch(patches.Rectangle((154, 150), 12, 34, fc="#0B1120", ec=AMBER, lw=1.1))
    # Main body
    ax_f.add_patch(FancyBboxPatch((0, 0), 200, 150, boxstyle="round,pad=0,rounding_size=8", fc=BODY_DARK, ec=BODY_EDGE, lw=1.6))
    ax_f.add_patch(FancyBboxPatch((10, 10), 180, 130, boxstyle="round,pad=0,rounding_size=5", fc="#1B2538", ec="#475569", lw=1.0))
    # Radar window
    ax_f.add_patch(FancyBboxPatch((24, 34), 90, 68, boxstyle="round,pad=0,rounding_size=4", fc="#0F172A", ec=SKY, lw=1.2))
    ax_f.text(69, 68, "HLK-LD2410\nRadome Window\n(90 × 68 mm)", color=SKY, fontsize=7.2, ha="center", va="center", fontweight="bold")
    # Badge & LED
    ax_f.add_patch(patches.Rectangle((126, 92), 54, 16, fc=AMBER, ec=WHITE, lw=0.6))
    ax_f.text(153, 100, "KESTREL", color=BG, fontsize=7.6, ha="center", va="center", fontweight="bold")
    ax_f.add_patch(patches.Circle((153, 66), 5, fc=EMERALD, ec=WHITE, lw=0.7))
    ax_f.text(153, 52, "Health LED", color=MUTED, fontsize=6.5, ha="center")
    # Bottom glands preview
    for gx, col in [(42, AMBER), (102, SKY), (156, EMERALD)]:
        ax_f.add_patch(patches.Rectangle((gx - 8, -16), 16, 16, fc="#0B1120", ec=col, lw=1.0))
    # Dimensions
    ext_line(ax_f, 0, -2, 0, -34)
    ext_line(ax_f, 200, -2, 200, -34)
    dim_h(ax_f, 0, 200, -30, "200 mm (Width)", offset=-3)
    ext_line(ax_f, -2, 0, -30, 0)
    ext_line(ax_f, -2, 150, -30, 150)
    dim_v(ax_f, -26, 0, 150, "150 mm (Height)", offset=-4)
    ax_f.text(100, 198, "LoRa 865 MHz  |  4G LTE (Opt.)", color=MUTED, fontsize=6.8, ha="center")

    # ── 3. RIGHT SIDE VIEW (Top-Right) ─────────────────────────────────
    ax_s = fig.add_axes([0.67, 0.485, 0.305, 0.385])
    draw_panel(ax_s, "SIDE VIEW", "85 mm + 35 mm Brk.")
    ax_s.set_xlim(-60, 195)
    ax_s.set_ylim(-55, 255)
    ax_s.set_aspect("equal")

    # Pole
    ax_s.add_patch(patches.Rectangle((125, -20), 42, 205, fc="#1E293B", ec="#475569", lw=1.1))
    ax_s.text(146, 190, "Pole\nØ60–110", color=MUTED, fontsize=6.6, ha="center", va="bottom")
    # Bracket + U-bolt
    ax_s.add_patch(patches.Rectangle((85, 22), 35, 106, fc="#334155", ec=BODY_EDGE, lw=1.1))
    for uy in (42, 108):
        ax_s.plot([120, 170], [uy, uy], color=AMBER, lw=2.6)
    # Main box depth
    ax_s.add_patch(FancyBboxPatch((0, 0), 85, 150, boxstyle="round,pad=0,rounding_size=6", fc=BODY_DARK, ec=BODY_EDGE, lw=1.6))
    # Lid seam
    ax_s.plot([18, 18], [0, 150], color=SKY, lw=1.2, ls="--")
    ax_s.text(9, 75, "Lid\n18", color=SKY, fontsize=6.8, ha="center", va="center", rotation=90)
    ax_s.text(52, 75, "Internal Bay\nESP32-S3 +\nPi Zero 2 W +\nBuck + Cap", color=WHITE, fontsize=6.9, ha="center", va="center")
    # Antenna
    ax_s.add_patch(patches.Rectangle((38, 150), 10, 42, fc="#0B1120", ec=EMERALD, lw=1.1))
    # Mic baffle downward
    ax_s.add_patch(patches.Rectangle((30, -18), 22, 18, fc="#0B1120", ec=AMBER, lw=1.1))
    ax_s.text(41, -24, "Mic Port", color=AMBER, fontsize=6.2, ha="center", va="top")
    # Dimensions
    ext_line(ax_s, 0, -2, 0, -40)
    ext_line(ax_s, 85, -2, 85, -40)
    dim_h(ax_s, 0, 85, -36, "85 mm", offset=-3)
    ext_line(ax_s, 120, 20, 120, -40)
    dim_h(ax_s, 85, 120, -36, "35 mm", color=AMBER, offset=-3)
    ext_line(ax_s, -2, 0, -32, 0)
    ext_line(ax_s, -2, 150, -32, 150)
    dim_v(ax_s, -28, 0, 150, "150 mm", offset=-4)

    # ── 4. TOP VIEW (Bottom-Center-Left) ───────────────────────────────
    ax_t = fig.add_axes([0.355, 0.06, 0.20, 0.395])
    draw_panel(ax_t, "TOP VIEW", "200 × 85 mm")
    ax_t.set_xlim(-35, 240)
    ax_t.set_ylim(-48, 155)
    ax_t.set_aspect("equal")

    ax_t.add_patch(FancyBboxPatch((0, 15), 200, 85, boxstyle="round,pad=0,rounding_size=7", fc=BODY_DARK, ec=BODY_EDGE, lw=1.5))
    ax_t.add_patch(patches.Circle((42, 58), 11, fc="#0B1120", ec=EMERALD, lw=1.5))
    ax_t.text(42, 58, "LoRa", color=EMERALD, fontsize=6.0, ha="center", va="center", fontweight="bold")
    ax_t.text(42, 32, "SMA #1\nIN865", color=MUTED, fontsize=6.0, ha="center", va="top")

    ax_t.add_patch(patches.Circle((158, 58), 11, fc="#0B1120", ec=AMBER, lw=1.5))
    ax_t.text(158, 58, "LTE", color=AMBER, fontsize=6.0, ha="center", va="center", fontweight="bold")
    ax_t.text(158, 32, "SMA #2\n(Opt.)", color=MUTED, fontsize=6.0, ha="center", va="top")

    ax_t.plot([0, 200], [32, 32], color=SKY, lw=0.9, ls="--", alpha=0.6)
    ax_t.text(100, 108, "Front Lid Side", color=SKY, fontsize=6.6, ha="center")
    dim_h(ax_t, 0, 200, -10, "200 mm", offset=-4)
    dim_v(ax_t, -18, 15, 100, "85 mm", offset=-4)

    # ── 5. BOTTOM VIEW (Bottom-Center-Right) ───────────────────────────
    ax_b = fig.add_axes([0.568, 0.06, 0.20, 0.395])
    draw_panel(ax_b, "BOTTOM VIEW", "Ports & Glands")
    ax_b.set_xlim(-35, 240)
    ax_b.set_ylim(-48, 155)
    ax_b.set_aspect("equal")

    ax_b.add_patch(FancyBboxPatch((0, 15), 200, 85, boxstyle="round,pad=0,rounding_size=7", fc=BODY_DARK, ec=BODY_EDGE, lw=1.5))
    ports = [
        (38, 58, 13, AMBER, "MIC", "INMP441\nePTFE Vent"),
        (92, 58, 10, SKY, "PWR", "PG9 Gland\n12V In"),
        (140, 58, 10, EMERALD, "DVR", "PG9 Gland\nHDMI/USB"),
        (178, 58, 6.5, MUTED, "V", "Breather\nVent"),
    ]
    for px, py, r, col, short, desc in ports:
        ax_b.add_patch(patches.Circle((px, py), r, fc="#0B1120", ec=col, lw=1.4))
        ax_b.text(px, py, short, color=col, fontsize=5.8, ha="center", va="center", fontweight="bold")
        ax_b.text(px, 31, desc, color=MUTED, fontsize=5.6, ha="center", va="top")

    ax_b.text(100, 108, "Downward (Monsoon-Safe)", color=EMERALD, fontsize=6.4, ha="center", fontweight="bold")
    dim_h(ax_b, 0, 200, -10, "200 mm", offset=-4)
    dim_v(ax_b, -18, 15, 100, "85 mm", offset=-4)

    # ── 6. BACK VIEW (Bottom-Right) ────────────────────────────────────
    ax_k = fig.add_axes([0.781, 0.06, 0.194, 0.395])
    draw_panel(ax_k, "BACK VIEW", "Pole Mounting")
    ax_k.set_xlim(-35, 240)
    ax_k.set_ylim(-48, 195)
    ax_k.set_aspect("equal")

    ax_k.add_patch(FancyBboxPatch((0, 0), 200, 150, boxstyle="round,pad=0,rounding_size=7", fc=BODY_DARK, ec=BODY_EDGE, lw=1.5))
    # Stainless mounting plate
    ax_k.add_patch(patches.Rectangle((35, 20), 130, 110, fc=BODY_MID, ec=BODY_EDGE, lw=1.1))
    # Two U-bolt clamps
    for uy in (48, 102):
        ax_k.add_patch(patches.Rectangle((52, uy - 7), 96, 14, fc="#0F172A", ec=AMBER, lw=1.3))
        ax_k.add_patch(patches.Circle((60, uy), 4, fc=AMBER))
        ax_k.add_patch(patches.Circle((140, uy), 4, fc=AMBER))
    ax_k.text(100, 75, "SS U-Bolt Bracket\nFits Ø60–110 mm Pole", color=WHITE, fontsize=6.5, ha="center", va="center", fontweight="bold")
    # Mounting hole spacing
    dim_h(ax_k, 60, 140, 14, "80 mm", color=AMBER, offset=-14)
    dim_h(ax_k, 0, 200, -28, "200 mm", offset=-3)
    dim_v(ax_k, -18, 0, 150, "150 mm", offset=-4)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=120, facecolor=BG)
    plt.close(fig)
    print(f"Saved {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
