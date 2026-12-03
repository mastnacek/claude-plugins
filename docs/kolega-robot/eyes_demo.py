"""Ukázka nových očí robota podle fotografie (šedomodrá duhovka): nic v robotovi nemění.

Duhovka se kreslí po jemných pixelech (S = 2, duhovka asi 9 x 9 skutečných pixelů):
tmavý šedomodrý okraj (limbus), světlejší střed s paprsčitou kresbou, tmavší tečky,
zornice, odlesk vpravo nahoře u zornice a stín horního víčka na bělmu.

    python eyes_demo.py [výstup.png]      (výchozí: eyes_preview.png vedle skriptu)
"""
import math
import sys
from pathlib import Path

import cislo5 as c
from export_sheet import png_rgba

# paleta duhovky podle fotografie
c.P.update({
    "1": (70, 96, 118),     # limbus: tmavý šedomodrý okraj
    "2": (132, 164, 184),   # duhovka, vnější pás
    "3": (176, 200, 214),   # duhovka, vnitřní světlý pás
    "4": (104, 134, 154),   # paprsky kresby v duhovce
    "5": (206, 214, 222),   # bělmo ve stínu horního víčka
})

OLD_LENS = c.lens


def lens_real(cv, cx, cy, iris, look, open_, brow, happy=False):
    """Jako cislo5.lens, jen duhovka je kreslená podle fotografie (pro iris "c"; jiné barvy stavů zůstávají)."""
    if happy or iris != "c":
        return OLD_LENS(cv, cx, cy, iris, look, open_, brow, happy)
    cv.disc(cx, cy, 5.2, "d")
    cv.disc(cx - 0.4, cy - 0.4, 4.7, "h")
    cv.disc(cx, cy, 3.7, "o")
    # stín víčka: horní okraj bělma
    s = c.S
    ccx, ccy = (cx + 0.5) * s, (cy + 0.5) * s
    r_white = (3.7 + 0.25) * s
    for fy in range(int(ccy - r_white), int(ccy - r_white + 2)):
        for fx in range(int(ccx - r_white), int(ccx + r_white) + 1):
            if (fx + 0.5 - ccx) ** 2 + (fy + 0.5 - ccy) ** 2 <= r_white ** 2:
                cv.fine(fx, fy, "5")
    # duhovka po jemných pixelech
    lx, ly = look
    icx, icy = (cx + lx * 1.3 + 0.5) * s, (cy + ly * 1.3 + 0.5) * s
    R, pupil = 2.6 * s, 0.95 * s
    for fy in range(int(icy - R) - 1, int(icy + R) + 2):
        for fx in range(int(ccx - r_white), int(ccx + r_white) + 1):
            dx, dy = fx + 0.5 - icx, fy + 0.5 - icy
            d = math.hypot(dx, dy)
            if d > R or (fx + 0.5 - ccx) ** 2 + (fy + 0.5 - ccy) ** 2 > r_white ** 2:
                continue
            if d <= pupil:
                k = "p"
            elif d > R - 1.0:
                k = "1"                                   # limbus
            else:
                a = math.atan2(dy, dx)
                spoke = int((a + math.pi) / (2 * math.pi) * 9) % 2 == 0
                k = "3" if d < pupil + 1.4 else "2"       # světlejší kolem zornice
                if spoke and d > pupil + 0.8:
                    k = "4"                               # paprsky kresby
            cv.fine(fx, fy, k)
    # odlesk: dva bílé body vpravo nahoře u zornice (jako na fotce)
    hx, hy = int(icx + pupil * 0.45), int(icy - pupil * 0.9)
    cv.fine(hx, hy, "w")
    cv.fine(hx, hy + 1, "w")
    if open_ < 1:                                         # víčko shora (jako původní)
        cover = (1 - open_) * 8.0
        top = cy - 4
        cv.rect(cx - 3.7, top, cx + 3.7, top + cover - 1, "d")
        cv.line(cx - 3.6, top + cover - 0.5, cx + 3.6, top + cover - 0.5, "K", 0.5)
    bi, bo = brow
    cv.line(cx - 3.5, cy - 6.5 + bi, cx + 3.5, cy - 6.5 + bo, "s", 1)


def render(lens_fn, pose):
    c.lens = lens_fn
    try:
        return c.robot(pose)
    finally:
        c.lens = OLD_LENS


def blit(canvas, cw, grid, ox, oy, scale, crop=None):
    x0, y0, x1, y1 = crop if crop else (0, 0, len(grid[0]), len(grid))
    for y in range(y0, y1):
        for x in range(x0, x1):
            v = grid[y][x]
            rgb = c.P[v] if v is not None else (253, 246, 227)
            for sy in range(scale):
                for sx in range(scale):
                    i = ((oy + (y - y0) * scale + sy) * cw + ox + (x - x0) * scale + sx) * 3
                    canvas[i:i + 3] = bytes(rgb)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("eyes_preview.png")
    b = c.Brain(seed=3)
    b.set("čeká")
    pose = b.pose()
    pose["look"] = (0.3, -0.2)
    old, new = render(OLD_LENS, pose), render(lens_real, pose)
    crop = (8 * c.S, 1 * c.S, 33 * c.S, 15 * c.S)            # hlava s očima
    zoom, full = 10, 3
    cw_crop = (crop[2] - crop[0]) * zoom
    ch_crop = (crop[3] - crop[1]) * zoom
    fw, fh = len(old[0]) * full, len(old) * full
    gap = 40
    cw = max(cw_crop * 2 + gap, fw * 2 + gap) + 2 * gap
    ch = ch_crop + fh + 3 * gap
    canvas = bytearray([253, 246, 227] * cw * ch)
    blit(canvas, cw, old, gap, gap, zoom, crop)
    blit(canvas, cw, new, gap * 2 + cw_crop, gap, zoom, crop)
    blit(canvas, cw, old, gap, gap * 2 + ch_crop, full)
    blit(canvas, cw, new, gap * 2 + cw_crop, gap * 2 + ch_crop, full)
    rgba = bytearray()
    for i in range(0, len(canvas), 3):
        rgba += canvas[i:i + 3] + b"\xff"
    out.write_bytes(png_rgba(cw, ch, rgba))
    print(out)


if __name__ == "__main__":
    main()
