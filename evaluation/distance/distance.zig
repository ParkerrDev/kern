const std = @import("std");
extern fn printf(fmt: [*:0]const u8, ...) c_int;

fn distance(x: []const u8, y: []const u8) usize {
    if (x.len == 0) return y.len;
    var row: [1025]usize = undefined;
    for (0..x.len + 1) |j| row[j] = j;
    for (y, 0..) |ch, i| {
        var diag = i;
        var left = i + 1;
        for (x, 1..) |letter, j| {
            const above = row[j];
            left = @min(diag + @as(usize, @intFromBool(ch != letter)), above + 1, left + 1);
            row[j] = left;
            diag = above;
        }
    }
    return row[x.len];
}

pub fn main(init: std.process.Init.Minimal) u8 {
    var args = init.args.iterate();
    _ = args.skip();
    while (args.next()) |x| {
        var rest = args;
        while (rest.next()) |y| {
            if (@max(x.len, y.len) > 1024) return 2;
            const value = if (x.len <= y.len) distance(x, y) else distance(y, x);
            if (printf("%zu\n", value) < 0) return 1;
        }
    }
    return 0;
}
