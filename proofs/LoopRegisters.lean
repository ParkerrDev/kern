import Init

namespace LoopRegisters

abbrev Word := BitVec 64
def checked (z : Int) : Option Int :=
  if -(2^63) ≤ z ∧ z < 2^63 then some z else none

def add (x d : Word) : Option Int :=
  if x.saddOverflow d then none else some (x+d).toInt

def sub (x d : Word) : Option Int :=
  if x.ssubOverflow d then none else some (x-d).toInt

theorem checkedAdd (x d : Word) : add x d = checked (x.toInt+d.toInt) := by
  unfold add checked
  split
  next h =>
    simp [BitVec.saddOverflow] at h
    rw [ite_eq_right (by omega)]
  next h =>
    rw [BitVec.toInt_add_of_not_saddOverflow h]
    simp [BitVec.saddOverflow] at h
    rw [ite_eq_left (by omega)]

theorem checkedSub (x d : Word) : sub x d = checked (x.toInt-d.toInt) := by
  unfold sub checked
  split
  next h =>
    simp [BitVec.ssubOverflow] at h
    rw [ite_eq_right (by omega)]
  next h =>
    rw [BitVec.toInt_sub_of_not_ssubOverflow h]
    simp [BitVec.ssubOverflow] at h
    rw [ite_eq_left (by omega)]

theorem fits (x : Word) : checked x.toInt = some x.toInt := by
  exact ite_eq_left ⟨BitVec.le_toInt x, BitVec.toInt_lt⟩

theorem countUp (x : Word) (p : Bool) :
    add x (if p then 1 else 0) = if p then checked (x.toInt+1) else some x.toInt := by
  rw [checkedAdd]
  cases p
  · change checked (x.toInt + 0) = _
    rw [Int.add_zero, fits]
    rfl
  · rfl

theorem countDown (x : Word) (p : Bool) :
    sub x (if p then 1 else 0) = if p then checked (x.toInt-1) else some x.toInt := by
  rw [checkedSub]
  cases p
  · change checked (x.toInt - 0) = _
    rw [Int.sub_zero, fits]
    rfl
  · rfl

theorem negatedCount (x : Word) (p : Bool) :
    add x (if p then -1 else 0) = sub x (if p then 1 else 0) := by
  rw [checkedAdd, checkedSub]
  cases p
  · change checked (x.toInt + 0) = checked (x.toInt - 0)
    rw [Int.add_zero, Int.sub_zero]
  · change checked (x.toInt + -1) = checked (x.toInt - 1)
    rw [Int.sub_eq_add_neg]

-- The unselected bit-vector sum is allowed to wrap. If selected, the
-- original strict inequality guarantees the mathematical result fits.
theorem lower (x y : Word) :
    some (if x.toInt < y.toInt then x+1 else y).toInt =
      if x.toInt < y.toInt then checked (x.toInt+1) else some y.toInt := by
  by_cases h : x.toInt < y.toInt
  · have hi : y.toInt < 2^63 := BitVec.toInt_lt
    have lo : -(2^63) ≤ x.toInt := BitVec.le_toInt x
    have no : ¬ x.saddOverflow 1 := by
      simp [BitVec.saddOverflow]
      omega
    rw [ite_eq_left h, ite_eq_left h, BitVec.toInt_add_of_not_saddOverflow no]
    exact (ite_eq_left (by omega : -(2^63) ≤ x.toInt+1 ∧ x.toInt+1 < 2^63)).symm
  · rw [ite_eq_right h, ite_eq_right h]

theorem upper (x y : Word) :
    some (if x.toInt > y.toInt then x-1 else y).toInt =
      if x.toInt > y.toInt then checked (x.toInt-1) else some y.toInt := by
  by_cases h : x.toInt > y.toInt
  · have hi : x.toInt < 2^63 := BitVec.toInt_lt
    have lo : -(2^63) ≤ y.toInt := BitVec.le_toInt y
    have no : ¬ x.ssubOverflow 1 := by
      simp [BitVec.ssubOverflow]
      omega
    rw [ite_eq_left h, ite_eq_left h, BitVec.toInt_sub_of_not_ssubOverflow no]
    exact (ite_eq_left (by omega : -(2^63) ≤ x.toInt-1 ∧ x.toInt-1 < 2^63)).symm
  · rw [ite_eq_right h, ite_eq_right h]

def agrees (frame registers : Nat → Word) : Prop :=
  ∀ i, i < 6 → registers i = frame i

def write (f : Nat → Word) (slot : Nat) (v : Word) : Nat → Word :=
  fun i => if i = slot then v else f i

theorem writeThrough (f r : Nat → Word) (h : agrees f r) (slot : Nat) (v : Word) :
    agrees (write f slot v) (if slot < 6 then write r slot v else r) := by
  intro i hi
  by_cases eq : i = slot
  · subst i
    simp [hi, write]
  · split <;> simp [write, eq, h i hi]

end LoopRegisters
