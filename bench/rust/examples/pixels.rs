//! The pixel benchmark enables wasm32 SIMD for this whole compilation unit.
#![cfg(all(target_arch = "wasm32", target_feature = "simd128"))]
#![forbid(unsafe_code)]

use core::arch::wasm32::{
    i32x4, i32x4_add as add, i32x4_extract_lane, i32x4_max as max, i32x4_min as min,
    i32x4_mul as mul, i32x4_splat as splat, i32x4_sub as sub, u32x4_shr as shr, v128, v128_and,
};

fn rings(value: v128) -> v128 {
    let p = v128_and(value, splat(31));
    max(splat(0), sub(splat(4), min(p, sub(splat(32), p))))
}

fn shade(x: v128, cx: v128, moving_y: v128, fixed_y: v128, phase: v128) -> [i32; 4] {
    let u = min(x, splat(1023));
    let dx = sub(u, cx);
    let sx = sub(u, splat(260));
    let first = shr(add(mul(dx, dx), moving_y), 9);
    let second = shr(mul(shr(add(mul(sx, sx), fixed_y), 8), splat(2731)), 13);
    let left = rings(add(first, phase));
    let right = rings(sub(second, phase));
    let glow = min(splat(8), add(add(left, left), right));
    let color = add(splat(-15_987_445), mul(glow, splat(859_671)));
    [
        i32x4_extract_lane::<0>(color),
        i32x4_extract_lane::<1>(color),
        i32x4_extract_lane::<2>(color),
        i32x4_extract_lane::<3>(color),
    ]
}

fn square(delta: i32) -> v128 {
    splat(delta.wrapping_mul(delta))
}

#[must_use]
pub extern "C" fn frame(
    dst: &mut [i32; 384_000],
    width: usize,
    height: usize,
    x0: i64,
    y0: i64,
    time: i64,
) -> i32 {
    let Some(out) = width.checked_mul(height).and_then(|n| dst.get_mut(..n)) else {
        return -1;
    };
    if width == 0 || height == 0 {
        return 0;
    }
    let [Ok(cx), Ok(cy), Ok(phase)] = [x0, y0, time].map(|v| i32::try_from(v.clamp(0, 1023)))
    else {
        return -1;
    };
    for (row, pixels) in out.chunks_exact_mut(width).enumerate() {
        let Ok(y) = i32::try_from(row.min(1023)) else {
            return -1;
        };
        let moving_y = square(y.wrapping_sub(cy));
        let fixed_y = square(y.wrapping_sub(175));
        let mut x = i32x4(0, 1, 2, 3);
        let (groups, tail) = pixels.as_chunks_mut::<4>();
        for group in groups {
            *group = shade(x, splat(cx), moving_y, fixed_y, splat(phase));
            x = add(x, splat(4));
        }
        if !tail.is_empty() {
            let values = shade(x, splat(cx), moving_y, fixed_y, splat(phase));
            for (pixel, value) in tail.iter_mut().zip(values) {
                *pixel = value;
            }
        }
    }
    0
}
