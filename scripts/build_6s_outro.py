"""Render a matching 6.0-second 1080p H.264 WhatsApp-ready MP4 outro for Kestrel.

Same visual language as kestrel_5s_news_intro_whatsapp.mp4, highlighting:
- Hardware prototype build in progress: 40% complete (animated progress bar)
- Kestrel lockup + Team Battleworld Tetras + Theme 3 PanIIT Odisha Summit 2027
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 30
DURATION = 6.0
TOTAL_FRAMES = int(FPS * DURATION)

OUT_DIR = Path(r"c:\Users\surij\Downloads\IIT_M\docs\visuals")
RAW_MP4 = OUT_DIR / "kestrel_6s_outro_raw.mp4"
FINAL_MP4 = OUT_DIR / "kestrel_6s_outro_whatsapp.mp4"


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


FONT_TOP = load_font(18, bold=True)
FONT_TITLE = load_font(94, bold=True, serif=True)
FONT_TAG = load_font(31, bold=False)
FONT_TEAM = load_font(24, bold=True)
FONT_MAST = load_font(21, bold=True)
FONT_CARD_H = load_font(34, bold=True, serif=True)
FONT_PCT = load_font(44, bold=True)
FONT_CHIP = load_font(20, bold=True)
FONT_SUB = load_font(20, bold=False)
FONT_FOOT = load_font(19, bold=False)


def ease_out_cubic(u: float) -> float:
    return 1.0 - (1.0 - u) ** 3


def make_base_bg() -> Image.Image:
    img = Image.new("RGBA", (W, H), (11, 17, 32, 255))
    d = ImageDraw.Draw(img)
    for x in range(0, W, 64):
        d.line((x, 0, x, H), fill=(22, 33, 56, 255), width=1)
    for y in range(0, H, 64):
        d.line((0, y, W, y), fill=(22, 33, 56, 255), width=1)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((W // 2 - 660, H // 2 - 420, W // 2 + 660, H // 2 + 420), fill=(27, 54, 93, 95))
    gd.ellipse((W // 2 - 360, H // 2 + 40, W // 2 + 360, H // 2 + 420), fill=(180, 83, 9, 44))
    glow = glow.filter(ImageFilter.GaussianBlur(130))
    img.alpha_composite(glow)
    # Matching top bar
    d.rectangle((0, 0, W, 44), fill=(27, 54, 93, 235))
    d.text((34, 10), "KESTREL  •  ROAD SAFETY INNOVATION CHALLENGE & HACKATHON 2027", font=FONT_TOP, fill=(241, 245, 249, 255))
    d.text((W - 315, 10), "THEME 3  •  EMERGENCY CARE", font=FONT_TOP, fill=(253, 230, 138, 255))
    return img


def make_status_card(progress_frac: float) -> Image.Image:
    cw, ch = 980, 276
    pad = 28
    canvas = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))

    # Drop shadow matching intro cards
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((pad + 6, pad + 12, pad + cw + 6, pad + ch + 12), radius=14, fill=(0, 0, 0, 175))
    shadow = shadow.filter(ImageFilter.GaussianBlur(12))
    canvas.alpha_composite(shadow)

    # Cream card matching intro newspaper cards
    card = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((pad, pad, pad + cw, pad + ch), radius=12, fill=(250, 248, 243, 255), outline=(210, 205, 194, 255), width=2)
    d.rounded_rectangle((pad, pad, pad + cw, pad + 10), radius=4, fill=(180, 83, 9, 255))

    # Card header row
    d.text((pad + 34, pad + 26), "HARDWARE PROTOTYPE STATUS", font=FONT_MAST, fill=(154, 52, 18, 255))
    badge = "IN PROGRESS"
    bw = d.textlength(badge, font=FONT_TOP)
    d.rounded_rectangle((pad + cw - bw - 56, pad + 22, pad + cw - 30, pad + 52), radius=5, fill=(254, 243, 199, 255), outline=(217, 119, 6, 255), width=1)
    d.text((pad + cw - bw - 43, pad + 26), badge, font=FONT_TOP, fill=(146, 64, 14, 255))
    d.line((pad + 34, pad + 62, pad + cw - 34, pad + 62), fill=(214, 209, 198, 255), width=2)

    # Main title + live % number
    d.text((pad + 34, pad + 80), "Physical Node Build — Currently In Progress", font=FONT_CARD_H, fill=(24, 24, 27, 255))
    pct_val = int(round(progress_frac * 40))
    pct_str = f"{pct_val}%"
    pw = d.textlength(pct_str, font=FONT_PCT)
    d.text((pad + cw - 34 - pw, pad + 72), pct_str, font=FONT_PCT, fill=(154, 52, 18, 255))

    # Progress bar track & fill (0 → 40%)
    bx1, by1, bx2, by2 = pad + 34, pad + 138, pad + cw - 34, pad + 170
    d.rounded_rectangle((bx1, by1, bx2, by2), radius=10, fill=(229, 224, 214, 255))
    fill_w = max(0, int((bx2 - bx1) * 0.40 * progress_frac))
    if fill_w > 12:
        d.rounded_rectangle((bx1, by1, bx1 + fill_w, by2), radius=10, fill=(217, 119, 6, 255))
    # Subtle 40% marker tick
    tx = bx1 + int((bx2 - bx1) * 0.40)
    d.line((tx, by1 - 6, tx, by2 + 6), fill=(27, 54, 93, 255), width=3)

    # Component milestone chips
    chips = [
        ("ESP32-S3 + Sensors", (22, 101, 52), (220, 252, 231)),
        ("SX1262 IN865 LoRa", (27, 54, 93), (219, 234, 254)),
        ("IP65 Enclosure & Field Test", (146, 64, 14), (254, 243, 199)),
    ]
    cx = pad + 34
    cy = pad + 194
    for label, fg, bg in chips:
        tw = d.textlength(label, font=FONT_CHIP)
        d.rounded_rectangle((cx, cy, cx + tw + 30, cy + 36), radius=7, fill=bg + (255,), outline=fg + (160,), width=1)
        d.text((cx + 15, cy + 5), label, font=FONT_CHIP, fill=fg + (255,))
        cx += int(tw + 44)

    d.text((pad + 34, pad + 240), "Software & web simulation live  •  Physical assembly continuing toward Final Pitch (Jan 9, 2027)", font=FONT_SUB, fill=(92, 88, 82, 255))

    canvas.alpha_composite(card)
    return canvas


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base_bg = make_base_bg()

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(RAW_MP4), fourcc, float(FPS), (W, H))

    pins = [(280, 240), (1640, 260), (260, 820), (1650, 800)]

    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        frame = base_bg.copy()
        d = ImageDraw.Draw(frame)

        # Subtle pulsing ambient rings
        for px, py in pins:
            phase = ((t * 0.9) + (px + py) * 0.0008) % 1.0
            rad = int(18 + phase * 110)
            alpha = int(70 * (1.0 - phase))
            d.ellipse((px - rad, py - rad, px + rad, py + rad), outline=(245, 158, 11, alpha), width=2)

        # Title block fade-in (0.0s → 0.8s)
        tp = ease_out_cubic(min(1.0, t / 0.8))
        ta = int(255 * tp)
        dy_title = int((1.0 - tp) * 28)

        # Small red/amber rule matching intro
        lw = int(420 * tp)
        d.rectangle((W // 2 - lw // 2, 148 + dy_title, W // 2 + lw // 2, 154 + dy_title), fill=(239, 68, 68, ta))

        title = "KESTREL"
        tw = d.textlength(title, font=FONT_TITLE)
        d.text((W // 2 - tw / 2, 168 + dy_title), title, font=FONT_TITLE, fill=(255, 255, 255, ta))

        tag = "Sees When It Can.  Hears When It Can't.  Calls 108 in Seconds."
        tgw = d.textlength(tag, font=FONT_TAG)
        d.text((W // 2 - tgw / 2, 286 + dy_title), tag, font=FONT_TAG, fill=(245, 158, 11, ta))

        team = "TEAM BATTLEWORLD TETRAS"
        tmw = d.textlength(team, font=FONT_TEAM)
        d.text((W // 2 - tmw / 2, 342 + dy_title), team, font=FONT_TEAM, fill=(148, 163, 184, ta))

        # Status card slides up (0.55s → 1.3s), progress bar fills (1.1s → 3.2s)
        if t >= 0.55:
            cp = ease_out_cubic(min(1.0, (t - 0.55) / 0.65))
            prog = ease_out_cubic(min(1.0, max(0.0, (t - 1.1) / 2.0)))
            card_img = make_status_card(prog)
            cy = int(585 + (1.0 - cp) * 140)
            frame.alpha_composite(card_img, (W // 2 - card_img.width // 2, cy - card_img.height // 2))

        # Bottom closing line (2.6s → 6.0s)
        if t >= 2.6:
            fp = min(1.0, (t - 2.6) / 0.6)
            fa = int(255 * fp)
            foot1 = "Thank you for watching  •  Every Second Matters."
            f1w = d.textlength(foot1, font=FONT_TEAM)
            d.text((W // 2 - f1w / 2, 855), foot1, font=FONT_TEAM, fill=(255, 255, 255, fa))
            foot2 = "PanIIT Odisha Summit 2027  •  kestrel-web-app-build.vercel.app"
            f2w = d.textlength(foot2, font=FONT_FOOT)
            d.text((W // 2 - f2w / 2, 902), foot2, font=FONT_FOOT, fill=(148, 163, 184, fa))

        # Clean fade to dark navy on final 0.55s
        if t >= 5.45:
            fo = min(1.0, (t - 5.45) / 0.55)
            fade = Image.new("RGBA", (W, H), (11, 17, 32, int(255 * fo)))
            frame.alpha_composite(fade)

        bgr = cv2.cvtColor(np.array(frame.convert("RGB")), cv2.COLOR_RGB2BGR)
        writer.write(bgr)

    writer.release()

    # Encode WhatsApp-ready H.264 + silent AAC + faststart
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ff, "-y",
        "-i", str(RAW_MP4),
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-shortest",
        "-c:v", "libx264", "-profile:v", "main", "-level", "4.0",
        "-pix_fmt", "yuv420p", "-crf", "22", "-preset", "medium",
        "-c:a", "aac", "-b:a", "96k",
        "-movflags", "+faststart",
        str(FINAL_MP4),
    ]
    subprocess.run(cmd, check=True)
    RAW_MP4.unlink(missing_ok=True)
    print(f"OK -> {FINAL_MP4} ({FINAL_MP4.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
