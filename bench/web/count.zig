export fn count(data: [*]const u8, n: u32, key: u8) u32 {
    var hits: u32 = 0;
    for (data[0..n]) |v| hits += @intFromBool(v == key);
    return hits;
}

export fn lanes(data: [*]const u8, n: u32, key: u8) u32 {
    const value: @Vector(16, u8) = @splat(key);
    var hits: u32 = 0;
    var i: u32 = 0;
    while (n - i >= 16) : (i += 16) {
        const chunk: @Vector(16, u8) = data[i..][0..16].*;
        const mask: u16 = @bitCast(chunk == value);
        hits += @popCount(mask);
    }
    for (data[i..n]) |v| hits += @intFromBool(v == key);
    return hits;
}
