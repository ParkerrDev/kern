from std.sys import argv

def main() raises:
    var args = argv()
    var a = Int(args[1])
    var b = Int(args[2])
    var c = Int(args[3])
    print(1 if a <= b and b <= c else 0)
