//! Signed scalar kernels for the WebAssembly comparison.
#![no_std]

#[must_use]
pub extern "C" fn clamp(x: i64) -> i64 {
    x.clamp(0, 100)
}

#[must_use]
pub extern "C" fn median(a: i64, b: i64, c: i64) -> i64 {
    a.min(b).max(a.max(b).min(c))
}

#[must_use]
pub extern "C" fn between(a: i64, b: i64, c: i64) -> i64 {
    i64::from(a <= b && b <= c)
}

#[must_use]
pub extern "C" fn quotient(x: i64) -> i64 {
    x / 7
}

#[must_use]
pub extern "C" fn remainder(x: i64) -> i64 {
    x % 32
}

#[must_use]
pub extern "C" fn mask(a: i64, b: i64, m: i64) -> i64 {
    (a & m) | (b & !m)
}

/// Count one byte in a bounded input slice.
#[must_use]
pub fn bytecount(data: &[u8], key: u8) -> usize {
    data.iter().map(|&byte| usize::from(byte == key)).sum()
}

// Coordinates are clamped before subtraction. The largest squared
// distance is 2 * 1023 * 1023. All operations fit even in i32.
fn distance(x: i64, y: i64) -> i64 {
    x.wrapping_mul(x).wrapping_add(y.wrapping_mul(y))
}

fn phase_at(offset: i64, phase: i64) -> i64 {
    let wave = offset.wrapping_add(phase).wrapping_rem(32);
    4_i64
        .wrapping_sub(wave.min(32_i64.wrapping_sub(wave)))
        .max(0)
}

#[must_use]
pub extern "C" fn ripples(x: i64, y: i64, cx: i64, cy: i64, t: i64) -> i64 {
    let (column, row, phase) = (x.clamp(0, 1023), y.clamp(0, 1023), t.clamp(0, 1023));
    let moving_distance = distance(
        column.wrapping_sub(cx.clamp(0, 1023)),
        row.wrapping_sub(cy.clamp(0, 1023)),
    );
    let fixed_distance = distance(column.wrapping_sub(260), row.wrapping_sub(175));
    let moving = phase_at(moving_distance / 512, phase);
    let fixed = phase_at(fixed_distance / 768, 1024_i64.wrapping_sub(phase));
    let glow = moving.wrapping_mul(2).wrapping_add(fixed).min(8);
    4_278_979_851_i64.wrapping_add(glow.wrapping_mul(859_671))
}
