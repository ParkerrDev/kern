import WordCode

/- A one-input expression describes both the two-flag test and the
   expected function bytes. Assume the loader, calling convention and
   machine instruction semantics. Both targets normalize NE to 0 or 1. -/
open Kern.WordProof Kern.WordCode
namespace Kern.Exclusive

inductive Expr where
  | input
  | lit (v : BitVec 8)
  | mask (a b : Expr)
  | ne (a b : Expr)
  | select (guard yes no : Expr)

def run (x : Word) : Expr → Word
  | .input => x
  | .lit v => v.zeroExtend 64
  | .mask a b => run x a &&& run x b
  | .ne a b => if run x a = run x b then 0 else 1
  | .select guard yes no => if run x guard = 0 then run x no else run x yes

def flag (m : BitVec 8) : Expr := .ne (.mask .input (.lit m)) (.lit 0)
def program : Expr := .select (.ne (flag 1) (flag 2)) (.lit 1) (.lit 0)

structure Target where
  layout : Layout
  imm : Nat → Bytes
  ne : Bytes
  branch : Bytes → Bytes → Bytes
  leave : Bytes

def encode (t : Target) : Expr → Bytes
  | .input => t.layout.load 2
  | .lit v => t.imm v.toNat
  | .mask a b => encode t a ++ t.layout.save ++ encode t b ++ t.layout.swap ++ t.layout.band
  | .ne a b => encode t a ++ t.layout.save ++ encode t b ++ t.layout.swap ++ t.ne
  | .select g y n => encode t g ++ t.branch (encode t y) (encode t n)

def body (t : Target) := t.layout.enter ++ encode t program ++ t.leave

def native : Target where
  layout := x86
  imm n := [0x48,0xc7,0xc0] ++ le n
  ne := [0x48,0x39,0xc8,0x0f,0x95,0xc0,0x0f,0xb6,0xc0]
  branch yes no := [0x48,0x85,0xc0,0x0f,0x84] ++ le (yes.length + 5) ++
    yes ++ [0xe9] ++ le no.length ++ no
  leave := x86.leave

def arm64 : Target where
  layout := arm
  imm n := le (0xd2800000 + 32*n)
  ne := le 0xeb01001f ++ le 0x9a9f07e0
  branch yes no :=
    let skip := fun bytes => le (0x14000000 + 1 + bytes / 4)
    le 0xf100001f ++ le 0x54000041 ++ skip (yes.length + 4) ++ yes ++ skip no.length ++ no
  leave := arm.leave.take 12 ++ le 1 ++ le 176

set_option maxRecDepth 4096 in
theorem images :
    body native = (wordBody "exclusive-x86_64" machine 62) ∧
    body arm64 = (wordBody "exclusive-aarch64" machine 183) := by
  decide +kernel

theorem exact_result (x out : Word) :
    out = run x program ↔
      if x &&& 3#64 = 1 ∨ x &&& 3#64 = 2 then out = 1 else out = 0 := by
  let low := x &&& 3#64
  have one : x &&& 1#64 = low &&& 1#64 := by
    unfold low
    rw [BitVec.and_assoc]
    rfl
  have two : x &&& 2#64 = low &&& 2#64 := by
    unfold low
    rw [BitVec.and_assoc]
    rfl
  have small : low.toNat ≤ 3 := by
    unfold low
    rw [BitVec.toNat_and]
    exact Nat.and_le_right
  have possibilities : low = 0 ∨ low = 1 ∨ low = 2 ∨ low = 3 := by
    simp only [← BitVec.toNat_inj]
    change low.toNat = 0 ∨ low.toNat = 1 ∨ low.toNat = 2 ∨ low.toNat = 3
    omega
  change out = (if (if (if x &&& 1#64 = 0 then 0#64 else 1) =
      (if x &&& 2#64 = 0 then 0#64 else 1) then 0#64 else 1) = 0 then 0 else 1) ↔
      if low = 1 ∨ low = 2 then out = 1 else out = 0
  rw [one, two]
  rcases possibilities with h | h | h | h <;> rw [h] <;> rfl

end Kern.Exclusive
#print axioms Kern.Exclusive.images
#print axioms Kern.Exclusive.exact_result
