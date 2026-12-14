const V = @Vector(4, i32);

// The benchmark selects Zig's LLVM backend with wasm32 SIMD enabled.
const Bytes = @Vector(16, u8);
const Half = @Vector(8, i16);
extern fn @"llvm.wasm.swizzle"(table: Bytes, index: Bytes) Bytes;
extern fn @"llvm.wasm.dot"(values: Half, weights: Half) V;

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

inline fn cached(words: [4]u32, offset: V) V {
    const column: V = @bitCast(words);
    const index = ((column +% offset) >> @splat(9)) & splat(0x1f001f);
    const table = Bytes{ 0, 1, 2, 3, 4, 3, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0 };
    const heights = @"llvm.wasm.swizzle"(table, @bitCast(index));
    const sum = @"llvm.wasm.dot"(@bitCast(heights), @bitCast(splat(65538)));
    return splat(-15987445) + @min(splat(8), sum) * splat(859671);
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
        if (reuse) {
            const cache = (stop - 1) * w;
            const offset = splat((a & 16383) | (row << 15));
            while (x + 16 <= prefix) : (x += 16) {
                inline for (0..4) |i| {
                    color = cached(dst[cache + x + i * 4 ..][0..4].*, offset);
                    dst[at + i * 4 ..][0..4].* = @bitCast(color);
                }
                at += 16;
            }
            while (x + 4 <= prefix) : (x += 4) {
                color = cached(dst[cache + x ..][0..4].*, offset);
                dst[at..][0..4].* = @bitCast(color);
                at += 4;
            }
        } else {
            while (x + 4 <= prefix) : (x += 4) {
                const u = lanes;
                lanes += splat(4);
                const dx = u - splat(cx);
                const sx = u - splat(260);
                const i = (dx * dx + splat(a)) >> @splat(9);
                const k = (sx * sx + splat(b)) >> @splat(8);
                const j = ((k * splat(2731)) >> @splat(13)) - splat(phase);
                const l = rings(i);
                const glow = @min(splat(8), l + l + rings(j));
                color = splat(-15987445) + glow * splat(859671);
                dst[at..][0..4].* = @bitCast(color);
                at += 4;
            }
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
    if (w >= 4 and h >= 8) {
        const cache = w * (h - 1);
        var x: usize = 0;
        var lanes = V{ 0, 1, 2, 3 };
        while (x + 4 <= @min(w, 1024)) : (x += 4) {
            const u = lanes;
            lanes += splat(4);
            const dx = u - splat(cx);
            const sx = u - splat(260);
            const low = (dx * dx + splat(2048)) & splat(16383);
            const value = sx * sx;
            const q = ((value >> @splat(8)) * splat(2731)) >> @splat(13);
            const high = value + (q << @splat(8)) + splat(4096);
            dst[cache + x ..][0..4].* = @bitCast(low | (high << @splat(15)));
        }
        rows(dst, w, 0, h, cx, cy, phase, true);
    } else {
        rows(dst, w, 0, h, cx, cy, phase, false);
    }
    return 0;
}
