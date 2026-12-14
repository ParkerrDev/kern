"""Offline drawing traces in whole millimetres and millimetres per minute."""
import re
from dataclasses import dataclass

MAX_MOVES = 4096
LIMIT = 1_000_000
MAX_BYTES = 256 << 10
NUMBER = re.compile(r"0|-?[1-9][0-9]{0,6}")
WORD = re.compile(r"([GXYZF])(-?[0-9]{1,7})")
SPACE = re.compile(r"[ \r\n\t]+")


@dataclass(frozen=True, slots=True)
class Move:
    x: int
    y: int
    z: int
    feed: int
    mode: int

    def __post_init__(self):
        for value in (self.x, self.y, self.z, self.feed, self.mode):
            if type(value) is not int or abs(value) > LIMIT:
                raise ValueError("expected a whole number within +/-1000000")
        if self.feed <= 0 or self.mode not in (0, 1):
            raise ValueError("expected a positive feed and mode 0 or 1")


@dataclass(frozen=True, slots=True)
class PathData:
    moves: tuple[Move, ...]

    def __post_init__(self):
        if type(self.moves) is not tuple or not 1 <= len(self.moves) <= MAX_MOVES:
            raise ValueError(f"expected 1 to {MAX_MOVES} moves")
        if any(type(move) is not Move for move in self.moves):
            raise ValueError("expected absolute moves")


def _text(value):
    if type(value) is not str or len(value) > MAX_BYTES or not value.isascii():
        raise ValueError("expected up to 256 KiB of ASCII path data")
    return value.strip(" \t\r\n")


def _number(token):
    if not NUMBER.fullmatch(token):
        raise ValueError("expected an integer without leading zeros")
    return int(token)


def _points(raw, z):
    if raw.startswith((":", "^")):
        stride = 4 if raw[0] == ":" else 6
        digits = raw[1:]
        if not digits.isdecimal() or len(digits) % stride:
            raise ValueError("incomplete packed coordinates")
        for i in range(0, len(digits), stride):
            x = int(digits[i:i+2])
            y = int(digits[i+2:i+4])
            yield x, y, z if stride == 4 else int(digits[i+4:i+6])
        return
    fields = raw.split(" ", 3)
    if len(fields) not in (2, 3):
        raise ValueError("expected an XY or XYZ point")
    yield _number(fields[0]), _number(fields[1]), z if len(fields) == 2 else _number(fields[2])


def parse(body: str) -> PathData:
    initial, _, path = SPACE.sub(" ", _text(body)).partition(" ")
    feed = _number(initial)
    moves = []
    for index, raw in enumerate(path.split(",", MAX_MOVES), 1):
        point = raw.strip(" ")
        if point.startswith("@"):
            if index == 1:
                raise ValueError("initial feed specified twice")
            rate, _, point = point[1:].partition(" ")
            feed = _number(rate)
        mode = 0 if point.startswith("!") else 1
        point = point.removeprefix("!")
        for x, y, z in _points(point, moves[-1].z if moves else 0):
            if len(moves) == MAX_MOVES:
                raise ValueError("too many moves")
            moves.append(Move(x, y, z, feed, mode))
    return PathData(tuple(moves))


def _packable(move):
    return 0 <= move.x <= 99 and 0 <= move.y <= 99 and 0 <= move.z <= 99


def encode(data: PathData, *, packed=True) -> str:
    moves = data.moves
    feed, z = moves[0].feed, 0
    parts = []
    i = 0
    while i < len(moves):
        move = moves[i]
        prefix = f"@{move.feed} " if feed != move.feed else ""
        if move.mode == 0:
            prefix += "!"
        end = i + 1
        if packed and _packable(move):
            while end < len(moves) and _packable(moves[end]):
                if moves[end].feed != move.feed or moves[end].mode != move.mode:
                    break
                end += 1
        if end == i + 1:
            body = f"{move.x} {move.y}" + (f" {move.z}" if z != move.z else "")
        elif all(m.z == z for m in moves[i:end]):
            body = ":" + "".join(f"{m.x:02}{m.y:02}" for m in moves[i:end])
        else:
            body = "^" + "".join(f"{m.x:02}{m.y:02}{m.z:02}" for m in moves[i:end])
        parts.append(prefix + body)
        feed, z = move.feed, moves[end-1].z
        i = end
    return f"{moves[0].feed} " + ",".join(parts)


def gcode(data: PathData) -> str:
    """Emit the offline profile with mode, feed and unchanged coordinates elided."""
    lines = ["G21G90G94"]
    mode = feed = None
    xyz = (0, 0, 0)
    for move in data.moves:
        target = (move.x, move.y, move.z)
        words = [f"{axis}{value}" for axis, value in zip("XYZ", target)]
        changes = "".join(word for word, a, b in zip(words, xyz, target) if a != b)
        # Preserve repeated points even when no coordinate changed.
        block = (f"G{move.mode}" if mode != move.mode else "") + (changes or min(words, key=len))
        lines.append(block + (f"F{move.feed}" if feed != move.feed else ""))
        mode, feed, xyz = move.mode, move.feed, target
    return "\n".join(lines)


def _block(line):
    words = {}
    pos = 0
    while pos < len(line):
        token = WORD.match(line, pos)
        if not token or token[1] in words:
            raise ValueError("unknown or duplicate word")
        letter, value = token.groups()
        if letter == "G" and value not in ("0", "1", "00", "01"):
            raise ValueError("unsupported motion mode")
        words[letter] = int(value) if letter == "G" else _number(value)
        pos = token.end()
        while pos < len(line) and line[pos] in " \t":
            pos += 1
    return words


def from_gcode(text: str) -> PathData:
    lines = _text(text).upper().replace("\r\n", "\n").split("\n", MAX_MOVES + 1)
    if not re.fullmatch(r"G21[ \t]*G90[ \t]*G94[ \t]*", lines[0]):
        raise ValueError("expected G21 G90 G94 before motion")
    if len(lines) > MAX_MOVES + 1:
        raise ValueError("too many motion blocks")
    state = {"X": 0, "Y": 0, "Z": 0}
    moves = []
    for line in lines[1:]:
        words = _block(line.strip(" \t"))
        state.update(words)
        if not words.keys() & {"X", "Y", "Z"} or "G" not in state or "F" not in state:
            raise ValueError("motion needs an axis, mode and feed")
        moves.append(Move(state["X"], state["Y"], state["Z"], state["F"], state["G"]))
    return PathData(tuple(moves))
