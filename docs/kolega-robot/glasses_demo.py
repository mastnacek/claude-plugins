"""Ukázka animace: robot si nasazuje brýle. Samostatný skript, do pluginu se nic nezapojuje.

Použije robota z cislo5.py (pózu, ruce, oči) a brýle doplní jako překryv na hotovou mřížku.
Výstup ve složce skriptu:
    glasses.gif         animace (10 snímků za sekundu, smyčka), 4x zvětšená na tmavém pozadí
    glasses_strip.png   všechny snímky vedle sebe (2x), na prohlédnutí po jednom

Spuštění:  python glasses_demo.py
"""
import math
import time
from pathlib import Path

from PIL import Image

import cislo5 as c

FPS = 10
OUT = Path(__file__).parent
BG = (34, 38, 46)

# barvy brýlí: obroučky, jejich odlesk, odlesk skla
c.P["G"] = (214, 48, 62)          # červené obroučky: na šedé hlavě dobře vynikají
c.P["F"] = (255, 150, 158)         # odlesk na obroučce
c.P["V"] = (235, 248, 255)         # odlesk na skle

clock = [1000.0]
time.time = lambda: clock[0]


# ------------------------------------------------------------------ geometrie ruky a brýlí

SHOULDER = (28.5, 17.5)          # pravé rameno robota (design souřadnice)
GLASS_W = 14.0                   # vzdálenost středů obou skel = vzdálenost očí (13 a 27)
RING_R = 6.8                     # vnější poloměr obroučky
EYE_Y = 8.0


def hand(a1, a2):
    """Poloha klepeta pravé ruky pro úhly paže (stejný vzorec jako arm() v cislo5.py)."""
    r1, r2 = math.radians(a1), math.radians(a1 + a2)
    ex, ey = SHOULDER[0] + 5 * math.sin(r1), SHOULDER[1] + 5 * math.cos(r1)
    return ex + 5 * math.sin(r2), ey + 5 * math.cos(r2)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def glasses_layer(cx, cy, glint=None):
    """Brýle se středem (cx, cy) v souřadnicích návrhu jako samostatná mřížka (None = průhledné).
    glint = poloha odlesku přes skla (-9..9) nebo None."""
    pix = c.Pix()
    for ex in (cx - GLASS_W / 2, cx + GLASS_W / 2):
        pix.disc(ex, cy, RING_R, "G")
        pix.disc(ex, cy, RING_R - 1.6, None)            # sklo je průhledné: je vidět oko
        # odlesk na horním okraji obroučky
        pix.line(ex - 3.6, cy - RING_R + 1.0, ex + 1.8, cy - RING_R + 1.0, "F", 0.5)
    # můstek mezi skly a stranice k uším
    pix.line(cx - 1.8, cy - 0.8, cx + 1.8, cy - 0.8, "G", 1.5)
    pix.line(cx - GLASS_W / 2 - RING_R + 0.5, cy - 1.0, cx - GLASS_W / 2 - RING_R - 2.2, cy - 0.6, "G", 1.0)
    pix.line(cx + GLASS_W / 2 + RING_R - 0.5, cy - 1.0, cx + GLASS_W / 2 + RING_R + 2.2, cy - 0.6, "G", 1.0)
    if glint is not None:                                # šikmý světlý pruh přejíždí přes obě skla
        for ex in (cx - GLASS_W / 2, cx + GLASS_W / 2):
            for fy in range(int((cy - RING_R) * c.S), int((cy + RING_R) * c.S) + 1):
                for fx in range(int((ex - RING_R) * c.S), int((ex + RING_R) * c.S) + 1):
                    dx, dy = (fx + 0.5) / c.S - ex, (fy + 0.5) / c.S - cy
                    if dx * dx + dy * dy < (RING_R - 1.6) ** 2 and abs((dx - dy * 0.7) - glint) < 0.9:
                        pix.fine(fx, fy, "V")
    return pix.g


def overlay(grid, layer):
    """Překryje hotovou mřížku robota vrstvou brýlí (jen neprázdné body)."""
    for y, row in enumerate(layer):
        for x, v in enumerate(row):
            if v is not None and 0 <= y < len(grid) and 0 <= x < len(grid[0]):
                grid[y][x] = v


def sparkle(grid, x, y, key="w"):
    """Malá čtyřcípá jiskra na souřadnicích návrhu."""
    pix = c.Pix()
    pix.line(x - 1.5, y, x + 1.5, y, key, 0.5)
    pix.line(x, y - 1.5, x, y + 1.5, key, 0.5)
    overlay(grid, pix.g)


# ------------------------------------------------------------------ scénář

N = 46                                   # snímků (4,6 s)
T_REACH = (5, 10)                        # pravá ruka se natáhne do strany (zatím prázdná)
T_APPEAR = 10                            # v ruce se objeví brýle
T_LIFT = (11, 24)                        # brýle putují k hlavě
T_SETTLE = (24, 28)                      # usadí se na oči
T_RELEASE = (27, 34)                     # ruka klesne
T_GLINT = (34, 42)                       # odlesk na sklech

REST = c.REST[0]
ARM_OUT = (84.0, 14.0)                   # ruka do strany s brýlemi
ARM_UP = (150.0, 25.0)                   # ruka u pravého spánku (brýle na očích)


def phase(f, rng):
    return ease((f - rng[0]) / float(rng[1] - rng[0]))


def build_frame(f, brain):
    p = brain.pose()
    # --- pravá paže
    reach, lift, release = phase(f, T_REACH), phase(f, T_LIFT), phase(f, T_RELEASE)
    if f < T_REACH[0]:
        a = (10.0, 10.0)
    elif f < T_LIFT[0]:
        a = (lerp(10.0, ARM_OUT[0], reach), lerp(10.0, ARM_OUT[1], reach))
    elif f < T_RELEASE[0]:
        a = (lerp(ARM_OUT[0], ARM_UP[0], lift), lerp(ARM_OUT[1], ARM_UP[1], lift))
    else:
        a = (lerp(ARM_UP[0], 10.0, release), lerp(ARM_UP[1], 10.0, release))
    holding = T_APPEAR <= f < T_RELEASE[0]
    # --- hlava a oči
    head, look, brow = (0, 0), (0, 0), ((0, 0), (0, 0))
    if T_REACH[0] <= f < T_SETTLE[1]:
        look = (1.0, 0.6) if f < T_LIFT[1] else (0, 0)          # dívá se na brýle
        brow = ((-1.2, -0.6), (-1.2, -0.6))
    if T_SETTLE[0] <= f < T_SETTLE[1] + 3:
        head = (0, 1) if f % 2 == 0 else (0, 0)                  # drobné kývnutí při nasazení
    if f >= T_GLINT[0]:
        brow = ((-0.8, 0.0), (-0.8, 0.0))
    p.update(arms=(REST, a), head=head, look=look, brow=brow)
    sprite = c.robot(p)
    hx_head, hy_head = head
    # --- brýle
    if holding:
        hx, hy = hand(*a)
        cx, cy = hx - (GLASS_W / 2 + RING_R - 0.8), hy        # klepeto drží pravou stranici
        if f < T_LIFT[1]:
            glass = glasses_layer(cx, cy)
        else:
            # usazení na oči: poslední kousek dolů a zpět s malým odrazem
            s = phase(f, T_SETTLE)
            glass = glasses_layer(lerp(cx, 20 + hx_head, s), lerp(cy, EYE_Y + hy_head + 0.4, s) + math.sin(s * math.pi) * 0.5)
        overlay(sprite, glass)
        if f in (T_APPEAR, T_APPEAR + 1):
            sparkle(sprite, cx + 3, cy - 5)                      # „ta-da“ při objevení brýlí
    elif f >= T_RELEASE[0]:
        glint = None
        if T_GLINT[0] <= f < T_GLINT[1]:
            glint = lerp(-9.0, 9.0, (f - T_GLINT[0]) / float(T_GLINT[1] - T_GLINT[0] - 1))
        overlay(sprite, glasses_layer(20 + hx_head, EYE_Y + hy_head, glint))
        if f in (T_GLINT[1] - 3, T_GLINT[1] - 2):
            sparkle(sprite, 12.5 + hx_head, EYE_Y + hy_head - 3.5)
            sparkle(sprite, 26.5 + hx_head, EYE_Y + hy_head - 3.5)
    return c.stage(sprite, p, c.W)


def to_image(grid, scale):
    h, w = len(grid), len(grid[0])
    img = Image.new("RGB", (w, h), BG)
    px = img.load()
    for y in range(h):
        for x in range(w):
            k = grid[y][x]
            if k is not None:
                px[x, y] = c.P[k]
    return img.resize((w * scale, h * scale), Image.NEAREST)


def main():
    brain = c.Brain(seed=5)
    brain.set("čeká")
    frames = []
    for f in range(N):
        frames.append(build_frame(f, brain))
        clock[0] += 1.0 / FPS
    imgs = [to_image(g, 4) for g in frames]
    # animace: poslední snímek se chvíli drží, ať je vidět výsledek
    durations = [1000 // FPS] * N
    durations[-1] = 1400
    imgs[0].save(OUT / "glasses.gif", save_all=True, append_images=imgs[1:], duration=durations, loop=0, disposal=2)
    # přehled snímků po jednom (2x)
    cols = 12
    small = [to_image(g, 2) for g in frames]
    w, h = small[0].size
    rows = (len(small) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), BG)
    for i, im in enumerate(small):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
    sheet.save(OUT / "glasses_strip.png")
    print(f"{N} snímků, {N / FPS:.1f} s: {OUT / 'glasses.gif'}")


if __name__ == "__main__":
    main()
