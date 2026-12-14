//! Replays Rune's anchored overlay placement for the Kern port. The three
//! functions below are copied verbatim from crates/rune/src/runtime/anchor/layout.rs
//! at 6310d14246e7dc3955f74990ef5604388c18e086 (MIT). Prints one record per line:
//! inputs and outputs in 1/64 point.
#![allow(dead_code)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Side { Top, Bottom, Left, Right }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Align { Start, Center, End }
struct Anchor { side: Side, align: Align, gap: f32, margin: f32, round: bool, backdrop: bool }
impl Anchor {
    fn effective_margin(&self) -> f32 {
        if !self.margin.is_finite() { 8.0 } else if self.margin > 0.0 { self.margin } else { 0.0 }
    }
}
fn anchor_position(a: &Anchor, t: [f32; 4], size: (f32, f32), bounds: [f32; 4]) -> (f32, f32, Side, Align) {
    if a.backdrop {
        return (bounds[0], bounds[1], a.side, a.align);
    }
    let (w, h) = size;
    let margin = a.effective_margin();
    let mx = margin.min((bounds[2] - bounds[0]).max(0.0) * 0.5);
    let my = margin.min((bounds[3] - bounds[1]).max(0.0) * 0.5);
    let (left_min, top_min) = (bounds[0] + mx, bounds[1] + my);
    let (right_max, bottom_max) = (bounds[2] - mx, bounds[3] - my);
    let along = |lo: f32, hi: f32, len: f32| match a.align {
        Align::Start => lo,
        Align::Center => (lo + hi - len) * 0.5,
        Align::End => hi - len,
    };
    let (mut side, mut align) = (a.side, a.align);
    let (mut x, mut y) = match a.side {
        Side::Top => (along(t[0], t[2], w), t[1] - h - a.gap),
        Side::Bottom => (along(t[0], t[2], w), t[3] + a.gap),
        Side::Left => (t[0] - w - a.gap, along(t[1], t[3], h)),
        Side::Right => (t[2] + a.gap, along(t[1], t[3], h)),
    };
    // Flip the side when the other one fits (Floating UI's `flip`).
    match a.side {
        Side::Bottom if y + h > bottom_max && t[1] - h - a.gap >= top_min => {
            y = t[1] - h - a.gap;
            side = Side::Top;
        }
        Side::Top if y < top_min && t[3] + a.gap + h <= bottom_max => {
            y = t[3] + a.gap;
            side = Side::Bottom;
        }
        Side::Right if x + w > right_max && t[0] - w - a.gap >= left_min => {
            x = t[0] - w - a.gap;
            side = Side::Left;
        }
        Side::Left if x < left_min && t[2] + a.gap + w <= right_max => {
            x = t[2] + a.gap;
            side = Side::Right;
        }
        _ => {}
    }
    // Flip the alignment when it overflows and the other end fits, then shift along the side.
    let vertical = matches!(a.side, Side::Top | Side::Bottom);
    let (pos, lo, hi, len, b_lo, b_hi) = if vertical {
        (&mut x, t[0], t[2], w, left_min, right_max)
    } else {
        (&mut y, t[1], t[3], h, top_min, bottom_max)
    };
    match a.align {
        Align::End if *pos < b_lo && lo + len <= b_hi => {
            *pos = lo;
            align = Align::Start;
        }
        Align::Start if *pos + len > b_hi && hi - len >= b_lo => {
            *pos = hi - len;
            align = Align::End;
        }
        _ => {}
    }
    *pos = pos.clamp(b_lo, (b_hi - len).max(b_lo));
    // Along the main axis only keep the start edge inside; a long list may run off the far end
    // (`El::anchored_fit` bounds it instead).
    if vertical { y = y.max(top_min) } else { x = x.max(left_min) }
    if a.round {
        // `Math.round`: halves go up.
        return ((x + 0.5).floor(), (y + 0.5).floor(), side, align);
    }
    (x, y, side, align)
}
fn fit_bound(a: &Anchor, t: [f32; 4], len: f32, bounds: [f32; 4]) -> Option<f32> {
    let margin = a.effective_margin();
    let (before, after) = match a.side {
        Side::Top | Side::Bottom => (t[1] - a.gap - (bounds[1] + margin), bounds[3] - margin - (t[3] + a.gap)),
        Side::Left | Side::Right => (t[0] - a.gap - (bounds[0] + margin), bounds[2] - margin - (t[2] + a.gap)),
    };
    let (own, other) = if matches!(a.side, Side::Top | Side::Left) { (before, after) } else { (after, before) };
    if len <= own || len <= other {
        return None;
    }
    Some((own.max(other) - 0.5).floor().max(0.0))
}
fn cross_fit_bound(a: &Anchor, cross_len: f32, bounds: [f32; 4]) -> Option<f32> {
    let margin = a.effective_margin();
    let room = match a.side {
        Side::Top | Side::Bottom => bounds[2] - bounds[0] - 2.0 * margin,
        Side::Left | Side::Right => bounds[3] - bounds[1] - 2.0 * margin,
    };
    let room = room.max(0.0);
    if cross_len <= room {
        return None;
    }
    Some(room.floor().max(0.0))
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 { self.0 ^= self.0 << 13; self.0 ^= self.0 >> 7; self.0 ^= self.0 << 17; self.0 }
    /// A multiple of 1/32 point in [lo, hi] points.
    fn len(&mut self, lo: i64, hi: i64) -> f32 { (lo * 32 + (self.next() % ((hi - lo) as u64 * 32 + 1)) as i64) as f32 / 32.0 }
}

fn units(v: f32) -> i64 {
    let u = v * 64.0;
    assert!(u == u.trunc(), "{v} is not a whole unit");
    u as i64
}

/// Moves one bound or the overlay size so a placement test lands exactly on its
/// edge. Kinds 0 to 7 put each side's own or opposite room at the overlay's
/// length, 8 and 9 put the alignment's far end at a bound, 10 and 11 make the
/// cross length equal the room across when there is room. q is 1/32 point.
fn edge(kind: usize, side: &mut Side, align: &mut Align, t: [f32; 4], size: &mut (f32, f32), b: &mut [f32; 4], gap: f32, m: f32) {
    let q = 1.0 / 32.0;
    let (w, h) = *size;
    match kind {
        0 => { *side = Side::Bottom; b[3] = t[3] + gap + h + m; }
        1 => { *side = Side::Bottom; b[3] = t[3] + gap + h + m - q; b[1] = t[1] - h - gap - m; }
        2 => { *side = Side::Top; b[1] = t[1] - h - gap - m; }
        3 => { *side = Side::Top; b[1] = t[1] - h - gap - m + q; b[3] = t[3] + gap + h + m; }
        4 => { *side = Side::Right; b[2] = t[2] + gap + w + m; }
        5 => { *side = Side::Right; b[2] = t[2] + gap + w + m - q; b[0] = t[0] - w - gap - m; }
        6 => { *side = Side::Left; b[0] = t[0] - w - gap - m; }
        7 => { *side = Side::Left; b[0] = t[0] - w - gap - m + q; b[2] = t[2] + gap + w + m; }
        8 => { *align = Align::End; b[2] = t[0] + w + m; b[0] = t[2] - w + q - m; }
        9 => { *align = Align::Start; b[0] = t[2] - w - m; b[2] = t[0] + w - q + m; }
        10 => { *side = Side::Top; *size = ((b[2] - b[0] - 2.0 * m).max(0.0), h); }
        _ => { *side = Side::Left; *size = (w, (b[3] - b[1] - 2.0 * m).max(0.0)); }
    }
}

fn main() {
    let mut r = Rng(0x2545_f491_4f6c_dd1d);
    let sides = [Side::Top, Side::Bottom, Side::Left, Side::Right];
    let aligns = [Align::Start, Align::Center, Align::End];
    for case in 0..4200 {
        let mut side = sides[case % 4];
        let mut align = aligns[case / 4 % 3];
        let round = case / 12 % 2 == 1;
        let small = case % 7 == 0 && case < 3000;
        let (bw, bh) = if small { (r.len(0, 30), r.len(0, 30)) } else { (r.len(40, 900), r.len(40, 700)) };
        let (bx, by) = (r.len(-50, 50), r.len(-50, 50));
        let mut bounds = [bx, by, bx + bw, by + bh];
        let tx = bx + r.len(-40, 900);
        let ty = by + r.len(-40, 700);
        let t = [tx, ty, tx + r.len(0, 200), ty + r.len(0, 60)];
        let mut size = (r.len(0, 500), r.len(0, 600));
        let gap = if case % 5 == 0 { 0.0 } else { r.len(0, 12) };
        let margin = if case % 3 == 0 { 8.0 } else { r.len(0, 24) };
        if case >= 3000 {
            edge(case % 12, &mut side, &mut align, t, &mut size, &mut bounds, gap, margin);
        }
        let a = Anchor { side, align, gap, margin, round, backdrop: false };
        let (x, y, s, al) = anchor_position(&a, t, size, bounds);
        let main_len = if matches!(side, Side::Top | Side::Bottom) { size.1 } else { size.0 };
        let cross_len = if matches!(side, Side::Top | Side::Bottom) { size.0 } else { size.1 };
        let fit = fit_bound(&a, t, main_len, bounds).map_or(-1, units);
        let cross = cross_fit_bound(&a, cross_len, bounds).map_or(-1, units);
        let code = |s: Side| sides.iter().position(|&v| v == s).unwrap();
        let acode = |s: Align| aligns.iter().position(|&v| v == s).unwrap();
        println!(
            "{} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
            code(side), acode(align), units(gap), units(margin), i64::from(round),
            units(t[0]), units(t[1]), units(t[2]), units(t[3]), units(size.0), units(size.1),
            units(bounds[0]), units(bounds[1]), units(bounds[2]), units(bounds[3]),
            units(x), units(y), code(s), acode(al), fit, cross
        );
    }
}
