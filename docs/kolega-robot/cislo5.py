"""Kolega jako tamagoči: pixelový robot (80 x 72 px), který žije podle práce agentů v herdr.

Stavy:  čeká · událost · čte · přemýšlí · blokace · hotovo · chyba · spí (+ probouzí se)
Zdroje (režim --live):
  - fronta událostí pluginu kolega.observer: %LOCALAPPDATA%/herdr/plugins/kolega.observer/queue.log
    (řádek: ts \\t status|detected|exited \\t pane \\t agent \\t blocked|done|idle|error)
  - stav panelu kolegy z `herdr pane list` a poslední řádky jeho přepisu (Read/Grep = čte,
    přemýšlení nebo text = přemýšlí)

Spuštění:
  python cislo5.py                 ukázka: všechny stavy dokola
  python cislo5.py přemýšlí        jen jeden stav
  python cislo5.py --live          podle skutečných událostí (jen uvnitř herdr)
  --mode sixel|blocks              sixel = skutečné pixely (Windows Terminal), blocks = půlbloky
                                   (výchozí: blocks uvnitř herdr, jinak sixel)
"""
import json
import math
import os
import random
import subprocess
import sys
import time
from pathlib import Path

W, H = 40, 36          # mřížka návrhu
S = 2                  # jemnost: skutečné pixely na pixel návrhu

P = {
    "K": (22, 24, 30), "h": (150, 162, 180), "m": (118, 130, 148), "d": (84, 94, 110),
    "s": (205, 214, 226), "o": (232, 240, 248), "c": (120, 200, 255), "g": (110, 230, 140),
    "y": (255, 214, 70), "R": (245, 70, 70), "p": (16, 18, 24), "w": (255, 255, 255),
    "A": (255, 210, 60), "b": (226, 146, 44), "B": (178, 106, 26), "O": (250, 186, 96),
    "x": (90, 170, 255), "X": (40, 90, 160), "t": (52, 56, 64), "T": (86, 92, 104),
    "q": (240, 244, 255), "l": (110, 190, 255), "n": (236, 226, 200), "u": (140, 150, 168),
    "r": (120, 170, 240), "e": (255, 236, 120), "k": (255, 120, 150),
}
NO_OUTLINE = ("q", "e", "r", "u", "k")      # efekty bez černého obrysu

# Duhovka podle fotografie šedomodrého oka (2026-11-29): tmavý okraj (limbus), vnější pás,
# světlý pás kolem zornice, paprsky kresby. Pro každou barvu stavu vlastní paleta ve stejném
# stylu, aby barva stavu zůstala čitelná (c základní šedomodrá, g zelená = čte, y žlutá = přemýšlí).
IRIS_PAL = {
    "c": ((70, 96, 118), (132, 164, 184), (176, 200, 214), (104, 134, 154)),
    "g": ((44, 104, 64), (96, 184, 118), (160, 228, 172), (72, 150, 96)),
    "y": ((138, 98, 18), (226, 178, 58), (255, 226, 132), (196, 146, 38)),
}
for _k, _pal in IRIS_PAL.items():
    for _i, _rgb in enumerate(_pal):
        P[_k + "_iris%d" % (_i + 1)] = _rgb
P["sclera_shade"] = (206, 214, 222)                  # bělmo ve stínu horního víčka


def iris_key(iris, part):
    """Klíč barvy části duhovky (1 okraj, 2 vnější, 3 vnitřní, 4 paprsky); neznámá barva = jednobarevná."""
    k = "%s_iris%d" % (iris, part)
    return k if k in P else iris


# ================================================================ kreslení

class Pix:
    """Kreslí se v souřadnicích návrhu (40 x 36), uvnitř v S-krát jemnější mřížce."""

    def __init__(self):
        self.w, self.h = W * S, H * S
        self.g = [[None] * self.w for _ in range(self.h)]

    def _set(self, fx, fy, k):
        if 0 <= fx < self.w and 0 <= fy < self.h:
            self.g[fy][fx] = k

    def fine(self, fx, fy, k):                       # jeden jemný pixel
        self._set(int(fx), int(fy), k)

    def px(self, x, y, k):
        x0, y0 = int(round(x * S)), int(round(y * S))
        for dy in range(S):
            for dx in range(S):
                self._set(x0 + dx, y0 + dy, k)

    def rect(self, x0, y0, x1, y1, k):
        for fy in range(int(round(y0 * S)), int(round((y1 + 1) * S))):
            for fx in range(int(round(x0 * S)), int(round((x1 + 1) * S))):
                self._set(fx, fy, k)

    def disc(self, cx, cy, r, k, ry=None):
        ccx, ccy = (cx + 0.5) * S, (cy + 0.5) * S
        rx, rr = (r + 0.25) * S, ((ry if ry is not None else r) + 0.25) * S
        for fy in range(int(ccy - rr) - 1, int(ccy + rr) + 2):
            for fx in range(int(ccx - rx) - 1, int(ccx + rx) + 2):
                if ((fx + 0.5 - ccx) / rx) ** 2 + ((fy + 0.5 - ccy) / rr) ** 2 <= 1:
                    self._set(fx, fy, k)

    def line(self, x0, y0, x1, y1, k, thick=1.0):
        """Úsečka v souřadnicích návrhu, tloušťka v pixelech návrhu (může být i 0.5)."""
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * S * 2) + 1
        t2 = max(1, int(round(thick * S)))
        for i in range(n + 1):
            t = i / n
            fx = (x0 + (x1 - x0) * t + 0.5) * S - t2 / 2
            fy = (y0 + (y1 - y0) * t + 0.5) * S - t2 / 2
            for dx in range(t2):
                for dy in range(t2):
                    self._set(int(fx + dx), int(fy + dy), k)

    def outline(self):
        out = [row[:] for row in self.g]
        for y in range(self.h):
            for x in range(self.w):
                if self.g[y][x] is not None:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.w and 0 <= ny < self.h:
                        v = self.g[ny][nx]
                        if v is not None and v != "K" and v not in NO_OUTLINE:
                            out[y][x] = "K"
                            break
        self.g = out


def arm(c, sx, sy, a1, a2, side, grip=0.0):
    """Ruka z ramene. Úhly ve stupních: 0 = dolů podél těla, 90 = do strany, 180 = nahoru.
    a2 = ohyb v lokti vůči nadloktí. Délky nadloktí i předloktí 5 px."""
    d = 1 if side > 0 else -1
    r1, r2 = math.radians(a1), math.radians(a1 + a2)
    ex, ey = sx + d * 5 * math.sin(r1), sy + 5 * math.cos(r1)
    hx, hy = ex + d * 5 * math.sin(r2), ey + 5 * math.cos(r2)
    c.line(sx, sy, ex, ey, "m", 2)
    c.disc(ex, ey, 1.1, "d")
    c.line(ex, ey, hx, hy, "h", 1.5)
    fx, fy = d * math.sin(r2), math.cos(r2)           # směr předloktí
    px, py = -fy, fx                                  # kolmice
    o = 0.8 + grip * 0.8                              # rozevření klepeta
    for sgn in (-1, 1):
        bx, by = hx + px * o * sgn, hy + py * o * sgn
        c.line(bx, by, bx + fx * 1.6, by + fy * 1.6, "s", 0.8)
    return hx, hy


def lens(c, cx, cy, iris, look, open_, brow, happy=False):
    """Dalekohledové oko. open_ 0..1, brow = (vnitřní, vnější) posun lišty v pixelech."""
    c.disc(cx, cy, 5.2, "d")
    c.disc(cx - 0.4, cy - 0.4, 4.7, "h")
    c.disc(cx, cy, 3.7, "o")
    if happy:                                          # oči ^ ^
        for i in range(-3, 4):
            c.px(cx + i, cy + abs(i) * 0.6 - 0.8, iris)
    else:
        # stín horního víčka na horním okraji bělma
        ccx, ccy = (cx + 0.5) * S, (cy + 0.5) * S
        r_white = (3.7 + 0.25) * S
        for fy in range(int(ccy - r_white), int(ccy - r_white + 2)):
            for fx in range(int(ccx - r_white), int(ccx + r_white) + 1):
                if (fx + 0.5 - ccx) ** 2 + (fy + 0.5 - ccy) ** 2 <= r_white ** 2:
                    c.fine(fx, fy, "sclera_shade")
        # duhovka po jemných pixelech: okraj, paprsky, světlý pás kolem zornice, zornice
        lx, ly = look
        icx, icy = (cx + lx * 1.3 + 0.5) * S, (cy + ly * 1.3 + 0.5) * S
        rad, pupil = 2.6 * S, 0.95 * S
        for fy in range(int(icy - rad) - 1, int(icy + rad) + 2):
            for fx in range(int(ccx - r_white), int(ccx + r_white) + 1):
                dx, dy = fx + 0.5 - icx, fy + 0.5 - icy
                d = math.hypot(dx, dy)
                if d > rad or (fx + 0.5 - ccx) ** 2 + (fy + 0.5 - ccy) ** 2 > r_white ** 2:
                    continue
                if d <= pupil:
                    k = "p"
                elif d > rad - 1.0:
                    k = iris_key(iris, 1)
                else:
                    spoke = int((math.atan2(dy, dx) + math.pi) / (2 * math.pi) * 9) % 2 == 0
                    k = iris_key(iris, 3) if d < pupil + 1.4 else iris_key(iris, 2)
                    if spoke and d > pupil + 0.8:
                        k = iris_key(iris, 4)
                c.fine(fx, fy, k)
        # odlesk vpravo nahoře u zornice
        hx, hy = int(icx + pupil * 0.45), int(icy - pupil * 0.9)
        c.fine(hx, hy, "w")
        c.fine(hx, hy + 1, "w")
    if open_ < 1:                                      # víčko shora
        cover = (1 - open_) * 8.0
        top = cy - 4
        c.rect(cx - 3.7, top, cx + 3.7, top + cover - 1, "d")
        c.line(cx - 3.6, top + cover - 0.5, cx + 3.6, top + cover - 0.5, "K", 0.5)
    bi, bo = brow
    c.line(cx - 3.5, cy - 6.5 + bi, cx + 3.5, cy - 6.5 + bo, "s", 1)


def robot(pose):
    g = pose.get
    c = Pix()
    hx, hy = g("head", (0, 0))
    t = g("tread", 0)
    # --- pásy
    for x0 in (8, 23):
        c.rect(x0, 28, x0 + 8, 34, "t")
        c.rect(x0 + 1, 27, x0 + 7, 27, "t")
        for i, wx in enumerate((x0 + 2, x0 + 4.5, x0 + 7)):
            c.disc(wx, 31, 1.6 if i == 1 else 1.2, "T")
            a = t * 0.8 + i
            c.px(wx + math.cos(a) * 0.6, 31 + math.sin(a) * 0.6, "d")
        for x in range(x0, x0 + 9):
            if (x + t) % 2 == 0:
                c.px(x, 28, "T")
            if (x - t) % 2 == 0:
                c.px(x, 34, "T")
    c.rect(17, 25, 23, 29, "d")
    c.rect(18, 25, 22, 26, "m")
    # --- tělo (dech posune horní hranu trupu o půl pixelu)
    by = g("body", 0)
    c.rect(13, 16 + by, 27, 25, "b")
    c.rect(13, 16 + by, 27, 16 + by, "O")
    c.rect(13, 16 + by, 13, 25, "O")
    c.rect(27, 17 + by, 27, 25, "B")
    c.rect(14, 25, 27, 25, "B")
    c.rect(15.5, 18 + by, 24.5, 23, "X")
    screen(c, g("screen", "scan"), g("phase", 0), by)
    c.disc(25.5, 17.5 + by, 0.7, g("light", "A"))
    # --- kniha před tělem, ruce přes ni
    if g("book"):
        flip = g("page", 0)
        c.rect(14, 21, 26, 26, "n")
        c.line(20, 21, 20, 26, "d", 0.5)
        for row, y in enumerate((22, 23.5, 25)):
            c.line(15, y, 18.5 - (row == flip % 3), y, "l", 0.5)
            c.line(21.5, y, 25 - (row == (flip + 1) % 3), y, "l", 0.5)
    la, ra = g("arms", ((10, 10), (10, 10)))
    arm(c, 11.5, 17.5 + by, la[0], la[1], -1, g("grip", 0))
    arm(c, 28.5, 17.5 + by, ra[0], ra[1], 1, g("grip", 0))
    for x in (12, 28):
        c.disc(x, 17 + by, 2, "m")
        c.disc(x - 0.4, 16.6 + by, 0.9, "s")
    # --- krk a hlava
    nx = 20 + hx / 2
    c.rect(nx - 1, 12 + hy, nx + 1, 16, "d")
    c.rect(nx - 2, 14 + hy / 2, nx + 2, 14 + hy / 2, "m")
    c.rect(10 + hx, 5 + hy, 30 + hx, 11 + hy, "m")
    c.rect(10 + hx, 5 + hy, 30 + hx, 5 + hy, "h")
    c.rect(10 + hx, 11 + hy, 30 + hx, 11 + hy, "d")
    c.rect(18 + hx, 8 + hy, 22 + hx, 9.5 + hy, "d")
    c.line(20 + hx, 3.5 + hy, 20 + hx, 5 + hy, "h", 0.5)
    c.disc(20 + hx, 3.2 + hy, 0.8, g("antenna", "A"))
    lo, ro = g("open", (1, 1))
    lb, rb = g("brow", ((0, 0), (0, 0)))
    look, iris, happy = g("look", (0, 0)), g("iris", "c"), g("happy", False)
    lens(c, 13 + hx, 8 + hy, iris, look, lo, (lb[1], lb[0]), happy)   # vlevo: vnitřní je vpravo
    lens(c, 27 + hx, 8 + hy, iris, look, ro, rb, happy)
    effects(c, pose)
    c.outline()
    return c.g


def robot_side(pose):
    """Profil robota natočeného doprava (zrcadlí se pro jízdu doleva)."""
    g = pose.get
    c = Pix()
    t = g("tread", 0)
    hy = g("head", (0, 0))[1]
    by = g("body", 0)
    # pás z boku: dlouhý ovál se třemi koly a běžícími články
    c.rect(11, 28, 29, 34, "t")
    c.disc(11, 31, 3, "t")
    c.disc(29, 31, 3, "t")
    for i, wx in enumerate((12, 20, 28)):
        c.disc(wx, 31, 2.2 if i != 1 else 1.8, "T")
        a = t * 0.9 + i * 2
        c.px(wx + math.cos(a) * 1.1, 31 + math.sin(a) * 1.1, "d")
        c.disc(wx, 31, 0.6, "d")
    for x in range(10, 31):
        if (x - t) % 2 == 0:
            c.px(x, 27.6, "T")
        if (x + t) % 2 == 0:
            c.px(x, 34.4, "T")
    c.rect(18, 25, 22, 28, "d")
    # trup z boku
    c.rect(15, 16 + by, 25, 25, "b")
    c.rect(15, 16 + by, 25, 16 + by, "O")
    c.rect(15, 16 + by, 15, 25, "O")
    c.rect(25, 17 + by, 25, 25, "B")
    for y in (19, 21, 23):                              # větrací štěrbiny
        c.line(17, y + by * 0, 21, y, "B", 0.5)
    c.disc(23.5, 18 + by, 0.7, g("light", "A"))
    # ruka vpředu, klepeto natažené
    c.disc(20, 17.5 + by, 2, "m")
    c.disc(19.6, 17.1 + by, 0.9, "s")
    c.line(20, 18 + by, 24, 22, "m", 2)
    c.disc(24.5, 22.5, 1.1, "d")
    c.line(24.5, 22.5, 29, 21, "h", 1.5)
    c.line(29.5, 20, 31, 20, "s", 0.8)
    c.line(29.5, 22, 31, 22.2, "s", 0.8)
    # krk a hlava z boku: jeden tubus míří dopředu
    c.rect(19, 12 + hy, 21, 16, "d")
    c.rect(18, 14 + hy / 2, 22, 14 + hy / 2, "m")
    c.rect(14, 5 + hy, 24, 11 + hy, "m")
    c.rect(14, 5 + hy, 24, 5 + hy, "h")
    c.rect(14, 11 + hy, 24, 11 + hy, "d")
    c.rect(21, 5.5 + hy, 29, 10.5 + hy, "h")            # tubus oka
    c.rect(21, 10 + hy, 29, 10.5 + hy, "d")
    c.rect(21, 5.5 + hy, 29, 6 + hy, "s")
    c.rect(29, 6 + hy, 30.5, 10 + hy, "o")              # sklo zepředu
    open_ = g("open", (1, 1))[1]
    if open_ > 0.3:
        ir = g("iris", "c")                             # duhovka z boku: stejné barvy jako zepředu
        c.rect(29.6, 7 + hy, 30.5, 9 + hy, iris_key(ir, 2))
        c.rect(29.6, 7 + hy, 30.5, 7 + hy, iris_key(ir, 1))
        c.rect(29.6, 9 + hy, 30.5, 9 + hy, iris_key(ir, 1))
        c.rect(30, 7.6 + hy, 30.5, 8.4 + hy, "p")
        c.fine(int(30.25 * S), int((7.6 + hy) * S), "w")
    else:
        c.rect(29, 6 + hy, 30.5, 10 + hy, "d")
    c.line(21, 4.6 + hy, 28.5, 4.6 + hy + g("brow", ((0, 0), (0, 0)))[1][0] * 0.5, "s", 0.8)
    c.line(17, 3.5 + hy, 17, 5 + hy, "h", 0.5)
    c.disc(17, 3.2 + hy, 0.8, g("antenna", "A"))
    if g("dust"):
        ph = g("phase", 0)
        for i in range(3):
            k = (ph + i) % 3
            c.disc(8 - i * 2.2 - k * 0.6, 33 - k * 0.8, 0.8 + k * 0.4, "u")
    c.outline()
    return c.g


def stage(grid, pose, width):
    """Postaví spritu na širší scénu: posun x, otočení (zúžení) a zrcadlení."""
    sw, h = width * S, len(grid)
    sq = max(0.05, pose.get("squash", 1.0))
    flip = pose.get("facing", 1) < 0
    ox = int(round((width - W) / 2 * S + pose.get("x", 0) * S))
    out = [[None] * sw for _ in range(h)]
    cx = W * S / 2
    for y in range(h):
        row, dst = grid[y], out[y]
        for fx in range(W * S):
            src = cx + (fx + 0.5 - cx) / sq
            if not 0 <= src < W * S:
                continue
            if flip:
                src = W * S - 1 - src
            v = row[int(src)]
            tx = ox + fx
            if v is not None and 0 <= tx < sw:
                dst[tx] = v
    for x in range(sw):                                 # podlaha
        if out[h - 1][x] is None and x % 3 != 0:
            out[h - 1][x] = "T"
    return out


def screen(c, mode, ph, by):
    """Displej na hrudi: scan, bars, lines, heart, alert, off."""
    x0, y0, y1 = 16, 18.5 + by, 22.5
    if mode == "scan":
        x = x0 + (ph % 9)
        c.line(x, y0, x, y1, "x", 0.5)
    elif mode == "bars":
        for i in range(5):
            hgt = 1 + (math.sin(ph * 0.9 + i * 1.3) + 1) * 1.6
            c.rect(x0 + i * 1.8, y1 - hgt, x0 + i * 1.8 + 0.5, y1, "x")
    elif mode == "lines":
        for i, y in enumerate((y0 + 0.5, y0 + 2, y0 + 3.5)):
            c.line(x0, y, x0 + 3 + (ph + i * 2) % 6, y, "x", 0.5)
    elif mode == "heart":
        k = "k" if ph % 4 < 2 else "R"
        c.disc(18.8, 20, 1.2, k)
        c.disc(21.2, 20, 1.2, k)
        for i in range(4):
            c.line(17.6 + i * 0.6, 20.6 + i * 0.5, 22.4 - i * 0.6, 20.6 + i * 0.5, k, 0.5)
    elif mode == "alert" and ph % 2 == 0:
        c.rect(19.5, y0 + 0.2, 20.5, y1 - 1.8, "R")
        c.rect(19.5, y1 - 1, 20.5, y1 - 0.2, "R")


def effects(c, pose):
    ph = pose.get("phase", 0)
    fx = pose.get("fx", ())
    if "zzz" in fx:
        for i in range(3):
            k = (ph // 2 + i) % 4
            if k == 3:
                continue
            zx, zy, sz = 31 + i * 2.5, 6 - i * 2.2 - k * 0.6, 1.2 + i * 0.4
            c.line(zx, zy, zx + sz, zy, "q", 0.5)
            c.line(zx + sz, zy, zx, zy + sz, "q", 0.5)
            c.line(zx, zy + sz, zx + sz, zy + sz, "q", 0.5)
    if "bubble" in fx:
        c.disc(35, 3.5, 3.6, "q", ry=2.6)
        c.disc(31.5, 7.5, 0.8, "q")
        c.disc(30.2, 9.5, 0.5, "q")
        for i in range(3):
            if i <= ph % 4:
                c.disc(33.2 + i * 1.8, 3.6, 0.45, "d")
    if "alert" in fx and ph % 2 == 0:
        c.rect(36, 1, 37, 5, "R")
        c.rect(36, 6.5, 37, 7.5, "R")
    if "sweat" in fx:
        c.disc(32.5, 6 + (ph % 4) * 0.8, 0.6, "r", ry=0.9)
    if "sparkle" in fx:
        for i, (sx, sy) in enumerate(((4, 6), (36, 9), (6, 20), (35, 22), (20, 1))):
            if (ph + i) % 3 == 0:
                c.line(sx - 1, sy, sx + 1, sy, "e", 0.5)
                c.line(sx, sy - 1, sx, sy + 1, "e", 0.5)
    if "rain" in fx:
        c.disc(20, 0.8, 4, "u", ry=1.4)
        c.disc(17, 1.3, 2.5, "u", ry=1.2)
        c.disc(23, 1.3, 2.5, "u", ry=1.2)
        for i in range(4):
            y = 3 + ((ph + i * 2) % 4) * 0.5
            c.line(16.5 + i * 2.3, y, 16.3 + i * 2.3, y + 0.6, "r", 0.5)
    if "question" in fx:
        c.line(35, 2, 37, 2, "y", 0.8)
        c.line(37, 2, 37, 4, "y", 0.8)
        c.line(37, 4, 36, 4.5, "y", 0.8)
        c.rect(35.8, 5.6, 36.4, 6.2, "y")


# ================================================================ chování (tamagoči)

N0 = ((0, 0), (0, 0))               # obočí (vnitřní, vnější) pro levé a pravé oko
ANGRY = ((1.4, -0.4), (1.4, -0.4))  # vnitřní konce dolů
SAD = ((-1.0, 0.8), (-1.0, 0.8))    # vnitřní konce nahoru
UP = ((-1, -1), (-1, -1))
REST = ((8, 12), (8, 12))           # ruce volně podél těla


class Brain:
    """Z času a stavu skládá pózu. Mrkání, rozhlížení a dech běží ve všech bdělých stavech."""

    def __init__(self, seed=1):
        self.rnd = random.Random(seed)
        self.state, self.since = "čeká", time.time()
        self.next_blink = time.time() + 2
        self.next_glance, self.glance = time.time() + 3, (0, 0)
        self.frame = 0
        self.trip = None                                   # začátek projížďky
        self.next_trip = time.time() + self.rnd.uniform(40, 90)
        self.reach = 40                                    # jak daleko vyjede (nastaví main)

    def set(self, state):
        if state != self.state:
            if self.state == "spí" and state != "spí":
                state = "probouzí se"
            elif self.state == "probouzí se":
                return                                   # nejdřív se doprobudí
            self.state, self.since = state, time.time()
            self.trip = time.time() if state == "jede" else None

    TRIP = 9.0                                           # délka projížďky v sekundách

    def drive(self, el, p):
        """Projížďka: otočit doprava, odjet, vrátit se zprava, otočit čelem. Vrací True, dokud jede."""
        R, ph = self.reach, p["phase"]
        side = dict(view="side", tread=int(el * 10), dust=True, body=0.5 * (ph % 2))
        if el < 0.35:                                    # čelem -> zúžit
            p.update(squash=1 - el / 0.35 * 0.85)
        elif el < 0.7:                                   # profil se rozšíří
            p.update(view="side", squash=0.15 + (el - 0.35) / 0.35 * 0.85, facing=1)
        elif el < 3.2:                                   # odjíždí doprava
            p.update(side, facing=1, x=(el - 0.7) / 2.5 * R)
        elif el < 4.4:                                   # pryč ze scény
            p.update(side, facing=-1, x=R)
        elif el < 6.9:                                   # vrací se zprava
            p.update(side, facing=-1, x=R * (1 - (el - 4.4) / 2.5))
        elif el < 7.25:                                  # profil se zúží
            p.update(view="side", facing=-1, squash=1 - (el - 6.9) / 0.35 * 0.85)
        elif el < 7.6:                                   # čelem se rozšíří
            p.update(squash=0.15 + (el - 7.25) / 0.35 * 0.85, look=(0, 0))
        else:
            return False
        if el < 7.6:
            p["look"] = (0, 0)
        return True

    def pose(self):
        now = time.time()
        el = now - self.since
        self.frame += 1
        ph = self.frame
        st = self.state
        if st == "probouzí se" and el > 1.6:
            self.state, self.since, st, el = "čeká", now, "čeká", 0.0
        breath = 0.5 if math.sin(now * 1.6) > 0.6 else 0
        p = {"phase": ph, "body": breath, "head": (0, 0), "look": (0, 0), "open": (1, 1),
             "brow": N0, "arms": REST, "iris": "c", "screen": "scan", "light": "A",
             "fx": (), "tread": 0}
        blink = False
        if now >= self.next_blink:
            blink = True
            if now >= self.next_blink + 0.18:
                self.next_blink = now + self.rnd.uniform(2.5, 6.0)
        if now >= self.next_glance:
            self.glance = self.rnd.choice(((0, 0), (-1, 0), (1, 0), (0, -0.6), (1, 0.5), (-1, 0.5)))
            self.next_glance = now + self.rnd.uniform(2.0, 5.0)

        if st == "čeká" and self.trip is None and now >= self.next_trip:
            self.trip = now                                  # sám od sebe si vyjede
        if st in ("čeká", "jede") and self.trip is not None:
            if self.drive(now - self.trip, p):
                return p
            self.trip = None
            self.next_trip = now + self.rnd.uniform(60, 180)
            if st == "jede":
                self.state, self.since, st = "čeká", now, "čeká"
        if st == "čeká":
            p.update(look=self.glance, head=(round(self.glance[0] * 0.6), 0))
        elif st == "událost":
            side = -1 if int(el * 3) % 2 == 0 else 1
            p.update(look=(side, -0.3), head=(side, -1 if el < 0.35 else 0), brow=UP,
                     screen="alert", arms=(REST[0], (150 + 25 * math.sin(el * 12), 30)),
                     tread=int(el * 8), grip=1, fx=("alert",) if el < 1.2 else ())
        elif st == "čte":
            sweep = ((el * 0.9) % 2) - 1
            p.update(iris="g", look=(sweep, 0.8), open=(0.75, 0.75), head=(0, 1), book=True,
                     page=int(el / 3), screen="lines", arms=((25, 75), (25, 75)))
        elif st == "přemýšlí":
            p.update(iris="y", look=(0.8, -1), brow=((0, 0), (-1.4, -1.0)), head=(1, 0),
                     arms=(REST[0], (55, 140)), screen="bars", fx=("bubble",))
        elif st == "blokace":
            shake = 6 * math.sin(el * 18)
            p.update(brow=ANGRY, screen="alert", light="R" if ph % 2 else "K",
                     arms=((160 + shake, 20), (160 - shake, 20)), grip=1, head=(0, -1),
                     fx=("alert", "sweat"), antenna="R" if ph % 2 else "K")
        elif st == "hotovo":
            w1 = math.sin(el * 10)
            p.update(happy=True, brow=UP, screen="heart", head=(0, -1 if ph % 4 < 2 else 0),
                     arms=((150 + 20 * w1, 25), (150 - 20 * w1, 25)), tread=int(el * 6),
                     fx=("sparkle",))
        elif st == "chyba":
            p.update(brow=SAD, look=(0, 1), open=(0.6, 0.6), head=(0, 1), screen="off",
                     arms=((3, 0), (3, 0)), light="R", fx=("rain",))
        elif st == "spí":
            nod = 1 if math.sin(now * 0.8) > 0 else 0
            p.update(open=(0, 0), head=(0, 1 + nod), screen="off", light="K", antenna="K",
                     arms=((3, 0), (3, 0)), body=0, fx=("zzz",), phase=int(now * 2))
            blink = False
        elif st == "probouzí se":
            k = min(1.0, el / 0.8)
            p.update(open=(0.3 + 0.7 * k,) * 2, arms=((10 + 150 * k, 20),) * 2,
                     head=(0, -round(k)), fx=("question",) if el > 0.9 else ())
        if blink and st != "hotovo":
            o = p["open"]
            p["open"] = (min(o[0], 0.05), min(o[1], 0.05))
        return p


# ================================================================ živé zdroje (herdr)

class Live:
    """Čte frontu kolega.observer a stav kolegy z herdr; vrací (stav, popisek)."""

    def __init__(self, kolega_pane=None, sleep_after=600):
        base = Path(os.environ.get("HERDR_PLUGIN_STATE_DIR")
                    or Path(os.environ.get("LOCALAPPDATA", "")) / "herdr/plugins/kolega.observer")
        self.queue = base / "queue.log"
        self.offset = self.queue.stat().st_size if self.queue.exists() else 0
        self.pane = kolega_pane
        self.sleep_after = sleep_after
        self.last_activity = time.time()
        self.blocked = {}                   # pane -> čas
        self.flash = None                   # (stav, do kdy, popisek)
        self.k_status, self.k_session = "", None
        self.next_poll = 0.0

    def _events(self):
        try:
            size = self.queue.stat().st_size
        except OSError:
            return []
        if size < self.offset:              # fronta smazaná nebo zkrácená
            self.offset = 0
        if size == self.offset:
            return []
        with open(self.queue, "rb") as f:
            f.seek(self.offset)
            data = f.read()
        self.offset += len(data)
        out = []
        for line in data.decode("utf-8", "replace").splitlines():
            parts = line.split("\t")
            if len(parts) >= 5:
                out.append(dict(zip(("ts", "kind", "pane", "agent", "status"), parts)))
        return out

    def _poll_herdr(self):
        try:
            res = subprocess.run(["herdr", "pane", "list"], capture_output=True, text=True,
                                 encoding="utf-8", timeout=5)
            panes = json.loads(res.stdout)["result"]["panes"]
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            return
        for p in panes:
            mine = p.get("pane_id") == self.pane if self.pane else \
                "kolega" in (p.get("label") or "").lower()
            if mine:
                self.pane = p.get("pane_id")
                self.k_status = p.get("agent_status") or p.get("status") or ""
                self.k_session = (p.get("agent_session") or {}).get("value")
                return

    def _kolega_activity(self):
        """Poslední blok přepisu kolegy: nástroj čtení -> čte, jinak přemýšlí."""
        if not self.k_session:
            return "přemýšlí"
        hits = list((Path.home() / ".claude/projects").glob(f"*/{self.k_session}.jsonl"))
        if not hits:
            return "přemýšlí"
        try:
            with open(hits[0], "rb") as f:
                f.seek(max(0, hits[0].stat().st_size - 20000))
                tail = f.read().decode("utf-8", "replace").splitlines()[-30:]
        except OSError:
            return "přemýšlí"
        for line in reversed(tail):
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("type") != "assistant":
                continue
            for b in reversed((rec.get("message") or {}).get("content") or []):
                if b.get("type") == "tool_use":
                    return "čte" if b.get("name") in ("Read", "Grep", "Glob") else "přemýšlí"
                if b.get("type") in ("thinking", "text"):
                    return "přemýšlí"
        return "přemýšlí"

    def state(self):
        now = time.time()
        for e in self._events():
            if e["pane"] == self.pane:
                continue                    # vlastní události kolegy nepočítám
            self.last_activity = now
            who = f"{e['agent'] or 'agent'} {e['pane']}"
            kind, status = e["kind"], e["status"]
            if kind == "status" and status == "blocked":
                self.blocked[e["pane"]] = now
            else:
                self.blocked.pop(e["pane"], None)
            if status == "done":
                self.flash = ("hotovo", now + 4, f"{who} dokončil tah")
            elif status == "error":
                self.flash = ("chyba", now + 6, f"{who} skončil chybou")
            elif kind in ("detected", "exited"):
                what = "nový agent" if kind == "detected" else "agent skončil"
                self.flash = ("událost", now + 3, f"{what}: {who}")
            elif status == "idle":
                self.flash = ("událost", now + 2, f"{who} čeká")
        if now >= self.next_poll:
            self._poll_herdr()
            self.next_poll = now + 1.5
        if self.blocked:
            return "blokace", "blokováno: " + ", ".join(sorted(self.blocked))
        if self.flash and now < self.flash[1]:
            return self.flash[0], self.flash[2]
        if self.k_status == "working":
            self.last_activity = now
            act = self._kolega_activity()
            return act, "kolega " + ("čte přepisy" if act == "čte" else "přemýšlí")
        if self.k_status == "blocked":
            return "blokace", "kolega čeká na schválení"
        if now - self.last_activity > self.sleep_after:
            return "spí", f"klid {int((now - self.last_activity) / 60)} min"
        return "čeká", f"kolega {self.pane or '?'} čeká na události"


# ================================================================ terminál

def cell(top, bot):
    t, b = P.get(top), P.get(bot)
    if t and b:
        return f"\x1b[38;2;{t[0]};{t[1]};{t[2]}m\x1b[48;2;{b[0]};{b[1]};{b[2]}m▀\x1b[0m"
    if t:
        return f"\x1b[38;2;{t[0]};{t[1]};{t[2]}m▀\x1b[0m"
    if b:
        return f"\x1b[38;2;{b[0]};{b[1]};{b[2]}m▄\x1b[0m"
    return " "


def shrink(grid):
    """Pro půlbloky: z jemné mřížky na mřížku návrhu (převládající barva bloku S x S)."""
    if S == 1:
        return grid
    out = []
    for y in range(0, len(grid), S):
        row = []
        for x in range(0, len(grid[0]), S):
            vals = [grid[y + dy][x + dx] for dy in range(S) for dx in range(S)]
            vals = [v for v in vals if v is not None]
            row.append(max(set(vals), key=vals.count) if vals else None)
        out.append(row)
    return out


def draw_blocks(grid, label):
    grid = shrink(grid)
    out = ["\x1b[H"]
    for y in range(0, len(grid) - 1, 2):
        out.append(" " + "".join(cell(a, b) for a, b in zip(grid[y], grid[y + 1])) + "\x1b[K\n")
    out.append(f" \x1b[2m{label}\x1b[0m\x1b[K\x1b[J")
    sys.stdout.write("".join(out))
    sys.stdout.flush()


KEYS = list(P)
BG = (12, 12, 16)


def sixel(grid, zoom):
    h, w = len(grid) * zoom, len(grid[0]) * zoom
    idx = {k: i + 1 for i, k in enumerate(KEYS)}
    out = ['\x1bP0;1;0q"1;1;%d;%d' % (w, h),
           "#0;2;%d;%d;%d" % tuple(round(c * 100 / 255) for c in BG)]
    for k, i in idx.items():
        out.append("#%d;2;%d;%d;%d" % ((i,) + tuple(round(c * 100 / 255) for c in P[k])))
    for band in range(0, h, 6):
        used = {}
        for r in range(6):
            if band + r >= h:
                break
            row = grid[(band + r) // zoom]
            for x in range(w):
                used.setdefault(idx.get(row[x // zoom], 0), [0] * w)[x] |= 1 << r
        for n, (col, bits) in enumerate(used.items()):
            out.append(("$" if n else "") + "#%d" % col)
            run_ch, run = None, 0
            for b in bits:
                ch = chr(63 + b)
                if ch == run_ch:
                    run += 1
                    continue
                if run_ch:
                    out.append(("!%d%s" % (run, run_ch)) if run > 3 else run_ch * run)
                run_ch, run = ch, 1
            out.append(("!%d%s" % (run, run_ch)) if run > 3 else run_ch * run)
        out.append("-")
    out.append("\x1b\\")
    return "".join(out)


def draw_sixel(grid, label, zoom):
    sys.stdout.write("\x1b[H" + sixel(grid, zoom) + f"\r\n \x1b[2m{label}\x1b[0m\x1b[K")
    sys.stdout.flush()


DEMO = ["čeká", "jede", "událost", "čte", "přemýšlí", "blokace", "hotovo", "chyba", "spí", "čeká"]


def demo_state(el):
    """Ukázka: každý stav 6 s, projížďka 9 s, pak znovu dokola."""
    lengths = [9 if st == "jede" else 6 for st in DEMO]
    el %= sum(lengths)
    for st, ln in zip(DEMO, lengths):
        if el < ln:
            return st
        el -= ln
    return DEMO[0]


def main():
    import argparse
    ap = argparse.ArgumentParser(description="kolega tamagoči")
    ap.add_argument("state", nargs="?", help="jen jeden stav (ukázka)")
    ap.add_argument("--live", action="store_true", help="podle událostí herdr a stavu kolegy")
    ap.add_argument("--pane", help="panel kolegy (jinak se hledá podle popisku 'kolega')")
    ap.add_argument("--sleep-min", type=float, default=10, help="usne po tolika minutách klidu")
    ap.add_argument("--mode", choices=["sixel", "blocks"],
                    default="blocks" if os.environ.get("HERDR_ENV") == "1" else "sixel")
    ap.add_argument("--zoom", type=int, default=3)
    ap.add_argument("--fps", type=float, default=12)
    ap.add_argument("--stage", type=int, default=72,
                    help="šířka scény v pixelech návrhu (robot má 40); kam až může odjet")
    a = ap.parse_args()
    if a.state and a.state not in DEMO:
        ap.error(f"neznámý stav {a.state!r}; možné: {', '.join(dict.fromkeys(DEMO))}")
    brain = Brain()
    brain.reach = (max(a.stage, W) + W) / 2 + 2       # vyjede celý za okraj scény
    live = Live(a.pane, a.sleep_min * 60) if a.live else None
    show = (lambda gr, lb: draw_sixel(gr, lb, a.zoom)) if a.mode == "sixel" else draw_blocks
    os.system("")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write("\x1b[2J\x1b[?25l")
    start = time.time()
    try:
        while True:
            if live:
                st, label = live.state()
            elif a.state:
                st, label = a.state, ""
            else:
                st, label = demo_state(time.time() - start), ""
            brain.set(st)
            pose = brain.pose()
            sprite = robot_side(pose) if pose.get("view") == "side" else robot(pose)
            text = brain.state + (" · na obhlídce" if brain.trip and brain.state == "čeká" else "")
            show(stage(sprite, pose, max(a.stage, W)), text + (f" · {label}" if label else ""))
            time.sleep(1 / a.fps)
    except KeyboardInterrupt:
        sys.stdout.write("\x1b[?25h\x1b[0m\n")


if __name__ == "__main__":
    main()
