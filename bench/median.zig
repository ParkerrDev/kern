const std = @import("std");
extern fn printf(fmt: [*:0]const u8, ...) c_int;

pub fn main(init: std.process.Init.Minimal) u8 {
    var args = init.args.iterate();
    _ = args.skip();
    var values: [3]u32 = undefined;
    for (&values) |*v| v.* = std.fmt.parseInt(u32, args.next() orelse return 64, 10) catch return 64;
    const a, const b, const c = values;
    const result: u32 = @max(@min(a, b), @min(@max(a, b), c));
    return if (printf("%u\n", result) < 0) 1 else 0;
}
