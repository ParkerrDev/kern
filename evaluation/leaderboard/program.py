import sys

mode, seed = map(int, sys.argv[1:])
total = 0
if mode == 0:
    total = seed
elif mode == 1:
    total = seed
    for _ in range(3000000):
        total = total * 48271 % 2147483647
elif mode == 2:
    for i in range(1, 150001):
        a, b = i + seed, 360360
        while b:
            a, b = b, a % b
        total += a
elif mode == 3:
    n = 1000000 + seed
    data = bytearray(n + 1)
    for i in range(2, n + 1):
        if data[i]:
            continue
        total += 1
        for j in range(i*i, n + 1, i):
            data[j] = 1
elif mode == 4:
    data = sys.stdin.buffer.read(1048576)
    if len(data) != 1048576:
        sys.exit(1)
    prev = seed
    for value in data:
        total += abs(value - prev)
        prev = value
print(total)
