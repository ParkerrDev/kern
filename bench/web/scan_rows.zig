// Compile together with count.zig.
export fn rows(input: [*]const u8, output: [*]u32, n: u32, mask: u32, width: u32, salt: u32) void {
    for (0..n) |i| {
        const pos: u32 = @intCast(i);
        const size = width + ((pos >> 4) & mask);
        const key: u8 = @truncate((pos >> 11) + salt);
        output[i] = lanes(input + (pos & 15), size, key);
    }
}
