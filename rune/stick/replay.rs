//! Replays Rune's settled scroll offsets for the Kern port. Each case builds a column of rows
//! in a 400 point scroll viewport, with or without `stick_bottom` and `scroll_anchor`, scrolls
//! to a target, commits one change to the rows, runs frames until nothing animates and prints where
//! the viewport stands, with the 56 point tail gap report before and after.
//!
//! Line: case stick anchor target before after far_before far_after n0 (id h)* n1 (id h)* follow
//! where follow is the offset after a second commit appends a 30 point row.
//! Lengths are points as Rust prints f32.

use rune::{Cx, El, Env, Runtime, ScrollSpec, col, el};

const V: f32 = 400.0;

#[derive(Default)]
struct S {
    rows: Vec<(u32, f32)>,
    stick: bool,
    anchor: bool,
    far: Vec<bool>,
}

fn view(s: &S, _: &mut Cx<S>) -> El {
    let spec = if s.stick { ScrollSpec::stick_bottom() } else { ScrollSpec::default() };
    let mut c = col().key("scroll").size(200.0, V).scroll(spec);
    if s.anchor {
        c = c.scroll_anchor();
    }
    c.children(s.rows.iter().map(|&(id, h)| el().key(format!("r{id}")).w_full().h(h)))
        .on_scroll_tail_gap_if(56.0, |st: &mut S, far| {
            st.far.push(far);
            false
        })
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0
    }
    fn below(&mut self, n: u64) -> u64 { self.next() % n }
    /// A multiple of 1/4 point in [lo, hi].
    fn len(&mut self, lo: u64, hi: u64) -> f32 { (lo * 4 + self.below((hi - lo) * 4 + 1)) as f32 / 4.0 }
}

/// The offset, from any row that is drawn: its center is its content top plus half its height
/// less the offset.
fn offset(rt: &Runtime<S>) -> f32 {
    if rt.state.rows.is_empty() {
        return 0.0;
    }
    let mut top = 0.0;
    for &(id, h) in &rt.state.rows {
        if let Some((_, y)) = rt.find(&format!("r{id}")) {
            return top + h * 0.5 - y;
        }
        top += h;
    }
    f32::NAN
}

/// Runs frames until nothing animates, as a window does between inputs. `settle_all` is not
/// used: it lands follow-the-end on every `stick_bottom` viewport, pinned or not.
fn settle(rt: &mut Runtime<S>) {
    for _ in 0..600 {
        rt.frame(1.0 / 60.0);
        if !rt.animating() {
            break;
        }
    }
    assert!(!rt.animating(), "still animating after ten seconds");
    rt.frame(1.0 / 60.0);
}

fn change(r: &mut Rng, kind: u64, rows: &mut Vec<(u32, f32)>, next: &mut u32) {
    let n = rows.len();
    let mut fresh = |r: &mut Rng| {
        *next += 1;
        (*next, r.len(8, 120))
    };
    match kind {
        0 => {
            for _ in 0..1 + r.below(3) {
                let row = fresh(r);
                rows.push(row);
            }
        }
        1 => {
            for _ in 0..1 + r.below(3) {
                let row = fresh(r);
                rows.insert(0, row);
            }
        }
        2 => {
            let j = r.below(n as u64) as usize;
            rows[j].1 = r.len(8, 160);
        }
        3 if n > 1 => {
            let j = r.below(n as u64) as usize;
            rows.remove(j);
        }
        4 => {
            rows[n - 1].1 += r.len(1, 80);
        }
        6 => {
            let row = fresh(r);
            rows.insert(0, row);
            let row = fresh(r);
            rows.push(row);
        }
        _ => {}
    }
}

fn main() {
    let mut r = Rng(0x9e37_79b9_7f4a_7c15);
    for case in 0..2200u64 {
        let stick = case % 2 == 1;
        let anchor = case / 2 % 2 == 1;
        let mut next = 0u32;
        let n = 1 + r.below(24) as usize;
        let mut rows: Vec<(u32, f32)> = (0..n)
            .map(|_| {
                next += 1;
                (next, r.len(8, 120))
            })
            .collect();
        // Cases from 1400 put the target on an edge: a row's bottom half a point (or three
        // quarters) below the view's top, with that row growing; a row's top at the view's
        // bottom under a row taller than the view, which goes; the tail gap at 56 points; or a
        // removal that leaves the old offset at the new end, a quarter or three quarters of a
        // point past it, or a quarter or three quarters short of it.
        let k = r.below(n as u64) as usize;
        let edge = case / 4 % 11;
        if case >= 1400 && edge == 2 && k > 0 {
            // A row taller than the view sits just above row k, so row k is the only other
            // row the view could anchor to once the tall row goes.
            rows[k - 1].1 = V + r.len(1, 60);
        }
        let content: f32 = rows.iter().map(|&(_, h)| h).sum();
        let max = (content - V).max(0.0);
        let top: f32 = rows[..k].iter().map(|&(_, h)| h).sum();
        let mut kind = case / 48 % 7;
        let target = if case < 1400 {
            match case / 4 % 12 {
                0 => 0.0,
                1 => 0.25,
                2 => 0.5,
                3 => 0.75,
                4 => max - 1.5,
                5 => max - 1.0,
                6 => max - 0.75,
                7 => max,
                8 => max * 0.5,
                _ => (r.below((max * 4.0) as u64 + 1) as f32) / 4.0,
            }
        } else {
            match edge {
                0 => { kind = 8; top + rows[k].1 - 0.5 }
                1 => { kind = 8; top + rows[k].1 - 0.75 }
                2 => { kind = 9; top - V }
                3 => max - 56.0,
                4 => max - 56.25,
                5 => max - 55.75,
                6 => { kind = 7; max - rows[k].1 }
                7 => { kind = 7; max - rows[k].1 + 0.25 }
                8 => { kind = 7; max - rows[k].1 - 0.25 }
                9 => { kind = 7; max - rows[k].1 - 0.75 }
                _ => { kind = 7; max - rows[k].1 + 0.75 }
            }
        }
        .clamp(0.0, max);
        let state = S { rows: rows.clone(), stick, anchor, far: Vec::new() };
        let mut rt = Runtime::new(state, view, (200.0, V), Env::new(true, 1.0));
        rt.frame(0.0);
        rt.frame(1.0 / 60.0);
        rt.update_if(move |_, tx| {
            tx.scroll_to_y("scroll", target);
            false
        });
        settle(&mut rt);
        let before = offset(&rt);
        let far_before = rt.state.far.last().copied();
        let mut after_rows = rows.clone();
        if kind == 7 {
            after_rows.remove(k);
        } else if kind == 8 {
            // Row k's bottom sits on the anchor edge: growing it moves only the rows below.
            after_rows[k].1 += r.len(1, 80);
        } else if kind == 9 {
            if k > 0 {
                after_rows.remove(k - 1);
            }
        } else {
            change(&mut r, kind, &mut after_rows, &mut next);
        }
        let new_rows = after_rows.clone();
        rt.update_if(move |s, _| {
            s.rows = new_rows;
            true
        });
        settle(&mut rt);
        let after = offset(&rt);
        let far_after = rt.state.far.last().copied();
        // A second commit appends a 30 point row: a viewport that follows its end moves to the
        // new end, one that doesn't stays put.
        let tail = next + 1;
        rt.update_if(move |s, _| {
            s.rows.push((tail, 30.0));
            true
        });
        settle(&mut rt);
        let follow = offset(&rt);
        let code = |f: Option<bool>| f.map_or(-1, i32::from);
        let list = |rows: &[(u32, f32)]| {
            let mut s = format!("{}", rows.len());
            for &(id, h) in rows {
                s += &format!(" {id} {h}");
            }
            s
        };
        println!(
            "{case} {} {} {target} {before} {after} {} {} {} {} {follow}",
            i32::from(stick),
            i32::from(anchor),
            code(far_before),
            code(far_after),
            list(&rows),
            list(&after_rows)
        );
    }
}
