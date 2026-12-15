fn channel(x: i32) i32 {
    return @min(255, @max(0, x));
}

export fn clip(p: [*]i32, n: usize) void {
    for (0..n) |i| p[i] = @min(100, @max(0, p[i]));
}

export fn lower(p: [*]i32, n: usize) void {
    for (0..n) |i| p[i] = @min(p[i * 2], p[i * 2 + 1]);
}

const Op = enum { median, ascending, choose, intensity };
fn rows(comptime T: type, p: [*]T, n: usize, comptime op: Op) void {
    for (0..n) |i| {
        const a = p[i * 3];
        const b = p[i * 3 + 1];
        const c = p[i * 3 + 2];
        p[i] = switch (op) {
            .median => @max(@min(a, b), @min(@max(a, b), c)),
            .ascending => @intFromBool(a <= b and b <= c),
            .choose => (a & c) | (b & ~c),
            .intensity => (77 * channel(a) + 150 * channel(b) + 29 * channel(c) + 128) >> 8,
        };
    }
}

export fn middle(p: [*]i32, n: usize) void {
    rows(i32, p, n, .median);
}
export fn ascending(p: [*]i32, n: usize) void {
    rows(i32, p, n, .ascending);
}
export fn choose(p: [*]i32, n: usize) void {
    rows(i32, p, n, .choose);
}
export fn intensity(p: [*]i32, n: usize) void {
    rows(i32, p, n, .intensity);
}
export fn median64(p: [*]i64, n: usize) void {
    rows(i64, p, n, .median);
}
export fn choose64(p: [*]i64, n: usize) void {
    rows(i64, p, n, .choose);
}
