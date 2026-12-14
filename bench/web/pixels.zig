const V = @Vector(4, i32);

fn splat(x: i32) V {
    return @splat(x);
}
fn clamp(x: i64) i32 {
    return @intCast(@min(@max(x, 0), 1023));
}
fn square(x: i32) i32 {
    return x * x;
}
fn ring(offset: i32) i32 {
    const p = offset & 31;
    return @max(0, 4 - @min(p, 32 - p));
}
fn rings(offset: V) V {
    const p = offset & splat(31);
    return @max(splat(0), splat(4) - @min(p, splat(32) - p));
}

export fn frame(dst: *[384000]u32, w: usize, h: usize, x0: i64, y0: i64, t: i64) i32 {
    if (@as(u64, w) * h > dst.len) return -1;
    if (w == 0 or h == 0) return 0;
    const cx = clamp(x0);
    const cy = clamp(y0);
    const phase = clamp(t);
    var at: usize = 0;
    for (0..h) |y| {
        const a = square(clamp(y) - cy);
        const b = square(clamp(y) - 175);
        var x: usize = 0;
        var lanes = V{ 0, 1, 2, 3 };
        while (x + 4 <= w) : (x += 4) {
            const u = @min(lanes, splat(1023));
            lanes += splat(4);
            const dx = u - splat(cx);
            const sx = u - splat(260);
            const i = (dx * dx + splat(a)) >> @splat(9);
            const j = (((sx * sx + splat(b)) >> @splat(8)) * splat(2731)) >> @splat(13);
            const l = rings(i + splat(phase));
            const r = rings(j - splat(phase));
            const glow = @min(splat(8), l + l + r);
            dst[at..][0..4].* = @bitCast(splat(-15987445) + glow * splat(859671));
            at += 4;
        }
        while (x < w) : (x += 1) {
            const l = ring(@divTrunc(square(clamp(x) - cx) + a, 512) + phase);
            const r = ring(@divTrunc(square(clamp(x) - 260) + b, 768) - phase);
            dst[at] = @bitCast(-15987445 + @min(8, l + l + r) * 859671);
            at += 1;
        }
    }
    return 0;
}
