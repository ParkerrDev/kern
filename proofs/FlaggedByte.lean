import WordCode

/- A flagged byte either supplies its low seven bits or selects the
   other argument. Assume the ELF loader, ABI and instruction semantics.
   Derive each jump displacement from the complete arm it skips. -/
open Kern.WordProof Kern.WordCode
namespace Kern.FlaggedByte

structure Filter where
  flag : BitVec 8
  payload : BitVec 8

def run (p : Filter) (x y : Word) : Word :=
  if x &&& p.flag.zeroExtend 64 = 0 then x &&& p.payload.zeroExtend 64 else y

def body (p : Filter) (layout : Layout) (imm : Nat → Bytes)
    (equal : Bytes) (branch : Bytes → Bytes → Bytes) (leave : Bytes) : Bytes :=
  let masked := fun m => layout.load 1 ++ layout.save ++ imm m ++ layout.swap ++ layout.band
  layout.enter ++ masked p.flag.toNat ++ layout.save ++ imm 0 ++ layout.swap ++ equal ++
    branch (masked p.payload.toNat) (layout.load 2) ++ leave

def native (p : Filter) : Bytes :=
  -- CMP, SETE, MOVZX. A zero Boolean jumps over the payload and JMP.
  body p x86 (fun n => [0x48,0xc7,0xc0] ++ le n)
    [0x48,0x39,0xc8,0x0f,0x94,0xc0,0x0f,0xb6,0xc0]
    (fun yes no => [0x48,0x85,0xc0,0x0f,0x84] ++ le (yes.length + 5) ++
      yes ++ [0xe9] ++ le no.length ++ no) x86.leave

def arm64 (p : Filter) : Bytes :=
  -- CMP, CSET, CMP, B.NE to the payload. Each B counts from its own PC.
  let skip := fun bytes => le (0x14000000 + 1 + bytes / 4)
  body p arm (fun n => le (0xd2800000 + 32*n))
    (le 0xeb01001f ++ le 0x9a9f17e0 ++ le 0xf100001f ++ le 0x54000041)
    (fun yes no => skip (yes.length + 4) ++ yes ++ skip no.length ++ no)
    (arm.leave.take 12 ++ le 2 ++ le 176)

def filterByte : Filter := ⟨128, 127⟩

set_option maxRecDepth 4096 in
theorem images :
    native filterByte = (wordBody "flagged-byte-x86_64" machine 62) ∧
    arm64 filterByte = (wordBody "flagged-byte-aarch64" machine 183) := by
  decide +kernel

theorem exact_result (x y out : Word) :
    out = run filterByte x y ↔
      ¬(x &&& 128#64 = 0 ∧ out ≠ x &&& 127#64) ∧
      ¬(x &&& 128#64 ≠ 0 ∧ out ≠ y) := by
  change out = (if x &&& 128#64 = 0 then x &&& 127#64 else y) ↔ _
  split <;> grind

end Kern.FlaggedByte
#print axioms Kern.FlaggedByte.images
#print axioms Kern.FlaggedByte.exact_result
