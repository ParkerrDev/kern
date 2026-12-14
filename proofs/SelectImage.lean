import Lean
import Select

/- Read the complete function region from each small executable.
   This model assumes the x86-64 argument frame, signed instruction
   semantics and stable memory. It does not model ELF startup or I/O. -/
open Lean Elab Term

elab "selectBody " path:str : term => do
  let file ← IO.FS.readBinFile path.getString
  let bytes := file.data.toList.map UInt8.toNat
  let word := fun (offset size : Nat) =>
    ((bytes.drop offset).take size).foldr (fun b n => b + 256 * n) 0
  let entry := word 24 8
  if bytes.take 6 != [127,69,76,70,2,1] || word 18 2 != 62 ||
      entry ≤ 176 || entry > 240 || entry ≥ bytes.length then
    throwError "expected a little-endian x86-64 ELF with a short code region"
  return toExpr ((bytes.drop 176).take (entry - 176))

namespace Select
def imm32 (a b c d : Nat) : Int :=
  let n := Int.ofNat (a + 256 * (b + 256 * (c + 256*d)))
  if n < 2147483648 then n else n - 4294967296

def run (x y : Int) (code : List Nat) : Option Int := do
  if let [0x48,0x8b,0x44,0x24,8, 0x48,0x3d,i,j,k,l, 0x48,0xc7,0xc1,a,b,c,d,
          0x48,0x0f,cc,0xc1, 0xc3] := code then
    return ← cmov x (imm32 i j k l) x (imm32 a b c d) cc
  let 0x55::0x48::0x89::0xe5::0x48::0x81::0xec::0::0::0::0::body := code | none
  match body with
  | [0x48,0x8b,0x45,24, 0x48,0x8b,0x4d,16, 0x48,0x39,0xc8,
     0x48,0xc7,0xc1,a,b,c,d, 0x48,0x0f,cc,0xc1, 0xc9,0xc3] =>
      cmov x y x (imm32 a b c d) cc
  | [0x48,0x8b,0x45,24, 0x48,0x8b,0x4d,16, 0x48,0x39,0xc8,
     0x48,0x0f,cc,0xc1, 0xc9,0xc3] =>
      cmov x y x y cc
  | _ => none

set_option maxRecDepth 4096

theorem signed (x y : Int) :
    run x y (selectBody "eq") = some (if x = y then -2147483648 else x) ∧
    run x y (selectBody "ne") = some (if x ≠ y then -2147483648 else x) ∧
    run x y (selectBody "lt") = some (if x < y then -2147483648 else x) ∧
    run x y (selectBody "ge") = some (if x ≥ y then -2147483648 else x) ∧
    run x y (selectBody "le") = some (if x ≤ y then -2147483648 else x) ∧
    run x y (selectBody "gt") = some (if x > y then -2147483648 else x) := by
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl⟩

theorem inverted (x y : Int) :
    run x y (selectBody "max") = some (max x y) := by
  change some (if x < y then y else x) = some (max x y)
  split <;> congr 1 <;> omega

theorem node (x : Int) :
    run x 0 (selectBody "node") = some (if x = 65535 then -65536 else x) := by
  rfl

/- Decode all three comparisons, including the sole input load and RET.
   Each replacement feeds the next comparison, so order is observable. -/
def block (x : Int) : List Nat → Option Int
  | [0xc3] => some x
  | 0x48::0x3d::i::j::k::l::0x48::0xc7::0xc1::a::b::c::d::
      0x48::0x0f::cc::0xc1::tail => do
    let y ← cmov x (imm32 i j k l) x (imm32 a b c d) cc
    block y tail
  | _ => none

def launch (x : Int) : List Nat → Option Int
  | 0x48::0x8b::0x44::0x24::8::xs => block x xs
  | _ => none

theorem packed (x : Int) :
    launch x (selectBody "packed") =
      let y := if x = 7 then 5 else x
      let z := if y = 5 then 3 else y
      some (if z = 3 then 42 else z) := by rfl

#print axioms packed
#print axioms signed
#print axioms inverted
#print axioms node
end Select
