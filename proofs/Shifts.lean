import Init

namespace Shifts

abbrev Word := BitVec 64
def scale (n : Nat) : Int := ↑(2 ^ n : Nat)
def fits (z : Int) := -(2^63) ≤ z ∧ z < 2^63

theorem count (w : Word) : w.toNat < 64 ↔ 0 ≤ w.toInt ∧ w.toInt < 64 := by
  have := w.isLt
  rw [BitVec.toInt_eq_toNat_cond]
  split <;> omega

theorem arithmetic_right (x : Word) (n : Nat) :
    (x.sshiftRight n).toInt = x.toInt / scale n := by
  rw [BitVec.toInt_sshiftRight, Int.shiftRight_eq_div_pow]
  rfl

theorem logical_right (x : Word) (n : Nat) :
    (x >>> n).toNat = x.toNat / 2^n := by
  rw [BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]

theorem logical_signed (x : Word) (n : Nat) (pos : 0 < n) :
    (x >>> n).toInt = ↑(x.toNat / 2^n) := by
  rw [BitVec.toInt_ushiftRight_of_lt pos, Nat.shiftRight_eq_div_pow]

theorem product (x : Word) (n : Nat) :
    x <<< n = BitVec.ofInt 64 (x.toInt * scale n) := by
  rw [BitVec.shiftLeft_eq_mul_twoPow, BitVec.ofInt_mul, BitVec.ofInt_toInt]
  congr 1
  apply BitVec.eq_of_toNat_eq
  rw [scale, BitVec.ofInt_natCast]
  simp [BitVec.twoPow_eq, Nat.shiftLeft_eq]

/-- Even after truncation, all n low bits are zero. The signed value
    differs from the unsigned one by either zero or a multiple of 2^64. -/
theorem divides (x : Word) (n : Nat) (valid : n < 64) :
    scale n ∣ (x <<< n).toInt := by
  have modulus := Nat.pow_dvd_pow 2 (Nat.le_of_lt valid)
  have low : scale n ∣ (↑(x <<< n).toNat : Int) := by
    rw [scale, Int.ofNat_dvd, BitVec.toNat_shiftLeft, Nat.shiftLeft_eq]
    exact (Nat.dvd_mod_iff modulus).mpr (Nat.dvd_mul_left _ _)
  rw [BitVec.toInt_eq_toNat_cond]
  split
  · exact low
  · exact Int.dvd_sub low (Int.ofNat_dvd.mpr modulus)

theorem undo_exact (x : Word) (n : Nat) (valid : n < 64) :
    (x <<< n).sshiftRight n = x ↔ (x <<< n).toInt = x.toInt * scale n := by
  constructor
  · intro same
    rw [← Int.ediv_mul_cancel (divides x n valid), ← arithmetic_right, same]
  · intro exactValue
    apply BitVec.eq_of_toInt_eq
    rw [arithmetic_right, exactValue, Int.mul_ediv_cancel]
    exact Int.ofNat_ne_zero.mpr (Nat.ne_of_gt (Nat.two_pow_pos _))

theorem undo_iff_fits (x : Word) (n : Nat) (valid : n < 64) :
    (x <<< n).sshiftRight n = x ↔ fits (x.toInt * scale n) := by
  rw [undo_exact x n valid]
  constructor
  · intro same
    rw [← same]
    exact ⟨BitVec.le_toInt _, BitVec.toInt_lt⟩
  · intro inRange
    rw [product]
    exact BitVec.toInt_ofInt_eq_self (by decide) inRange.1 inRange.2

def checked (x amount : Word) : Option Word :=
  let n := amount.toNat
  if n < 64 then
    let result := x <<< n
    if result.sshiftRight n = x then some result else none
  else none

theorem checked_iff (x amount result : Word) :
    checked x amount = some result ↔
      (0 ≤ amount.toInt ∧ amount.toInt < 64) ∧
      fits (x.toInt * scale amount.toNat) ∧ result.toInt = x.toInt * scale amount.toNat := by
  rw [← count]
  by_cases valid : amount.toNat < 64
  · simp only [checked, valid, ite_true, true_and]
    split
    · rename_i pass
      have ok := (undo_iff_fits x _ valid).mp pass
      have exactValue := (undo_exact x _ valid).mp pass
      simp only [ok, true_and, Option.some.injEq]
      rw [← exactValue]
      exact ⟨fun eq => by rw [eq], fun eq => BitVec.eq_of_toInt_eq eq.symm⟩
    · rename_i fail
      have bad := mt (undo_iff_fits x _ valid).mpr fail
      simp [bad]
  · simp [checked, valid]

end Shifts
