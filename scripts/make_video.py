"""Render the weekly ~90 s "Blueprint" recap video (MP4, 1920x1080) from an issue JSON.

Usage: python scripts/make_video.py 2026-12-07 [--preview]
  --preview  only write a few still frames to out/ (fast check of the layout)

Outputs (in out/):  video-<date>.mp4, thumb-<date>.png, youtube-<date>.txt (title + description + chapters)
Fonts: drop Inter-Regular.ttf, InterTight-ExtraBold.ttf, JetBrainsMono-Regular.ttf into assets/fonts/ to use the
spec fonts; otherwise Segoe UI / Consolas are used.
"""
import math
import subprocess
import sys
import wave
from functools import lru_cache
from urllib.parse import urlparse

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import OUT, ROOT, load_config, load_issue, stories

W, H, FPS = 1920, 1080, 30
GROUND, MAIN, INK, ACCENT = (14, 26, 43), (61, 214, 196), (234, 242, 248), (255, 138, 61)
COLORS = {"ink": INK, "main": MAIN, "accent": ACCENT}
SECTION_TAG = {"top": "TOP STORY", "research": "RESEARCH", "robots": "HUMANOIDS & ROBOTS",
               "infra": "CHIPS & INFRASTRUCTURE", "opensource": "OPEN SOURCE", "money": "MONEY",
               "policy": "POLICY", "watch": "NEXT WEEK"}
DEFAULT_DRAWING = {"top": "humanoid", "research": "graph", "robots": "humanoid", "infra": "chip",
                   "opensource": "arm_cube", "money": "graph", "policy": "document", "watch": "stack"}
ROBOT_DRAWINGS = {"humanoid", "arm_cube", "motion", "cup", "aircraft", "excavator", "cell", "quadruped", "hand"}
FONTS_DIR = ROOT / "assets" / "fonts"
WIN = "C:/Windows/Fonts/"


@lru_cache(None)
def font(kind, size):
    options = {
        "head": [FONTS_DIR / "InterTight-ExtraBold.ttf", WIN + "seguibl.ttf", WIN + "segoeuib.ttf", "DejaVuSans-Bold.ttf"],
        "text": [FONTS_DIR / "Inter-Regular.ttf", WIN + "segoeui.ttf", "DejaVuSans.ttf"],
        "mono": [FONTS_DIR / "JetBrainsMono-Regular.ttf", WIN + "consola.ttf", "DejaVuSansMono.ttf"],
    }[kind]
    for f in options:
        try:
            return ImageFont.truetype(str(f), size)
        except OSError:
            continue
    return ImageFont.load_default(size)


# ---------------------------------------------------------------- drawings (unit box, y down)
def circle(cx, cy, r, n=36):
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def d_humanoid(t):
    a = 0.5 * math.sin(2.2 * t)
    ex, ey = 0.74, 0.2
    return [(circle(0.5, 0.12, 0.07), "ink"), ([(0.45, 0.115), (0.55, 0.115)], "main"),
            ([(0.5, 0.19), (0.5, 0.23)], "ink"),
            ([(0.38, 0.23), (0.62, 0.23), (0.6, 0.52), (0.4, 0.52), (0.38, 0.23)], "ink"),
            (circle(0.5, 0.33, 0.03), "accent"),
            ([(0.38, 0.25), (0.31, 0.38), (0.29, 0.52)], "ink"),
            ([(0.62, 0.25), (ex, ey), (ex + 0.11 * math.sin(a), ey - 0.11 * math.cos(a))], "ink"),
            ([(0.44, 0.52), (0.43, 0.75), (0.42, 0.95)], "ink"), ([(0.56, 0.52), (0.57, 0.75), (0.58, 0.95)], "ink"),
            ([(0.35, 0.95), (0.46, 0.95)], "ink"), ([(0.54, 0.95), (0.65, 0.95)], "ink"),
            ([(0.1, 0.97), (0.9, 0.97)], "main")]


def d_arm_cube(t):
    g = 0.012 * math.sin(3 * t)
    out = [([(0.05, 0.9), (0.95, 0.9)], "main"), ([(0.12, 0.9), (0.15, 0.82), (0.3, 0.82), (0.33, 0.9)], "ink"),
           ([(0.22, 0.82), (0.25, 0.5), (0.55, 0.45), (0.6, 0.62)], "ink"),
           (circle(0.25, 0.5, 0.025), "main"), (circle(0.55, 0.45, 0.025), "main"),
           ([(0.54 - g, 0.68), (0.54 - g, 0.62), (0.66 + g, 0.62), (0.66 + g, 0.68)], "ink"),
           (rect(0.56, 0.68, 0.64, 0.76), "accent")]
    for k in range(3):
        x, y = 0.6 + k * 0.05, 0.06 + k * 0.05
        out.append((rect(x, y, x + 0.3, y + 0.2), "main"))
    return out


def d_motion(t):
    a = 0.9 * math.sin(1.6 * t)
    hx, hy = 0.2, 0.33
    rx, ry = 0.8, 0.55
    return [(circle(0.2, 0.2, 0.05), "main"), ([(0.2, 0.25), (0.2, 0.58)], "main"),
            ([(0.2, 0.58), (0.14, 0.85)], "main"), ([(0.2, 0.58), (0.26, 0.85)], "main"),
            ([(hx, hy), (hx + 0.14 * math.cos(a), hy - 0.14 * math.sin(a))], "main"),
            ([(0.36, 0.5), (0.58, 0.5)], "accent"), ([(0.54, 0.46), (0.58, 0.5), (0.54, 0.54)], "accent"),
            ([(0.68, 0.9), (0.92, 0.9)], "ink"), ([(0.8, 0.9), (rx, ry)], "ink"), (circle(rx, ry, 0.025), "main"),
            ([(rx, ry), (rx + 0.16 * math.cos(a), ry - 0.16 * math.sin(a))], "ink")]


def d_cup(t):
    nudge = 0.1 * ease((t - 1.5) / 0.4)
    follow = 0.1 * ease((t - 2.2) / 0.8)
    cx = 0.62 + nudge
    tx = 0.62 + follow
    return [([(0.05, 0.8), (0.95, 0.8)], "main"), ([(0.1, 0.8), (0.2, 0.7), (0.3, 0.8)], "ink"),
            ([(0.2, 0.7), (0.3, 0.35), (tx, 0.45), (tx, 0.58)], "ink"), (circle(0.3, 0.35, 0.025), "main"),
            ([(tx - 0.05, 0.62), (tx - 0.05, 0.58), (tx + 0.05, 0.58), (tx + 0.05, 0.62)], "ink"),
            ([(cx - 0.05, 0.66), (cx - 0.04, 0.8), (cx + 0.04, 0.8), (cx + 0.05, 0.66), (cx - 0.05, 0.66)], "accent"),
            ([(0.62, 0.9), (0.72, 0.9)], "main"), ([(0.69, 0.87), (0.72, 0.9), (0.69, 0.93)], "main")]


def d_interfaces(t):
    hi = int(max(t - 1.5, 0) / 1.3) % 3 if t > 1.5 else -1
    c = lambda i: "accent" if i == hi else "ink"
    return [(rect(0.05, 0.3, 0.3, 0.65), c(0)), (rect(0.08, 0.33, 0.27, 0.6), "main"),
            ([(0.37, 0.48), (0.42, 0.4), (0.58, 0.4), (0.63, 0.48), (0.6, 0.6), (0.53, 0.55), (0.47, 0.55),
              (0.4, 0.6), (0.37, 0.48)], c(1)), (circle(0.45, 0.47, 0.02), "main"), (circle(0.55, 0.47, 0.02), "main"),
            ([(0.7, 0.7), (0.95, 0.7)], c(2)), ([(0.78, 0.7), (0.8, 0.45), (0.92, 0.38), (0.94, 0.48)], c(2)),
            (circle(0.8, 0.45, 0.02), "main"), ([(0.05, 0.85), (0.95, 0.85)], "main")]


def d_aircraft(t):
    dy = 0.015 * math.sin(2.5 * t)
    scan = 0.5 + 0.5 * math.sin(1.5 * t)
    sx = 0.3 + 0.35 * scan
    return [([(0.02, 0.3), (0.1, 0.24), (0.85, 0.24), (0.97, 0.3), (0.85, 0.36), (0.1, 0.36), (0.02, 0.3)], "ink"),
            ([(0.35, 0.36), (0.55, 0.5), (0.62, 0.5), (0.5, 0.36)], "ink"),
            ([(0.85, 0.24), (0.92, 0.08), (0.97, 0.08), (0.95, 0.27)], "ink"),
            (circle(0.3, 0.6, 0.035), "ink"), ([(0.3, 0.64), (0.3, 0.8)], "ink"), ([(0.3, 0.8), (0.26, 0.95)], "ink"),
            ([(0.3, 0.8), (0.34, 0.95)], "ink"), ([(0.3, 0.68), (0.37, 0.62)], "ink"),
            ([(0.32, 0.6), (sx, 0.37)], "accent"),
            ([(0.7, 0.62 + dy), (0.86, 0.62 + dy)], "main"), (circle(0.7, 0.6 + dy, 0.035), "main"),
            (circle(0.86, 0.6 + dy, 0.035), "main"), (rect(0.75, 0.6 + dy, 0.81, 0.65 + dy), "ink"),
            ([(0.02, 0.96), (0.98, 0.96)], "main")]


def d_chip(t):
    out = [(rect(0.08, 0.35, 0.38, 0.65), "ink"), (rect(0.14, 0.41, 0.32, 0.59), "main")]
    for k in range(5):
        y = 0.39 + k * 0.055
        out += [([(0.03, y), (0.08, y)], "ink"), ([(0.38, y), (0.43, y)], "ink")]
    targets = [(0.82, 0.18), (0.82, 0.5), (0.82, 0.82)]
    for i, (x, y) in enumerate(targets):
        out.append(([(0.43, 0.5), (x - 0.08, y)], "main"))
        out += [(circle(x, y - 0.06, 0.04), "ink"), (rect(x - 0.06, y - 0.02, x + 0.06, y + 0.08), "ink")]
        p = ((t * 0.7) + i * 0.33) % 1
        px, py = 0.43 + (x - 0.08 - 0.43) * p, 0.5 + (y - 0.5) * p
        out.append((circle(px, py, 0.015, 12), "accent"))
    return out


def d_excavator(t):
    a = 0.35 * math.sin(1.4 * t)
    bx, by = 0.42, 0.55
    ex, ey = bx + 0.28 * math.cos(-0.6 + a), by + 0.28 * math.sin(-0.6 + a)
    kx, ky = ex + 0.15, ey + 0.2
    return [([(0.05, 0.85), (0.6, 0.85)], "main"),
            ([(0.1, 0.72), (0.48, 0.72), (0.52, 0.78), (0.48, 0.84), (0.1, 0.84), (0.06, 0.78), (0.1, 0.72)], "ink"),
            (circle(0.14, 0.78, 0.03), "main"), (circle(0.44, 0.78, 0.03), "main"),
            (rect(0.14, 0.5, 0.42, 0.72), "ink"), (rect(0.16, 0.53, 0.26, 0.64), "main"),
            ([(bx, by), (ex, ey), (kx, ky)], "accent"),
            ([(kx - 0.05, ky), (kx + 0.04, ky + 0.05), (kx + 0.05, ky - 0.03)], "accent"),
            (rect(0.7, 0.62, 0.95, 0.67), "ink"), (rect(0.75, 0.44, 0.9, 0.58), "ink"),
            ([(0.825, 0.58), (0.825, 0.62)], "ink"), ([(0.72, 0.67), (0.72, 0.85)], "ink"),
            ([(0.93, 0.67), (0.93, 0.85)], "ink"), ([(0.6, 0.55), (0.7, 0.5)], "main")]


def d_cell(t):
    out = [(rect(0.05, 0.08, 0.95, 0.92), "main"), ([(0.05, 0.75), (0.95, 0.75)], "ink"),
           ([(0.05, 0.82), (0.95, 0.82)], "ink")]
    s = 0.04 * math.sin(2 * t)
    out += [([(0.35, 0.08), (0.35, 0.3), (0.42 + s, 0.5), (0.45 + s, 0.62)], "ink"),
            ([(0.65, 0.08), (0.65, 0.3), (0.58 - s, 0.5), (0.55 - s, 0.62)], "ink"),
            (circle(0.35, 0.3, 0.022), "main"), (circle(0.65, 0.3, 0.022), "main")]
    for k in range(4):
        x = ((t * 0.12 + k * 0.25) % 1.0) * 0.86 + 0.07
        out.append((rect(x - 0.03, 0.69, x + 0.03, 0.75), "accent"))
    return out


def d_quadruped(t):
    x0 = -0.3 + min(t / 2.5, 1) * 0.35
    out = [(rect(x0 + 0.1, 0.45, x0 + 0.45, 0.58), "ink"), (rect(x0 + 0.45, 0.4, x0 + 0.55, 0.5), "ink")]
    for i, lx in enumerate([0.13, 0.22, 0.34, 0.43]):
        ph = math.sin(5 * t + (i % 2) * math.pi) * (0.04 if t < 2.5 else 0.0)
        out.append(([(x0 + lx, 0.58), (x0 + lx + 0.04 + ph, 0.7), (x0 + lx + ph, 0.82)], "ink"))
    out.append(([(0.0, 0.83), (1.0, 0.83)], "main"))
    out += [(rect(0.62, 0.1, 0.92, 0.5), "main")] + [([(0.66, y), (0.88, y)], "main") for y in (0.17, 0.23, 0.29, 0.35)]
    st = ease((t - 2.8) / 0.25)
    if st > 0:
        r = 0.09 * (1.4 - 0.4 * st)
        out += [(circle(0.8, 0.4, r), "accent"), (circle(0.8, 0.4, r * 0.75), "accent")]
    return out


def d_hand(t):
    curl = 0.5 + 0.5 * math.sin(1.4 * t - 1.5)
    out = [([(0.3, 0.95), (0.3, 0.55), (0.72, 0.55), (0.72, 0.95)], "ink")]
    for i, (x, ln) in enumerate([(0.34, 0.12), (0.45, 0.14), (0.56, 0.13), (0.67, 0.1)]):
        pts, ang, px, py = [(x, 0.55)], -math.pi / 2, x, 0.55
        for _ in range(3):
            ang += curl * 0.55
            px, py = px + ln * math.cos(ang), py + ln * math.sin(ang)
            pts.append((px, py))
        out.append((pts, "ink"))
        out += [(circle(p[0], p[1], 0.012, 10), "main") for p in pts[1:-1]]
    a2 = math.pi + 0.6 - curl * 0.8
    out.append(([(0.3, 0.75), (0.2, 0.65), (0.2 + 0.12 * math.cos(a2), 0.65 + 0.12 * math.sin(a2))], "ink"))
    out.append(([(0.25, 0.95), (0.77, 0.95)], "main"))
    return out


def d_document(t):
    out = [([(0.25, 0.08), (0.65, 0.08), (0.78, 0.2), (0.78, 0.92), (0.25, 0.92), (0.25, 0.08)], "ink"),
           ([(0.65, 0.08), (0.65, 0.2), (0.78, 0.2)], "ink")]
    out += [([(0.32, y), (0.71, y)], "main") for y in (0.3, 0.38, 0.46, 0.54, 0.62)]
    st = ease((t - 2.5) / 0.25)
    if st > 0:
        out.append((circle(0.62, 0.78, 0.08 * (1.4 - 0.4 * st)), "accent"))
    return out


def d_graph(t):
    pts = [(0.12 + k * 0.1, 0.8 - 0.55 * (k / 7) ** 1.6 - 0.03 * math.sin(k * 1.7)) for k in range(8)]
    return [([(0.1, 0.08), (0.1, 0.88), (0.92, 0.88)], "main"), (pts, "accent"),
            ] + [(circle(x, y, 0.015, 12), "ink") for x, y in pts]


def d_drone(t):
    dy = 0.03 * math.sin(2 * t)
    out = [(rect(0.4, 0.45 + dy, 0.6, 0.55 + dy), "ink"),
           ([(0.25, 0.35 + dy), (0.75, 0.65 + dy)], "ink"), ([(0.75, 0.35 + dy), (0.25, 0.65 + dy)], "ink")]
    out += [(circle(x, y + dy, 0.08), "main") for x, y in [(0.25, 0.35), (0.75, 0.35), (0.25, 0.65), (0.75, 0.65)]]
    return out


def d_stack(t):
    out = []
    for k in range(5):
        if t > k * 0.4:
            o = k * 0.04
            out.append((rect(0.15 + o, 0.55 - o, 0.75 + o, 0.9 - o), "main" if k < 4 else "ink"))
    out.append(([(0.25, 0.62 - 0.16), (0.6, 0.62 - 0.16)], "accent"))
    return out


DRAW = {"humanoid": d_humanoid, "arm_cube": d_arm_cube, "motion": d_motion, "cup": d_cup, "interfaces": d_interfaces,
        "aircraft": d_aircraft, "chip": d_chip, "excavator": d_excavator, "cell": d_cell, "quadruped": d_quadruped,
        "hand": d_hand, "document": d_document, "graph": d_graph, "drone": d_drone, "stack": d_stack}


def reveal(polys, p):
    """Keep the first fraction p of the total stroke length (stroke draws itself in)."""
    lens = []
    for pts, _ in polys:
        lens.append([math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)])
    budget = p * sum(sum(l) for l in lens)
    out = []
    for (pts, col), seg in zip(polys, lens):
        if budget <= 0:
            break
        keep = [pts[0]]
        for i, L in enumerate(seg):
            if budget >= L:
                keep.append(pts[i + 1]); budget -= L
            else:
                f = budget / L if L else 0
                a, b = pts[i], pts[i + 1]
                keep.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)); budget = 0
                break
        out.append((keep, col))
    return out


# ---------------------------------------------------------------- scenes
def wrap(text, f, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if f.getlength(t) <= width or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def build_scenes(issue, cfg):
    items = list(stories(issue))
    total = len(items) + 2
    scenes = [dict(tag="PHYSICAL AI WEEKLY", headline="Physical AI Weekly", figure=issue["week_label"],
                   detail=f"{len(items)} stories · every one checked against its source",
                   source=f"Issue #{issue['number']} · {urlparse(cfg['site_url']).netloc}", drawing="hand", dur=5.5,
                   chapter="Intro")]
    for key, it in items:
        v = it.get("video") or {}
        title = v.get("title") or it["headline"]
        if len(title) > 60:
            title = title.split(":")[0][:60]
        figure, detail = v.get("figure", ""), v.get("detail", "")
        src = f"Source: {it['outlet']}, {it.get('source_date', '')} · {urlparse(it['source']).netloc.removeprefix('www.')}"
        words = len((title + " " + figure + " " + detail + " " + src).split())
        scenes.append(dict(tag=SECTION_TAG[key], headline=title, figure=figure, detail=detail, source=src,
                           drawing=v.get("drawing") or DEFAULT_DRAWING[key],
                           dur=round(max(8.0, 1.0 + 0.3 * words), 1), chapter=it.get("headline")))
    scenes.append(dict(tag="SEE YOU NEXT MONDAY", headline="New issue every Monday", figure="",
                       detail="Sources and links in the description", source=cfg["site_url"].replace("https://", ""),
                       drawing="stack", dur=6.0, chapter="Next week"))
    for i, s in enumerate(scenes):
        s["num"], s["total"] = i, total - 1
    t = 0.0
    for s in scenes:
        s["start"] = t
        t += s["dur"]
    return scenes


def make_base():
    img = Image.new("RGB", (W, H), GROUND)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 24):
        d.line([(x, 0), (x, H)], fill=(20, 40, 58) if x % 96 else (28, 60, 76))
    for y in range(0, H, 24):
        d.line([(0, y), (W, y)], fill=(20, 40, 58) if y % 96 else (28, 60, 76))
    d.rectangle([40, 40, W - 40, H - 40], outline=MAIN, width=2)
    return img


class SceneRenderer:
    def __init__(self, s):
        self.s = s
        self.f_head, self.f_fig = font("head", 84), font("head", 150)
        self.f_det, self.f_mono = font("text", 36), font("mono", 26)
        lines = wrap(s["headline"], self.f_head, 960)
        self.words, y = [], 230
        for ln in lines[:3]:
            x = 110
            for w in ln.split():
                self.words.append((w, x, y))
                x += self.f_head.getlength(w + " ")
            y += 98
        self.y_after = y + 20
        if s["figure"] and self.f_fig.getlength(s["figure"]) > 1000:
            self.f_fig = font("head", 110)

    def draw(self, base, t):
        s = self.s
        fade = min(1.0, t / 0.35, (s["dur"] - t) / 0.35)
        fade = max(0.0, fade)
        img = base.copy()
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        A = lambda c, a=1.0: c + (int(255 * max(0, min(1, a)) * fade),)
        d.text((110, 110), f"{s['num']:02d}", font=self.f_mono, fill=A(ACCENT))
        d.text((170, 110), " ".join(s["tag"]) if len(s["tag"]) < 14 else s["tag"], font=self.f_mono, fill=A(MAIN))
        for i, (w, x, y) in enumerate(self.words):
            p = ease((t - 0.3 - 0.11 * i) / 0.4)
            if p > 0:
                d.text((x + 40 * (1 - p), y), w, font=self.f_head, fill=A(INK, p))
        y = self.y_after
        t_fig = 0.5 + 0.11 * len(self.words)
        if s["figure"]:
            p = ease((t - t_fig) / 0.35)
            d.text((110, y), s["figure"], font=self.f_fig, fill=A(ACCENT, p))
            y += self.f_fig.size + 55
        if s["detail"]:
            p = ease((t - t_fig - 0.3) / 0.4)
            for k, ln in enumerate(wrap(s["detail"], self.f_det, 960)[:2]):
                d.text((110, y + k * 48), ln, font=self.f_det, fill=A(INK, p * 0.9))
        d.text((110, H - 110), s["source"], font=self.f_mono, fill=A(MAIN, 0.9))
        sheet = f"SHEET {s['num']:02d} / {s['total']:02d}"
        d.text((W - 110 - self.f_mono.getlength(sheet), H - 110), sheet, font=self.f_mono, fill=A(MAIN, 0.9))
        # line drawing, right half
        polys = DRAW[s["drawing"]](t)
        polys = reveal(polys, ease(t / 2.4))
        bx0, by0, size = 1150, 200, 650
        k = 1 + 0.03 * (t / s["dur"])
        cx, cy = bx0 + size / 2, by0 + size / 2 + 6 * math.sin(t * 1.1)
        for pts, col in polys:
            if len(pts) < 2:
                continue
            xy = [(cx + (px - 0.5) * size * k, cy + (py - 0.5) * size * k) for px, py in pts]
            d.line(xy, fill=A(COLORS[col]), width=5 if col != "main" else 3, joint="curve")
        if s["drawing"] in ROBOT_DRAWINGS:
            d.text((bx0, by0 + size + 20), "ILLUSTRATIVE SKETCH", font=font("mono", 18), fill=A(MAIN, 0.6))
        img.paste(ov, (0, 0), ov)
        return img


# ---------------------------------------------------------------- audio
SR = 44100


def synth(scenes, total):
    n = int(total * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    beat = 0.5  # 120 BPM
    chords = [[48, 52, 55, 59], [45, 48, 52, 55], [41, 45, 48, 52], [43, 47, 50, 52]]  # Cmaj7 Am7 Fmaj7 G6
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    end_start = scenes[-1]["start"]
    drop = (t > end_start - 2.0) & (t < end_start)
    for i in range(int(total / 4) + 1):  # one chord per 2 bars = 4 s
        c = chords[i % 4]
        s0, s1 = int(i * 4 * SR), min(n, int((i + 1) * 4 * SR))
        if s0 >= n:
            break
        tt = t[s0:s1] - i * 4
        env = np.minimum(1, tt / 0.8) * np.minimum(1, (4 - tt) / 0.6 + 0.2)
        for m in c:
            f = hz(m + 12)
            out[s0:s1] += 0.035 * env * (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2.003 * f * tt))
        for b in range(8):  # beats in this chord
            bt = i * 4 + b * beat
            k0 = int(bt * SR)
            if k0 >= n or (end_start - 2.0 <= bt < end_start):
                continue
            L = min(n - k0, int(0.6 * SR))
            tb = np.arange(L) / SR
            if b % 2 == 0:  # round bass + soft kick
                out[k0:k0 + L] += 0.16 * np.sin(2 * np.pi * hz(c[0] - 12) * tb) * np.exp(-tb * 4)
                out[k0:k0 + L] += 0.18 * np.sin(2 * np.pi * (50 + 80 * np.exp(-tb * 30)) * tb) * np.exp(-tb * 18)
            else:  # light hat
                out[k0:k0 + L] += 0.012 * np.random.default_rng(b).standard_normal(L) * np.exp(-tb * 60)
            for e, m in enumerate([c[(b + 1) % 4] + 24, c[(b + 3) % 4] + 24]):  # marimba 8ths
                k1 = k0 + int(e * beat / 2 * SR)
                L2 = min(n - k1, int(0.5 * SR))
                if L2 <= 0:
                    continue
                tm = np.arange(L2) / SR
                f = hz(m)
                out[k1:k1 + L2] += 0.05 * (np.sin(2 * np.pi * f * tm) + 0.25 * np.sin(2 * np.pi * 4 * f * tm) * np.exp(-tm * 30)) * np.exp(-tm * 9)
    out[drop] *= 0.6
    # hit on the end card, then ring out
    k0 = int(end_start * SR)
    tb = np.arange(n - k0) / SR
    for m in chords[0] + [36]:
        out[k0:] += 0.06 * np.sin(2 * np.pi * hz(m + 12) * tb) * np.exp(-tb * 0.7)
    # effects: pop when a figure appears
    for s in scenes:
        if s["figure"] and s["num"] > 0:
            ft = s["start"] + 0.5 + 0.11 * len(s["headline"].split())
            k0 = int(ft * SR)
            L = min(n - k0, int(0.12 * SR))
            tb = np.arange(L) / SR
            out[k0:k0 + L] += 0.12 * np.sin(2 * np.pi * (900 - 3000 * tb) * tb) * np.exp(-tb * 40)
    fade = np.minimum(1, t / 1.0) * np.minimum(1, (total - t) / 2.0)
    out *= fade
    out /= max(1e-9, np.abs(out).max()) / 0.8
    return (out * 32767).astype(np.int16)


def write_wav(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(samples.tobytes())


# ---------------------------------------------------------------- youtube text
def mmss(sec):
    sec = int(sec)
    return f"{sec // 60:02d}:{sec % 60:02d}"


def youtube_text(issue, cfg, scenes):
    items = list(stories(issue))
    title = f"Physical AI Weekly — {issue['week_label']}: {issue['subject_hook']}"[:100]
    lines = [f"Physical AI Weekly — {issue['week_label']}", "Every story checked against its source.",
             f"Full issue: {cfg['site_url'].rstrip('/')}/issues/{issue['date']}/", "", "00:00 Intro"]
    for s, (_, it) in zip(scenes[1:-1], items):
        lines += [f"{mmss(s['start'])} {it['headline'][:90]}", it["source"]]
    lines += [f"{mmss(scenes[-1]['start'])} Next week", "",
              "Robot drawings are generic illustrative sketches, not any company's design.",
              "#robotics #physicalAI #embodiedAI #humanoid"]
    return title, "\n".join(lines)[:4900]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    issue, cfg = load_issue(args[0]), load_config()
    scenes = build_scenes(issue, cfg)
    total = scenes[-1]["start"] + scenes[-1]["dur"]
    OUT.mkdir(exist_ok=True)
    base = make_base()
    rends = [SceneRenderer(s) for s in scenes]
    d = issue["date"]

    rends[0].draw(base, 4.5).save(OUT / f"thumb-{d}.png")
    title, desc = youtube_text(issue, cfg, scenes)
    (OUT / f"youtube-{d}.txt").write_text(title + "\n\n" + desc, encoding="utf-8")
    if "--preview" in sys.argv:
        for r in rends[:3] + rends[-1:]:
            r.draw(base, r.s["dur"] - 1).save(OUT / f"preview-{d}-{r.s['num']:02d}.png")
        print(f"preview frames written to out/ (total length {total:.1f}s)")
        return

    import imageio_ffmpeg
    wav = OUT / f"audio-{d}.wav"
    write_wav(wav, synth(scenes, total))
    mp4 = OUT / f"video-{d}.mp4"
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = int(total * FPS)
    si = 0
    for f in range(frames):
        t = f / FPS
        while si < len(scenes) - 1 and t >= scenes[si + 1]["start"]:
            si += 1
        proc.stdin.write(rends[si].draw(base, t - scenes[si]["start"]).tobytes())
        if f % (FPS * 10) == 0:
            print(f"  {t:5.1f}s / {total:.1f}s", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed")
    wav.unlink(missing_ok=True)
    print(f"wrote {mp4} ({total:.1f}s), thumb-{d}.png, youtube-{d}.txt")


if __name__ == "__main__":
    main()
