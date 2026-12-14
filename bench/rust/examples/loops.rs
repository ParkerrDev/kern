//! Groups of four vectors with final-row reuse for the resident frame comparison.
#![cfg(all(target_arch = "wasm32", target_feature = "simd128"))]
#![forbid(unsafe_code)]

use core::arch::wasm32::{
    i8x16, i8x16_swizzle, i32x4, i32x4_add as add, i32x4_dot_i16x8, i32x4_extract_lane,
    i32x4_min as min, i32x4_mul as mul, i32x4_shl as shl, i32x4_splat as splat, i32x4_sub as sub,
    u16x8_sub_sat, u32x4_shr as shr, v128, v128_and, v128_or,
};

fn unpack(v: v128) -> [i32; 4] {
    [
        i32x4_extract_lane::<0>(v),
        i32x4_extract_lane::<1>(v),
        i32x4_extract_lane::<2>(v),
        i32x4_extract_lane::<3>(v),
    ]
}

fn pack([a, b, c, d]: [i32; 4]) -> v128 {
    i32x4(a, b, c, d)
}

fn rings(value: v128) -> v128 {
    let p = v128_and(value, splat(31));
    u16x8_sub_sat(splat(4), min(p, sub(splat(32), p)))
}

fn squares(x: v128, cx: v128) -> (v128, v128) {
    let u = x;
    let dx = sub(u, cx);
    let sx = sub(u, splat(260));
    (mul(dx, dx), mul(sx, sx))
}

fn scaled(value: v128) -> v128 {
    let quotient = shr(mul(shr(value, 8), splat(2731)), 13);
    add(value, shl(quotient, 8))
}

fn pair(low: v128, high: v128) -> v128 {
    v128_or(v128_and(low, splat(16383)), shl(high, 15))
}

fn cached(value: v128) -> [i32; 4] {
    let index = v128_and(shr(value, 9), splat(0x001f_001f));
    let table = i8x16(0, 1, 2, 3, 4, 3, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0);
    let levels = i8x16_swizzle(table, index);
    let glow = min(splat(8), i32x4_dot_i16x8(levels, splat(65538)));
    unpack(add(splat(-15_987_445), mul(glow, splat(859_671))))
}

fn shade((dx, sx): (v128, v128), (dy, sy): (v128, v128), phase: v128) -> [i32; 4] {
    let first = shr(add(dx, dy), 9);
    let second = shr(mul(shr(add(sx, sy), 8), splat(2731)), 13);
    color(first, sub(second, phase))
}

fn color(first: v128, second: v128) -> [i32; 4] {
    let left = rings(first);
    let right = rings(second);
    let glow = min(splat(8), add(add(left, left), right));
    unpack(add(splat(-15_987_445), mul(glow, splat(859_671))))
}

fn row_terms(row: usize, cy: i32, phase: i32) -> Option<(v128, v128)> {
    let y = i32::try_from(row.min(1023)).ok()?;
    let dy = y.wrapping_sub(cy);
    let sy = y.wrapping_sub(175);
    let a = dy.wrapping_mul(dy).wrapping_add(phase.wrapping_shl(9));
    Some((splat(a), splat(sy.wrapping_mul(sy))))
}

fn draw(groups: &mut [[i32; 4]], columns: &[[i32; 4]], offset: v128) {
    let (out, rest) = groups.as_chunks_mut::<4>();
    let (source, end) = columns.as_chunks::<4>();
    for (pixels, [a, b, c, d]) in out.iter_mut().zip(source) {
        *pixels = [
            cached(add(pack(*a), offset)),
            cached(add(pack(*b), offset)),
            cached(add(pack(*c), offset)),
            cached(add(pack(*d), offset)),
        ];
    }
    for (group, column) in rest.iter_mut().zip(end) {
        *group = cached(add(pack(*column), offset));
    }
}

fn render(out: &mut [i32], width: usize, height: usize, [cx, cy, phase]: [i32; 3]) -> Option<()> {
    let prefix = width.min(1024);
    let first = i32x4(0, 1, 2, 3);
    let step = splat(4);
    let center = splat(cx);
    let t = splat(phase);
    let count = if width >= 4 && height >= 8 {
        height.checked_sub(1)?
    } else {
        0
    };
    let (rows, last) = out.split_at_mut_checked(count.checked_mul(width)?)?;
    if count > 0 {
        let (columns, _) = last.get_mut(..prefix)?.as_chunks_mut::<4>();
        let mut x = first;
        for column in columns.iter_mut() {
            let (moving, fixed) = squares(x, center);
            *column = unpack(pair(
                add(moving, splat(2048)),
                add(scaled(fixed), splat(4096)),
            ));
            x = add(x, step);
        }
        let tail = squares(x, center);
        for (row, pixels) in rows.chunks_exact_mut(width).enumerate() {
            let terms = row_terms(row, cy, phase)?;
            let sy = sub(add(scaled(terms.1), splat(256)), shl(t, 10));
            let offset = pair(terms.0, sy);
            let (head, span) = pixels.split_at_mut_checked(prefix)?;
            let (groups, rest) = head.as_chunks_mut::<4>();
            draw(groups, columns, offset);
            if !rest.is_empty() {
                rest.copy_from_slice(shade(tail, terms, t).get(..rest.len())?);
            }
            if !span.is_empty() {
                span.fill(*head.last()?);
            }
        }
        let terms = row_terms(count, cy, phase)?;
        let sy = sub(add(scaled(terms.1), splat(256)), shl(t, 10));
        let offset = pair(terms.0, sy);
        let (head, span) = last.split_at_mut_checked(prefix)?;
        let (groups, rest) = head.as_chunks_mut::<4>();
        for group in groups {
            *group = cached(add(pack(*group), offset));
        }
        if !rest.is_empty() {
            rest.copy_from_slice(shade(tail, terms, t).get(..rest.len())?);
        }
        if !span.is_empty() {
            span.fill(*head.last()?);
        }
        return Some(());
    }
    direct(last, width, cy, phase, center)
}

fn direct(last: &mut [i32], width: usize, cy: i32, phase: i32, center: v128) -> Option<()> {
    let prefix = width.min(1024);
    let first = i32x4(0, 1, 2, 3);
    let step = splat(4);
    let t = splat(phase);
    for (row, pixels) in last.chunks_exact_mut(width).enumerate() {
        let terms = row_terms(row, cy, phase)?;
        let (head, span) = pixels.split_at_mut_checked(prefix)?;
        let (groups, rest) = head.as_chunks_mut::<4>();
        let mut x = first;
        for group in groups {
            *group = shade(squares(x, center), terms, t);
            x = add(x, step);
        }
        if !rest.is_empty() {
            rest.copy_from_slice(shade(squares(x, center), terms, t).get(..rest.len())?);
        }
        if !span.is_empty() {
            span.fill(*head.last()?);
        }
    }
    Some(())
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
    if render(out, width, height, [cx, cy, phase]).is_some() {
        0
    } else {
        -1
    }
}
