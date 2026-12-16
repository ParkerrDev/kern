"""Additional small programs. One restricted control-flow tree feeds every backend.

s consists of ASCII bytes. table is local scratch space with 257 signed slots.
"""


def adler(s):
    a = 1
    b = 0
    i = 0
    while i < len(s):
        a = (a + s[i]) % 65521
        b = (b + a) % 65521
        i += 1
    return 65536 * b + a


def fletcher(s):
    a = 0
    b = 0
    i = 0
    while i < len(s):
        a = (a + s[i]) % 255
        b = (b + a) % 255
        i += 1
    return 256 * b + a


def isbn(s):
    v = 0
    i = 0
    while i < len(s):
        v += (s[i] - 48) * (1 + 2 * (i % 2))
        i += 1
    return (10 - v % 10) % 10


def ones(n):
    x = n
    v = 0
    while x > 0:
        v += x % 2
        x //= 2
    return v


def trailing(n):
    x = n
    v = 0
    while x % 2 == 0:
        v += 1
        x //= 2
    return v


def mirror(n):
    x = n
    v = 0
    i = 0
    while i < 24:
        v = v * 2 + x % 2
        x //= 2
        i += 1
    return v


def insertion(s):
    table = [0] * 257
    i = 0
    while i < len(s):
        j = i
        while j > 0 and table[j - 1] > s[i]:
            table[j] = table[j - 1]
            j -= 1
        table[j] = s[i]
        i += 1
    v = 0
    i = 0
    while i < len(s):
        v += i * table[i]
        i += 1
    return v


def inversions(s):
    i = 0
    v = 0
    while i < len(s):
        j = i + 1
        while j < len(s):
            if s[i] > s[j]:
                v += 1
            j += 1
        i += 1
    return v


def select_k(s):
    table = [0] * 257
    i = 0
    while i < 10:
        table[i] = 0
        i += 1
    i = 0
    while i < len(s):
        k = s[i] - 48
        table[k] = table[k] + 1
        i += 1
    i = 0
    r = len(s) // 2
    while r >= table[i]:
        r -= table[i]
        i += 1
    return i


def lower_bound(s):
    a = 0
    b = len(s)
    while a < b:
        m = (a + b) // 2
        if s[m] < 53:
            a = m + 1
        else:
            b = m
    return a


def first_pair(s):
    i = 1
    while i < len(s):
        if s[i - 1] == 51 and s[i] == 55:
            return i - 1
        i += 1
    return -1


def find_wild(s):
    i = 0
    while i + 2 < len(s):
        if s[i] == s[i + 2] and s[i] != s[i + 1]:
            return i
        i += 1
    return -1


def area(s):
    i = 0
    v = 0
    while i < len(s):
        j = (i + 2) % len(s)
        v += s[i] * s[j + 1] - s[j] * s[i + 1]
        i += 2
    if v < 0:
        return -v
    return v


def diameter(s):
    i = 0
    best = 0
    while i < len(s):
        j = i + 2
        while j < len(s):
            x = s[i] - s[j]
            y = s[i + 1] - s[j + 1]
            if x * x + y * y > best:
                best = x * x + y * y
            j += 2
        i += 2
    return best


def manhattan(s):
    v = 0
    i = 2
    while i < len(s):
        d = s[i] - s[i - 2]
        if d < 0:
            v -= d
        else:
            v += d
        i += 1
    return v


def drawdown(s):
    peak = 0
    worst = 0
    i = 0
    while i < len(s):
        if s[i] > peak:
            peak = s[i]
        if peak - s[i] > worst:
            worst = peak - s[i]
        i += 1
    return worst


def trades(s):
    v = 0
    i = 1
    while i < len(s):
        if s[i] > s[i - 1]:
            v += s[i] - s[i - 1]
        i += 1
    return v


def interest(s):
    v = 10000
    i = 0
    while i < len(s):
        v += v * (s[i] - 48) // 100
        i += 1
    return v


def components(s):
    table = [0] * 257
    i = 0
    while i < 10:
        table[i] = i
        i += 1
    v = 10
    i = 0
    while i < len(s):
        a = table[s[i] - 48]
        b = table[s[i + 1] - 48]
        if a != b:
            v -= 1
            j = 0
            while j < 10:
                if table[j] == b:
                    table[j] = a
                j += 1
        i += 2
    return v


def reach(s):
    table = [0] * 257
    table[0] = 1
    i = 1
    while i < 10:
        table[i] = 0
        i += 1
    k = 0
    while k < 9:
        i = 0
        while i < len(s):
            if table[s[i] - 48] == 1:
                table[s[i + 1] - 48] = 1
            i += 2
        k += 1
    return table[9]


def max_degree(s):
    table = [0] * 257
    i = 0
    while i < 10:
        table[i] = 0
        i += 1
    i = 0
    best = 0
    while i < len(s):
        k = s[i] - 48
        table[k] = table[k] + 1
        if table[k] > best:
            best = table[k]
        i += 1
    return best


def makespan(s):
    a = 0
    b = 0
    i = 0
    while i < len(s):
        if a < b:
            a += s[i] - 48
        else:
            b += s[i] - 48
        i += 1
    if a > b:
        return a
    return b


def waiting(s):
    v = 0
    t = 0
    i = 0
    while i < len(s):
        v += t
        t += s[i] - 48
        i += 1
    return v


def backlog(s):
    q = 0
    peak = 0
    i = 0
    while i < len(s):
        q += s[i] - 53
        if q < 0:
            q = 0
        if q > peak:
            peak = q
        i += 1
    return peak


def squared(s):
    v = 0
    i = 0
    while i < len(s):
        d = s[i] - s[i + 1]
        v += d * d
        i += 2
    return v


def dot(s):
    v = 0
    i = 0
    while i < len(s):
        v += (s[i] - 48) * (s[i + 1] - 48)
        i += 2
    return v


def variance(s):
    x = 0
    y = 0
    i = 0
    while i < len(s):
        x += s[i]
        y += s[i] * s[i]
        i += 1
    return len(s) * y - x * x


def run_bytes(s):
    v = 0
    i = 0
    while i < len(s):
        if i == 0 or s[i] != s[i - 1]:
            v += 2
        i += 1
    return v


def varint(n):
    x = n
    v = 1
    while x > 127:
        x //= 128
        v += 1
    return v


def delta(s):
    i = 0
    last = 0
    v = 0
    while i < len(s):
        x = s[i] - 48
        d = x - last
        if d < 0:
            v = v * 19 - 2 * d - 1
        else:
            v = v * 19 + 2 * d
        v = v % 1000003
        last = x
        i += 1
    return v


def catalan(n):
    x = 1
    i = 0
    while i < n:
        x = x * (4 * i + 2) // (i + 2)
        i += 1
    return x


def choose(n):
    v = 1
    i = 1
    while i <= 5:
        v = v * (n + 1 - i) // i
        i += 1
    return v


def partition(n):
    table = [0] * 257
    table[0] = 1
    i = 1
    while i <= n:
        table[i] = 0
        i += 1
    i = 1
    while i <= n:
        j = i
        while j <= n:
            table[j] = (table[j] + table[j - i]) % 1000003
            j += 1
        i += 1
    return table[n]


def residue(n):
    v = 1
    i = 2
    while i <= n:
        v = (v * i) % 1000003
        i += 1
    return v


def inverse(n):
    x = 1
    while (x * n) % 1009 != 1:
        x += 1
    return x


def polynomial(s):
    i = 0
    v = 0
    while i < len(s):
        v = (v * 31 + s[i]) % 65537
        i += 1
    return v


def caesar(s):
    i = 0
    v = 0
    while i < len(s):
        v = (v * 26 + (s[i] - 97 + 13) % 26) % 1000003
        i += 1
    return v


def pangram(s):
    i = 97
    while i < 123:
        j = 0
        while j < len(s) and s[j] != i:
            j += 1
        if j == len(s):
            return 0
        i += 1
    return 1


def vowels(s):
    v = 0
    i = 0
    while i < len(s):
        c = s[i]
        if c == 97 or c == 101 or c == 105 or c == 111 or c == 117:
            v += 1
        i += 1
    return v


def walk(s):
    v = 0
    i = 0
    while i < len(s):
        if s[i] < 53:
            v -= 1
        else:
            v += 1
        if v == 0:
            return i + 1
        i += 1
    return -1


def carpark(s):
    v = 0
    i = 0
    while i < len(s):
        if s[i] < 53:
            if v > 0:
                v -= 1
        else:
            if v < 8:
                v += 1
        i += 1
    return v


def debounce(s):
    v = 0
    i = 0
    while i < len(s):
        if s[i] >= 53:
            v += 1
            i += 3
        else:
            i += 1
    return v


def convolution(s):
    i = 1
    v = 0
    while i + 1 < len(s):
        x = s[i - 1] + s[i + 1] - 2 * s[i]
        v += x * x
        i += 1
    return v


def autocorr(s):
    i = 3
    v = 0
    while i < len(s):
        v += (s[i] - 53) * (s[i - 3] - 53)
        i += 1
    return v


def threshold(s):
    v = 0
    i = 1
    while i < len(s):
        if (s[i] - 53) * (s[i - 1] - 53) < 0:
            v += 1
        i += 1
    return v


def unique(s):
    table = [0] * 257
    i = 0
    while i < 10:
        table[i] = 0
        i += 1
    i = 0
    v = 0
    while i < len(s):
        x = s[i] - 48
        if table[x] == 0:
            v += 1
            table[x] = 1
        i += 1
    return v


def mode(s):
    table = [0] * 257
    i = 0
    while i < 10:
        table[i] = 0
        i += 1
    i = 0
    while i < len(s):
        x = s[i] - 48
        table[x] = table[x] + 1
        i += 1
    i = 1
    best = 0
    while i < 10:
        if table[i] > table[best]:
            best = i
        i += 1
    return best


def collisions(s):
    table = [0] * 257
    i = 0
    while i < 10:
        table[i] = 0
        i += 1
    i = 0
    v = 0
    while i < len(s):
        x = s[i] - 48
        v += table[x]
        table[x] = table[x] + 1
        i += 1
    return v
