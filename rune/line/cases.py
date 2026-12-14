"""Fixed quarter-point rows. Send the same bytes to Rune and Kern."""
from struct import pack


class Random:
    state = 0x2545F4914F6CDD1D ^ 0x5BD1E995

    def below(self, n):
        mask = 2**64 - 1
        self.state ^= (self.state << 13) & mask
        self.state ^= self.state >> 7
        self.state ^= (self.state << 17) & mask
        return self.state % n

    def length(self, high):
        return self.below(high * 4 + 1) * 16

    def child(self, case):
        base = 0 if case % 9 == 0 else self.length(400)
        low = self.below(4)
        if low == 1:
            low = self.length(200)
        elif low == 2:
            low = max(0, base - self.length(100))
        else:
            low = -1 if low == 0 else 0
        high = self.below(4)
        if high == 0:
            high = max(0, low) + self.length(300)
        elif high == 1:
            high = max(low, base + self.length(100))
        else:
            high = -1
        grow = (0, 256, 512, 1024, 1024, 2048, 3072)[self.below(7)]
        shrink = (0, 512, 1024, 1024, 2048)[self.below(5)]
        margins = (self.length(16), self.length(16)) if self.below(3) == 0 else (0, 0)
        return (base, low, high, grow, shrink, *margins)


def encode(width, gap, children):
    return pack("<3i", len(children), width, gap) + b"".join(pack("<7i", *c) for c in children)


def rows():
    rng = Random()
    for case in range(3000):
        children = [rng.child(case) for _ in range(1 + rng.below(8))]
        gap = (0, 0, 256, 512, 784)[rng.below(5)]
        width = sum(c[0] + c[5] + c[6] for c in children) + gap * (len(children) - 1)
        if case % 4 == 1:
            width = max(0, width - rng.length(600))
        elif case % 4 >= 2:
            width = rng.length(1200)
        yield width, gap, children


if __name__ == "__main__":
    import sys
    for row in rows():
        sys.stdout.buffer.write(encode(*row))
