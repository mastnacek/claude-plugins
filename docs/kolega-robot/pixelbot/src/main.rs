//! pixelbot - an original pixel-art robot (128 x 128 px) that lives by the state of an AI agent.
//!
//! Look: a round head with a dark display face (LED eyes and mouth drawn on the screen), one
//! antenna with a light in the state colour, a small shell body with a teal panel and stub arms,
//! floating above a glowing base. Drawn on a 64 x 64 design grid, shown 2x.
//!
//! States (Czech names as in cislo5.py, English aliases):
//!   ceka/idle  udalost/event  cte/reading  premysli/thinking  blokace/blocked
//!   hotovo/done  chyba/error  spi/sleeping
//!
//! Usage:
//!   pixelbot                     demo: every state in turn, sixel in the terminal
//!   pixelbot premysli            one state
//!   pixelbot --frames 40         stop after 40 frames (default: until Ctrl+C)
//!   pixelbot --png out.png [state] [--frame N]   one frame as PNG
//!   pixelbot --sheet out.png     every state x 8 frames as one PNG (rows = states)
//!
//! Sixel needs a terminal that shows it (Windows Terminal 1.22+, WezTerm, mlterm, foot...).

use std::io::Write;

const G: usize = 64; // design grid
const SCALE: usize = 2; // shown size 128 x 128
const PX: usize = G * SCALE;

type Rgb = (u8, u8, u8);

// ---------------------------------------------------------------- palette

const OUTLINE: Rgb = (18, 20, 27);
const SHELL_HI: Rgb = (226, 232, 240);
const SHELL: Rgb = (178, 190, 206);
const SHELL_MID: Rgb = (138, 152, 172);
const SHELL_LO: Rgb = (96, 108, 128);
const SCREEN: Rgb = (16, 22, 30);
const SCREEN_RIM: Rgb = (44, 54, 68);
const SCREEN_GLARE: Rgb = (40, 52, 66);
const PANEL: Rgb = (36, 178, 160);
const PANEL_LO: Rgb = (22, 124, 112);
const PANEL_HI: Rgb = (110, 226, 206);
const JOINT: Rgb = (64, 72, 88);
const GLOW_OUT: Rgb = (40, 86, 120);
const GLOW_MID: Rgb = (70, 150, 210);
const GLOW_IN: Rgb = (150, 220, 255);
const WHITE: Rgb = (250, 252, 255);
const BUBBLE: Rgb = (236, 242, 255);

#[derive(Clone, Copy, PartialEq, Debug)]
enum State {
    Idle,
    Event,
    Reading,
    Thinking,
    Blocked,
    Done,
    Error,
    Sleeping,
}

const ALL: [State; 8] = [
    State::Idle,
    State::Event,
    State::Reading,
    State::Thinking,
    State::Blocked,
    State::Done,
    State::Error,
    State::Sleeping,
];

impl State {
    fn parse(s: &str) -> Option<State> {
        let s = s.to_lowercase();
        Some(match s.as_str() {
            "ceka" | "čeká" | "idle" => State::Idle,
            "udalost" | "událost" | "event" => State::Event,
            "cte" | "čte" | "reading" => State::Reading,
            "premysli" | "přemýšlí" | "thinking" => State::Thinking,
            "blokace" | "blocked" => State::Blocked,
            "hotovo" | "done" => State::Done,
            "chyba" | "error" => State::Error,
            "spi" | "spí" | "sleeping" => State::Sleeping,
            _ => return None,
        })
    }

    fn label(self) -> &'static str {
        match self {
            State::Idle => "čeká",
            State::Event => "událost",
            State::Reading => "čte",
            State::Thinking => "přemýšlí",
            State::Blocked => "blokace",
            State::Done => "hotovo",
            State::Error => "chyba",
            State::Sleeping => "spí",
        }
    }

    /// the colour of the eyes and the antenna light
    fn color(self) -> Rgb {
        match self {
            State::Idle => (110, 214, 255),
            State::Event => (255, 255, 255),
            State::Reading => (104, 232, 140),
            State::Thinking => (255, 210, 72),
            State::Blocked => (255, 148, 40),
            State::Done => (120, 240, 160),
            State::Error => (248, 72, 72),
            State::Sleeping => (90, 120, 170),
        }
    }
}

// ---------------------------------------------------------------- canvas

/// 64 x 64 design grid; `body` pixels get the black outline, `fx` pixels (bubbles, sparks) do not
struct Canvas {
    body: Vec<Option<Rgb>>,
    fx: Vec<Option<Rgb>>,
}

impl Canvas {
    fn new() -> Self {
        Canvas { body: vec![None; G * G], fx: vec![None; G * G] }
    }

    fn put(&mut self, x: i32, y: i32, c: Rgb) {
        if x >= 0 && y >= 0 && (x as usize) < G && (y as usize) < G {
            self.body[y as usize * G + x as usize] = Some(c);
        }
    }

    fn fx(&mut self, x: i32, y: i32, c: Rgb) {
        if x >= 0 && y >= 0 && (x as usize) < G && (y as usize) < G {
            self.fx[y as usize * G + x as usize] = Some(c);
        }
    }

    fn rect(&mut self, x0: i32, y0: i32, x1: i32, y1: i32, c: Rgb) {
        for y in y0..=y1 {
            for x in x0..=x1 {
                self.put(x, y, c);
            }
        }
    }

    /// rectangle with corners cut by radius r (pixel-art rounded)
    fn rrect(&mut self, x0: i32, y0: i32, x1: i32, y1: i32, r: i32, c: Rgb) {
        for y in y0..=y1 {
            for x in x0..=x1 {
                let dx = if x < x0 + r { x0 + r - x } else if x > x1 - r { x - (x1 - r) } else { 0 };
                let dy = if y < y0 + r { y0 + r - y } else if y > y1 - r { y - (y1 - r) } else { 0 };
                if (dx * dx + dy * dy) as f32 <= (r as f32 + 0.35) * (r as f32 + 0.35) {
                    self.put(x, y, c);
                }
            }
        }
    }

    fn ellipse(&mut self, cx: f32, cy: f32, rx: f32, ry: f32, c: Rgb, fx: bool) {
        let (x0, x1) = ((cx - rx).floor() as i32, (cx + rx).ceil() as i32);
        let (y0, y1) = ((cy - ry).floor() as i32, (cy + ry).ceil() as i32);
        for y in y0..=y1 {
            for x in x0..=x1 {
                let nx = (x as f32 + 0.5 - cx) / rx;
                let ny = (y as f32 + 0.5 - cy) / ry;
                if nx * nx + ny * ny <= 1.0 {
                    if fx {
                        self.fx(x, y, c)
                    } else {
                        self.put(x, y, c)
                    }
                }
            }
        }
    }

    fn line(&mut self, x0: i32, y0: i32, x1: i32, y1: i32, c: Rgb) {
        let n = (x1 - x0).abs().max((y1 - y0).abs()).max(1);
        for i in 0..=n {
            let t = i as f32 / n as f32;
            self.put((x0 as f32 + (x1 - x0) as f32 * t).round() as i32, (y0 as f32 + (y1 - y0) as f32 * t).round() as i32, c);
        }
    }

    /// black outline around the body (4-neighbourhood), then the effects on top; 128 x 128 RGBA-less pixels
    fn finish(&self) -> Vec<Option<Rgb>> {
        let mut out = self.body.clone();
        for y in 0..G as i32 {
            for x in 0..G as i32 {
                if self.body[y as usize * G + x as usize].is_some() {
                    continue;
                }
                let near = [(1, 0), (-1, 0), (0, 1), (0, -1)].iter().any(|(dx, dy)| {
                    let (nx, ny) = (x + dx, y + dy);
                    nx >= 0 && ny >= 0 && (nx as usize) < G && (ny as usize) < G && self.body[ny as usize * G + nx as usize].is_some()
                });
                if near {
                    out[y as usize * G + x as usize] = Some(OUTLINE);
                }
            }
        }
        for i in 0..G * G {
            if self.fx[i].is_some() {
                out[i] = self.fx[i];
            }
        }
        // scale to 128 x 128
        let mut big = vec![None; PX * PX];
        for y in 0..PX {
            for x in 0..PX {
                big[y * PX + x] = out[(y / SCALE) * G + x / SCALE];
            }
        }
        big
    }
}

// ---------------------------------------------------------------- tiny pixel font for Z, !, ?

fn glyph(c: &mut Canvas, x: i32, y: i32, rows: &[&str], col: Rgb) {
    for (j, r) in rows.iter().enumerate() {
        for (i, ch) in r.chars().enumerate() {
            if ch == '#' {
                c.fx(x + i as i32, y + j as i32, col);
            }
        }
    }
}

const Z_BIG: [&str; 5] = ["####", "...#", "..#.", ".#..", "####"];
const Z_SMALL: [&str; 3] = ["###", ".#.", "###"];
const BANG: [&str; 5] = ["##", "##", "##", "..", "##"];

// ---------------------------------------------------------------- the robot

fn dim(c: Rgb, f: f32) -> Rgb {
    ((c.0 as f32 * f) as u8, (c.1 as f32 * f) as u8, (c.2 as f32 * f) as u8)
}

fn mix(a: Rgb, b: Rgb, t: f32) -> Rgb {
    let m = |x: u8, y: u8| (x as f32 + (y as f32 - x as f32) * t).round() as u8;
    (m(a.0, b.0), m(a.1, b.1), m(a.2, b.2))
}

/// small deterministic noise for blinking and glances
fn hash(n: u32) -> u32 {
    let mut x = n.wrapping_mul(0x9E37_79B1) ^ 0x85EB_CA6B;
    x ^= x >> 15;
    x = x.wrapping_mul(0x2C1B_3C6D);
    x ^ (x >> 12)
}

fn draw(state: State, f: u32) -> Canvas {
    let mut c = Canvas::new();
    let t = f as f32;
    let col = state.color();

    // floating: a slow bob; a jump for an event; a shake when blocked; sinking while asleep
    let mut bob = ((t * 0.35).sin() * 1.5).round() as i32;
    let mut sx = 0;
    match state {
        State::Event => bob = -[0, 3, 5, 4, 2, 1, 0, 0][(f % 8) as usize],
        State::Blocked => sx = [0, 1, 0, -1][(f % 4) as usize],
        State::Sleeping => bob = 2 + ((t * 0.15).sin() * 0.8).round() as i32,
        State::Done => bob = -((t * 0.7).sin().abs() * 3.0).round() as i32,
        _ => {}
    }
    let x = |v: i32| v + sx;
    let y = |v: i32| v + bob;

    // the glowing base (does not move); dimmer while asleep
    let g = if state == State::Sleeping { 0.55 } else { 0.9 + 0.1 * (t * 0.5).sin() };
    let spread = 1.0 + (bob.min(2) as f32) * -0.06;
    c.ellipse(32.0, 59.0, 15.0 * spread, 3.0, dim(GLOW_OUT, g), true);
    c.ellipse(32.0, 59.0, 10.5 * spread, 2.0, dim(GLOW_MID, g), true);
    c.ellipse(32.0, 59.0, 5.5 * spread, 1.0, dim(GLOW_IN, g), true);

    // thruster under the body
    c.rrect(x(28), y(50), x(36), y(53), 2, SHELL_LO);
    c.rect(x(30), y(53), x(34), y(53), JOINT);
    let flame = if state == State::Sleeping { 1 } else { 2 + (f % 3) as i32 };
    for i in 0..flame {
        c.fx(x(31), y(54 + i), GLOW_IN);
        c.fx(x(32), y(54 + i), mix(GLOW_IN, WHITE, 0.5));
        c.fx(x(33), y(54 + i), GLOW_IN);
    }

    // body: a rounded shell with a teal panel
    c.rrect(x(21), y(37), x(43), y(51), 5, SHELL);
    c.rect(x(23), y(39), x(24), y(48), SHELL_HI);
    c.rect(x(40), y(40), x(42), y(49), SHELL_MID);
    c.rect(x(26), y(50), x(38), y(51), SHELL_MID);
    c.rrect(x(27), y(40), x(37), y(47), 2, PANEL);
    c.rect(x(28), y(41), x(36), y(41), PANEL_HI);
    c.rect(x(28), y(46), x(36), y(46), PANEL_LO);
    // two status LEDs on the panel
    let led = |on: bool| if on { col } else { dim(col, 0.35) };
    c.rect(x(29), y(43), x(30), y(44), led(f % 6 < 3));
    c.rect(x(34), y(43), x(35), y(44), led(f % 6 >= 3));

    // arms: short and round; up for joy, waving when blocked, folded while asleep
    let (la, ra) = match state {
        State::Done => (-6, -6),
        State::Event => (-3, -3),
        State::Blocked => ([-5, -2, -5, -2][(f % 4) as usize], 0),
        State::Error => (2, 2),
        State::Sleeping => (2, 2),
        State::Thinking => (0, -4),
        _ => (0, 0),
    };
    for (side, lift) in [(-1i32, la), (1i32, ra)] {
        let sx0 = if side < 0 { 17 } else { 43 };
        c.rrect(x(sx0), y(40 + lift), x(sx0 + 3), y(46 + lift), 1, SHELL_MID);
        c.rect(x(sx0 + if side < 0 { 0 } else { 2 }), y(41 + lift), x(sx0 + if side < 0 { 1 } else { 3 }), y(45 + lift), SHELL);
        c.ellipse(x(sx0) as f32 + 1.9, y(47 + lift) as f32 + 1.0, 2.6, 2.2, SHELL_LO, false);
    }

    // neck
    c.rect(x(29), y(34), x(35), y(37), JOINT);
    c.rect(x(30), y(35), x(34), y(35), SHELL_LO);

    // head: a wide rounded shell with ear pods
    c.rrect(x(10), y(19), x(14), y(29), 2, SHELL_MID);
    c.rrect(x(50), y(19), x(54), y(29), 2, SHELL_MID);
    c.rect(x(11), y(23), x(12), y(25), led(true));
    c.rect(x(52), y(23), x(53), y(25), led(true));
    c.rrect(x(13), y(10), x(51), y(35), 8, SHELL);
    c.rect(x(17), y(12), x(46), y(12), SHELL_HI);
    c.rect(x(15), y(14), x(15), y(28), SHELL_HI);
    c.rect(x(49), y(16), x(49), y(31), SHELL_MID);
    c.rect(x(20), y(34), x(44), y(34), SHELL_MID);

    // antenna with the state light (blinks for event / blocked / error, off while asleep)
    c.line(x(38), y(10), x(41), y(4), SHELL_LO);
    let lit = match state {
        State::Sleeping => false,
        State::Event | State::Blocked | State::Error => f % 2 == 0,
        _ => true,
    };
    let bulb = if lit { col } else { dim(col, 0.4) };
    c.ellipse(x(42) as f32, y(3) as f32 + 0.5, 2.4, 2.4, bulb, false);
    c.put(x(41), y(2), if lit { WHITE } else { dim(WHITE, 0.5) });
    if lit && state != State::Idle {
        // halo
        for (dx, dy) in [(-4, 0), (4, 0), (0, -4), (-3, -3), (3, -3)] {
            c.fx(x(42 + dx), y(3 + dy), dim(col, 0.7));
        }
    }

    // the display face
    c.rrect(x(17), y(14), x(47), y(31), 5, SCREEN_RIM);
    c.rrect(x(18), y(15), x(46), y(30), 4, SCREEN);
    c.line(x(21), y(16), x(26), y(16), SCREEN_GLARE);
    let scr = |c: &mut Canvas, px: i32, py: i32, k: Rgb| c.put(x(px), y(py), k);

    // eyes: two LED shapes at (26, 22) and (38, 22)
    let glance = match (hash(f / 10) % 5) as i32 {
        0 => -1,
        1 => 1,
        _ => 0,
    };
    let blink = state == State::Idle && hash(f / 3) % 9 == 0;
    let eye_box = |c: &mut Canvas, ex: i32, ey: i32, w: i32, h: i32, k: Rgb| {
        for j in 0..h {
            for i in 0..w {
                scr(c, ex + i, ey + j, k);
            }
        }
    };
    let (ex_l, ex_r, ey) = (24, 36, 20);
    match state {
        State::Idle => {
            if blink {
                eye_box(&mut c, ex_l + glance, ey + 3, 5, 1, col);
                eye_box(&mut c, ex_r + glance, ey + 3, 5, 1, col);
            } else {
                for ex in [ex_l, ex_r] {
                    eye_box(&mut c, ex + glance, ey, 5, 6, col);
                    scr(&mut c, ex + glance + 1, ey + 1, WHITE);
                }
            }
            // a calm little mouth
            eye_box(&mut c, 30, 28, 5, 1, dim(col, 0.6));
        }
        State::Event => {
            // wide round eyes
            for ex in [ex_l, ex_r] {
                eye_box(&mut c, ex, ey - 1, 5, 7, col);
                eye_box(&mut c, ex + 1, ey + 1, 3, 3, SCREEN);
                scr(&mut c, ex + 2, ey + 2, col);
            }
            eye_box(&mut c, 31, 27, 3, 2, col);
            glyph(&mut c, x(54), y(2), &BANG, (255, 230, 90));
        }
        State::Reading => {
            // narrowed eyes scanning left to right, text lines scrolling below
            let scan = [-2, -1, 0, 1, 2, 1, 0, -1][(f % 8) as usize];
            for ex in [ex_l, ex_r] {
                eye_box(&mut c, ex + scan, ey + 1, 5, 3, col);
            }
            for row in 0..2 {
                let len = 6 + (hash(f / 2 + row) % 12) as i32;
                eye_box(&mut c, 21, 26 + row as i32 * 2, len.min(23), 1, dim(col, 0.55));
            }
        }
        State::Thinking => {
            // eyes up and to the side, three dots loading on the screen
            for ex in [ex_l, ex_r] {
                eye_box(&mut c, ex + 1, ey - 1, 4, 4, col);
                eye_box(&mut c, ex + 1, ey + 2, 4, 1, dim(col, 0.5));
            }
            for i in 0..3 {
                let on = (f / 2) % 4 > i;
                eye_box(&mut c, 26 + i as i32 * 5, 28, 2, 1, if on { col } else { dim(col, 0.3) });
            }
            // thought bubble
            let k = BUBBLE;
            c.ellipse(x(55) as f32, y(8) as f32, 5.5, 4.0, k, true);
            c.ellipse(x(50) as f32, y(14) as f32, 1.6, 1.4, k, true);
            c.ellipse(x(52) as f32 + 0.5, y(12) as f32, 1.0, 1.0, k, true);
            let q = ((f / 3) % 3) as i32;
            for i in 0..3 {
                c.fx(x(52 + i * 3), y(8), if i <= q { (120, 130, 150) } else { (200, 206, 220) });
            }
        }
        State::Blocked => {
            // square alert eyes, an exclamation mark, a flat mouth
            for ex in [ex_l, ex_r] {
                eye_box(&mut c, ex, ey, 5, 5, col);
                eye_box(&mut c, ex + 1, ey + 1, 3, 3, SCREEN);
                scr(&mut c, ex + 2, ey + 2, col);
            }
            eye_box(&mut c, 28, 28, 9, 1, col);
            if f % 2 == 0 {
                glyph(&mut c, x(55), y(3), &BANG, col);
            }
        }
        State::Done => {
            // happy "^ ^" eyes, a smile, sparkles around
            for ex in [ex_l, ex_r] {
                scr(&mut c, ex, ey + 3, col);
                scr(&mut c, ex + 1, ey + 2, col);
                scr(&mut c, ex + 2, ey + 1, col);
                scr(&mut c, ex + 3, ey + 2, col);
                scr(&mut c, ex + 4, ey + 3, col);
            }
            for (i, dy) in [(0, 0), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 0)].iter() {
                scr(&mut c, 29 + i, 27 + dy, col);
            }
            let sparks = [(6, 8), (58, 14), (8, 44), (57, 40), (4, 26), (60, 26)];
            for (i, (sxp, syp)) in sparks.iter().enumerate() {
                if (f as usize + i) % 3 != 0 {
                    let k = if i % 2 == 0 { (255, 232, 110) } else { col };
                    c.fx(*sxp, *syp, k);
                    c.fx(sxp - 1, *syp, dim(k, 0.6));
                    c.fx(sxp + 1, *syp, dim(k, 0.6));
                    c.fx(*sxp, syp - 1, dim(k, 0.6));
                    c.fx(*sxp, syp + 1, dim(k, 0.6));
                }
            }
        }
        State::Error => {
            // X eyes, a wavy mouth, a puff of smoke
            for ex in [ex_l, ex_r] {
                for i in 0..5 {
                    scr(&mut c, ex + i, ey + i, col);
                    scr(&mut c, ex + 4 - i, ey + i, col);
                }
            }
            for i in 0..9 {
                scr(&mut c, 28 + i, 28 + if i % 2 == 0 { 0 } else { -1 }, col);
            }
            let puff = (f % 6) as i32;
            for (i, r) in [(0, 1.6f32), (1, 2.0), (2, 2.4)].iter() {
                let py = 8 - puff - i * 3;
                if py > 0 {
                    c.ellipse(x(10 - i) as f32, y(py) as f32, *r, *r * 0.8, (120, 124, 134), true);
                }
            }
        }
        State::Sleeping => {
            // closed eyes, dark screen, Zzz drifting up
            for ex in [ex_l, ex_r] {
                eye_box(&mut c, ex, ey + 3, 5, 1, dim(col, 0.8));
                scr(&mut c, ex, ey + 2, dim(col, 0.5));
                scr(&mut c, ex + 4, ey + 2, dim(col, 0.5));
            }
            let drift = ((f / 2) % 8) as i32;
            glyph(&mut c, 50, 14 - drift, &Z_BIG, BUBBLE);
            if drift > 2 {
                glyph(&mut c, 56, 8 - drift / 2, &Z_SMALL, dim(BUBBLE, 0.8));
            }
        }
    }
    c
}

// ---------------------------------------------------------------- sixel

/// one 128 x 128 frame as sixel; transparent pixels stay the terminal background (P2 = 1)
fn sixel(px: &[Option<Rgb>]) -> String {
    let mut pal: Vec<Rgb> = Vec::new();
    let idx: Vec<i32> = px
        .iter()
        .map(|p| match p {
            None => -1,
            Some(c) => {
                if let Some(i) = pal.iter().position(|x| x == c) {
                    i as i32
                } else {
                    pal.push(*c);
                    (pal.len() - 1) as i32
                }
            }
        })
        .collect();
    let mut s = String::from("\x1bP0;1;0q\"1;1;128;128");
    for (i, c) in pal.iter().enumerate() {
        s.push_str(&format!("#{};2;{};{};{}", i, c.0 as u32 * 100 / 255, c.1 as u32 * 100 / 255, c.2 as u32 * 100 / 255));
    }
    for band in 0..(PX + 5) / 6 {
        let mut first = true;
        for ci in 0..pal.len() as i32 {
            let mut row: Vec<u8> = Vec::with_capacity(PX);
            let mut any = false;
            for x in 0..PX {
                let mut bits = 0u8;
                for b in 0..6 {
                    let y = band * 6 + b;
                    if y < PX && idx[y * PX + x] == ci {
                        bits |= 1 << b;
                    }
                }
                any |= bits != 0;
                row.push(bits);
            }
            if !any {
                continue;
            }
            if !first {
                s.push('$');
            }
            first = false;
            s.push_str(&format!("#{}", ci));
            // run-length: !n<char>
            let mut i = 0;
            while i < row.len() {
                let mut j = i;
                while j < row.len() && row[j] == row[i] {
                    j += 1;
                }
                let ch = (63 + row[i]) as char;
                let n = j - i;
                if n > 3 {
                    s.push_str(&format!("!{}{}", n, ch));
                } else {
                    for _ in 0..n {
                        s.push(ch);
                    }
                }
                i = j;
            }
        }
        s.push('-');
    }
    s.push_str("\x1b\\");
    s
}

// ---------------------------------------------------------------- PNG (stored deflate, no crates)

fn crc32(data: &[u8]) -> u32 {
    let mut c = 0xFFFF_FFFFu32;
    for &b in data {
        c ^= b as u32;
        for _ in 0..8 {
            c = if c & 1 != 0 { 0xEDB8_8320 ^ (c >> 1) } else { c >> 1 };
        }
    }
    !c
}

fn png(w: usize, h: usize, rgba: &[u8]) -> Vec<u8> {
    let mut raw = Vec::with_capacity((w * 4 + 1) * h);
    for y in 0..h {
        raw.push(0);
        raw.extend_from_slice(&rgba[y * w * 4..(y + 1) * w * 4]);
    }
    // zlib with stored blocks
    let mut z = vec![0x78, 0x01];
    for (k, chunk) in raw.chunks(65535).enumerate() {
        let last = (k + 1) * 65535 >= raw.len();
        z.push(if last { 1 } else { 0 });
        let n = chunk.len() as u16;
        z.extend_from_slice(&n.to_le_bytes());
        z.extend_from_slice(&(!n).to_le_bytes());
        z.extend_from_slice(chunk);
    }
    let (mut a, mut b) = (1u32, 0u32);
    for &v in &raw {
        a = (a + v as u32) % 65521;
        b = (b + a) % 65521;
    }
    z.extend_from_slice(&((b << 16) | a).to_be_bytes());
    let mut out = vec![0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A];
    let mut chunk = |name: &[u8], data: &[u8]| {
        out.extend_from_slice(&(data.len() as u32).to_be_bytes());
        let mut c = name.to_vec();
        c.extend_from_slice(data);
        out.extend_from_slice(&c);
        out.extend_from_slice(&crc32(&c).to_be_bytes());
    };
    let mut ihdr = Vec::new();
    ihdr.extend_from_slice(&(w as u32).to_be_bytes());
    ihdr.extend_from_slice(&(h as u32).to_be_bytes());
    ihdr.extend_from_slice(&[8, 6, 0, 0, 0]);
    chunk(b"IHDR", &ihdr);
    chunk(b"IDAT", &z);
    chunk(b"IEND", &[]);
    out
}

fn to_rgba(px: &[Option<Rgb>], bg: Option<Rgb>) -> Vec<u8> {
    let mut v = Vec::with_capacity(px.len() * 4);
    for p in px {
        match (p, bg) {
            (Some(c), _) => v.extend_from_slice(&[c.0, c.1, c.2, 255]),
            (None, Some(b)) => v.extend_from_slice(&[b.0, b.1, b.2, 255]),
            (None, None) => v.extend_from_slice(&[0, 0, 0, 0]),
        }
    }
    v
}

// ---------------------------------------------------------------- main

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut state: Option<State> = None;
    let mut frames: Option<u32> = None;
    let mut png_out: Option<String> = None;
    let mut sheet_out: Option<String> = None;
    let mut frame_no = 0u32;
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--frames" => {
                i += 1;
                frames = args.get(i).and_then(|v| v.parse().ok());
            }
            "--png" => {
                i += 1;
                png_out = args.get(i).cloned();
            }
            "--sheet" => {
                i += 1;
                sheet_out = args.get(i).cloned();
            }
            "--frame" => {
                i += 1;
                frame_no = args.get(i).and_then(|v| v.parse().ok()).unwrap_or(0);
            }
            "-h" | "--help" => {
                println!("pixelbot [state] [--frames N] [--png out.png [--frame N]] [--sheet out.png]");
                println!("states: ceka udalost cte premysli blokace hotovo chyba spi (or idle event reading thinking blocked done error sleeping)");
                return;
            }
            s => match State::parse(s) {
                Some(st) => state = Some(st),
                None => {
                    eprintln!("unknown argument: {}", s);
                    std::process::exit(2);
                }
            },
        }
        i += 1;
    }

    if let Some(path) = sheet_out {
        // rows = states, 8 frames each, on a dark tile so it can be looked at
        let (cols, rows) = (8usize, ALL.len());
        let (w, h) = (cols * PX, rows * PX);
        let mut rgba = vec![0u8; w * h * 4];
        for (r, st) in ALL.iter().enumerate() {
            for k in 0..cols {
                let px = draw(*st, k as u32 * 2).finish();
                let tile = to_rgba(&px, Some((34, 38, 46)));
                for y in 0..PX {
                    let dst = ((r * PX + y) * w + k * PX) * 4;
                    rgba[dst..dst + PX * 4].copy_from_slice(&tile[y * PX * 4..(y + 1) * PX * 4]);
                }
            }
        }
        std::fs::write(&path, png(w, h, &rgba)).expect("write sheet");
        println!("{}", path);
        return;
    }
    if let Some(path) = png_out {
        let px = draw(state.unwrap_or(State::Idle), frame_no).finish();
        std::fs::write(&path, png(PX, PX, &to_rgba(&px, None))).expect("write png");
        println!("{}", path);
        return;
    }

    // the terminal: clear, hide the cursor, redraw at the top left
    let out = std::io::stdout();
    let mut o = out.lock();
    let _ = write!(o, "\x1b[2J\x1b[?25l");
    let mut f = 0u32;
    loop {
        let st = state.unwrap_or(ALL[((f / 24) as usize) % ALL.len()]);
        let px = draw(st, f).finish();
        let _ = write!(o, "\x1b[H{}\r\n\x1b[K  {}   \r\n", sixel(&px), st.label());
        let _ = o.flush();
        f += 1;
        if let Some(n) = frames {
            if f >= n {
                break;
            }
        }
        std::thread::sleep(std::time::Duration::from_millis(125));
    }
    let _ = write!(o, "\x1b[?25h");
}
