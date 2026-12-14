export fn clamp(x: i64) i64 {
    return @min(@max(x, 0), 100);
}
export fn median(a: i64, b: i64, c: i64) i64 {
    return @max(@min(a, b), @min(@max(a, b), c));
}
export fn between(a: i64, b: i64, c: i64) i64 {
    return @intFromBool(a <= b and b <= c);
}
export fn quotient(x: i64) i64 {
    return @divTrunc(x, 7);
}
export fn remainder(x: i64) i64 {
    return @rem(x, 32);
}
export fn mask(a: i64, b: i64, m: i64) i64 {
    return (a & m) | (b & ~m);
}
fn limit(x: i64) i64 {
    return @min(@max(x, 0), 1023);
}
fn wave(x: i64, y: i64, d: i64, t: i64) i64 {
    const p = @rem(@divTrunc(x * x + y * y, d) + t, 32);
    return @max(0, 4 - @min(p, 32 - p));
}
export fn ripples(x: i64, y: i64, cx: i64, cy: i64, t: i64) i64 {
    const u = limit(x);
    const v = limit(y);
    const phase = limit(t);
    const i = wave(u - limit(cx), v - limit(cy), 512, phase);
    const j = wave(u - 260, v - 175, 768, 1024 - phase);
    return 4278979851 + @min(8, 2 * i + j) * 859671;
}
