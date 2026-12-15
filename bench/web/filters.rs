#![no_std]
#![forbid(unsafe_code)]

// The runner checks each slice length before timing. Use a safe slice
// throughout, including for overlapping input and output.
const LIMIT: usize = 1_048_576;

pub fn clip(data: &mut [i32], count: usize) {
    for x in data.iter_mut().take(count.min(LIMIT)) {
        *x = (*x).clamp(0, 100);
    }
}

pub fn lower(data: &mut [i32], count: usize) {
    for i in 0..count.min(LIMIT) {
        let Some(&[a, b, ..]) = data.get(i.saturating_mul(2)..) else {
            return;
        };
        let Some(out) = data.get_mut(i) else { return };
        *out = a.min(b);
    }
}

fn rows<T: Copy>(data: &mut [T], count: usize, op: impl Fn(T, T, T) -> T) {
    for i in 0..count.min(LIMIT) {
        let Some(&[a, b, c, ..]) = data.get(i.saturating_mul(3)..) else {
            return;
        };
        let Some(out) = data.get_mut(i) else { return };
        *out = op(a, b, c);
    }
}

pub fn middle(data: &mut [i32], count: usize) {
    rows(data, count, |a, b, c| a.min(b).max(a.max(b).min(c)));
}

pub fn ascending(data: &mut [i32], count: usize) {
    rows(data, count, |a, b, c| i32::from(a <= b && b <= c));
}

pub fn choose(data: &mut [i32], count: usize) {
    rows(data, count, |a, b, c| (a & c) | (b & !c));
}

pub fn intensity(data: &mut [i32], count: usize) {
    // The three weighted channels and bias sum to at most 65,408.
    let weight = |x: i32, scale| x.clamp(0, 255).wrapping_mul(scale);
    rows(data, count, |a, b, c| {
        weight(a, 77)
            .wrapping_add(weight(b, 150))
            .wrapping_add(weight(c, 29))
            .wrapping_add(128)
            >> 8
    });
}

pub fn median64(data: &mut [i64], count: usize) {
    rows(data, count, |a, b, c| a.min(b).max(a.max(b).min(c)));
}

pub fn choose64(data: &mut [i64], count: usize) {
    rows(data, count, |a, b, c| (a & c) | (b & !c));
}
