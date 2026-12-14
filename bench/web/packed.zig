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
    const halves = @Vector(8, u16);
    const dist: halves = @bitCast(@min(p, splat(32) - p));
    return @bitCast(@as(halves, @bitCast(splat(4))) -| dist);
}

fn rows(dst: *[384000]u32, w: usize, start: usize, stop: usize, cx: i32, cy: i32, phase: i32, comptime reuse: bool) void {
    const prefix = @min(w, 1024);
    var at = w * start;
    for (start..stop) |y| {
        const a = square(clamp(y) - cy) + (phase << 9);
        const b = square(clamp(y) - 175);
        const row = b + @divTrunc(b, 768) * 256 + 256 - (phase << 10);
        var x: usize = 0;
        var lanes = V{ 0, 1, 2, 3 };
        var color = splat(0);
        while (x + 4 <= prefix) : (x += 4) {
            var left: V = undefined;
            var right: V = undefined;
            if (reuse) {
                const cache = stop * w;
                left = @bitCast(dst[cache + x ..][0..4].*);
                right = @bitCast(dst[cache + w + x ..][0..4].*);
            } else {
                const u = lanes;
                lanes += splat(4);
                const dx = u - splat(cx);
                const sx = u - splat(260);
                left = dx * dx;
                right = sx * sx;
            }
            const i = (left + splat(a)) >> @splat(9);
            const j = if (reuse)
                (right + splat(row)) >> @splat(10)
            else
                ((((right + splat(b)) >> @splat(8)) * splat(2731)) >> @splat(13)) - splat(phase);
            const l = rings(i);
            const r = rings(j);
            const glow = @min(splat(8), l + l + r);
            color = splat(-15987445) + glow * splat(859671);
            dst[at..][0..4].* = @bitCast(color);
            at += 4;
        }
        if (w > 1024) {
            const repeat: [4]u32 = @bitCast(splat(color[3]));
            while (x + 16 <= w) : (x += 16) {
                inline for (0..4) |i| dst[at + i * 4 ..][0..4].* = repeat;
                at += 16;
            }
            while (x + 4 <= w) : (x += 4) {
                dst[at..][0..4].* = repeat;
                at += 4;
            }
            @memset(dst[at..][0 .. w - x], repeat[0]);
            at += w - x;
            continue;
        }
        while (x < w) : (x += 1) {
            const l = ring(@divTrunc(square(clamp(x) - cx) + a, 512));
            const r = ring(@divTrunc(square(clamp(x) - 260) + b, 768) - phase);
            dst[at] = @bitCast(-15987445 + @min(8, l + l + r) * 859671);
            at += 1;
        }
    }
}

export fn frame(dst: *[384000]u32, w: usize, h: usize, x0: i64, y0: i64, t: i64) i32 {
    if (@as(u64, w) * h > dst.len) return -1;
    if (w == 0 or h == 0) return 0;
    const cx = clamp(x0);
    const cy = clamp(y0);
    const phase = clamp(t);
    var stop: usize = 0;
    if (w >= 4 and w <= 16384 and h >= 8) {
        stop = h - 2;
        const cache = w * stop;
        var x: usize = 0;
        var lanes = V{ 0, 1, 2, 3 };
        while (x + 4 <= @min(w, 1024)) : (x += 4) {
            const u = lanes;
            lanes += splat(4);
            const dx = u - splat(cx);
            const sx = u - splat(260);
            dst[cache + x ..][0..4].* = @bitCast(dx * dx);
            const value = sx * sx;
            const q = ((value >> @splat(8)) * splat(2731)) >> @splat(13);
            dst[cache + w + x ..][0..4].* = @bitCast(value + (q << @splat(8)));
        }
        rows(dst, w, 0, stop, cx, cy, phase, true);
    }
    rows(dst, w, stop, h, cx, cy, phase, false);
    return 0;
}
