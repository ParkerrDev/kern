import sys


def distance(x, y):
    if not x or not y:
        return len(x) + len(y)
    if len(x) > len(y):
        x, y = y, x
    row = list(range(len(x) + 1))
    for i, ch in enumerate(y):
        diag, left = i, i + 1
        for j, letter in enumerate(x, 1):
            above = row[j]
            value = diag + (ch != letter)
            if left < value:
                value = left + 1
            if above < value:
                value = above + 1
            row[j] = left = value
            diag = above
    return row[-1]


words = [s.encode("ascii") for s in sys.argv[1:]]
for index, first in enumerate(words):
    for second in words[index + 1:]:
        print(distance(first, second))
