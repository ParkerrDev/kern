import Std

namespace MaskImmediate

/- AND RAX,imm32 sign extends the immediate. An EAX destination clears
   bits 32 through 63, even when the original input is negative. -/
def wide (x : BitVec 64) (m : BitVec 32) := x &&& m.signExtend 64

theorem positive (x : BitVec 64) (m : BitVec 32) (fit : m < 0x80000000) :
    wide x m = ((x.truncate 32) &&& m).zeroExtend 64 := by
  have nonneg : m.msb = false := by
    rw [BitVec.msb_eq_false_iff_two_mul_lt]
    change m.toNat < 2147483648 at fit
    omega
  apply BitVec.eq_of_toNat_eq
  unfold wide BitVec.zeroExtend BitVec.truncate
  rw [BitVec.signExtend_eq_setWidth_of_msb_false nonneg, BitVec.toNat_and,
      BitVec.toNat_setWidth_of_le (by decide), BitVec.toNat_setWidth_of_le (by decide),
      BitVec.toNat_and, BitVec.toNat_setWidth]
  have h := m.isLt
  have small := Nat.and_lt_two_pow x.toNat h
  have eq := Nat.and_mod_two_pow (a := x.toNat) (b := m.toNat) (n := 32)
  rwa [Nat.mod_eq_of_lt small, Nat.mod_eq_of_lt h] at eq

theorem small (x : BitVec 64) (m : BitVec 32) (fit : m ≤ 127) :
    wide x m = ((x.truncate 32) &&& (m.truncate 8).signExtend 32).zeroExtend 64 := by
  change m.toNat ≤ 127 at fit
  have high : (m.truncate 8).msb = false := by
    rw [BitVec.msb_eq_false_iff_two_mul_lt, BitVec.toNat_setWidth]
    omega
  have eq : (m.truncate 8).signExtend 32 = m := by
    rw [BitVec.signExtend_eq_setWidth_of_msb_false high]
    apply BitVec.eq_of_toNat_eq
    rw [BitVec.toNat_setWidth_of_le (by decide), BitVec.toNat_setWidth]
    omega
  rw [eq]
  exact positive x m (by
    change m.toNat < 2147483648
    omega)

theorem negative (x : BitVec 64) (m : BitVec 32) (fit : 0xffffff80 ≤ m) :
    wide x m = x &&& (m.truncate 8).signExtend 64 := by
  change 4294967168 ≤ m.toNat at fit
  have high : m.msb = true := by
    rw [BitVec.msb_eq_true_iff_two_mul_ge]
    omega
  have byte : (m.truncate 8).msb = true := by
    rw [BitVec.msb_eq_true_iff_two_mul_ge, BitVec.toNat_setWidth]
    omega
  unfold wide
  congr 1
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_signExtend, BitVec.toNat_signExtend, high, byte,
      BitVec.toNat_setWidth_of_le (by decide), BitVec.toNat_setWidth_of_le (by decide),
      BitVec.toNat_setWidth]
  simp only [ite_true]
  omega

theorem lowByte (x : BitVec 64) :
    wide x 255 = (x.truncate 8).zeroExtend 64 := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_setWidth_of_le (by decide), BitVec.toNat_setWidth]
  exact Nat.and_two_pow_sub_one_eq_mod x.toNat 8

theorem lowWord (x : BitVec 64) :
    wide x 65535 = (x.truncate 16).zeroExtend 64 := by
  apply BitVec.eq_of_toNat_eq
  rw [BitVec.toNat_setWidth_of_le (by decide), BitVec.toNat_setWidth]
  exact Nat.and_two_pow_sub_one_eq_mod x.toNat 16

theorem zero (x : BitVec 64) : wide x 0 = 0 := by
  change x &&& 0 = (0 : BitVec 64)
  simp

end MaskImmediate
