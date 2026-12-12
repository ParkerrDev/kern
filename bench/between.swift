let values = CommandLine.arguments.dropFirst().compactMap { Int($0) }
let a = values[0], b = values[1], c = values[2]
print(a <= b && b <= c ? 1 : 0)
