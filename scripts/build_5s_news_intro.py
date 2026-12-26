"""Render a cinematic 5.0-second 1080p MP4 opening hook:
Real verified Indian road-accident news headlines piling up from every direction.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 30
DURATION = 5.0
TOTAL_FRAMES = int(FPS * DURATION)

OUT_DIR = Path(r"c:\Users\surij\Downloads\IIT_M\docs\visuals")
RAW_MP4 = OUT_DIR / "kestrel_5s_news_intro_raw.mp4"
FINAL_MP4 = OUT_DIR / "kestrel_5s_news_intro.mp4"


def load_font(size: int, bold: bool = False, serif: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if serif and bold:
        candidates += [r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\timesbd.ttf"]
    elif serif:
        candidates += [r"C:\Windows\Fonts\georgia.ttf", r"C:\Windows\Fonts\times.ttf"]
    elif bold:
        candidates += [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\calibrib.ttf"]
    else:
        candidates += [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\calibri.ttf"]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


FONT_MAST = load_font(22, bold=True)
FONT_REGION = load_font(18, bold=True)
FONT_HEAD = load_font(31, bold=True, serif=True)
FONT_SUB = load_font(21, bold=False)
FONT_BIG = load_font(96, bold=True)
FONT_MED = load_font(38, bold=True)
FONT_SMALL = load_font(20, bold=False)

# Verified headlines from real Indian news outlets (2024–2025 MoRTH reports)
CARDS = [
    {
        "source": "THE HINDU",
        "region": "NATIONAL",
        "color": (185, 28, 28),
        "headline": "Road accident deaths rise to\n1.77 lakh in 2024: Gadkari",
        "sub": "MoRTH data • 4,87,707 crashes recorded nationwide",
        "target": (450, 275),
        "start": (-600, -180),
        "angle": -4.2,
        "t_in": 0.08,
    },
    {
        "source": "TIMES OF INDIA",
        "region": "NATIONAL",
        "color": (27, 54, 93),
        "headline": "Daily road deaths touched\n485 in 2024",
        "sub": "Over 20 lives lost every single hour across India",
        "target": (1440, 260),
        "start": (2450, -160),
        "angle": 3.8,
        "t_in": 0.42,
    },
    {
        "source": "OMMCOM NEWS",
        "region": "EAST  •  ODISHA",
        "color": (154, 52, 18),
        "headline": "Odisha roads claim 18 lives\ndaily; fatalities rise 5.6%",
        "sub": "6,483 deaths in 2025 • Severity index 50.7 / 100 crashes",
        "target": (1380, 770),
        "start": (2500, 1250),
        "angle": -3.1,
        "t_in": 0.78,
    },
    {
        "source": "INDIA TODAY",
        "region": "NORTH  •  UP",
        "color": (185, 28, 28),
        "headline": "UP tops road fatalities\nwith 27,205 deaths in 2025",
        "sub": "Nearly 15% of India's total road crash death toll",
        "target": (470, 765),
        "start": (-580, 1260),
        "angle": 3.5,
        "t_in": 1.12,
    },
    {
        "source": "TIMES OF INDIA",
        "region": "HIGHWAYS",
        "color": (180, 83, 9),
        "headline": "70% of 2024 road deaths\nwere caused by speeding",
        "sub": "Over 1.2 lakh fatalities linked to over-speeding",
        "target": (960, 235),
        "start": (960, -420),
        "angle": -2.0,
        "t_in": 1.48,
    },
    {
        "source": "INDIA TODAY",
        "region": "SOUTH  •  TAMIL NADU",
        "color": (27, 54, 93),
        "headline": "Tamil Nadu leads total crashes:\n71,221 accidents, 18,503 deaths",
        "sub": "Highest crash frequency across all Indian states",
        "target": (620, 560),
        "start": (-620, 540),
        "angle": 2.6,
        "t_in": 1.85,
    },
    {
        "source": "HINDUSTAN TIMES",
        "region": "NATIONAL",
        "color": (185, 28, 28),
        "headline": "India's road crashes hit\n20.2 deaths every hour",
        "sub": "Two-wheelers & pedestrians: over two-thirds of victims",
        "target": (1260, 520),
        "start": (2560, 520),
        "angle": -2.8,
        "t_in": 2.22,
    },
    {
        "source": "INDIA TODAY • MoRTH",
        "region": "BREAKING  •  2025",
        "color": (185, 28, 28),
        "headline": "India's road deaths hit record\n1.85 lakh in 2025 — 506 a day",
        "sub": "Every delayed minute after a crash costs a life",
        "target": (960, 535),
        "start": (960, 1460),
        "angle": 0.4,
        "t_in": 2.62,
    },
]


def make_news_card(spec: dict) -> Image.Image:
    cw, ch = 660, 232
    pad = 28
    canvas = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))

    # Drop shadow
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((pad + 6, pad + 10, pad + cw + 6, pad + ch + 10), radius=12, fill=(0, 0, 0, 165))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(shadow)

    # Cream newspaper-style card
    card = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((pad, pad, pad + cw, pad + ch), radius=10, fill=(250, 248, 243, 255), outline=(210, 205, 194, 255), width=2)
    # Top accent bar
    bar_col = spec["color"] + (255,)
    d.rounded_rectangle((pad, pad, pad + cw, pad + 10), radius=4, fill=bar_col)
    # Source pill
    d.text((pad + 26, pad + 26), spec["source"], font=FONT_MAST, fill=bar_col)
    # Region tag on right
    rw = d.textlength(spec["region"], font=FONT_REGION)
    d.rounded_rectangle((pad + cw - rw - 42, pad + 22, pad + cw - 22, pad + 52), radius=5, fill=(234, 229, 218, 255))
    d.text((pad + cw - rw - 32, pad + 26), spec["region"], font=FONT_REGION, fill=(55, 65, 81, 255))
    # Hairline divider
    d.line((pad + 26, pad + 62, pad + cw - 26, pad + 62), fill=(214, 209, 198, 255), width=2)
    # Headline
    d.multiline_text((pad + 26, pad + 76), spec["headline"], font=FONT_HEAD, fill=(22, 22, 26, 255), spacing=6)
    # Subline
    d.text((pad + 26, pad + 184), spec["sub"], font=FONT_SUB, fill=(92, 88, 82, 255))

    canvas.alpha_composite(card)
    return canvas.rotate(spec["angle"], resample=Image.BICUBIC, expand=True)


def make_base_bg() -> Image.Image:
    img = Image.new("RGBA", (W, H), (11, 17, 32, 255))
    d = ImageDraw.Draw(img)
    # Subtle grid
    for x in range(0, W, 64):
        d.line((x, 0, x, H), fill=(22, 33, 56, 255), width=1)
    for y in range(0, H, 64):
        d.line((0, y, W, y), fill=(22, 33, 56, 255), width=1)
    # Soft radial vignette glow in center
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((W // 2 - 640, H // 2 - 420, W // 2 + 640, H // 2 + 420), fill=(185, 28, 28, 42))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img.alpha_composite(glow)
    # Top subtle ticker bar
    d.rectangle((0, 0, W, 44), fill=(127, 29, 29, 220))
    d.text((34, 10), "INDIA ROAD SAFETY CRISIS  •  VERIFIED NEWS & MoRTH REPORTS  •  2024–2025", font=FONT_REGION, fill=(254, 242, 242, 255))
    d.text((W - 330, 10), "N  •  S  •  E  •  W  ACROSS INDIA", font=FONT_REGION, fill=(253, 230, 138, 255))
    return img


def ease_out_cubic(u: float) -> float:
    return 1.0 - (1.0 - u) ** 3


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base_bg = make_base_bg()
    rendered_cards = [make_news_card(c) for c in CARDS]

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(RAW_MP4), fourcc, float(FPS), (W, H))

    # Subtle pulsing alert coordinates across the frame
    pins = [(440, 260), (960, 230), (1440, 260), (620, 560), (1260, 520), (470, 760), (1380, 770)]

    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        frame = base_bg.copy()
        d = ImageDraw.Draw(frame)

        # Pulsing crimson radar pings on background
        for px, py in pins:
            phase = ((t * 1.4) + (px + py) * 0.001) % 1.0
            rad = int(14 + phase * 88)
            alpha = int(115 * (1.0 - phase))
            d.ellipse((px - rad, py - rad, px + rad, py + rad), outline=(239, 68, 68, alpha), width=2)

        # Slight impact shake when a card slams in
        shake_x, shake_y = 0, 0
        for c in CARDS:
            dt = t - c["t_in"]
            if 0.24 <= dt <= 0.36:
                amp = 7.0 * (1.0 - (dt - 0.24) / 0.12)
                shake_x = int(math.sin(fi * 2.9) * amp)
                shake_y = int(math.cos(fi * 3.3) * amp)

        # Composite piling news cards
        for c, cimg in zip(CARDS, rendered_cards):
            dt = t - c["t_in"]
            if dt < 0:
                continue
            u = min(1.0, dt / 0.32)
            e = ease_out_cubic(u)
            cx = c["start"][0] + (c["target"][0] - c["start"][0]) * e + shake_x
            cy = c["start"][1] + (c["target"][1] - c["start"][1]) * e + shake_y
            paste_x = int(cx - cimg.width / 2)
            paste_y = int(cy - cimg.height / 2)
            frame.alpha_composite(cimg, (paste_x, paste_y))

        # Final dramatic summary overlay (3.55s → 5.0s)
        if t >= 3.55:
            p = min(1.0, (t - 3.55) / 0.38)
            ov = Image.new("RGBA", (W, H), (8, 12, 24, int(232 * ease_out_cubic(p))))
            od = ImageDraw.Draw(ov)
            if p > 0.25:
                tp = min(1.0, (p - 0.25) / 0.75)
                ta = int(255 * tp)
                # Red accent line
                lw = int(520 * tp)
                od.rectangle((W // 2 - lw // 2, 392, W // 2 + lw // 2, 398), fill=(239, 68, 68, ta))
                txt1 = "1.85 LAKH+ LIVES LOST IN 2025"
                tw1 = od.textlength(txt1, font=FONT_BIG)
                od.text((W // 2 - tw1 / 2, 420), txt1, font=FONT_BIG, fill=(255, 255, 255, ta))
                txt2 = "506 deaths every single day  •  Every second matters."
                tw2 = od.textlength(txt2, font=FONT_MED)
                od.text((W // 2 - tw2 / 2, 550), txt2, font=FONT_MED, fill=(245, 158, 11, ta))
                src = "Sources: MoRTH • The Hindu • Times of India • India Today • Hindustan Times • Ommcom News (2024–2025)"
                sw = od.textlength(src, font=FONT_SMALL)
                od.text((W // 2 - sw / 2, 1010), src, font=FONT_SMALL, fill=(148, 163, 184, ta))
            frame.alpha_composite(ov)

        bgr = cv2.cvtColor(np.array(frame.convert("RGB")), cv2.COLOR_RGB2BGR)
        writer.write(bgr)

    writer.release()

    # Transcode to H.264 yuv420p if ffmpeg is available (best compatibility with Clipchamp/CapCut/WhatsApp)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        cmd = [
            ffmpeg, "-y", "-i", str(RAW_MP4),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-preset", "medium", "-crf", "20", "-movflags", "+faststart",
            str(FINAL_MP4),
        ]
        subprocess.run(cmd, check=True)
        RAW_MP4.unlink(missing_ok=True)
        print(f"Encoded H.264 MP4 -> {FINAL_MP4} ({FINAL_MP4.stat().st_size:,} bytes)")
    else:
        RAW_MP4.replace(FINAL_MP4)
        print(f"Saved MP4 (mp4v) -> {FINAL_MP4} ({FINAL_MP4.stat().st_size:,} bytes) [ffmpeg not found]")


if __name__ == "__main__":
    main()
