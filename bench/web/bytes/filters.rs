#![no_std]
#![forbid(unsafe_code)]

// The runner checks each slice length before timing. Use a safe slice
// throughout, including for overlapping input and output.
const LIMIT: usize = 1_048_576;

pub fn clip(data: &mut [u8], count: usize) {
    for x in data.iter_mut().take(count.min(LIMIT)) {
        *x = (*x).min(100);
    }
}

pub fn lower(data: &mut [u8], count: usize) {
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

pub fn middle(data: &mut [u8], count: usize) {
    rows(data, count, |a, b, c| a.min(b).max(a.max(b).min(c)));
}

pub fn ascending(data: &mut [u8], count: usize) {
    rows(data, count, |a, b, c| u8::from(a <= b && b <= c));
}

pub fn choose(data: &mut [u8], count: usize) {
    rows(data, count, |a, b, c| (a & c) | (b & !c));
}

pub fn intensity(data: &mut [u8], count: usize) {
    // The largest sum, including the rounding bias, is 65,408.
    rows(data, count, |a, b, c| {
        let sum = u16::from(a)
            .wrapping_mul(77)
            .wrapping_add(u16::from(b).wrapping_mul(150))
            .wrapping_add(u16::from(c).wrapping_mul(29))
            .wrapping_add(128);
        let [high, _] = sum.to_be_bytes();
        high
    });
}
