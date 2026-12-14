func distance(_ a: [UInt8], _ b: [UInt8]) -> Int {
    let (x, y) = a.count <= b.count ? (a, b) : (b, a)
    if x.isEmpty { return y.count }
    var row = Array(0...x.count)
    for (i, ch) in y.enumerated() {
        var diag = i
        var left = i + 1
        for j in 1...x.count {
            let above = row[j]
            left = min(diag + (x[j-1] == ch ? 0 : 1), above + 1, left + 1)
            row[j] = left
            diag = above
        }
    }
    return row[x.count]
}

let words = CommandLine.arguments.dropFirst().map { Array($0.utf8) }
for (i, first) in words.enumerated() {
    for second in words.dropFirst(i + 1) {
        print(distance(first, second))
    }
}
