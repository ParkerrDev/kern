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

-- A checked failure has no successor. On success expose every signed
-- register, including the untouched slots, after the in-place update.
def commit (r : Nat → Word) (dst : Nat) (z : Int) : Nat → Int :=
  fun i => if i = dst then z else (r i).toInt

theorem directCount (r : Nat → Word) (dst : Nat) (down take : Bool) :
    let d : Word := if take then 1 else 0
    (if down then sub (r dst) d else add (r dst) d).map (commit r dst) =
      if take then
        (checked (if down then (r dst).toInt - 1 else (r dst).toInt + 1)).map (commit r dst)
      else some (fun i => (r i).toInt) := by
  have unchanged : commit r dst (r dst).toInt = fun i => (r i).toInt := by
    funext i
    by_cases h : i = dst <;> simp [commit, h]
  cases down <;> simp only [Bool.false_eq_true, ite_false, ite_true, countUp, countDown] <;>
    cases take <;> simp [unchanged]

-- A false condition cannot trap, even when x is the minimum word.
-- On the true edge complementing before the checked subtraction
-- makes its overflow test coincide with that of signed negation.
theorem conditionalNegate (x : Word) (take : Bool) :
    let mask : Word := -(if take then 1 else 0)
    sub (x ^^^ mask) mask =
      if take then checked (-x.toInt) else some x.toInt := by
  dsimp
  rw [checkedSub]
  cases take
  · change checked ((x ^^^ 0#64).toInt - 0) = some x.toInt
    rw [BitVec.xor_zero, Int.sub_zero, fits]
  · change checked ((x ^^^ BitVec.allOnes 64).toInt - (-1)) = checked (-x.toInt)
    rw [BitVec.xor_allOnes]
    have h := BitVec.isLt x
    congr 1
    simp only [BitVec.toInt_eq_toNat_cond, BitVec.toNat_not]
    split <;> split <;> omega

def setLow (rhs : Word) (take : Bool) : Word :=
  BitVec.ofNat 64 (rhs.toNat / 256 * 256 + if take then 1 else 0)

theorem byteCount (r : Nat → Word) (dst : Nat) (rhs : Word) (h : rhs.toNat < 256)
    (down take : Bool) :
    let d := setLow rhs take
    (if down then sub (r dst) d else add (r dst) d).map (commit r dst) =
      if take then
        (checked (if down then (r dst).toInt - 1 else (r dst).toInt + 1)).map (commit r dst)
      else some (fun i => (r i).toInt) := by
  have zero : rhs.toNat / 256 = 0 := Nat.div_eq_of_lt h
  have step : setLow rhs take = if take then 1 else 0 := by
    unfold setLow
    rw [zero, Nat.zero_mul, Nat.zero_add]
    cases take <;> rfl
  dsimp only
  rw [step]
  exact directCount r dst down take

end LoopRegisters
