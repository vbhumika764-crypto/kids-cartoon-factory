"""
Turns a script (list of beats) into a finished video:
narration -> timeline -> animated frames (cairo) -> captions (ASS) -> music mix -> mp4.
Works for 16:9 long videos and 9:16 Shorts/Reels.
"""
import math
import os
import random
import subprocess

import cairocffi as cairo
import numpy as np

from .cast import draw_person, CAST
from .draw import (paper, hand_text, draw_icon, stroke_on, wobble_circle, fill_now, hexrgb, tint,
                   INK, GREY, rrect, ease_out)
from .music import make_bed, sfx, SR
from .voice import synthesize, read_wav

FPS = 24
LEAD_IN = 0.5
PAD_BEFORE = 0.22
GAP = 0.42
CHAPTER_EXTRA = 0.55
FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")


def prog(lt, start, dur):
    return max(0.0, min(1.0, (lt - start) / dur))


# ====================================================================== layouts
class Frame:
    """Everything a layout needs to know to draw one beat."""

    def __init__(self, W, H, vertical, beat, lt, dur, known, seed):
        self.W, self.H, self.V = W, H, vertical
        self.b, self.lt, self.dur, self.known, self.seed = beat, lt, dur, known, seed
        self.GY = H * (0.86 if vertical else 0.88)
        hero = beat["chars"][0]["who"] if beat["chars"] else "leo"
        self.hot = hexrgb(CAST[hero]["color"])

    def char(self, ctx, i, x, y, scale, facing=1, pose=None, appear_at=0.0):
        chars = self.b["chars"]
        if i >= len(chars):
            return
        ch = chars[i]
        pose = pose or ch["pose"]
        key = (ch["who"], i)
        ap = 1.0 if key in self.known else prog(self.lt, appear_at, 0.38)
        if pose in ("walk", "run") and self.b["layout"] not in ("path",):
            span = (0.09 if self.V else 0.08) * self.W * (2 if pose == "run" else 1)
            x += (-span + 2 * span * min(1.0, self.lt / max(1.0, self.dur))) * facing
        draw_person(ctx, ch["who"], x, y, scale, facing, pose, self.lt, ap, seed=i + self.seed)

    def text(self, ctx, x, y, size, max_w, start=0.15, key="text", color=INK):
        t = self.b.get(key) or ""
        if not t:
            return
        n = len(t.replace("*", ""))
        p = prog(self.lt, start, min(1.1, 0.12 + n * 0.035))
        hand_text(ctx, t, x, y, size, p, hot=self.hot, max_w=max_w, color=color)

    def icons(self, ctx, spots, start=0.35, stagger=0.28):
        for k, name in enumerate(self.b["icons"][:len(spots)]):
            x, y, s = spots[k]
            p = prog(self.lt, start + k * stagger, 0.75)
            if p > 0:
                bob = math.sin(self.lt * 1.6 + k) * 4 * s
                draw_icon(ctx, name, x, y + bob, s, ease_out(p))


def icon_spots(n, cx, cy, s, gap, vertical_stack=False):
    if n <= 1:
        return [(cx, cy, s)]
    sc = s * (0.8 if n == 2 else 0.64)
    g = gap * (0.85 if n == 3 else 1)
    if vertical_stack:
        return [(cx, cy + (k - (n - 1) / 2) * g, sc) for k in range(n)]
    return [(cx + (k - (n - 1) / 2) * g, cy, sc) for k in range(n)]


def L_one(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    n = len(F.b["icons"])
    if static:
        if V:
            F.text(ctx, W / 2, H * 0.17, 80, W * 0.86)
            F.icons(ctx, icon_spots(n, W * 0.70, H * 0.52, 1.05, H * 0.15, True))
        else:
            F.text(ctx, W / 2, H * 0.13, 84, W * 0.84)
            F.icons(ctx, icon_spots(n, W * 0.69, H * 0.54, 1.25, W * 0.17))
        return
    if V:
        F.char(ctx, 0, W * 0.32, F.GY, 1.5, 1)
        F.char(ctx, 1, W * 0.12, F.GY, 1.15, 1, appear_at=0.2)
    else:
        F.char(ctx, 0, W * 0.33, F.GY, 1.45, 1)
        F.char(ctx, 1, W * 0.14, F.GY, 1.1, 1, appear_at=0.2)


def L_two(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    n = len(F.b["icons"])
    if static:
        F.text(ctx, W / 2, H * (0.17 if V else 0.13), 80 if V else 84, W * 0.86)
        F.icons(ctx, icon_spots(n, W / 2, H * (0.42 if V else 0.44), 0.75, W * (0.22 if V else 0.12)))
        return
    s = 1.2 if V else 1.25
    F.char(ctx, 0, W * (0.27 if V else 0.3), F.GY, s, 1)
    F.char(ctx, 1, W * (0.73 if V else 0.7), F.GY, s, -1, appear_at=0.15)


def L_compare(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    if static:
        ctx.move_to(W / 2, H * 0.08)
        ctx.curve_to(W / 2 + 6, H * 0.4, W / 2 - 6, H * 0.6, W / 2, H * 0.96)
        stroke_on(ctx, ease_out(prog(F.lt, 0.0, 0.5)), INK, 5)
        cols = [hexrgb(CAST[c["who"]]["color"]) for c in F.b["chars"][:2]] + [INK, INK]
        for k, side in enumerate(("left", "right")):
            x = W * (0.25 if k == 0 else 0.75)
            t = F.b[side]
            p = prog(F.lt, 0.2 + k * 0.5, 0.6)
            hand_text(ctx, t, x, H * (0.27 if V else 0.13), 64 if V else 80, p, hot=cols[k],
                      max_w=W * 0.44, color=cols[k])
        ic = F.b["icons"]
        spots = [(W * 0.25, H * 0.45, 0.6), (W * 0.75, H * 0.45, 0.6)] if V else \
                [(W * 0.39, H * 0.47, 0.62), (W * 0.89, H * 0.47, 0.62)]
        for k, name in enumerate(ic[:2]):
            p = prog(F.lt, 0.5 + k * 0.5, 0.7)
            if p > 0:
                draw_icon(ctx, name, *spots[k], ease_out(p))
        return
    s = 0.95 if V else 1.15
    F.char(ctx, 0, W * (0.25 if V else 0.2), F.GY, s, 1)
    F.char(ctx, 1, W * (0.75 if V else 0.7), F.GY, s, 1, appear_at=0.5)


def L_icon(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    n = len(F.b["icons"]) or 1
    if static:
        F.text(ctx, W / 2, H * (0.17 if V else 0.12), 80 if V else 84, W * 0.86)
        if not F.b["icons"]:
            F.b["icons"] = ["question"]
        F.icons(ctx, icon_spots(n, W / 2, H * (0.45 if V else 0.5), 1.6 if V else 1.75,
                                W * (0.34 if V else 0.25)), start=0.2)
        return
    F.char(ctx, 0, W * (0.2 if V else 0.13), F.GY, 1.05 if V else 1.0, 1, appear_at=0.4)


def _road(ctx, W, H, V):
    if V:
        ctx.move_to(W * 0.02, H * 0.97)
        ctx.curve_to(W * 0.9, H * 0.88, W * 0.05, H * 0.62, W * 0.78, H * 0.42)
    else:
        ctx.move_to(W * 0.02, H * 0.97)
        ctx.curve_to(W * 0.45, H * 0.95, W * 0.4, H * 0.55, W * 0.84, H * 0.42)


def _bez(p0, p1, p2, p3, u):
    return tuple((1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b + 3 * (1 - u) * u ** 2 * c + u ** 3 * d
                 for a, b, c, d in zip(p0, p1, p2, p3))


def L_path(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    goal = F.b["icons"][0] if F.b["icons"] else "mountain"
    if static:
        p = ease_out(prog(F.lt, 0.0, 0.9))
        _road(ctx, W, H, V)
        stroke_on(ctx, p, INK, 6)
        ctx.save(); ctx.translate(0, 34)
        _road(ctx, W, H, V)
        stroke_on(ctx, p, INK, 3, 0.5)
        ctx.restore()
        gx, gy = (W * 0.82, H * 0.32) if V else (W * 0.88, H * 0.3)
        draw_icon(ctx, goal, gx, gy, 0.75 if V else 0.85, ease_out(prog(F.lt, 0.5, 0.8)))
        for k, name in enumerate(F.b["icons"][1:3]):
            pos = [(W * 0.25, H * 0.75), (W * 0.62, H * 0.6)] if not V else [(W * 0.72, H * 0.8), (W * 0.25, H * 0.6)]
            draw_icon(ctx, name, pos[k][0], pos[k][1], 0.5, ease_out(prog(F.lt, 0.8 + k * 0.3, 0.7)))
        if V:
            F.text(ctx, W / 2, H * 0.15, 78, W * 0.86)
        else:
            F.text(ctx, W * 0.33, H * 0.14, 80, W * 0.56)
        return
    if V:
        pts = ((W * 0.02, H * 0.97), (W * 0.9, H * 0.88), (W * 0.05, H * 0.62), (W * 0.78, H * 0.42))
    else:
        pts = ((W * 0.02, H * 0.97), (W * 0.45, H * 0.95), (W * 0.4, H * 0.55), (W * 0.84, H * 0.42))
    u = 0.08 + 0.5 * min(1.0, F.lt / max(1.0, F.dur))
    x, y = _bez(*pts, u)
    x2, _ = _bez(*pts, u + 0.01)
    ch = F.b["chars"]
    pose = ch[0]["pose"] if ch and ch[0]["pose"] in ("walk", "run", "tired", "celebrate") else "walk"
    F.char(ctx, 0, x, y + 16, (1.05 if V else 1.0) * (1.05 - u * 0.45), 1 if x2 >= x else -1, pose=pose)


def L_chapter(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    if static:
        t = F.b.get("text") or ""
        p = prog(F.lt, 0.15, 0.9)
        cx = W / 2 if V else W * 0.58
        cy = H * (0.36 if V else 0.42)
        h = hand_text(ctx, t, cx, cy, 104 if V else 120, p, hot=F.hot, max_w=W * (0.86 if V else 0.6))
        ctx.move_to(cx - W * 0.2, cy + h / 2 + 30)
        ctx.curve_to(cx - W * 0.05, cy + h / 2 + 18, cx + W * 0.08, cy + h / 2 + 40, cx + W * 0.2, cy + h / 2 + 24)
        stroke_on(ctx, ease_out(prog(F.lt, 0.7, 0.6)), F.hot, 7)
        if F.b["icons"]:
            draw_icon(ctx, F.b["icons"][0], cx, cy + h / 2 + (150 if V else 140), 0.6,
                      ease_out(prog(F.lt, 0.9, 0.7)))
        return
    F.char(ctx, 0, W * (0.5 if V else 0.17), F.GY, 1.35 if V else 1.3, 1,
           pose=(F.b["chars"][0]["pose"] if F.b["chars"] else "point"))


def L_quote(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    if static:
        t = F.b.get("text") or F.b["say"]
        if len(t) > 90:
            t = t[:87].rsplit(" ", 1)[0] + "..."
        cx = W / 2 if V else W * 0.58
        cy = H * (0.38 if V else 0.44)
        hand_text(ctx, "“", cx - W * (0.38 if V else 0.3), cy - 110, 220, prog(F.lt, 0, 0.2), color=F.hot)
        hand_text(ctx, t, cx, cy, 92 if V else 96, prog(F.lt, 0.2, 1.4), hot=F.hot,
                  max_w=W * (0.84 if V else 0.6))
        return
    F.char(ctx, 0, W * (0.5 if V else 0.15), F.GY, 1.25 if V else 1.1, 1,
           pose=(F.b["chars"][0]["pose"] if F.b["chars"] else "think"))


def L_crowd(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    if static:
        F.text(ctx, W / 2, H * (0.17 if V else 0.12), 80 if V else 84, W * 0.86)
        return
    rnd = random.Random(F.seed)
    cpose = F.b["chars"][1]["pose"] if len(F.b["chars"]) > 1 else "stand"
    rows = [(0.62, 0.48, 8), (0.75, 0.62, 7), (0.9, 0.78, 6)] if not V else [(0.56, 0.55, 4), (0.7, 0.7, 4), (0.86, 0.88, 3)]
    cx = W / 2
    for r, (yy, sc, n) in enumerate(rows):
        for k in range(n):
            x = W * (0.06 + 0.88 * (k + 0.5 * (r % 2)) / max(1, n - 0.5))
            if r == len(rows) - 1 and abs(x - cx) < W * 0.12:
                continue
            draw_person(ctx, "crowd", x, H * yy, sc, rnd.choice((1, -1)), cpose if r == len(rows) - 1 or cpose not in ('celebrate', 'run') else 'stand', F.lt + k, prog(F.lt, 0.05 * (r * n + k) * 0.3, 0.35), seed=k + r)
    F.char(ctx, 0, cx, F.GY + 10, 1.15 if V else 1.05, 1, appear_at=0.6)


def L_thought(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    bx, by = (W * 0.6, H * 0.4) if V else (W * 0.64, H * 0.4)
    bw, bh = (W * 0.7, H * 0.24) if V else (W * 0.5, H * 0.48)
    if static:
        p = ease_out(prog(F.lt, 0.15, 0.7))
        n = 9
        for i in range(n + 1):
            a = i / n * 2 * math.pi
            x = bx + math.cos(a) * bw / 2
            y = by + math.sin(a) * bh / 2
            if i == 0:
                ctx.move_to(x, y)
            else:
                a0 = (i - 0.5) / n * 2 * math.pi
                ctx.curve_to(bx + math.cos(a0 - 0.12) * bw * 0.62, by + math.sin(a0 - 0.12) * bh * 0.66,
                             bx + math.cos(a0 + 0.12) * bw * 0.62, by + math.sin(a0 + 0.12) * bh * 0.66, x, y)
        stroke_on(ctx, p, INK, 5)
        sc = 1.45 if V else 1.3
        hx, hy = W * 0.3 + 70 * sc, F.GY - 330 * sc
        tx, ty = bx - bw * 0.36, by + bh * 0.42
        for k, r in enumerate((10, 16, 24)):
            if p > 0.25 + k * 0.2:
                f = 0.25 + k * 0.25
                wobble_circle(ctx, hx + (tx - hx) * f, hy + (ty - hy) * f, r, seed=k)
                stroke_on(ctx, 1, INK, 4)
        n_i = len(F.b["icons"])
        F.icons(ctx, icon_spots(n_i, bx, by, 0.95 if not V else 0.8, bw * 0.3), start=0.6)
        if F.b.get("text"):
            F.text(ctx, W / 2, H * (0.17 if V else 0.1), 76 if V else 72, W * 0.86)
        return
    F.char(ctx, 0, W * 0.3, F.GY, 1.45 if V else 1.3, 1,
           pose=(F.b["chars"][0]["pose"] if F.b["chars"] else "think"))


def L_list(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    bx, by = (W * 0.08, H * 0.27) if V else (W * 0.42, H * 0.22)
    bw = W * (0.84 if V else 0.5)
    items = F.b["items"]
    rh = 120 if V else 118
    if static:
        F.text(ctx, W / 2 if V else W * 0.5, H * (0.17 if V else 0.11), 78 if V else 80, W * 0.86)
        rrect(ctx, bx, by, bw, rh * len(items) + 60, 18)
        stroke_on(ctx, ease_out(prog(F.lt, 0.1, 0.6)), INK, 5)
        for k, it in enumerate(items):
            st = 0.5 + k * 0.6
            y = by + 40 + rh * k + rh / 2
            ctx.rectangle(bx + 40, y - 24, 48, 48)
            stroke_on(ctx, ease_out(prog(F.lt, st, 0.3)), INK, 4.5)
            hand_text(ctx, it, bx + 120, y, 66 if V else 64, prog(F.lt, st + 0.15, 0.6), align="left",
                      max_w=bw - 150)
            pc = prog(F.lt, st + 0.6, 0.3)
            if pc > 0:
                ctx.move_to(bx + 46, y - 2); ctx.line_to(bx + 62, y + 18); ctx.line_to(bx + 96, y - 34)
                stroke_on(ctx, ease_out(pc), F.hot, 7)
        return
    if not V:
        F.char(ctx, 0, W * 0.2, F.GY, 1.3, 1, pose=(F.b["chars"][0]["pose"] if F.b["chars"] else "point"))
    else:
        F.char(ctx, 0, W * 0.5, F.GY, 1.2, 1, pose=(F.b["chars"][0]["pose"] if F.b["chars"] else "point"))


def L_end(ctx, F, static):
    W, H, V = F.W, F.H, F.V
    if static:
        hand_text(ctx, F.b.get("text", ""), W / 2, H * (0.3 if V else 0.28), 90, prog(F.lt, 0.2, 1.0),
                  hot=F.hot, max_w=W * 0.8)
        return
    F.char(ctx, 0, W * 0.5, F.GY, 1.35, 1, pose="wave")


LAYOUT_FN = {"one": L_one, "two": L_two, "compare": L_compare, "icon": L_icon, "path": L_path,
             "chapter": L_chapter, "quote": L_quote, "crowd": L_crowd, "thought": L_thought,
             "list": L_list, "end": L_end}
SETTLE = {"list": 4.0, "compare": 1.8, "path": 1.8, "quote": 2.0}


# ====================================================================== captions
def _ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def chunk_words(text, n=7):
    words = text.split()
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= n or (len(cur) >= 3 and w[-1] in ",.;:!?"):
            out.append(" ".join(cur)); cur = []
    if cur:
        if out and len(cur) <= 2:
            out[-1] += " " + " ".join(cur)
        else:
            out.append(" ".join(cur))
    return out


def write_ass(path, cues, W, H, vertical):
    # Shorts/Reels: big one-line captions ABOVE the bottom 21% that YouTube/Facebook cover with
    # the title, channel name and buttons (they used to sit right under those and could not be read)
    size = 96 if vertical else 62
    mv = int(H * 0.035) if not vertical else int(H * 0.21)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Patrick Hand,{size},&H002E2928,&H002E2928,&H00F5F9FB,&H00000000,{1 if vertical else 0},0,0,0,100,100,0,0,1,{7 if vertical else 5},0,2,70,70,{mv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(path, "w") as f:
        f.write(head)
        for a, b, t in cues:
            t = t.replace("*", "").replace("{", "(").replace("}", ")")
            f.write(f"Dialogue: 0,{_ts(a)},{_ts(b)},Cap,,0,0,0,,{t}\n")


# ====================================================================== main render
def plan(beats, voices, vertical, end_text=None):
    t = 0.05 if vertical else LEAD_IN          # Shorts start talking at once (no silent first second)
    tl = []
    for b, (wav, d) in zip(beats, voices):
        pre = PAD_BEFORE + (0.35 if b["layout"] == "chapter" else 0)
        post = GAP + (CHAPTER_EXTRA if b["layout"] == "chapter" else 0)
        tl.append({"beat": b, "start": t, "vstart": t + pre, "wav": wav, "vdur": d, "end": t + pre + d + post})
        t = tl[-1]["end"]
    if end_text:
        tl.append({"beat": {"layout": "end", "chars": [{"who": "leo", "pose": "wave"}], "icons": [],
                            "text": end_text, "say": ""}, "start": t, "vstart": t, "wav": None, "vdur": 0,
                   "end": t + 7.0})
        t += 7.0
    return tl, t


def build_audio(tl, total, out_wav, seed, music_vol=0.12):
    n = int(total * SR) + SR
    voice = np.zeros(n, np.float32)
    fx = np.zeros(n, np.float32)
    prev_chars = set()
    for k, seg in enumerate(tl):
        if seg["wav"]:
            a, sr = read_wav(seg["wav"])
            if sr != SR:
                x = np.linspace(0, len(a) - 1, int(len(a) * SR / sr))
                a = np.interp(x, np.arange(len(a)), a).astype(np.float32)
            s0 = int(seg["vstart"] * SR)
            voice[s0:s0 + len(a)] += a[: n - s0]
        b = seg["beat"]
        s0 = int(seg["start"] * SR)
        if b["layout"] == "chapter":
            w = sfx("swish") * 0.35
            fx[s0:s0 + len(w)] += w
        cur = {c["who"] for c in b["chars"]}
        if cur - prev_chars:
            p = sfx("pop") * 0.18
            fx[s0 + 1200:s0 + 1200 + len(p)] += p
        prev_chars = cur
    bed = make_bed(total + 1, seed)[:n]
    bed = np.pad(bed, (0, n - len(bed)))
    env = np.convolve(np.abs(voice), np.ones(4800) / 4800, mode="same")
    duck = 1.0 - 0.45 * np.clip(env / 0.08, 0, 1)
    mix = voice * 0.95 + bed * music_vol * duck + fx
    mix /= max(1.0, float(np.max(np.abs(mix))) / 0.97)
    from .voice import write_wav
    write_wav(out_wav, mix, SR)


def render(ep, cfg, workdir, out_mp4, vertical=False, seed=0, engine=None, max_seconds=None):
    os.makedirs(workdir, exist_ok=True)
    beats = ep["beats"]
    W, H = (1080, 1920) if vertical else (1920, 1080)
    if vertical and beats and not beats[0].get("text"):
        # the hook must be readable on the very first frame of a Short (that frame decides the swipe)
        beats[0]["text"] = ep.get("hook_text") or ep.get("title", "")
    lift = -H * 0.12 if vertical else 0.0       # Shorts: move the scene up, clear of the captions + app buttons
    vc = cfg["voice"]
    print(f"   voice: {len(beats)} lines")
    voices = synthesize([b["say"] for b in beats], vc, os.path.join(workdir, "..", "voice_cache"), engine)
    end_text = None if vertical else cfg.get("end_text", "If this helped, *subscribe* for more.")
    tl, total = plan(beats, voices, vertical, end_text)
    if max_seconds and total > max_seconds:
        keep = [s for s in tl if s["end"] <= max_seconds - 0.2] or tl[:1]
        tl, total = keep, keep[-1]["end"]
    print(f"   length: {total:.0f}s")
    wav = os.path.join(workdir, "mix.wav")
    build_audio(tl, total, wav, seed, cfg.get("music_volume", 0.12))

    cues = []
    for seg in tl:
        if not seg["wav"]:
            continue
        chunks = chunk_words(seg["beat"]["say"], 4 if vertical else 8)
        tot = sum(len(c) for c in chunks) or 1
        t = seg["vstart"]
        for c in chunks:
            d = seg["vdur"] * len(c) / tot
            cues.append((t, t + d, c))
            t += d
    ass = os.path.join(workdir, "captions.ass")
    write_ass(ass, cues, W, H, vertical)

    base = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    paper(cairo.Context(base), W, H, seed)
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surf)
    vf = f"subtitles={ass}:fontsdir={FONTS_DIR}" if cfg.get("captions", True) else "null"
    wm = cfg.get("watermark")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav, "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
           "-tune", "animation", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
           "-ar", "48000", "-shortest", "-movflags", "+faststart", out_mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(total * FPS)
    si = 0
    cache = None
    cache_for = -1
    known = set()
    for fi in range(nframes):
        t = fi / FPS
        while si < len(tl) - 1 and t >= tl[si]["end"]:
            si += 1
        seg = tl[si]
        b = seg["beat"]
        if cache_for != si:
            prev = tl[si - 1]["beat"] if si > 0 else None
            known = set()
            if prev and prev["layout"] == b["layout"]:
                for i, (c1, c2) in enumerate(zip(prev["chars"], b["chars"])):
                    if c1["who"] == c2["who"]:
                        known.add((c2["who"], i))
            cache = None
            cache_for = si
        lt = t - seg["start"]
        if si == 0:
            lt += SETTLE.get(b["layout"], 2.4)  # first frame already shows the full scene (no blank page)
        F = Frame(W, H, vertical, b, lt, seg["end"] - seg["start"], known, si)
        fn = LAYOUT_FN.get(b["layout"], L_one)
        settled = lt >= SETTLE.get(b["layout"], 2.4)
        if cache is not None:
            ctx.set_source_surface(cache)
            ctx.paint()
        else:
            ctx.set_source_surface(base)
            ctx.paint()
            ctx.save()
            ctx.translate(0, lift)
            fn(ctx, F, True)
            ctx.restore()
            if wm:
                hand_text(ctx, wm, W - 150, H - 40 if not vertical else 120, 30, 1.0, color=GREY, bold=False)
            if settled:
                cache = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
                cc = cairo.Context(cache)
                cc.set_source_surface(surf)
                cc.paint()
        ctx.save()
        ctx.translate(0, lift)
        fn(ctx, F, False)
        ctx.restore()
        surf.flush()
        proc.stdin.write(bytes(surf.get_data()))
        if fi % (FPS * 60) == 0:
            print(f"   frame {fi}/{nframes}")
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return total


def thumbnail(ep, path, seed=0):
    W, H = 1280, 720
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    c = cairo.Context(s)
    paper(c, W, H, seed)
    hero = ep.get("hero", "leo")
    col = hexrgb(CAST[hero]["color"])
    c.arc(330, 420, 250, 0, 2 * math.pi)
    fill_now(c, tint(col, 0.9))
    draw_person(c, hero, 300, 690, 1.75, 1, ep.get("thumbnail_pose", "sad"), 1.3, 1.0)
    ic = ep.get("thumbnail_icon")
    if ic:
        draw_icon(c, ic, 520, 200, 0.7, 1.0, 6)
    hand_text(c, ep.get("thumbnail_text", ep["title"]), 920, 360, 118, 1.0, hot=col, max_w=640)
    png = path + ".png"
    s.write_to_png(png)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", png, "-q:v", "3", path], check=True)
    os.remove(png)
