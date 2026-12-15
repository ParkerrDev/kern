"""Replay a pure store offset change against the high-word study."""

from contextlib import contextmanager
from unittest.mock import patch

from . import ROOT, high_math, map_quads

ARCHIVE = ROOT/"history/store_offset"
BASE = "9527d0582971e4a1c302ffe586dd58d22db8e39f28d452964aab9ade65b8778b"
TARGET = "b0277689202e842214aee03461df6b1852704d5ab086be170bd210278c4de8d2"
CHANGES = ("src/task_word.s",)
GROUPS = {
    "scalar":(("Slop","Prior","Check","Clang"),(103112923,103781117)),
    "peers":(("Slop","Check","GCC","Rust"),(105655031,106724423)),
}
MODULES = ("store_offset.py",*high_math.MODULES)
PEERS, NAMES, cases = high_math.PEERS, high_math.NAMES, high_math.cases


@contextmanager
def settings():
    # Keep the archived collector intact. Its previous-image check must
    # compare to the high-word programs for this next revision.
    with patch.object(map_quads,"ARCHIVE",high_math.ARCHIVE), \
         patch.multiple(high_math,BASE=BASE,TARGET=TARGET,CHANGES=CHANGES,
                        GROUPS=GROUPS,MODULES=MODULES,ARCHIVE=ARCHIVE):
        yield


@contextmanager
def configured():
    with settings(), high_math.configured():
        yield


if __name__ == "__main__":
    with settings():
        high_math.main()
