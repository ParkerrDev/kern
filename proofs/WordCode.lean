import Lean
import WordProof

/- Independently reconstruct the complete three-argument leaf frames
   from the expressions in WordProof. The loader, stubs, register and
   memory semantics of the individual instructions are assumed. -/
open Lean Elab Term Kern.WordProof

elab "wordBody " path:str " machine " machine:num : term => do
  let file ← IO.FS.readBinFile path.getString
  let bytes := file.data.toList.map UInt8.toNat
  let word := fun (offset size : Nat) =>
    ((bytes.drop offset).take size).foldr (fun b n => b + 256 * n) 0
  let entry := word 24 8
  if bytes.take 6 != [127, 69, 76, 70, 2, 1] || word 18 2 != machine.getNat ||
      entry < 176 || entry + 8 > bytes.length then
    throwError "expected a Kern ELF64 image with a complete function"
  return toExpr ((bytes.drop 176).take (entry - 176))

namespace Kern.WordCode
abbrev Bytes := List Nat

def le (w : Nat) : Bytes := (List.range 4).map fun i => (w / 256^i) % 256

structure Layout where
  enter : Bytes
  load : Fin 3 → Bytes
  save : Bytes
  swap : Bytes
  band : Bytes
  bor : Bytes
  bxor : Bytes
  bnot : Bytes
  leave : Bytes

def x86 : Layout where
  enter := [0x55,0x48,0x89,0xe5,0x48,0x81,0xec,0,0,0,0]
  load i := [0x48,0x8b,0x85,32-8*i.val,0,0,0]
  save := [0x50]
  swap := [0x48,0x89,0xc1,0x58]
  band := [0x48,0x21,0xc8]
  bor := [0x48,0x09,0xc8]
  bxor := [0x48,0x31,0xc8]
  bnot := [0x48,0xf7,0xd0]
  leave := [0xc9,0xc3]

def arm : Layout where
  enter := le 0xa9bf7b9d ++ le 0xaa1c03fd ++ le 0xd2800002 ++ le 0xcb020f9c
  load i := le (0xd2800002 + (4-i.val)*32) ++ le 0x8b020fa2 ++ le 0xf9400040
  save := le 0xf81f8f80
  swap := le 0xaa0003e1 ++ le 0xf8408780
  band := le 0x8a010000
  bor := le 0xaa010000
  bxor := le 0xca010000
  bnot := le 0xaa2003e0
  leave := le 0xaa1d03fc ++ le 0xa8c17b9d ++ le 0xd65f03c0 ++ le 3 ++ le 176

def expr (l : Layout) : Term 3 → Option Bytes
  | .arg i => some (l.load i)
  | .lit _ => none
  | .band a b => do return (← expr l a) ++ l.save ++ (← expr l b) ++ l.swap ++ l.band
  | .bor a b => do return (← expr l a) ++ l.save ++ (← expr l b) ++ l.swap ++ l.bor
  | .bxor a b => do return (← expr l a) ++ l.save ++ (← expr l b) ++ l.swap ++ l.bxor
  | .bnot a => do return (← expr l a) ++ l.bnot

def frame (l : Layout) (t : Term 3) : Option Bytes := do
  return l.enter ++ (← expr l t) ++ l.leave

set_option maxRecDepth 4096 in
theorem images :
    frame x86 vote = some (wordBody "vote-bits-x86_64" machine 62) ∧
    frame arm vote = some (wordBody "vote-bits-aarch64" machine 183) ∧
    frame x86 mask = some (wordBody "mask-x86_64" machine 62) ∧
    frame arm mask = some (wordBody "mask-aarch64" machine 183) := by
  decide +kernel

end Kern.WordCode
#print axioms Kern.WordCode.images
