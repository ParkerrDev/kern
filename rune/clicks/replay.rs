//! Replays Rune's click runs for the Kern port. Two 150 by 100 point pads with `on_drag` sit
//! side by side in a 400 by 200 point window; the rest of the window has no handler. Each scene
//! presses the primary button near the last press, moves while held, releases, and sometimes
//! clicks the secondary button, on the runtime's own clock at multiples of 1/64 second.
//!
//! Lines, in 1/64 point and microseconds:
//! `p now x y pad clicks` a primary press, with the pad whose drag went down (0 for none) and
//! `Drag::clicks` on `Phase::Down` (0 for none); `m x y` a move while held; `u x y` the release;
//! `s now x y` a secondary press and release.
//!
//! `cargo run -p rune --example kern_clicks`

use rune::{Cx, Drag, El, Env, Phase, Runtime, el, row};

#[derive(Default)]
struct S {
    down: Vec<(u32, u32)>,
}

fn pad(key: &'static str, id: u32) -> El {
    el().key(key).size(150.0, 100.0).on_drag(move |s: &mut S, d: &mut Drag, _| {
        if d.phase == Phase::Down {
            s.down.push((id, d.clicks));
        }
    })
}

fn view(_: &S, _: &mut Cx<S>) -> El {
    row().key("root").size(400.0, 200.0).child(pad("a", 1)).child(pad("b", 2))
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        self.0 >> 33
    }
    fn below(&mut self, n: u64) -> u64 { self.next() % n }
    /// A multiple of 1/4 point within `r` points of zero.
    fn near(&mut self, r: u64) -> f32 { (self.below(8 * r + 1) as f32 - (4 * r) as f32) / 4.0 }
}

fn units(v: f32) -> i64 { (f64::from(v) * 64.0) as i64 }

/// A point inside pad `id` (1 or 2), or in the empty part of the window for 0, kept away from
/// the edges so the target does not depend on how edges hit.
fn spot(rng: &mut Rng, id: u64) -> (f32, f32) {
    let y = 10.0 + rng.below(320) as f32 / 4.0;
    match id {
        0 => (310.0 + rng.below(320) as f32 / 4.0, 10.0 + rng.below(640) as f32 / 4.0),
        1 => (10.0 + rng.below(480) as f32 / 4.0, y),
        _ => (160.0 + rng.below(480) as f32 / 4.0, y),
    }
}

fn inside(p: (f32, f32), id: u64) -> bool {
    let (x, y) = p;
    match id {
        0 => x > 302.0 && y > 2.0 && y < 198.0,
        1 => x > 2.0 && x <= 148.0 && y > 2.0 && y < 98.0,
        _ => x >= 152.0 && x < 298.0 && y > 2.0 && y < 98.0,
    }
}

/// Presses the primary button at `p`, moves while held, releases and prints each step.
fn press(rt: &mut Runtime<S>, rng: &mut Rng, now: u64, p: (f32, f32), moves: bool) {
    rt.pointer_move(p.0, p.1);
    rt.pointer_down(p.0, p.1);
    rt.frame(0.0);
    let (pad, clicks) = rt.state.down.pop().unwrap_or((0, 0));
    rt.state.down.clear();
    println!("p {now} {} {} {pad} {clicks}", units(p.0), units(p.1));
    let mut at = p;
    for _ in 0..(if moves { rng.below(4) } else { 0 }) {
        let r = if rng.below(2) == 0 { 4 } else { 7 };
        at = (p.0 + rng.near(r), p.1 + rng.near(r));
        rt.pointer_move(at.0, at.1);
        rt.frame(0.0);
        println!("m {} {}", units(at.0), units(at.1));
    }
    if moves && rng.below(4) == 0 {
        at = (p.0 + rng.near(5), p.1 + rng.near(5));
    }
    rt.pointer_up(at.0, at.1);
    rt.frame(0.0);
    rt.state.down.clear();
    println!("u {} {}", units(at.0), units(at.1));
}

/// A press beside the edge the two pads share: 148 or 147.75 points in the first, 152 or
/// 152.25 in the second, so presses on different pads can fall within 4 points.
fn border(rng: &mut Rng, y: f32) -> (u64, (f32, f32)) {
    let id = 1 + rng.below(2);
    let step = rng.below(2) as f32 / 4.0;
    let x = if id == 1 { 148.0 - step } else { 152.0 + step };
    (id, (x, (y + rng.near(1)).clamp(10.0, 90.0)))
}

fn scene(rng: &mut Rng, n: u32) {
    let mut rt = Runtime::new(S::default(), view, (400.0, 200.0), Env::new(true, 1.0));
    rt.frame(0.0);
    let mut now: u64 = 0;
    let edge = rng.below(4) == 0;
    let (mut id, mut last) = if edge { border(rng, 50.0) } else { (1, spot(rng, 1)) };
    println!("scene {n}");
    for _ in 0..(4 + rng.below(9)) {
        // Steps of 1/64 second, clustered around Rune's 0.5 second interval.
        let k = match rng.below(4) {
            0 => rng.below(64),
            1 => 30 + rng.below(5),
            _ => rng.below(24),
        };
        now += k * 15625;
        rt.frame(k as f64 / 64.0);
        let roll = rng.below(16);
        if roll == 0 {
            let which = rng.below(3);
            let p = spot(rng, which);
            rt.pointer_move(p.0, p.1);
            rt.secondary_down(p.0, p.1);
            rt.secondary_up(p.0, p.1);
            rt.frame(0.0);
            println!("s {now} {} {}", units(p.0), units(p.1));
            continue;
        }
        if roll == 1 {
            let p = spot(rng, 0);
            press(&mut rt, rng, now, p, false);
            continue;
        }
        if roll < 4 {
            id = rng.below(3);
            last = spot(rng, id);
        } else if edge {
            (id, last) = border(rng, last.1);
        } else {
            let r = if rng.below(3) == 0 { 4 } else { 6 };
            let p = (last.0 + rng.near(r), last.1 + rng.near(r));
            if inside(p, id) {
                last = p;
            }
        }
        press(&mut rt, rng, now, last, true);
    }
}

fn main() {
    let mut rng = Rng(0x6b65726e_636c6963);
    for n in 0..600 {
        scene(&mut rng, n);
    }
}
