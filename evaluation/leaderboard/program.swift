import Glibc

let mode = Int(CommandLine.arguments[1])!
let seed = Int(CommandLine.arguments[2])!
var sum = 0
switch mode {
case 0:
    sum = seed
case 1:
    sum = seed
    for _ in 0..<3000000 { sum = sum * 48271 % 2147483647 }
case 2:
    for i in 1...150000 {
        var (a, b) = (i + seed, 360360)
        while b != 0 { (a, b) = (b, a % b) }
        sum += a
    }
case 3:
    let n = 1000000 + seed
    var data = [UInt8](repeating: 0, count: n + 1)
    for i in 2...n where data[i] == 0 {
        sum += 1
        var j = i * i
        while j <= n {
            data[j] = 1
            j += i
        }
    }
case 4:
    var data = [UInt8](repeating: 0, count: 1048576)
    if fread(&data, 1, 1048576, stdin) != 1048576 { exit(1) }
    var prev = seed
    for value in data {
        sum += abs(Int(value) - prev)
        prev = Int(value)
    }
default:
    exit(1)
}
print(sum)
