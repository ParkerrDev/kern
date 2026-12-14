"""KTL1 change logs: framing, torn tails, damage, replay and compaction."""
import unittest
from binascii import crc32
from random import Random
from struct import pack

from forms.log import MAGIC, Delete, Put, apply, read, record
from forms.storage import decode, encode
from forms.table import Table


def log(*transactions):
    return MAGIC + b"".join(record(t) for t in transactions)


def keyed(rng, count):
    ids = sorted(rng.sample(range(-50, 50), count))
    return Table(("id", "note", "size"),
                 tuple((i, rng.choice(["a", "b", "é", None]), rng.choice([0, 7, None])) for i in ids))


def changes(rng, count):
    made = []
    for _ in range(count):
        key = rng.randrange(-60, 60)
        table = rng.choice(["one", "two"])
        if rng.random() < 0.7:
            made.append(Put(table, 1, (key, rng.choice(["x", "", "ü", None]), rng.choice([1, -2, None]))))
        else:
            made.append(Delete(table, (key,)))
    return tuple(made)


class ChangeLog(unittest.TestCase):
    def test_wire_example(self):
        data = record([Put("t", 1, (5, "hi", None)), Delete("t", (-1,))])
        payload = bytes.fromhex("02 01 0174 01 03 010a 02026869 00 02 0174 01 0101")
        head = pack("<II", len(payload), crc32(payload))
        self.assertEqual(data, head + pack("<I", crc32(head)) + payload)
        self.assertEqual(read(MAGIC + data).transactions,
                         ((Put("t", 1, (5, "hi", None)), Delete("t", (-1,))),))

    def test_round_trip(self):
        rng = Random(7)
        cells = [None, 0, -1, 1 << 62, -(1 << 63), (1 << 63) - 1, "", "text", "ñ\U0001f600",
                 b"", b"\0\xff", 1.5, -0.0, float("inf")]
        transactions = []
        for _ in range(40):
            row = (rng.choice([3, "k", b"k"]),) + tuple(rng.choice(cells) for _ in range(rng.randrange(0, 5)))
            transactions.append((Put("rows", 1, row), Delete("rows", (row[0],))))
        result = read(log(*transactions))
        self.assertEqual(result.transactions, tuple(transactions))
        self.assertFalse(result.torn)

    def test_bad_changes(self):
        for bad in ([], [Put("T", 1, (1,))], [Put("t", 0, (1,))], [Put("t", 2, (1,))],
                    [Put("t", 1, (None,))], [Put("t", 1, (1.5,))], [Delete("t", ())],
                    [Delete("t", (None,))], [Put("t", 1, (1, "a\0"))], [Put("t", 1, (1 << 63,))],
                    [Put("t", 1, [1])], ["put"]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                record(bad)

    def test_every_truncation_is_torn(self):
        parts = [record(changes(Random(i), 3)) for i in range(3)]
        data = MAGIC + b"".join(parts)
        ends = [4]
        for part in parts:
            ends.append(ends[-1] + len(part))
        for cut in range(len(data) + 1):
            result = read(data[:cut])
            whole = max(e for e in ends if e <= cut) if cut >= 4 else 0
            self.assertEqual(result.valid, whole, cut)
            self.assertEqual(len(result.transactions), max(0, ends.index(whole)) if cut >= 4 else 0)
            self.assertEqual(result.torn, cut != whole, cut)

    def test_unwritten_tail_is_torn(self):
        data = log(changes(Random(1), 4), changes(Random(2), 2))
        last = record(changes(Random(3), 5))
        for tail in (bytes(len(last)), bytes(40), last[:12] + bytes(len(last) - 12),
                     bytes(12) + last[12:], last[:-1] + bytes([last[-1] ^ 1])):
            result = read(data + tail)
            self.assertEqual((result.valid, result.torn, len(result.transactions)), (len(data), True, 2))

    def test_damage_before_committed_data_is_refused(self):
        first = record(changes(Random(4), 3))
        data = MAGIC + first + record(changes(Random(5), 2))
        for at in range(4, 4 + len(first)):
            for bit in range(8):
                damaged = bytearray(data)
                damaged[at] ^= 1 << bit
                with self.assertRaises(ValueError, msg=(at, bit)):
                    read(bytes(damaged))
        for bad in (b"KTL2", b"XX", b"KTB1" + data[4:]):
            with self.assertRaises(ValueError):
                read(bad)
        self.assertEqual(read(b"KT"), ((), 0, True))
        self.assertEqual(read(b""), ((), 0, False))

    def test_checksummed_nonsense_is_not_a_record(self):
        payload = b"\x01\x09"
        head = pack("<II", len(payload), crc32(payload))
        data = log(changes(Random(6), 1))
        result = read(data + head + pack("<I", crc32(head)) + payload)
        self.assertEqual((result.valid, result.torn), (len(data), True))

    def test_replay(self):
        start = Table(("id", "note"), ((1, "a"), (3, "c")))
        steps = [(Put("t", 1, (2, "b")), Put("t", 1, (3, "C"))), (Delete("t", (1,)), Delete("t", (9,)))]
        done = apply({"t": start}, steps, {"t": 1})["t"]
        self.assertEqual(done.rows, ((2, "b"), (3, "C")))
        pair = Table(("a", "b", "v"), (("x", 1, 0), ("x", 2, 0)))
        done = apply({"p": pair}, [(Put("p", 2, ("x", 1, 5)), Put("p", 2, ("w", 9, 1)))], {"p": 2})["p"]
        self.assertEqual(done.rows, (("w", 9, 1), ("x", 1, 5), ("x", 2, 0)))
        for bad_tables, bad_steps in (
                ({"t": Table(("id",), ((2,), (1,)))}, []),
                ({"t": start}, [(Put("t", 1, (1,)),)]),
                ({"t": start}, [(Put("u", 1, (1, "a")),)]),
                ({"t": start}, [(Put("t", 1, (1, 2)),)]),
                ({"t": start}, [(Delete("t", (1, 2)),)])):
            with self.assertRaises(ValueError):
                apply(bad_tables, bad_steps, {"t": 1})

    def test_replay_twice_and_interrupted_compaction(self):
        for seed in range(200):
            rng = Random(seed)
            tables = {"one": keyed(rng, rng.randrange(0, 8)), "two": keyed(rng, rng.randrange(0, 8))}
            keys = {"one": 1, "two": 1}
            steps = [changes(rng, rng.randrange(1, 6)) for _ in range(rng.randrange(1, 6))]
            final = apply(tables, steps, keys)
            self.assertEqual(apply(final, steps, keys), final, seed)
            for done in ("one", "two"):
                partial = dict(tables, **{done: final[done]})
                self.assertEqual(apply(partial, steps, keys), final, seed)
            snapshots = {name: decode(encode(table)) for name, table in final.items()}
            self.assertEqual(snapshots, final)
            self.assertEqual(read(log(*steps)).transactions, tuple(steps))


if __name__ == "__main__":
    unittest.main()
