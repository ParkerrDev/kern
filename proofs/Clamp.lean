import Lean

/- Read the actual function bytes from the current build as a closed term.
The model below decodes only the straight-line instruction groups, forward
branches and argument offsets used by clamp. Unknown forms fail closed. -/
open Lean Elab Term

elab "compiledClamp" : term => do
  let file ← IO.FS.readBinFile "build/clamp"
  let code := file.extract 176 253
  if code.size != 77 then throwError "missing clamp function"
  return toExpr (code.data.toList.map UInt8.toNat)

namespace Clamp

def code : List Nat := compiledClamp

structure Args where
  x : Int
  lo : Int
  hi : Int

def load (p : Args) : Nat → Option Int
  | 32 => some p.x
  | 24 => some p.lo
  | 16 => some p.hi
  | _ => none

/- The outer comparison group saves the left operand, loads a second parameter,
restores the left operand, does a signed comparison and jumps on false.
A saved operand cannot survive the group. Branch offsets count bytes. -/
def run (p : Args) : Nat → List Nat → Int → Option Int
  | 0, _, _ => none
  | k+1, 0x55::0x48::0x89::0xe5::0x48::0x81::0xec::0::0::0::0::xs, a =>
      run p k xs a
  | k+1, 0x48::0x8b::0x85::d::0::0::0::xs, _ =>
      (load p d).bind (run p k xs)
  | k+1, 0x50::0x48::0x8b::0x85::d::0::0::0::0x48::0x89::0xc1::0x58::
      0x48::0x39::0xc8::0x0f::cc::0xc0::0x0f::0xb6::0xc0::0x48::0x85::0xc0::
      0x0f::0x84::n::0::0::0::xs, a => do
      let b ← load p d
      let yes ← match cc with
        | 0x9c => some (decide (a < b))
        | 0x9f => some (decide (a > b))
        | _ => none
      if yes then run p k xs 1 else run p k (xs.drop n) 0
  | k+1, 0x48::0x8b::0x45::x::0x48::0x8b::0x4d::y::0x48::0x39::0xc8::
      0x48::0x0f::cc::0xc1::xs, _ => do
      let lhs ← load p x
      let rhs ← load p y
      let takeRight ← match cc with
        | 0x4f => some (decide (lhs > rhs))
        | 0x4e => some (decide (lhs ≤ rhs))
        | _ => none
      run p k xs (if takeRight then rhs else lhs)
  | k+1, 0xe9::n::0::0::0::xs, a => run p k (xs.drop n) a
  | _+1, [0xc9,0xc3], a => some a
  | _+1, _, _ => none

set_option maxRecDepth 4096
set_option maxHeartbeats 1600000

theorem result (p : Args) (initial : Int) :
    run p 10 code initial =
    some (if p.x < p.lo then p.lo else if p.x > p.hi then p.hi else p.x) := by
  by_cases h : p.x < p.lo
  · simp [run, code, load, h, bind, Option.bind]
  · by_cases g : p.x > p.hi <;> simp [run, code, load, h, g, bind, Option.bind]

theorem bounds (p : Args) (initial : Int) (ordered : p.lo ≤ p.hi) :
    ∃ y, run p 10 code initial = some y ∧ p.lo ≤ y ∧ y ≤ p.hi := by
  rw [result]
  refine ⟨_, rfl, ?_⟩
  split
  · omega
  · split <;> omega

end Clamp
