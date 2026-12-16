//! Replays Rune's intersection reports for the Kern port. Elements of random sizes, some of
//! zero width or height and one transparent in some scenes, are pinned in a 400 by 300 point
//! window, partly or wholly outside it at times. Each observes the window with one root margin
//! per scene and thresholds 0, 0.25, 0.5, 0.75 and 1. Each step moves some elements at once
//! (`Tx::settle`) and runs a frame.
//!
//! Lines, in 1/64 point:
//! `scene n top right bottom left boxed` a new runtime and the root margin; boxed is 1 when the
//! elements sit in a 280 by 200 point clipping box at (60, 40)
//! `item id x y w h clear` an element's place within its parent; clear is 1 for the
//! transparent one
//! `step` the frames after a move
//! `e id hit ratio ix iy iw ih tx ty tw th rx ry rw rh` a report, with the ratio's f32 bits
//!
//! `cargo run -p rune --example kern_isect`

use rune::{Cx, El, Env, IntersectionSpec, Runtime, el};

type Item = (u32, f32, f32, f32, f32, bool);

struct S {
    items: Vec<Item>,
    boxed: bool,
    margin: [f32; 4],
    seen: Vec<(u32, rune::IntersectionEntry)>,
}

fn view(s: &S, _: &mut Cx<S>) -> El {
    let spec = IntersectionSpec::new().root_margin(s.margin).thresholds(&[0.0, 0.25, 0.5, 0.75, 1.0]);
    let items = s.items.iter().map(move |&(id, x, y, w, h, clear)| {
        let item = el().key(format!("i{id}")).size(w, h).pin(Some(x), Some(y), None, None)
            .on_intersection(spec.clone(), move |st: &mut S, entry, _| st.seen.push((id, entry)));
        if clear { item.opacity(0.0) } else { item }
    });
    if s.boxed {
        // A clipping box at (60, 40), 280 by 200 points: its children's reports are clipped to it.
        let clip = el().key("box").size(280.0, 200.0).pin(Some(60.0), Some(40.0), None, None).clip_rounded(0.0);
        el().key("root").w_full().h_full().child(clip.children(items))
    } else {
        el().key("root").w_full().h_full().children(items)
    }
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        self.0 >> 33
    }
    fn below(&mut self, n: u64) -> u64 { self.next() % n }
    /// A multiple of 1/4 point in [lo, hi].
    fn len(&mut self, lo: u64, hi: u64) -> f32 { (lo * 4 + self.below((hi - lo) * 4 + 1)) as f32 / 4.0 }
}

fn units(v: f32) -> i64 { (f64::from(v) * 64.0) as i64 }

fn rect(r: [f32; 4]) -> String { r.map(|v| units(v).to_string()).join(" ") }

/// A place and size: often across an edge of the window, sometimes far outside it.
fn place(rng: &mut Rng) -> (f32, f32, f32, f32) {
    let w = match rng.below(8) { 0 => 0.0, 1 => rng.len(400, 520), _ => rng.len(1, 160) };
    let h = match rng.below(8) { 0 => 0.0, 1 => rng.len(300, 420), _ => rng.len(1, 120) };
    let x = rng.len(0, 600) - 100.0 - w * 0.5;
    let y = rng.len(0, 500) - 100.0 - h * 0.5;
    (x, y, w, h)
}

fn scene(rng: &mut Rng, n: u32) {
    let margin = if rng.below(3) == 0 { [0.0; 4] } else { [0, 1, 2, 3].map(|_| rng.len(0, 80) - 40.0) };
    let clear = if rng.below(3) == 0 { rng.below(6) as u32 } else { 99 };
    let items: Vec<Item> = (0..(2 + rng.below(5)) as u32)
        .map(|id| {
            let (x, y, w, h) = place(rng);
            (id, x, y, w, h, id == clear)
        })
        .collect();
    let boxed = rng.below(2) == 0;
    println!("scene {n} {} {}", margin.map(|v| units(v).to_string()).join(" "), u8::from(boxed));
    let state = S { items, boxed, margin, seen: Vec::new() };
    let mut rt = Runtime::new(state, view, (400.0, 300.0), Env::new(true, 1.0));
    for step in 0..(4 + rng.below(10)) {
        if step > 0 {
            let mut items = rt.state.items.clone();
            for item in &mut items {
                if rng.below(2) == 0 {
                    let (x, y, w, h) = if rng.below(3) == 0 {
                        place(rng)
                    } else {
                        (item.1 + rng.len(0, 60) - 30.0, item.2 + rng.len(0, 60) - 30.0, item.3, item.4)
                    };
                    (item.1, item.2, item.3, item.4) = (x, y, w, h);
                }
            }
            rt.update_if(move |s, tx| {
                s.items = items;
                tx.settle();
                true
            });
        }
        rt.frame(0.0);
        rt.frame(0.0);
        for &(id, x, y, w, h, c) in &rt.state.items {
            println!("item {id} {} {} {} {} {}", units(x), units(y), units(w), units(h), u8::from(c));
        }
        println!("step");
        for (id, e) in std::mem::take(&mut rt.state.seen) {
            println!(
                "e {id} {} {} {} {} {}",
                u8::from(e.is_intersecting),
                e.intersection_ratio.to_bits(),
                rect(e.intersection_rect),
                rect(e.target_rect),
                rect(e.root_rect)
            );
        }
    }
}

fn main() {
    let mut rng = Rng(0x6b65726e_69736563);
    for n in 0..500 {
        scene(&mut rng, n);
    }
}
