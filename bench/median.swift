let values = CommandLine.arguments.dropFirst().compactMap { Int($0) }
print(values.sorted()[1])
