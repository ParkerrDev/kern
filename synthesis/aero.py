"""Classical, symmetric lifting-line model for an untwisted wing at fixed lift."""
from math import cos, isfinite, pi, sin


def solve(matrix):
    """Gaussian elimination with partial pivoting, for a small augmented matrix."""
    n = len(matrix)
    for i in range(n):
        p = max(range(i, n), key=lambda j: abs(matrix[j][i]))
        matrix[i], matrix[p] = matrix[p], matrix[i]
        pivot = matrix[i]
        if abs(pivot[i]) < 1e-12:
            raise ValueError("singular lifting-line system")
        for j in range(i+1, n):
            row = matrix[j]
            scale = row[i]/pivot[i]
            for k in range(i+1, n+1):
                row[k] -= scale*pivot[k]
    x = [0.0]*n
    for i in reversed(range(n)):
        row = matrix[i]
        x[i] = (row[n]-sum(row[j]*x[j] for j in range(i+1, n)))/row[i]
    return x


def efficiency(span, chord, modes):
    # Odd harmonics on the half-span, section lift slope 2*pi per radian.
    harmonics = range(1, 2*modes, 2)
    matrix = []
    for i in range(1, modes+1):
        theta = pi*i/(2*modes)
        scale = 2*span/(pi*chord(cos(theta)))
        matrix.append([(scale+k/sin(theta))*sin(k*theta) for k in harmonics] + [1.0])
    a = solve(matrix)
    if not all(map(isfinite, a)) or a[0] <= 0:
        raise ValueError("invalid lift solution")
    return a[0]**2/sum(k*x*x for k, x in zip(harmonics, a, strict=True))


def drag(recipe, modes=16):
    span, area = recipe.values[:2]
    chords = recipe.chords()

    def chord(t):
        x = t*(len(chords)-1)
        i = min(int(x), len(chords)-2)
        return chords[i]+(x-i)*(chords[i+1]-chords[i])

    e = efficiency(span, chord, modes)
    return round(1e9*0.6**2*area/(pi*span**2*e))
