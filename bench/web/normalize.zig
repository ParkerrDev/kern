// Test neighboring vectors for CRLF pairs. Compact runs with bulk copies.
export fn normalize(src: [*]const u8, dst: [*]u8, size: u32, pending: *u8) u32 {
    if (size > 65536) @trap();
    var out: u32 = 0;
    if (pending.* != 0 and (size == 0 or src[0] != 10)) {
        dst[0] = 13;
        out = 1;
    }
    pending.* = @intFromBool(size != 0 and src[size - 1] == 13);
    const n = size - pending.*;
    const cr: @Vector(16, u8) = @splat(13);
    const lf: @Vector(16, u8) = @splat(10);
    var i: u32 = 0;
    var start: u32 = 0;
    while (i + 16 < n) : (i += 16) {
        const a: @Vector(16, u8) = src[i..][0..16].*;
        const b: @Vector(16, u8) = src[i + 1 ..][0..16].*;
        var bits = @as(u16, @bitCast(a == cr)) & @as(u16, @bitCast(b == lf));
        while (bits != 0) : (bits &= bits - 1) {
            const at = i + @ctz(bits);
            @memcpy(dst[out..][0 .. at - start], src[start..at]);
            out += at - start;
            start = at + 1;
        }
    }
    @memcpy(dst[out..][0 .. i - start], src[start..i]);
    out += i - start;
    while (i < n) : (i += 1) {
        if (src[i] == 13 and i + 1 < n and src[i + 1] == 10) continue;
        dst[out] = src[i];
        out += 1;
    }
    return out;
}
