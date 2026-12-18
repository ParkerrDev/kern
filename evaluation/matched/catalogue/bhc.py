"""BHC: the study's own Haskell program, compiled natively by the Basel Haskell Compiler.

The catalogue lists "BHC/hx"; hx only drives a Haskell compiler, so the entry
is Haskell as bhc compiles it. The program is the GHC entry's generated source
(`ports.source("Haskell")`), so the two entries differ only in the compiler.
Its kernels are reused byte for byte. bhc 0.2.35 implements `Data.Array.IO`
only as stubs (newArray, readArray, writeArray abort and the build refuses
them), so the one change is in the header: that import becomes bhc's
`Data.Array`, and a `type IOUArray` with three one-line functions of the same
names keeps the scratch table in an `IORef` and updates it with `(//)`, the
functional update the porting rules prescribe. bhc's `Data.Array.Unboxed`
forces all 257 elements on every `(//)`, so the boxed array is used; the
kernels already force each stored value with `$!`. The build is the
documented `bhc Suite.hs -o suite` (default profile, `-O2` by default).
"""

from . import step
from ..cases import TASKS

NAME = "hx"
DISPLAY = "BHC (Haskell)"
KEY = "bhc"
NOTE = "The GHC entry's Haskell source compiled by bhc 0.2.35 at -O2. A seven-line header replaces Data.Array.IO, which bhc only stubs."
VERSION = "0.2.35"
SOURCE = "https://github.com/arcanist-sh/bhc"
REVISION = "a1ab0c1a6fe1132ac1780ce1d8617f490607cf36"
LICENSE = "BSD-3-Clause"
TOOL = "bhc"
DIGEST = "f9f61f1eff33eb6ba88599101d5ba4892895e86675c0ef8c01542eafa666c40a"
ARTIFACT = "suite"
LAUNCH = ["./suite"]
RUN_ENV = {}

STUBBED = "import Data.Array.IO\n"
BUNDLED = "import Data.Array (Array, listArray, (!), (//))\n"
LAST_IMPORT = "import qualified Data.ByteString as B\n"
TABLE = """type IOUArray i e = IORef (Array i e)
newArray :: (Int, Int) -> Int -> IO (IOUArray Int Int)
newArray (lo, hi) x = newIORef (listArray (lo, hi) (replicate (hi - lo + 1) x))
readArray :: IOUArray Int Int -> Int -> IO Int
readArray a i = fmap (! i) (readIORef a)
writeArray :: IOUArray Int Int -> Int -> Int -> IO ()
writeArray a i x = modifyIORef' a (// [(i, x)])
"""


def kernels():
    from .. import ports

    return {task: ports.kernel("Haskell", task, i) for i, task in enumerate(TASKS)}


def files():
    from .. import ports

    text = ports.source("Haskell")
    if text.count(STUBBED) != 1 or text.count(LAST_IMPORT) != 1:
        raise ValueError("the Haskell entry's header changed; recheck the bhc adaptation")
    text = text.replace(STUBBED, BUNDLED).replace(LAST_IMPORT, LAST_IMPORT + TABLE)
    return {"Suite.hs": text}


def build(folder, tools):
    step([tools / TOOL, "Suite.hs", "-o", "suite"], cwd=folder)
    return ["suite"]
