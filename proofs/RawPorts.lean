import Lean

/- Read the complete two function bodies from each ELF, starting at the
   first byte after the program headers. The Linux loader, entry stub, ABI
   and register instruction meanings are assumptions of this model. -/
open Lean Elab Term

elab "rawBodies " path:str " machine " machine:num " entry " entry:num : term => do
  let file ← IO.FS.readBinFile path.getString
  let bytes := file.data.toList.map UInt8.toNat
  if bytes.length < entry.getNat + 8 || bytes.take 6 != [127, 69, 76, 70, 2, 1] then
    throwError "expected a complete little-endian ELF64 image"
  let word := fun (offset size : Nat) =>
    ((bytes.drop offset).take size).foldr (fun b n => b + 256 * n) 0
  if word 18 2 != machine.getNat || word 24 8 != entry.getNat then
    throwError "unexpected machine or entry point"
  return toExpr ((bytes.drop 176).take (entry.getNat - 176))

namespace RawPorts
abbrev Bytes := List Nat
def x86 : Bytes := rawBodies "build/raw-x86_64" machine 62 entry 235
def arm : Bytes := rawBodies "build/raw-aarch64" machine 183 entry 284

inductive Op where
  | double | increment | decrement | negate
  deriving DecidableEq

def signed (x : Int) : Int :=
  (x + 9223372036854775808) % 18446744073709551616 - 9223372036854775808

def applyOp (x : Int) : Op → Int
  | .double => signed (x+x)
  | .increment => signed (x+1)
  | .decrement => signed (x-1)
  | .negate => signed (-x)

def decodeX : Bytes → Option Op
  | [0x48, 0x01, 0xc0] => some .double
  | [0x48, 0xff, 0xc0] => some .increment
  | [0x48, 0xff, 0xc8] => some .decrement
  | [0x48, 0xf7, 0xd8] => some .negate
  | _ => none

def decodeA : Bytes → Option Op
  | [0, 0, 0, 0x8b] => some .double
  | [0, 4, 0, 0x91] => some .increment
  | [0, 4, 0, 0xd1] => some .decrement
  | [0xe0, 3, 0, 0xcb] => some .negate
  | _ => none

structure Layout where
  loadArg : Bytes
  ret : Bytes
  invoke : Bytes
  metadata : Bytes
  width : Nat
  decode : Bytes → Option Op

/- Both prologues load the sole argument at frame offset 16. The middle
   block saves the argument, calls the first function and drops its slot.
   x86 call displacement is -47 from the next PC. ARM BL is -19 words
   from the call PC. The ARM trailer is the arity and main offset. -/
def xLayout : Layout where
  loadArg := [0x55,0x48,0x89,0xe5,0x48,0x81,0xec,0,0,0,0,0x48,0x8b,0x85,16,0,0,0]
  ret := [0xc9,0xc3]
  invoke := [0x50,0xe8,0xd1,0xff,0xff,0xff,0x48,0x81,0xc4,8,0,0,0]
  metadata := []
  width := 3
  decode := decodeX

def aLayout : Layout where
  loadArg := [0x9d,0x7b,0xbf,0xa9,0xfd,3,0x1c,0xaa,2,0,0x80,0xd2,0x9c,15,2,0xcb,
              0x42,0,0x80,0xd2,0xa2,15,2,0x8b,0x40,0,0x40,0xf9]
  ret := [0xfc,3,0x1d,0xaa,0x9d,0x7b,0xc1,0xa8,0xc0,3,0x5f,0xd6]
  invoke := [0x80,0x8f,0x1f,0xf8,0xed,0xff,0xff,0x97,0x9c,0x23,0,0x91]
  metadata := [1,0,0,0,220,0,0,0]
  width := 4
  decode := decodeA

def decodePair (l : Layout) (code : Bytes) : Option (Op × Op) := do
  let first := (code.drop l.loadArg.length).take l.width
  let beforeSecond := l.loadArg ++ first ++ l.ret ++ l.loadArg ++ l.invoke
  let second := (code.drop beforeSecond.length).take l.width
  guard (code == beforeSecond ++ second ++ l.ret ++ l.metadata)
  return (← l.decode first, ← l.decode second)

set_option maxRecDepth 4096 in
theorem ports :
    decodePair xLayout x86 = some (.double, .increment) ∧
    decodePair aLayout arm = some (.double, .increment) := by
  decide

def run (layout : Layout) (code : Bytes) (x : Int) : Option Int :=
  (decodePair layout code).map fun (f,g) => applyOp (applyOp x f) g

def spec (x : Int) : Int :=
  if x < -4611686018427387904 then 2*x + 18446744073709551616 + 1
  else if x < 4611686018427387904 then 2*x + 1
  else 2*x - 18446744073709551616 + 1

theorem correct (x : Int) (lo : -9223372036854775808 ≤ x) (hi : x < 9223372036854775808) :
    run xLayout x86 x = some (spec x) ∧ run aLayout arm x = some (spec x) ∧
    spec x % 2 ≠ 0 ∧ -9223372036854775808 ≤ spec x ∧ spec x < 9223372036854775808 := by
  unfold run
  rw [ports.1, ports.2]
  simp only [Option.map_some, applyOp, Option.some.injEq, spec, signed]
  by_cases h : x < -4611686018427387904
  · simp only [ite_eq_left h]
    omega
  · simp only [ite_eq_right h]
    by_cases k : x < 4611686018427387904
    · simp only [ite_eq_left k]
      omega
    · simp only [ite_eq_right k]
      omega

#print axioms ports
#print axioms correct

/- Four single-instruction functions with i32 inputs followed by an
   identity entry point. Check the complete frames and ARM trailer. -/
def checkedX : Bytes := rawBodies "build/checked-x86_64" machine 62 entry 274
def checkedA : Bytes := rawBodies "build/checked-aarch64" machine 183 entry 400

def decodeChecked (l : Layout) (code trailer : Bytes) : Nat → Option (List Op)
  | 0 => do
    guard (code == trailer)
    return []
  | n+1 => do
    let op := (code.drop l.loadArg.length).take l.width
    let frame := l.loadArg ++ op ++ l.ret
    guard (code.take frame.length == frame)
    return (← l.decode op) :: (← decodeChecked l (code.drop frame.length) trailer n)

def expected : List Op := [.increment, .decrement, .negate, .double]

set_option maxRecDepth 4096 in
theorem checkedPorts :
    decodeChecked xLayout checkedX [0x48,0x8b,0x44,0x24,8,0xc3] 4 = some expected ∧
    decodeChecked aLayout checkedA (aLayout.loadArg ++ aLayout.ret ++ [1,0,0,0,0x60,1,0,0]) 4 = some expected := by
  decide

def model (x : Int) : Op → Int
  | .increment => x+1
  | .decrement => x-1
  | .negate => 0-x
  | .double => x+x

theorem exactResult (x : Int) (op : Op)
    (lo : -9223372036854775808 ≤ model x op)
    (hi : model x op < 9223372036854775808) :
    applyOp x op = model x op := by
  cases op <;> simp only [model, applyOp, signed] at * <;> omega

#print axioms checkedPorts
#print axioms exactResult
end RawPorts
