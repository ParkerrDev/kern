import Glibc

guard CommandLine.arguments.count == 2,
      let x = Int64(CommandLine.arguments[1]) else { exit(64) }
print(min(max(0, x), 100))
