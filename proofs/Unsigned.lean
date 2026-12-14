import Init

namespace Unsigned

abbrev Word := BitVec 64
abbrev modulus : Nat := 2^64

def checked (n : Nat) : Option Nat :=
  if n < modulus then some n else none

theorem addition (x y : Word) :
    (if x.uaddOverflow y then none else some (x+y).toNat) =
      checked (x.toNat+y.toNat) := by
  unfold checked modulus
  split
  next h =>
    simp [BitVec.uaddOverflow] at h
    rw [ite_eq_right (by omega)]
  next h =>
    rw [BitVec.toNat_add_of_not_uaddOverflow h]
    simp [BitVec.uaddOverflow] at h
    rw [ite_eq_left (by omega)]

theorem subtraction (x y : Word) :
    (if x.usubOverflow y then none else some (x-y).toNat) =
      if x.toNat < y.toNat then none else some (x.toNat-y.toNat) := by
  split
  next h =>
    simp [BitVec.usubOverflow] at h
    rw [ite_eq_left h]
  next h =>
    rw [BitVec.toNat_sub_of_not_usubOverflow h]
    simp [BitVec.usubOverflow] at h
    rw [ite_eq_right (by omega)]

theorem multiplication (x y : Word) :
    (if x.toNat*y.toNat / modulus = 0 then some (x*y).toNat else none) =
      checked (x.toNat*y.toNat) := by
  unfold checked
  simp only [Nat.div_eq_zero_iff, or_iff_right (by decide : modulus ≠ 0)]
  split
  next h => rw [BitVec.toNat_mul, Nat.mod_eq_of_lt h]
  next => rfl

theorem division (x y : Word) :
    (if y = 0 then none else some ((x/y).toNat, (x%y).toNat)) =
      if y.toNat = 0 then none else some (x.toNat/y.toNat, x.toNat%y.toNat) := by
  have zero : y = 0 ↔ y.toNat = 0 := by
    constructor
    · intro h
      rw [h]
      rfl
    · intro h
      exact BitVec.eq_of_toNat_eq h
  simp only [BitVec.toNat_udiv, BitVec.toNat_umod, zero]

theorem modular (x y : Word) :
    (x+y).toNat = (x.toNat+y.toNat)%modulus ∧
    (x-y).toNat = (modulus-y.toNat+x.toNat)%modulus ∧
    (x*y).toNat = (x.toNat*y.toNat)%modulus :=
  ⟨BitVec.toNat_add _ _, BitVec.toNat_sub _ _, BitVec.toNat_mul _ _⟩

theorem masks (x y : Word) :
    (x &&& y).toNat = x.toNat &&& y.toNat ∧
    (x ||| y).toNat = x.toNat ||| y.toNat ∧
    (x ^^^ y).toNat = x.toNat ^^^ y.toNat ∧
    (~~~x).toNat = modulus - 1 - x.toNat :=
  ⟨BitVec.toNat_and _ _, BitVec.toNat_or _ _, BitVec.toNat_xor _ _, BitVec.toNat_not⟩

theorem order (x y : Word) : x < y ↔ x.toNat < y.toNat := BitVec.lt_def

theorem conversion (x : Word) :
    (x.toNat < 2^63 ↔ 0 ≤ x.toInt) ∧
    (x.toNat < 2^63 ↔ x.toInt = ↑x.toNat) := by
  have := x.isLt
  rw [BitVec.toInt_eq_toNat_cond]
  split <;> omega

theorem count (k : Word) : k.toNat < 64 ↔ 0 ≤ k.toInt ∧ k.toInt < 64 := by
  have := k.isLt
  rw [BitVec.toInt_eq_toNat_cond]
  split <;> omega

theorem logical (x : Word) (n : Nat) :
    (x >>> n).toNat = x.toNat / 2^n := by
  rw [BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]

theorem left (x : Word) (n : Nat) :
    (if (x <<< n) >>> n = x then some (x <<< n).toNat else none) =
      checked (x.toNat * 2^n) := by
  have pos : 0 < 2^n := Nat.two_pow_pos _
  have exactShift : (x <<< n).toNat = (x.toNat * 2^n) % modulus := by
    rw [BitVec.toNat_shiftLeft, Nat.shiftLeft_eq]
  have undo : (x <<< n) >>> n = x ↔ x.toNat * 2^n < modulus := by
    constructor
    · intro h
      have eq := congrArg BitVec.toNat h
      rw [logical] at eq
      have le := Nat.div_mul_le_self (x <<< n).toNat (2^n)
      rw [eq] at le
      exact Nat.lt_of_le_of_lt le (x <<< n).isLt
    · intro h
      apply BitVec.eq_of_toNat_eq
      rw [logical, exactShift, Nat.mod_eq_of_lt h, Nat.mul_div_cancel _ pos]
  unfold checked
  simp only [undo]
  split
  next h => rw [exactShift, Nat.mod_eq_of_lt h]
  next => rfl

theorem slice (offset : Word) (capacity : Nat) :
    offset.toNat < capacity - 7 ↔ offset.toNat + 8 ≤ capacity := by
  omega

end Unsigned
