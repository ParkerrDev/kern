//! Prints upstream easing and tween samples for the Kern easing replay.
//!
//! Progress, control points, eased values and slopes are integers where 2^30 is 1.0.
//! Positions are 1/64 point, velocities 1/64 point per second, times microseconds.
//! Each value goes to Rune as the nearest f32, so Kern sees the same inputs.
//!
//! `cargo run -p rune-motion --example kern_ease`

use rune_motion::{Animated, CubicBezier, Curve, Easing, StepPosition};

const ONE: f64 = 1073741824.0;

struct Rng(u64);

impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        self.0 >> 11
    }
    fn range(&mut self, lo: i64, hi: i64) -> i64 {
        let span = (hi - lo + 1) as u64;
        lo + (self.next() % span) as i64
    }
}

fn unit(v: i64) -> f32 {
    (v as f64 / ONE) as f32
}

const NAMED: [[f64; 4]; 8] = [
    [0.25, 0.1, 0.25, 1.0],
    [0.42, 0.0, 1.0, 1.0],
    [0.0, 0.0, 0.58, 1.0],
    [0.42, 0.0, 0.58, 1.0],
    [0.2, 0.8, 0.2, 1.0],
    [0.4, 0.0, 1.0, 1.0],
    [0.34, 1.45, 0.64, 1.0],
    [0.45, 0.0, 0.2, 1.0],
];

fn q(v: f64) -> i64 {
    (v * ONE).round() as i64
}

fn curve(rng: &mut Rng, case: usize) -> [i64; 4] {
    let o = 1i64 << 30;
    if case % 10 < 3 {
        let n = NAMED[(case / 10) % NAMED.len()];
        return [q(n[0]), q(n[1]), q(n[2]), q(n[3])];
    }
    let special = case % 23;
    let mut c = [rng.range(0, o), rng.range(-o, 2 * o), rng.range(0, o), rng.range(-o, 2 * o)];
    match special {
        0 => c[0] = 0,
        1 => c[2] = o,
        2 => c = [o, c[1], 0, c[3]],
        3 => c[0] = rng.range(1, 400),
        4 => c[2] = o - rng.range(1, 400),
        5 => c = [rng.range(-o, -1), rng.range(-4 * o, 4 * o), rng.range(o + 1, 2 * o), rng.range(-4 * o, 4 * o)],
        6 => c = [c[0], c[0], c[2], c[2]],
        7 => c = [0, rng.range(0, 3 * o), o, rng.range(-2 * o, o)],
        8 => c = [c[0], rng.range(-4 * o, 4 * o), c[2], rng.range(-4 * o, 4 * o)],
        9 => c = [c[0], 0, c[2], o],
        _ => {}
    }
    c
}

fn progress(rng: &mut Rng, case: usize) -> i64 {
    let o = 1i64 << 30;
    match case % 17 {
        0 => [-5, 0, 1, 63, 64, 65][rng.range(0, 5) as usize],
        1 => o - [-1, 0, 1, 31, 32, 33, 64, 65][rng.range(0, 7) as usize],
        2 => rng.range(1, 1 << 12),
        3 => o - rng.range(1, 1 << 12),
        4 => rng.range(-o, -1),
        5 => rng.range(o, 2 * o),
        _ => rng.range(0, o),
    }
}

fn cubic(rng: &mut Rng, count: usize) {
    for case in 0..count {
        let c = curve(rng, case);
        let x = progress(rng, case);
        let b = CubicBezier::new(unit(c[0]), unit(c[1]), unit(c[2]), unit(c[3]));
        let (y, s) = b.eval_with_slope(unit(x));
        println!("c {} {} {} {} {} {:08x} {:08x}", c[0], c[1], c[2], c[3], x, y.to_bits(), s.to_bits());
    }
}

fn position(p: i64) -> StepPosition {
    [StepPosition::Start, StepPosition::End, StepPosition::None, StepPosition::Both][p as usize]
}

fn steps(rng: &mut Rng, count: usize) {
    let o = 1i64 << 30;
    for case in 0..count {
        let n = match case % 9 {
            0 => 0,
            1 => rng.range(100, 65535),
            _ => rng.range(1, 24),
        };
        let pos = (case % 4) as i64;
        let k = rng.range(0, n.max(1));
        let x = match case % 7 {
            0 => (k * o) / n.max(1) + rng.range(-2, 2),
            1 => rng.range(-o, 0),
            2 => rng.range(o - 64, 2 * o),
            _ => rng.range(0, o),
        };
        let e = Easing::Steps(n as u16, position(pos));
        let y = e.eval(unit(x));
        println!("s {} {} {} {:08x}", x, n, pos, y.to_bits());
    }
}

fn easing(kind: i64, p: [i64; 4]) -> Easing {
    match kind {
        0 => Easing::Linear,
        1 => Easing::cubic(unit(p[0]), unit(p[1]), unit(p[2]), unit(p[3])),
        _ => Easing::Steps(p[0] as u16, position(p[1])),
    }
}

fn pick(rng: &mut Rng, scene: usize) -> (i64, [i64; 4]) {
    let kind = [0, 1, 1, 1, 1, 2][rng.range(0, 5) as usize];
    let p = match kind {
        0 => [0; 4],
        1 => {
            let case = scene * 7 + rng.range(0, 6) as usize;
            curve(rng, case)
        }
        _ => [rng.range(1, 12), rng.range(0, 3), 0, 0],
    };
    (kind, p)
}

fn tweens(rng: &mut Rng, count: usize) {
    for scene in 0..count {
        let start = rng.range(-128000, 128000);
        let mut target = rng.range(-128000, 128000);
        let (kind, p) = pick(rng, scene);
        let mut d = [150000, 110000, 240000, rng.range(1000, 1 << 24), rng.range(50000, 600000)][scene % 5];
        let mut value = Animated::new(start as f32 / 64.0);
        let mut t0 = 0i64;
        println!("t {} {} {} {} {} {} {} {} {}", start, target, d, kind, p[0], p[1], p[2], p[3], t0);
        value.animate_to(target as f32 / 64.0, Curve::tween(d as f32 / 1e6, easing(kind, p)), 0.0);
        let retargets = scene % 3;
        let mut now = 0i64;
        for step in 0..(24 + 12 * retargets) {
            now += [16667, 16666, 8333, rng.range(1, 40000)][step % 4];
            if retargets > 0 && step % 12 == 11 {
                let (kind, p) = pick(rng, scene + step);
                target = rng.range(-128000, 128000);
                d = rng.range(20000, 400000);
                t0 = now;
                let at = now as f64 / 1e6;
                let (x, v) = (value.sample(at), value.velocity(at));
                println!(
                    "r {} {} {} {} {} {} {} {} {:08x} {:08x}",
                    target, d, kind, p[0], p[1], p[2], p[3], t0, x.to_bits(), v.to_bits()
                );
                value.animate_to(target as f32 / 64.0, Curve::tween(d as f32 / 1e6, easing(kind, p)), now as f64 / 1e6);
            }
            let at = now as f64 / 1e6;
            let (x, v) = (value.sample(at), value.velocity(at));
            println!("p {} {:08x} {:08x}", now, x.to_bits(), v.to_bits());
        }
    }
}

fn main() {
    let mut rng = Rng(0x6b65726e_65617365);
    cubic(&mut rng, 3000);
    steps(&mut rng, 1500);
    tweens(&mut rng, 240);
}
