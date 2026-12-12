import Lean

/- Functional fragment for the six exact CPU symbols. All instruction meanings
   and the calling conventions listed in native/cpu/README.md are assumptions.
   Load/extraction, adapter validation, address translation, register allocation
   and unchanged parts of the machine are outside this model. -/
open Lean Elab Term

elab "cpuBytes " name:str : term => do
  let bytes ← IO.FS.readBinFile name.getString
  return toExpr (bytes.data.toList.map UInt8.toNat)

namespace Native

abbrev Code := List Nat
abbrev Word := BitVec 64
abbrev Bytes := List UInt8

def xadd : Code := cpuBytes "x86_64.modular_u64_add"
def aadd : Code := cpuBytes "aarch64.modular_u64_add"
def xscan : Code := cpuBytes "x86_64.bounded_byte_scan"
def ascan : Code := cpuBytes "aarch64.bounded_byte_scan"
def xcopy : Code := cpuBytes "x86_64.bounded_byte_copy"
def acopy : Code := cpuBytes "aarch64.bounded_byte_copy"

-- Decode the two addition instruction sequences and their return.
def addX (x y : Word) : Code → Option Word
  | [0x48,0x89,0xf8, 0x48,0x01,0xf0, 0xc3] => some (x + y)
  | _ => none

def addA (x y : Word) : Code → Option Word
  | [0,0,1,0x8b, 0xc0,3,0x5f,0xd6] => some (x + y)
  | _ => none

theorem add_correct (x y : Word) :
    (addX x y xadd).map BitVec.toNat = some ((x.toNat + y.toNat) % 2^64) ∧
    addA x y aadd = addX x y xadd := by
  change some (x + y).toNat = _ ∧ some (x + y) = some (x + y)
  rw [BitVec.toNat_add]
  exact ⟨rfl, rfl⟩

-- The unsigned count check precedes every read. A missing byte while n is
-- positive is an invalid state. Track returned index and total load count.
def scanLoop (needle : UInt8) : Nat → Bytes → Option (Nat × Nat)
  | 0, _ => some (0, 0)
  | _+1, [] => none
  | n+1, b :: rest =>
    if b == needle then some (0, 1)
    else (scanLoop needle n rest).map fun (index, reads) => (index+1, reads+1)

-- In the AMD64 loop both conditional branches exit at 17 and the back
-- edge targets 2. The load compares DL with the byte at RDI + RAX.
def runXScan (x : UInt8) (n : Nat) (mem : Bytes) : Code → Option (Nat × Nat)
  | [0x31,0xc0, 0x48,0x39,0xf0, 0x73,0x0a,
     0x38,0x14,0x07, 0x74,5, 0x48,0xff,0xc0, 0xeb,0xf1, 0xc3] =>
    scanLoop x n mem
  | _ => none

-- On ARM the conditional branches target 32 and the back edge targets 4.
-- LDRB zero extends the byte for comparison with the needle in W2.
def runAScan (x : UInt8) (n : Nat) (mem : Bytes) (code : Code) : Option (Nat × Nat) :=
  if code == [3,0,0x80,0xd2, 0x7f,0,1,0xeb, 0xc2,0,0,0x54,
     4,0x68,0x63,0x38, 0x9f,0,2,0x6b, 0x60,0,0,0x54,
     0x63,4,0,0x91, 0xfa,0xff,0xff,0x17,
     0xe0,3,3,0xaa, 0xc0,3,0x5f,0xd6] then scanLoop x n mem
  else none

theorem scan_spec (x : UInt8) (n : Nat) (mem : Bytes) (valid : n ≤ mem.length) :
    ∃ reads ≤ n, scanLoop x n mem = some ((mem.take n).idxOf x, reads) := by
  induction n generalizing mem with
  | zero => exact ⟨0, Nat.le_refl 0, by simp [scanLoop]⟩
  | succ n ih =>
    cases mem with
    | nil => simp at valid
    | cons b rest =>
      simp only [List.length_cons, Nat.succ_le_succ_iff] at valid
      obtain ⟨r, hr, step⟩ := ih rest valid
      by_cases hit : b == x
      · exact ⟨1, by omega, by simp [scanLoop, List.idxOf_cons, hit]⟩
      · exact ⟨r+1, by omega, by simp [scanLoop, List.idxOf_cons, hit, step]⟩

theorem scan_correct (x : UInt8) (n : Nat) (mem : Bytes)
    (valid : n ≤ mem.length) (_word : n < 2^64) :
    ∃ r ≤ n, runXScan x n mem xscan = some ((mem.take n).idxOf x, r) ∧
      runAScan x n mem ascan = runXScan x n mem xscan := by
  obtain ⟨r, h, e⟩ := scan_spec x n mem valid
  exact ⟨r, h, e, rfl⟩

-- One step of forward MOVSB, or LDRB followed by STRB. Source and
-- destination are disjoint regions. The result includes the unwritten tail.
def forward : Nat → Bytes → Bytes → Option (Bytes × Nat)
  | 0, _, dst => some (dst, 0)
  | _+1, [], _ => none
  | _+1, _, [] => none
  | n+1, b :: src, _ :: dst =>
    (forward n src dst).map fun (out, count) => (b :: out, count+1)

def runXCopy (n : Nat) (src dst : Bytes) : Code → Option (Bytes × Nat)
  | [0x48,0x89,0xd0, 0x48,0x89,0xd1, 0xfc, 0xf3,0xa4, 0xc3] => forward n src dst
  | _ => none

def runACopy (n : Nat) (src dst : Bytes) (code : Code) : Option (Bytes × Nat) :=
  if code == [3,0,0x80,0xd2, 0x7f,0,2,0xeb, 0xa2,0,0,0x54,
     0x24,0x68,0x63,0x38, 4,0x68,0x23,0x38,
     0x63,4,0,0x91, 0xfb,0xff,0xff,0x17,
     0xe0,3,3,0xaa, 0xc0,3,0x5f,0xd6] then forward n src dst
  else none

theorem copy_spec (n : Nat) (src dst : Bytes)
    (readable : n ≤ src.length) (writable : n ≤ dst.length) :
    forward n src dst = some (src.take n ++ dst.drop n, n) := by
  induction n generalizing src dst with
  | zero => simp [forward]
  | succ n ih =>
    cases src with
    | nil => simp at readable
    | cons x xs =>
      cases dst with
      | nil => simp at writable
      | cons y ys =>
        simp only [List.length_cons, Nat.succ_le_succ_iff] at readable writable
        simp [forward, ih xs ys readable writable]

theorem copy_correct (n : Nat) (src dst : Bytes)
    (readable : n ≤ src.length) (writable : n ≤ dst.length) (_word : n < 2^64) :
    runXCopy n src dst xcopy = some (src.take n ++ dst.drop n, n) ∧
    runACopy n src dst acopy = runXCopy n src dst xcopy :=
  ⟨copy_spec n src dst readable writable, rfl⟩

#print axioms add_correct
#print axioms scan_correct
#print axioms copy_correct

end Native
