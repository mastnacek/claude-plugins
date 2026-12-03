"""Exportuje animace z cislo5.py do spritového listu (PNG s průhledností) a indexu (JSON).

List: buňky 80 x 72 px (mřížka návrhu 40 x 36 jemně dvojnásobná), po řádcích, 20 buněk na řádek.
Index: kdo se kdy přehrává: {"cell": [80, 72], "cols": 20, "fps": 10, "seq": {"jméno": [první buňka, počet, "loop"|"once"]}}

Hodiny Brain jsou nahrazené pevnými, takže výstup je pokaždé stejný. Spuštění:
    python export_sheet.py [adresář pro sheet.png a sheet.json]
Výchozí cíl je plugin Designeru: D:/01_programovani/LN_REA/odp-safesync/cz.lnrea.odpsync/icons
(soubory robot_sheet.png a robot_sheet.json).
"""
import json
import struct
import sys
import time
import zlib
from pathlib import Path

import cislo5 as c
import glasses_demo as gd           # brýle: překryv, ruka a scénář nasazení (ukázka sdílí hodiny)

FPS = 10
COLS = 20
CW, CH = c.W * c.S, c.H * c.S          # 80 x 72

# jméno sekvence: (stav v Brain, sekundy, "loop" | "once")
SEQ = [
    ("idle", "čeká", 4.0, "loop"),
    ("event", "událost", 2.4, "loop"),
    ("read", "čte", 3.0, "loop"),
    ("think", "přemýšlí", 2.4, "loop"),
    ("blocked", "blokace", 2.4, "loop"),
    ("done", "hotovo", 2.4, "loop"),
    ("error", "chyba", 2.4, "loop"),
    ("sleep", "spí", 3.2, "loop"),
    ("wake", "probouzí se", 1.7, "once"),
    ("ride", "jede", 7.7, "once"),
    ("talk", None, 1.6, "loop"),      # mluví: vlastní póza, viz talk_frames
    ("glasses_on", None, 0, "once"),  # nasazuje si brýle (snímky 5-33 ukázky glasses_demo)
    ("read_g", None, 3.0, "loop"),    # čte v brýlích
    ("glasses_off", None, 0, "once"),  # sundává brýle: nasazování pozpátku
]

clock = gd.clock                   # glasses_demo už nahradil time.time těmito hodinami


def frames(state, secs):
    b = c.Brain(seed=3)
    b.reach = (c.W + c.W) / 2 + 2                      # vyjede za okraj scény širší jen jako robot
    if state == "probouzí se":
        b.set("spí")
        clock[0] += 1.0
        b.set("čeká")                                  # spí -> probouzí se
    else:
        b.set(state)
    out = []
    for _ in range(int(round(secs * FPS))):
        p = b.pose()
        sprite = c.robot_side(p) if p.get("view") == "side" else c.robot(p)
        out.append(c.stage(sprite, p, c.W))
        clock[0] += 1.0 / FPS
    return out


def talk_frames(secs):
    """Mluvící robot: ekvalizér na hrudi, kývání hlavou v rytmu slabik, gestikulující pravá ruka.
    Smyčka má dvě periody po osmi snímcích, takže na sebe plynule navazuje."""
    import math
    b = c.Brain(seed=3)
    b.set("čeká")
    out = []
    for i in range(int(round(secs * FPS))):
        p = b.pose()
        nod = 1 if i % 4 in (1, 2) else 0
        swing = math.sin(i * 2 * math.pi / 8)
        p.update(screen="bars", head=(0, nod), look=(0, 0), phase=i,
                 arms=(c.REST[0], (100 + 35 * swing, 32 + 6 * abs(swing))))
        out.append(c.stage(c.robot(p), p, c.W))
        clock[0] += 1.0 / FPS
    return out


def read_glasses_frames(secs):
    """Čtení v brýlích: stav „čte“ a na očích brýle (sledují posun hlavy)."""
    b = c.Brain(seed=3)
    b.set("čte")
    out = []
    for _ in range(int(round(secs * FPS))):
        p = b.pose()
        sprite = c.robot(p)
        hx, hy = p.get("head", (0, 0))
        gd.overlay(sprite, gd.glasses_layer(20 + hx, gd.EYE_Y + hy))
        out.append(c.stage(sprite, p, c.W))
        clock[0] += 1.0 / FPS
    return out


def putting_on_frames():
    """Snímky 5-33 ukázky glasses_demo: natažení ruky, brýle, zvednutí, nasazení, ruka dolů."""
    brain = c.Brain(seed=5)
    brain.set("čeká")
    out = []
    for f in range(gd.N):
        out.append(gd.build_frame(f, brain))
        clock[0] += 1.0 / FPS
    return out[5:34]


def png_rgba(w, h, rgba):
    raw = b"".join(b"\x00" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("D:/01_programovani/LN_REA/odp-safesync/cz.lnrea.odpsync/icons")
    all_frames, index, cell = [], {}, 0
    for name, state, secs, mode in SEQ:
        if state is not None:
            fr = frames(state, secs)
        elif name == "talk":
            fr = talk_frames(secs)
        elif name == "read_g":
            fr = read_glasses_frames(secs)
        elif name == "glasses_on":
            fr = putting_on_frames()
        else:                                        # glasses_off: nasazování pozpátku
            fr = list(reversed(putting_on_frames()))
        index[name] = [cell, len(fr), mode]
        all_frames.extend(fr)
        cell += len(fr)
    rows = (len(all_frames) + COLS - 1) // COLS
    w, h = COLS * CW, rows * CH
    rgba = bytearray(w * h * 4)
    for n, g in enumerate(all_frames):
        ox, oy = (n % COLS) * CW, (n // COLS) * CH
        for y, row in enumerate(g):
            for x, v in enumerate(row):
                if v is None:
                    continue
                r, gg, b = c.P[v]
                i = ((oy + y) * w + ox + x) * 4
                rgba[i:i + 4] = bytes((r, gg, b, 255))
    out.mkdir(parents=True, exist_ok=True)
    (out / "robot_sheet.png").write_bytes(png_rgba(w, h, rgba))
    (out / "robot_sheet.json").write_text(json.dumps({"cell": [CW, CH], "cols": COLS, "fps": FPS, "seq": index}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(all_frames)} snímků, list {w}x{h}, {index}")


if __name__ == "__main__":
    main()
