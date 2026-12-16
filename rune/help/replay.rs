//! Replays Rune's tooltip timing for the Kern port. Four elements with `El::help` sit in a
//! 400 by 200 point window: A at (20, 20) and B at (80, 20), side by side and 60 by 30 points
//! each, C at (200, 20) with its own delay, and F at (20, 120), which `El::help_open` can hold
//! open. Each scene picks the look's skip delay and C's delay, then moves the pointer between
//! and within the elements, jitters it, presses, scrolls, leaves the window and holds F open,
//! running frames on the runtime's own clock at multiples of 1/64 second.
//!
//! Lines, in 1/64 point and microseconds:
//! `scene n skip delay_c` a new runtime; `m x y` a move; `p` a press and release where the
//! pointer is; `w` a wheel step there; `l` the pointer leaves the window; `o 0|1` F is held
//! open or let go; `v 0|1` a pressable 30 by 40 point element at (230, 10) covers C's right
//! half or goes; `d delay` C's delay changes; `f now tip` a frame and the tooltip it shows
//! (`-` for none).
//!
//! `cargo run -p rune --example kern_help`

use rune::{Cx, El, Env, HelpLook, Runtime, el};

struct S {
    skip: f64,
    delay_c: f64,
    forced: bool,
    cover: bool,
}

fn tip(key: &'static str, text: &'static str, x: f32, y: f32) -> El {
    el().key(key).size(60.0, 30.0).pin(Some(x), Some(y), None, None).help(text)
}

fn view(s: &S, cx: &mut Cx<S>) -> El {
    cx.help_look(HelpLook::system(false).skip_delay(s.skip));
    el().key("root").w_full().h_full()
        .child(tip("a", "A", 20.0, 20.0))
        .child(tip("b", "B", 80.0, 20.0))
        .child(tip("c", "C", 200.0, 20.0).help_delay(s.delay_c))
        .child(tip("f", "F", 20.0, 120.0).help_open(s.forced))
        .children(s.cover.then(|| {
            // A pressable element over C's right half: the pointer can't reach C through it.
            el().key("cover").size(30.0, 40.0).pin(Some(230.0), Some(10.0), None, None).on_press(|_: &mut S| {})
        }))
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

/// A point at least 2 points inside element `which` (0 A, 1 B, 2 C, 3 F), or in empty space.
fn spot(rng: &mut Rng, which: u64) -> (f32, f32) {
    let (x, y) = match which {
        0 => (22.0, 22.0),
        1 => (82.0, 22.0),
        2 => (202.0, 22.0),
        3 => (22.0, 122.0),
        _ => return (300.0 + rng.below(320) as f32 / 4.0, 80.0 + rng.below(320) as f32 / 4.0),
    };
    (x + rng.below(224) as f32 / 4.0, y + rng.below(104) as f32 / 4.0)
}

fn show(rt: &Runtime<S>) -> String { rt.help_tooltip().map_or("-".into(), |(t, _)| t.to_string()) }

fn scene(rng: &mut Rng, n: u32) {
    let skip = [0.0, 0.3, 0.125][rng.below(3) as usize];
    let delay_c = [0.0, 0.25][rng.below(2) as usize];
    let state = S { skip, delay_c, forced: false, cover: false };
    let mut rt = Runtime::new(state, view, (400.0, 200.0), Env::new(true, 1.0));
    rt.frame(0.0);
    println!("scene {n} {} {}", (skip * 1e6) as i64, (delay_c * 1e6) as i64);
    let mut now: u64 = 0;
    let mut at = (350.0, 150.0);
    let (mut forced, mut cover, mut slow) = (false, false, delay_c > 0.0);
    for _ in 0..(10 + rng.below(20)) {
        match rng.below(20) {
            0..=7 => {
                let which = rng.below(5);
                at = spot(rng, which);
                rt.pointer_move(at.0, at.1);
                println!("m {} {}", units(at.0), units(at.1));
            }
            8..=10 => {
                let r = if rng.below(2) == 0 { 2 } else { 3 };
                at = (at.0 + rng.near(r), at.1 + rng.near(r));
                rt.pointer_move(at.0, at.1);
                println!("m {} {}", units(at.0), units(at.1));
            }
            11 => {
                rt.pointer_down(at.0, at.1);
                rt.pointer_up(at.0, at.1);
                println!("p");
            }
            12 => {
                rt.wheel(at.0, at.1, 4.0);
                println!("w");
            }
            13 => {
                rt.pointer_leave();
                println!("l");
            }
            14 if forced || rng.below(3) == 0 => {
                forced = !forced;
                rt.update_if(move |s, _| {
                    s.forced = forced;
                    true
                });
                println!("o {}", u8::from(forced));
            }
            15 => {
                cover = !cover;
                rt.update_if(move |s, _| {
                    s.cover = cover;
                    true
                });
                println!("v {}", u8::from(cover));
            }
            16 => {
                slow = !slow;
                let d = if slow { 0.25 } else { 0.0 };
                rt.update_if(move |s, _| {
                    s.delay_c = d;
                    true
                });
                println!("d {}", if slow { 250000 } else { 0 });
            }
            17 if cover => {
                at = (232.0 + rng.below(104) as f32 / 4.0, 22.0 + rng.below(104) as f32 / 4.0);
                rt.pointer_move(at.0, at.1);
                println!("m {} {}", units(at.0), units(at.1));
            }
            _ => {}
        }
        // Frames at the event and then after waits of 1/64 second steps, clustered around the
        // delays and the skip delay.
        rt.frame(0.0);
        println!("f {now} {}", show(&rt));
        for _ in 0..rng.below(3) {
            let k = match rng.below(5) {
                0 => rng.below(48),
                1 => 30 + rng.below(5),
                2 => 14 + rng.below(5),
                3 => 6 + rng.below(4),
                _ => 17 + rng.below(4),
            };
            now += k * 15625;
            rt.frame(k as f64 / 64.0);
            println!("f {now} {}", show(&rt));
        }
    }
}

fn main() {
    let mut rng = Rng(0x6b65726e_68656c70);
    for n in 0..500 {
        scene(&mut rng, n);
    }
}
