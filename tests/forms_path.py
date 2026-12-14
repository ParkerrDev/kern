"""Check drawing order, feed and positioning against separately specified traces."""
import random
import re
import unittest
from pathlib import Path

from forms.path import MAX_MOVES, Move, PathData, encode, from_gcode, gcode, parse

FIXTURES = Path(__file__).resolve().parents[1] / "forms/paths"


def replay_blocks(text):
    """Interpret the generated modal stream without the frontend word parser."""
    header, *lines = text.splitlines()
    if re.findall("G[0-9]+", header) != ["G21", "G90", "G94"]:
        raise ValueError("unexpected units or coordinate convention")
    state = {"X": 0, "Y": 0, "Z": 0}
    for line in lines:
        tokens = re.findall(r"([GXYZF])(-?\d+)", line)
        if "".join(k+v for k, v in tokens) != line:
            raise ValueError("unsupported output syntax")
        state.update((k, int(v)) for k, v in tokens)
        yield Move(*(state[key] for key in "XYZFG"))


class Paths(unittest.TestCase):
    def round_trip(self, data):
        compact = encode(data)
        self.assertEqual(parse(compact), data)
        self.assertEqual(parse(encode(data, packed=False)), data)
        stream = gcode(data)
        self.assertEqual(tuple(replay_blocks(stream)), data.moves)
        self.assertEqual(from_gcode(stream), data)

    def test_modes_and_feeds(self):
        trace = PathData((
            Move(2, 1, 3, 600, 0), Move(9, 1, 3, 600, 1), Move(9, 4, 3, 300, 1),
            Move(9, 4, 3, 300, 1), Move(-1, 4, 3, 140, 0), Move(-1, 4, 0, 140, 1),
        ))
        compact = "600 !2 1 3,9 1,@300 9 4,9 4,@140 !-1 4,-1 4 0"
        stream = "G21 G90 G94\ng00 X2 Y1 Z3 F600\nG01X9\nF300Y4\nY4\nG0F140X-1\nG1Z0"
        self.assertEqual(parse(compact), trace)
        self.assertEqual(from_gcode(stream.replace("\n", "\r\n")), trace)
        self.round_trip(trace)

    def test_packed_runs(self):
        d = parse("360 !^010203100405,:00642570,@90 !:45281314")
        self.assertEqual(d.moves, (
            Move(1,2,3,360,0), Move(10,4,5,360,0), Move(0,64,5,360,1),
            Move(25,70,5,360,1), Move(45,28,5,90,0), Move(13,14,5,90,0),
        ))
        self.round_trip(d)

    def test_fixture_equivalence(self):
        for source in sorted(FIXTURES.glob("*.path")):
            with self.subTest(name=source.stem):
                self.round_trip(parse(source.read_text()))
        grid = parse((FIXTURES / "grid.path").read_text())
        strokes = [(a.x,a.y,b.x,b.y) for a,b in zip(grid.moves, grid.moves[1:]) if b.mode]
        expected = [(0,y,20,y) for y in range(0,21,5)] + [(x,0,x,20) for x in range(0,21,5)]
        self.assertEqual(strokes, expected)

    def test_mixed_traces(self):
        randomizer = random.Random(0x50415448)
        for _ in range(150):
            xyz = [0, 0, 0]
            moves = []
            for _ in range(randomizer.randrange(1, 40)):
                xyz[randomizer.randrange(3)] = randomizer.randrange(-10, 108)
                moves.append(Move(*xyz, randomizer.choice([10, 500, 500]), randomizer.randrange(2)))
            self.round_trip(PathData(tuple(moves)))

    def test_invalid_or_ambiguous_body(self):
        for body in (
            "", "12", "0 1 2", "-5 1 2", "6 @2 1 1", "6 1 1,@0 2 2", "6 1 1,@20",
            "6 1", "6 1 2 3 4", "6 1 2,", "6 ,1 2", "6 :123", "6 ^00000", "6 ^",
            "6 :12 12", "6 0,1", "6 :1000,!!3 4", "6 １ 2", "6 0 0#text",
            "6 0 +2", "3 01 1", "6 1.0 2", "6 1 -0", "6 -1000001 2", "1000001 2 3",
        ):
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse(body)

    def test_reject_unmodelled_commands(self):
        for header in ("", "G20G90G94", "G21G91G94", "G21G90G93", "G21G90", "G21G90G94G94"):
            with self.subTest(header=header), self.assertRaises(ValueError):
                from_gcode(header+"\nG1X0F3")
        for block in (
            "", "X2F6", "G1X2", "G1F25", "G1X0F0", "G1X2F-5", "G1G1X0F2", "G1X0X1F2",
            "G2X0F2", "G1X3F2F2", "G1X0.6F3", "G1X12345678F6", "G1X0F5\nY1Z2M3",
            "G1X0F3\nG91X3", "G1X0F3\nF5", "G1X0F3\n\nX6", "G1X0F3\nY1234567",
        ):
            with self.subTest(block=block), self.assertRaises(ValueError):
                from_gcode("G21G90G94\n"+block)

    def test_boundaries(self):
        edge = Move(1000000, -1000000, 0, 1000000, 1)
        self.round_trip(PathData((edge,) * MAX_MOVES))
        for bad in ((), (edge,) * (MAX_MOVES + 1), (object(),)):
            with self.assertRaises(ValueError):
                PathData(bad)
        for bad in (True, 1.0, 2, -1):
            with self.assertRaises(ValueError):
                Move(0, 0, 0, 1, bad)
        with self.assertRaises(ValueError):
            parse("5 :" + "1234" * (MAX_MOVES + 1))
        with self.assertRaises(ValueError):
            from_gcode("G21G90G94\n" + "G1X1F1\n"*(MAX_MOVES + 1))


if __name__ == "__main__":
    unittest.main()
