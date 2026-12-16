import Init

namespace CheckedChoice

-- A matched expression has a fixed register source followed by a list
-- of deterministic checked steps. Absence denotes the original trap.
inductive Step where
  | offset (k : Int)
  | load (capacity : Nat) (buffer : Nat → Int)

def step (x : Int) : Step → Option Int
  | .offset k => if -(2^63) ≤ x + k ∧ x + k < 2^63 then some (x + k) else none
  | .load n mem => if 0 ≤ x ∧ x < n then some (mem x.toNat) else none

def eval (x : Int) : List Step → Option Int
  | [] => some x
  | op :: rest => (step x op).bind (fun y => eval y rest)

-- Both observations precede the only write. The first trap is retained,
-- and successful computation has the same result on the selected edge.
theorem reuse (ops : List Step) (source old : Int) (take : Int → Int → Bool) :
    ((eval source ops).bind fun v =>
      if take v old then eval source ops else some old) =
    ((eval source ops).map fun v => if take v old then v else old) := by
  cases h : eval source ops with
  | none => rfl
  | some v => cases ht : take v old <;> simp [ht]

theorem lower (x y : Int) :
    (if x < y then x else y) = min x y ∧
    (if x ≤ y then x else y) = min x y := by omega

theorem upper (x y : Int) :
    (if x > y then x else y) = max x y ∧
    (if x ≥ y then x else y) = max x y := by omega

-- A signed imm8 may be added or subtracted, so the effective offset
-- includes positive 128. The read guard compares an unsigned word.
theorem offsetGuard (x k : Int) (n : Nat)
    (base : -(2^63) ≤ x ∧ x < 2^63) (offset : -128 ≤ k ∧ k ≤ 128)
    (limit : n ≤ 2^29) :
    ((x+k) % 2^64 < (n:Int)) ↔
    (-(2^63) ≤ x+k ∧ x+k < 2^63) ∧ (0 ≤ x+k ∧ x+k < (n:Int)) := by
  omega

-- A prior successful index check rules out negative overflow.
-- Without that fact the sum of two minimum words wraps to zero.
theorem pairGuard (x k : Int) (n : Nat)
    (base : -(2^63) ≤ x ∧ x < 2^63) (other : -(2^63) ≤ k ∧ k < 2^63)
    (known : 0 ≤ x ∨ 0 ≤ k)
    (limit : n ≤ 2^29) :
    ((x+k) % 2^64 < (n:Int)) ↔
    (-(2^63) ≤ x+k ∧ x+k < 2^63) ∧ (0 ≤ x+k ∧ x+k < (n:Int)) := by
  omega

theorem guardedRead (x k : Int) (n : Nat) (mem : Nat → Int) (rest : List Step)
    (guard : ((x+k) % 2^64 < (n:Int)) ↔
      (-(2^63) ≤ x+k ∧ x+k < 2^63) ∧ (0 ≤ x+k ∧ x+k < (n:Int))) :
    eval x (.offset k :: .load n mem :: rest) =
    if (x+k) % 2^64 < (n:Int) then eval (mem ((x+k) % 2^64).toNat) rest
    else none := by
  simp only [guard]
  simp only [eval, step]
  split
  · simp only [Option.bind_some]
    split
    · have eq : (x+k) % 2^64 = x+k := by omega
      rw [ite_eq_left (by omega), eq]
      rfl
    · rw [ite_eq_right (by omega)]
      rfl
  · rw [ite_eq_right (by omega)]
    rfl

-- Only the final offset is folded into the check. The caller must
-- first evaluate the complete base, including any trapping operations.
theorem checkedRead (x k : Int) (n : Nat) (mem : Nat → Int) (rest : List Step)
    (base : -(2^63) ≤ x ∧ x < 2^63) (offset : -128 ≤ k ∧ k ≤ 128)
    (limit : n ≤ 2^29) :
    eval x (.offset k :: .load n mem :: rest) =
    if (x+k) % 2^64 < (n:Int) then eval (mem ((x+k) % 2^64).toNat) rest
    else none := by
  exact guardedRead x k n mem rest (offsetGuard x k n base offset limit)

theorem pairRead (x k : Int) (n : Nat) (mem : Nat → Int) (rest : List Step)
    (base : -(2^63) ≤ x ∧ x < 2^63) (other : -(2^63) ≤ k ∧ k < 2^63)
    (known : 0 ≤ x ∨ 0 ≤ k)
    (limit : n ≤ 2^29) :
    eval x (.offset k :: .load n mem :: rest) =
    if (x+k) % 2^64 < (n:Int) then eval (mem ((x+k) % 2^64).toNat) rest
    else none := by
  exact guardedRead x k n mem rest (pairGuard x k n base other known limit)

-- Only entry facts on untouched slots survive a one-write conditional.
-- Neither evaluation of the condition nor a successful RHS rebinds
-- another caller local. On failure there is no successor.
def after (locals : Nat → Int) (dest : Nat) (value : Int) (take : Bool) (i : Nat) :=
  if take && i == dest then value else locals i

theorem entryBound (locals : Nat → Int) (dest i : Nat) (value : Int) (take : Bool)
    (n m : Nat) (different : i ≠ dest) (wide : n ≤ m)
    (bound : 0 ≤ locals i ∧ locals i < (n : Int)) :
    0 ≤ after locals dest value take i ∧ after locals dest value take i < (m : Int) := by
  simp [after, different]
  omega

-- The optimized x86 index path uses a one-based slot. The high bit
-- goes into REX.B for the comparison and REX.X for the SIB index.
def indexReg (s : Nat) : Nat :=
  match s with
  | 1 => 8 | 2 => 9 | 3 => 10 | 4 => 11 | 5 => 7
  | 6 => 6 | 7 => 3 | 8 => 12 | 9 => 13 | 10 => 14
  | _ => 0

def allowedIndex (reg : Nat) : Prop :=
  reg = 3 ∨ reg = 6 ∨ reg = 7 ∨ (8 ≤ reg ∧ reg ≤ 14)

theorem indexEncoding (s : Nat) (slot : 1 ≤ s ∧ s ≤ 10) :
    let reg := indexReg s
    let high := if s ≤ 4 ∨ 7 < s then 1 else 0
    let low := reg % 8
    allowedIndex reg ∧ high * 8 + low = reg ∧ (high = 0 → low ≠ 4) := by
  unfold allowedIndex indexReg
  split <;> subst_vars <;> simp_all <;> omega

theorem indexSource (high low : Nat) (rex : high ≤ 1) (bits : low < 8) :
    (if high = 1 then low < 7 else low = 3 ∨ 6 ≤ low) ↔
    allowedIndex (high * 8 + low) := by
  unfold allowedIndex
  split <;> omega

-- A successful guard applies to the exact same signed value, regardless
-- of the register carrying it. The second array may have a wider bound.
theorem widerRead (x : Int) (n m : Nat) (mem : Nat → Int) (rest : List Step)
    (guard : 0 ≤ x ∧ x < (n : Int)) (wider : n ≤ m) :
    eval x (.load m mem :: rest) = eval (mem x.toNat) rest := by
  have ok : 0 ≤ x ∧ x < (m : Int) := by omega
  simp [eval, step, ok]

-- The direct comparison reads r/m minus reg. The conditional move
-- reads r/m and writes reg. Both instructions use these same fields.
theorem compareFields (src dst : Nat) (hs : src < 16) (hd : dst < 16) :
    let rex := 4 * (dst / 8) + src / 8
    let fields := 8 * (dst % 8) + src % 8
    rex < 8 ∧ fields < 64 ∧ rex % 2 * 8 + fields % 8 = src ∧ rex / 4 * 8 + fields / 8 = dst := by
  dsimp
  omega

-- A still-live bound makes the signed offset exact before the outer operation.
theorem liveOffset (i k : Int) (n : Nat) (guard : 0 ≤ i ∧ i < (n:Int))
    (limit : n ≤ 2^29) (offset : -128 ≤ k ∧ k ≤ 127) :
    -(2^63) ≤ i+k ∧ i+k < 2^63 := by
  omega

-- The checked byte operand can be written directly into the second
-- register. On failure no equality result reaches the continuation.
def equality (different : Bool) (left right : Int) : Bool :=
  if different then decide (left ≠ right) else decide (left = right)

theorem byteOperand (left index : Int) (n : Nat) (mem : Nat → UInt8)
    (different : Bool) :
    ((step index (.load n (fun j => (mem j).toNat))).map
      (fun right => equality different left right)) =
    if 0 ≤ index ∧ index < (n : Int) then
      some (equality different left (mem index.toNat).toNat)
    else none := by
  simp only [step]
  split <;> rfl

-- Removing the push shortens the prefix by one byte. The backward
-- failure displacement increases by one and still names the same stub.
theorem byteTrap (start disp : Int) (back : disp < 0) (fits : -(2^31) ≤ disp) :
    start + 13 + (disp + 1) = start + 14 + disp ∧
    -(2^31) ≤ disp + 1 ∧ disp + 1 < 2^31 := by omega

end CheckedChoice
