var values = [_]i64{0} ** 64;
var cursor: usize = 0;
var total: i64 = 0;

export fn push(x: i64) i64 {
    if (x < 0 or x > 65535) return -1;
    total = total - values[cursor] + x;
    values[cursor] = x;
    cursor = (cursor + 1) % 64;
    return total;
}

export fn recent(age: i64) i64 {
    if (age < 0 or age >= 64) return -1;
    return values[(cursor + 63 - @as(usize, @intCast(age))) % 64];
}

export fn reset() i64 {
    @memset(&values, 0);
    cursor = 0;
    total = 0;
    return 0;
}
