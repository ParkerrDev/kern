"""The sampling frame, public fixtures and reference answers for the program study."""
import csv
import itertools
import math
import random
import re
import string
from collections import Counter
from functools import lru_cache
from ipaddress import IPv4Address

GROUPS = {
    "Number theory": "zeros root totient divisors prime factors",
    "Recurrences": "fibonacci collatz modpower josephus reverse fraction",
    "Text": "words_ascii run_length tabs csv_fields capitals percent",
    "Validation": "depth luhn binary clock_time identifier ipv4",
    "Signals": "peaks variation rise ascent water smoothing",
    "Subarrays": "maxsum equilibrium pairs balanced alternating window",
    "Strings": "palindromes period rotation bigrams border common",
    "Dynamic programming": "lis nonadjacent coins decode jumps edit",
}
TASKS = {name: group for group, names in GROUPS.items() for name in names.split()}
LANGS = dict(Metal="kn", C="c", Go="go", Kova="kova", Pomarlang="pmr", Zed="zed")
CASES = 40
BATCH = 256
NUMERIC = set(list(TASKS)[:12]) | {"coins"}


def inputs(task):
    rng = random.Random("metal-field-1/" + task)
    pick = rng.choice

    def letters(alphabet, length):
        return "".join(rng.choices(alphabet, k=length))

    if task in NUMERIC:
        top = dict(zeros=99999999, root=99999999, modpower=99999999, reverse=99999999,
                   fibonacci=5000, josephus=5000, coins=256).get(task, 20000)
        out = ["1", "2", "3", "4", "5", "7", "16", "25", "49", "97", str(top)]
        while len(out) < CASES:
            value = str(rng.randint(1, top))
            if value not in out:
                out.append(value)
        return out
    special = {
        "words_ascii": [" ", "a  b", " a ", " a b  c"],
        "run_length": ["aaabbb", "x", "xx", "abab", "baaaa"],
        "tabs": ["\t", "a\tb", "12345678\t", "\t\t"],
        "csv_fields": [",", '""', '"a,b",c', 'a,"b""c",d', "a,,"],
        "capitals": ["ABC", "abc", "aB", "aBcD"],
        "percent": ["%23", "a%FFb", "%AB%CD", "xyz"],
        "depth": ["()", "(())", "()()", ")(", "())", "(()", "(())()"],
        "binary": ["0", "1", "111", "1110", "10000"],
        "luhn": ["0", "18", "79927398713", "79927398714"],
        "clock_time": ["23:59", "00:00", "12:60", "24:00", "9:05", "09-05"],
        "identifier": ["_", "a1", "1a", "x_y", "a-b", "Z", "_9"],
        "ipv4": ["0.0.0.0", "255.255.255.255", "1..2.3", "01.2.3.4", "1.2.3", "0.0.0.256", "1.1.1.1."],
    }
    alpha = TASKS[task] == "Strings" or task == "edit"
    out = list(special.get(task, ["a", "aa", "abc", "aba", "aaaa", "ababab", "banana"] if alpha
                           else ["0", "1", "9", "00", "909", "12345", "98765", "5555", "12121"]))
    sizes = [3, 7, 12, 24, 40, 64, 96, 128]
    for attempt in range(1000):
        if len(out) == CASES:
            return out
        n = pick(sizes)
        if task == "csv_fields":
            row = [pick(['"x,y"', "a", "ab", '"a""b"', ""]) for _ in range(1+n//4)]
            value = ",".join(row)
        elif task == "percent":
            value = "".join(pick(["z", "%22", "a", "0", "%ab"]) for _ in range(n//2+1))
        elif task == "clock_time":
            value = f"{rng.randrange(pick([24, 36])):02}:{rng.randrange(pick([60, 90])):02}"
        elif task == "ipv4":
            value = ".".join(str(rng.randrange(pick([256, 300]))) for _ in range(4))
        elif task == "depth" and attempt % 2:
            value = "("*n + ")"*n
        else:
            alphabet = {"tabs":"ab\t", "words_ascii":"ab  c", "capitals":string.ascii_letters,
                        "binary":"01", "run_length":"aab", "depth":"()", "identifier":pick(["_abc09","az9-"])}
            value = letters(alphabet.get(task, "abac" if alpha else "0123456789"), n)
        if 0 < len(value) <= 256 and value not in out:
            out.append(value)
    raise ValueError(task)


def numeric(t, n):
    if t == "zeros":
        return sum(n // (5**k) for k in range(1, 14))
    if t == "root":
        return math.isqrt(n)
    if t == "totient":
        return sum(math.gcd(i, n) == 1 for i in range(1, n+1))
    if t == "divisors":
        return sum(i for i in range(1, n+1) if n % i == 0)
    if t == "prime":
        return int(n > 1 and all(n % i for i in range(2, math.isqrt(n)+1)))
    if t == "factors":
        return sum(numeric("prime", i) for i in range(2, n+1) if n % i == 0)
    if t == "fibonacci":
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a+b
        return a % 1000003
    if t == "collatz":
        for i in range(1000):
            if n == 1:
                return i
            n = n//2 if n%2 == 0 else 3*n+1
        raise ValueError(n)
    if t == "modpower":
        return pow(37, n, 1000003)
    if t == "josephus":
        ring = list(range(n))
        pos = 0
        while len(ring)>1:
            pos = (pos+6) % len(ring)
            ring.pop(pos)
        return ring[0]
    if t == "reverse":
        return int(str(n)[::-1])
    if t == "fraction":
        a, b, total = n, 997, 0
        while b:
            q, r = divmod(a,b)
            a,b,total = b,r,total+q
        return total
    if t == "coins":
        return min(i+j+n-7*i-4*j for i in range(n//7+1) for j in range((n-7*i)//4+1))
    raise KeyError(t)


def text(t,s):
    if t == "words_ascii":
        return len(s.split())
    if t == "run_length":
        return max(len(list(group)) for _,group in itertools.groupby(s))
    if t == "tabs":
        return len(s.expandtabs(8))
    if t == "csv_fields":
        return len(next(csv.reader([s])))
    if t == "capitals":
        return len(re.findall("[a-z][A-Z]",s))
    if t == "percent":
        return len(re.sub("%[0-9a-fA-F]{2}",".",s))
    if t == "depth":
        levels = list(itertools.accumulate(1 if x=="(" else -1 for x in s))
        return max(levels) if min(levels)>=0 and levels[-1]==0 else -1
    if t == "luhn":
        return sum(sum(map(int,str(int(x)*(i%2+1)))) for i,x in enumerate(reversed(s))) % 10
    if t == "binary":
        return int(int(s,2)%7==0)
    if t == "clock_time":
        return int(s[:2])*60+int(s[-2:]) if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d",s) else -1
    if t == "identifier":
        return int(bool(re.fullmatch("[a-z_][a-z_0-9]*",s)))
    if t == "ipv4":
        try:
            IPv4Address(s)
            return 1
        except ValueError:
            return 0
    raise KeyError(t)


def strings(t,s):
    n = len(s)
    if t == "palindromes":
        return sum(s[i:j]==s[i:j][::-1] for i in range(n) for j in range(i+1,n+1))
    if t == "period":
        return next(i for i in range(1,n+1) if (s[:i]*n)[:n]==s)
    if t == "rotation":
        return min(range(n),key=lambda i:s[i:]+s[:i])
    if t == "bigrams":
        return len(set(itertools.pairwise(s)))
    if t == "border":
        return max([0]+[i for i in range(1,n) if s.endswith(s[:i])])
    a,b = s[:n//2],s[n//2:]
    if t == "common":
        return max(j-i for i in range(len(a)+1) for j in range(i,len(a)+1) if a[i:j] in b)
    if t == "edit":
        @lru_cache(None)
        def distance(i,j):
            if not i or not j:
                return i+j
            return min(distance(i-1,j)+1, distance(i,j-1)+1, distance(i-1,j-1)+(a[i-1]!=b[j-1]))
        return distance(len(a),len(b))
    raise KeyError(t)


def answer(t,s):
    if t in NUMERIC:
        return numeric(t,int(s))
    if TASKS[t] in ("Text", "Validation"):
        return text(t,s)
    if TASKS[t] == "Strings" or t=="edit":
        return strings(t,s)
    x = list(map(int,s))
    n = len(x)
    indices = range(n)
    if t == "peaks":
        return sum(a<b>c for a,b,c in zip(x,x[1:],x[2:]))
    if t == "variation":
        return sum(abs(a-b) for a,b in itertools.pairwise(x))
    if t == "rise":
        return max(x[i]-min(x[:i+1]) for i in indices)
    if t == "ascent":
        return max(j-i for i in indices for j in range(i+1,n+1)
                   if all(a<b for a,b in itertools.pairwise(x[i:j])))
    if t == "water":
        return sum(min(max(x[:i+1]),max(x[i:]))-x[i] for i in indices)
    if t == "smoothing":
        return sum(i*((x[i-1]+2*x[i]+x[i+1])//4) for i in range(1,n-1))
    if t == "maxsum":
        p=list(itertools.accumulate((v-5 for v in x),initial=0))
        return max(p[i]-min(p[:i+1]) for i in range(n+1))
    if t == "equilibrium":
        return next((i for i in indices if sum(x[:i])==sum(x[i+1:])), -1)
    if t == "pairs":
        return sum(a<b for a,b in itertools.combinations(x,2))
    if t == "balanced":
        freq=Counter(itertools.accumulate((v-5 for v in x),initial=0))
        return sum(math.comb(k,2) for k in freq.values())
    if t == "alternating":
        return max(len(list(g)) for _,g in itertools.groupby(indices,lambda i:(x[i]+i)%2))
    if t == "window":
        return max((sum(x[i:i+5]) for i in range(n-4)),default=0)
    if t == "lis":
        from bisect import bisect_left
        tails=[]
        for a in x:
            i=bisect_left(tails,a)
            tails[i:i+1]=[a]
        return len(tails)
    if t == "nonadjacent":
        @lru_cache(None)
        def best(i):
            return 0 if i<0 else max(x[i]+best(i-2),best(i-1))
        return best(n-1)
    if t == "decode":
        @lru_cache(None)
        def ways(i):
            if i==n:
                return 1
            if x[i]==0:
                return 0
            return ways(i+1)+(ways(i+2) if i+1<n and int(s[i:i+2])<=26 else 0)
        return ways(0)%1000003
    if t == "jumps":
        dist=[n]*n
        dist[0]=0
        for i in indices:
            for j in range(i+1,min(n,i+1+x[i])):
                dist[j]=min(dist[j],dist[i]+1)
        return -1 if dist[-1]==n else dist[-1]
    raise KeyError(t)


@lru_cache(None)
def fixtures(name):
    return [(s,answer(name,s)) for s in inputs(name)]
