import Std

namespace ByteOffset

abbrev fits (v : Int) := -(2^63) ≤ v ∧ v < 2^63

-- The signed imm8 is sign-extended before all three operations.
theorem narrow {b c : Int} (byte : 0 ≤ b ∧ b ≤ 255) (imm : -128 ≤ c ∧ c ≤ 127) :
    fits (b+c) ∧ fits (b-c) ∧ fits (b*c) := by
  have lo := Int.mul_le_mul_of_nonneg_left imm.1 byte.1
  have hi := Int.mul_le_mul_of_nonneg_left imm.2 byte.1
  unfold fits
  omega

-- Removing the push moves the end of the bounds branch one byte
-- earlier. The emitter's in-image relative displacement is negative.
theorem relocate (pc disp : Int) (back : -(2^31) ≤ disp ∧ disp < 0) :
    pc - 1 + (disp + 1) = pc + disp ∧ -(2^31) ≤ disp + 1 ∧ disp + 1 < 2^31 := by
  omega

def checked (v : Int) : Option Int := if fits v then some v else none

-- The input is the outcome of the checked byte read. The surrounding
-- expression still observes failure of either operand and of its own op.
theorem paired (lhs rhs : Option Int) (op : Int → Int → Option Int)
    (delta : Int → Int) (safe : ∀ b ∈ rhs, fits (delta b)) :
    (lhs.bind fun x => rhs.bind fun b => (checked (delta b)).bind (op x)) =
    (lhs.bind fun x => rhs.bind fun b => op x (delta b)) := by
  cases lhs with
  | none => rfl
  | some x =>
    cases rhs with
    | none => rfl
    | some b =>
      change (checked (delta b)).bind (op x) = op x (delta b)
      rw [checked, ite_eq_left (safe b rfl)]
      rfl

/- A frame index cannot change during a checked read followed by
   immediate arithmetic. Model the distinct failures before the store. -/
inductive Result where
  | bounds
  | overflow
  | store (index value : Int)

def update (cap i : Int) (load : Int → Int) (op : Int → Int)
    (recheck : Bool) : Result :=
  if 0 ≤ i ∧ i < cap then
    match checked (op (load i)) with
    | none => .overflow
    | some v =>
      if recheck then
        if 0 ≤ i ∧ i < cap then .store i v else .bounds
      else .store i v
  else .bounds

theorem reuse (cap i : Int) (load op : Int → Int) :
    update cap i load op true = update cap i load op false := by
  unfold update
  split
  · cases checked (op (load i)) <;> rfl
  · rfl

/-- The longer compare takes exactly the byte freed by dropping PUSH.
    Both signed 32-bit displacements and the bounds target are unchanged. -/
theorem frameOffset (pc disp : Int) :
    pc + 1 + 7 + 6 + 6 + disp = pc + 7 + 7 + 6 + disp := by omega

/-- Evaluate the checked index read with the first operand in a
    register instead of saving and restoring it on the private stack. -/
theorem framePair (left i cap : Int) (load : Int → Int) (stack : List Int) :
    (if 0 ≤ i ∧ i < cap then
       some (load i, left :: stack)
     else none).map (fun (r, s) => (s.head?, r, s.tail)) =
    (if 0 ≤ i ∧ i < cap then some (some left, load i, stack) else none) := by
  split <;> rfl

-- A byte subscript is evaluated once. The result of an effectful right
-- operand includes its trace and either a word or an early failure.
-- A later mutation of the byte source cannot change the saved index.
def tableStore (index : Option (Fin 256)) (limit : Nat)
    (rhs : Fin 256 → List Int × Option Int) (guard : Bool) :
    List Int × Option (Nat × Int) :=
  match index with
  | none => ([], none)
  | some byte =>
    let (trace, value) := rhs byte
    (trace, value.bind fun v =>
      if guard && decide (limit ≤ byte.val) then none else some (byte.val, v))

theorem savedByte (index : Option (Fin 256)) (limit : Nat)
    (rhs : Fin 256 → List Int × Option Int) (full : 256 ≤ limit) :
    tableStore index limit rhs true = tableStore index limit rhs false := by
  cases index with
  | none => rfl
  | some b =>
    have below : ¬ limit ≤ b.val := by omega
    simp [tableStore, below]

theorem byteLookup (index : Option (Fin 256)) (limit : Nat) (load : Nat → Int)
    (full : 256 ≤ limit) :
    index.bind (fun b => if b.val < limit then some (load b.val) else none) =
      index.map (fun b => load b.val) := by
  cases index with
  | none => rfl
  | some b =>
    have below : b.val < limit := by omega
    simp [below]

-- The byte guard moves back four bytes and the terminal overflow branch
-- moves back eight. Both still name the same fault handler.
theorem moveExit (pc disp removed : Int) (back : -(2^31) ≤ disp ∧ disp < 0)
    (size : removed = 4 ∨ removed = 8) :
    pc - removed + (disp + removed) = pc + disp ∧
    -(2^31) ≤ disp + removed ∧ disp + removed < 2^31 := by
  omega

end ByteOffset
