const std = @import("std");
extern fn printf(fmt: [*:0]const u8, ...) c_int;

pub fn main(init: std.process.Init.Minimal) u8 {
    var args = init.args.iterate();
    _ = args.skip();
    const x = std.fmt.parseInt(i64, args.next() orelse return 64, 10) catch return 64;
    if (args.skip()) return 64;
    return if (printf("%ld\n", @as(i64, @min(@max(x, 0), 100))) < 0) 1 else 0;
}
