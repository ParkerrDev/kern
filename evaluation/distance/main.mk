
export Main(sys: &System): WriteError|OutOfMemory!void {
    var arena := try Arena.New(sys.heap)
    defer arena.Free()
    answers := try Distances(&arena, sys.args[1..])
    for d in answers {
        try sys.Print("{d}\n", (d))
    }
}
