import WordCode
import WordWitness

/- Reconstruct the peak function from its two masks and signed comparison.
   As in WordCode, assume the instruction semantics, ELF loader and caller.
   The two-argument ABI uses the last two offsets of the three-slot layout. -/
open Kern.WordProof Kern.WordCode
namespace Kern.PeakByte

structure Peak where
  left : BitVec 8
  right : BitVec 8

def run (p : Peak) (x y : Word) : Word :=
  let a := x &&& p.left.zeroExtend 64
  let b := y &&& p.right.zeroExtend 64
  if a.toInt ≥ b.toInt then a else b

def body (p : Peak) (layout : Layout) (imm : Nat → Bytes) (choose leave : Bytes) : Bytes :=
  let masked := fun slot mask =>
    layout.load slot ++ layout.save ++ imm mask ++ layout.swap ++ layout.band
  layout.enter ++ masked 1 p.left.toNat ++ layout.save ++
    masked 2 p.right.toNat ++ layout.swap ++ choose ++ leave

def native (p : Peak) : Bytes :=
  -- CMP RAX,RCX then CMOVL RAX,RCX selects the second value only if larger.
  body p x86 (fun n => [0x48,0xc7,0xc0] ++ le n)
    [0x48,0x39,0xc8,0x48,0x0f,0x4c,0xc1] x86.leave

def arm64 (p : Peak) : Bytes :=
  -- CMP X0,X1 then CSEL X0,X0,X1,GE. The trailer records arity and offset.
  body p arm (fun n => le (0xd2800000 + 32*n))
    (le 0xeb01001f ++ le 0x9a81a000) (arm.leave.take 12 ++ le 2 ++ le 176)

def peak : Peak := ⟨255, 255⟩

set_option maxRecDepth 4096 in
theorem images :
    native peak = (wordBody "peak-byte-x86_64" machine 62) ∧
    arm64 peak = (wordBody "peak-byte-aarch64" machine 183) := by
  decide +kernel

theorem exact_result (x y out : Word) :
    let a := x &&& 255#64
    let b := y &&& 255#64
    out = run peak x y ↔
      out.toInt ≥ a.toInt ∧ out.toInt ≥ b.toInt ∧ ¬(out ≠ a ∧ out ≠ b) := by
  have eq : run peak x y = Branches.extreme true (x &&& 255#64) (y &&& 255#64) := by
    change (if (x &&& 255#64).toInt ≥ (y &&& 255#64).toInt
            then x &&& 255#64 else y &&& 255#64) = _
    dsimp [Branches.extreme]
    split <;> split <;> simp only [← BitVec.toInt_inj] <;> omega
  rw [eq]
  exact Branches.peak_byte x y out

end Kern.PeakByte

#print axioms Kern.PeakByte.images
#print axioms Kern.PeakByte.exact_result
