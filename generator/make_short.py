"""
Brain Lag - Quiz-Short-Generator
Erzeugt aus einer JSON-Datei mit Quiz-Sets fertige YouTube-Shorts (1080x1920, MP4).

Benutzung:
    python make_short.py quizzes/week1.json            -> rendert alle Sets
    python make_short.py quizzes/week1.json 03-logic   -> rendert nur ein Set

Voraussetzungen: Python 3.9+, `pip install pillow numpy`, ffmpeg im PATH.
"""
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------- Look ----------
W, H, FPS = 1080, 1920, 30
BG = (14, 15, 26)
CARD = (30, 32, 50)
CARD_DIM = (22, 24, 38)
WHITE = (255, 255, 255)
GREY = (201, 204, 224)
DIM_TEXT = (110, 114, 140)
ACCENT = (255, 216, 77)      # Gelb
CYAN = (0, 229, 255)
PINK = (255, 46, 136)
RING_BG = (35, 38, 58)

# ---------- Timing (Sekunden) ----------
INTRO = 2.0
THINK = 5.0
REVEAL = 3.0
OUTRO = 2.5
DIFFICULTY = ["EASY", "MEDIUM", "HARD"]

HERE = Path(__file__).parent
FONT_BLACK = HERE / "fonts" / "ArchivoBlack-Regular.ttf"
FONT_SANS = HERE / "fonts" / "SpaceGrotesk.ttf"
OUT_DIR = HERE / "output"

_font_cache = {}


def font(kind, size):
    key = (kind, size)
    if key not in _font_cache:
        if kind == "black":
            f = ImageFont.truetype(str(FONT_BLACK), size)
        else:
            f = ImageFont.truetype(str(FONT_SANS), size)
            try:
                f.set_variation_by_axes([600 if kind == "bold" else 500])
            except Exception:
                pass
        _font_cache[key] = f
    return _font_cache[key]


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text_center(draw, y, text, fnt, fill, glitch=0):
    tw = draw.textlength(text, font=fnt)
    x = (W - tw) / 2
    if glitch:
        draw.text((x - glitch, y), text, font=fnt, fill=CYAN)
        draw.text((x + glitch, y), text, font=fnt, fill=PINK)
    draw.text((x, y), text, font=fnt, fill=fill)


def block_center(draw, y, text, fnt, fill, max_w, line_gap=1.2):
    lines = wrap(draw, text, fnt, max_w)
    lh = fnt.size * line_gap
    for i, line in enumerate(lines):
        text_center(draw, y + i * lh, line, fnt, fill)
    return y + len(lines) * lh


def ring(draw, cx, cy, r, width, frac, color):
    box = (cx - r, cy - r, cx + r, cy + r)
    draw.ellipse(box, outline=RING_BG, width=width)
    if frac > 0:
        draw.arc(box, -90, -90 + 360 * frac, fill=color, width=width)


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


# ---------- Szenen ----------
def draw_intro(img, quiz, t):
    d = ImageDraw.Draw(img)
    p = ease_out(t / 0.5)
    # Logo-Ring
    ring(d, W // 2, 560, 170, 26, 0.7 * p, ACCENT)
    text_center(d, 440, "?", font("black", 210), WHITE, glitch=6)
    # Kategorie
    cat = quiz["category"].upper()
    f = font("bold", 44)
    tw = d.textlength(cat, font=f)
    x0 = (W - tw) / 2 - 36
    d.rounded_rectangle((x0, 820, x0 + tw + 72, 900), radius=40, fill=ACCENT)
    text_center(d, 832, cat, f, BG)
    text_center(d, 980, "CAN YOU GET", font("black", 104), WHITE)
    text_center(d, 1100, "ALL 3?", font("black", 150), ACCENT, glitch=7)
    text_center(d, 1310, "Count your points!", font("sans", 48), GREY)


def draw_question(img, quiz, qi, t, reveal_t=None):
    d = ImageDraw.Draw(img)
    q = quiz["questions"][qi]
    # Kopfzeile
    head = f"QUESTION {qi + 1}/3"
    text_center(d, 150, head, font("bold", 40), GREY)
    diff = DIFFICULTY[qi]
    f = font("bold", 34)
    tw = d.textlength(diff, font=f)
    x0 = (W - tw) / 2 - 26
    d.rounded_rectangle((x0, 210, x0 + tw + 52, 268), radius=29, outline=ACCENT, width=4)
    text_center(d, 216, diff, f, ACCENT)

    # Frage
    fq = font("black", 66 if len(q["q"]) < 60 else 56)
    y = block_center(d, 320, q["q"], fq, WHITE, 900, 1.18)

    # Antwortkarten
    y = max(y + 50, 640)
    card_h, gap, x0, x1 = 120, 26, 90, W - 90
    letters = "ABCD"
    for i, opt in enumerate(q["options"]):
        top = y + i * (card_h + gap)
        appear = ease_out((t - 0.15 * i) / 0.35) if reveal_t is None else 1
        if appear <= 0:
            continue
        shift = int((1 - appear) * 60)
        correct = i == q["answer"]
        if reveal_t is None:
            fill, txt, badge_fill, badge_txt = CARD, WHITE, RING_BG, WHITE
        elif correct:
            fill, txt, badge_fill, badge_txt = ACCENT, BG, BG, ACCENT
        else:
            fill, txt, badge_fill, badge_txt = CARD_DIM, DIM_TEXT, CARD, DIM_TEXT
        d.rounded_rectangle((x0 + shift, top, x1 + shift, top + card_h), radius=28, fill=fill)
        d.ellipse((x0 + 24 + shift, top + 24, x0 + 96 + shift, top + 96), fill=badge_fill)
        fl = font("black", 40)
        lw = d.textlength(letters[i], font=fl)
        d.text((x0 + 60 - lw / 2 + shift, top + 33), letters[i], font=fl, fill=badge_txt)
        fo = font("bold", 50)
        d.text((x0 + 130 + shift, top + 30), opt, font=fo, fill=txt)
    bottom = y + 4 * (card_h + gap)

    if reveal_t is None:
        # Countdown-Ring
        left = max(0.0, THINK - t)
        cx, cy = W // 2, bottom + 130
        ring(d, cx, cy, 82, 16, left / THINK, ACCENT)
        n = str(max(1, math.ceil(left)))
        fn = font("black", 84)
        text_center(d, cy - 58, n, fn, WHITE)
    else:
        p = ease_out(reveal_t / 0.4)
        if p > 0:
            ex = q["explain"]
            fe = font("sans", 44)
            block_center(d, bottom + 40 + int((1 - p) * 30), ex, fe, GREY, 880, 1.25)


def draw_outro(img, t):
    d = ImageDraw.Draw(img)
    text_center(d, 530, "HOW MANY", font("black", 104), WHITE)
    text_center(d, 660, "DID YOU GET?", font("black", 104), ACCENT, glitch=7)
    text_center(d, 860, "Comment your score", font("bold", 56), WHITE)
    # 0/3 .. 3/3 Badges
    labels = ["0/3", "1/3", "2/3", "3/3"]
    f = font("black", 52)
    bw, gap = 190, 30
    x = (W - (4 * bw + 3 * gap)) / 2
    for i, lab in enumerate(labels):
        p = ease_out((t - 0.12 * i) / 0.3)
        if p <= 0:
            continue
        fill = ACCENT if i == 3 else CARD
        col = BG if i == 3 else WHITE
        d.rounded_rectangle((x, 980, x + bw, 1100), radius=26, fill=fill)
        lw = d.textlength(lab, font=f)
        d.text((x + (bw - lw) / 2, 1010), lab, font=f, fill=col)
        x += bw + gap
    text_center(d, 1220, "New quiz every day", font("sans", 46), GREY)


# ---------- Audio ----------
SR = 44100


def tone(freq, dur, vol=0.4, decay=8.0):
    t = np.arange(int(SR * dur)) / SR
    return vol * np.sin(2 * np.pi * freq * t) * np.exp(-decay * t)


def build_audio(total, events):
    buf = np.zeros(int(SR * total) + SR)
    for start, sig in events:
        i = int(start * SR)
        buf[i:i + len(sig)] += sig[: len(buf) - i]
    buf = np.clip(buf, -1, 1)
    return (buf * 32767).astype(np.int16)


def render(quiz):
    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"{quiz['id']}.mp4"
    wav = OUT_DIR / f"{quiz['id']}.wav"

    # Zeitplan
    scenes = [("intro", None, INTRO)]
    for qi in range(3):
        scenes.append(("think", qi, THINK))
        scenes.append(("reveal", qi, REVEAL))
    scenes.append(("outro", None, OUTRO))
    total = sum(s[2] for s in scenes)

    # Audio-Events
    tick = tone(1400, 0.06, 0.25, 60)
    ding = tone(880, 0.6, 0.35, 5) + tone(1320, 0.6, 0.2, 6)
    pop = tone(520, 0.15, 0.3, 25)
    events, t0 = [(0.05, pop)], 0.0
    for kind, qi, dur in scenes:
        if kind == "think":
            events += [(t0 + s, tick) for s in range(int(THINK))]
        elif kind == "reveal":
            events.append((t0, ding))
        elif kind == "outro":
            events.append((t0, pop))
        t0 += dur
    pcm = build_audio(total, events)
    with wave.open(str(wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    for kind, qi, dur in scenes:
        for f in range(int(dur * FPS)):
            t = f / FPS
            img = Image.new("RGB", (W, H), BG)
            if kind == "intro":
                draw_intro(img, quiz, t)
            elif kind == "think":
                draw_question(img, quiz, qi, t)
            elif kind == "reveal":
                draw_question(img, quiz, qi, THINK, reveal_t=t)
            else:
                draw_outro(img, t)
            proc.stdin.write(img.tobytes())
    proc.stdin.close()
    proc.wait()
    wav.unlink()
    print("fertig:", out)
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    quizzes = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    only = sys.argv[2] if len(sys.argv) > 2 else None
    for quiz in quizzes:
        if only and quiz["id"] != only:
            continue
        render(quiz)


if __name__ == "__main__":
    main()
