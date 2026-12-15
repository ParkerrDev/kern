export fn clip(p: [*]u8, n: usize) void {
    for (0..n) |i| p[i] = @min(100, p[i]);
}

export fn lower(p: [*]u8, n: usize) void {
    for (0..n) |i| p[i] = @min(p[i * 2], p[i * 2 + 1]);
}

const Op = enum { median, ascending, choose, intensity };
fn rows(p: [*]u8, n: usize, comptime op: Op) void {
    for (0..n) |i| {
        const a = p[i * 3];
        const b = p[i * 3 + 1];
        const c = p[i * 3 + 2];
        p[i] = switch (op) {
            .median => @max(@min(a, b), @min(@max(a, b), c)),
            .ascending => @intFromBool(a <= b and b <= c),
            .choose => (a & c) | (b & ~c),
            .intensity => @intCast((77 * @as(u16, a) + 150 * @as(u16, b) + 29 * @as(u16, c) + 128) >> 8),
        };
    }
}

export fn middle(p: [*]u8, n: usize) void {
    rows(p, n, .median);
}
export fn ascending(p: [*]u8, n: usize) void {
    rows(p, n, .ascending);
}
export fn choose(p: [*]u8, n: usize) void {
    rows(p, n, .choose);
}
export fn intensity(p: [*]u8, n: usize) void {
    rows(p, n, .intensity);
}
