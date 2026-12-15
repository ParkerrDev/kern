import Std

namespace WindowPadding

def bits (x : Nat) := x % 64 - x % 16

/- The mask clears the low four bits and selects the next two. -/
theorem mask (x : Nat) : x &&& 48 = bits x := by
  have high : (x &&& 48) / 16 = x / 16 % 4 := by
    change (x &&& 48) / 2^4 = x / 16 % 4
    rw [Nat.and_div_two_pow]
    exact Nat.and_two_pow_sub_one_eq_mod (x / 16) 2
  have low : (x &&& 48) % 16 = 0 := by
    change (x &&& 48) % 2^4 = 0
    rw [Nat.and_mod_two_pow]
    exact Nat.and_zero _
  unfold bits
  omega

theorem maskNat (x : BitVec 64) : (x &&& 48).toNat = bits x.toNat := by
  rw [BitVec.toNat_and]
  exact mask x.toNat

def slop (x : Nat) := 48 - bits x

def column (x : Nat) := (64 - bits x) % 64

def rust (addr x : Nat) := (64 - addr % 64 + column x) % 64

theorem selected (x : Nat) :
    bits x ≤ 48 ∧ bits x % 16 = 0 ∧
    (64 - bits x) % 64 - (64 - bits x) % 16 = column x := by
  unfold column bits
  omega

theorem placement (x addr : Nat) :
    slop x ≤ 48 ∧ column x ≤ 48 ∧ rust addr x ≤ 63 ∧
    (16 + slop x + x) % 64 = x % 16 ∧
    (column x + x) % 64 = x % 16 ∧
    (addr + rust addr x + x) % 64 = x % 16 := by
  unfold rust column slop bits
  omega

/- The same index in the old and new copies names the same input byte. -/
theorem copy (bytes : Nat → UInt8) (start pad stride i lane : Nat) :
    let atPos := start + i * stride
    let placed := fun p => bytes (p - pad)
    placed (start + pad + i * stride + lane) = bytes (atPos + lane) := by
  dsimp
  congr 1
  omega

theorem bounds (n width pad pos cap : Nat) (fit : width ≤ n)
    (size : n ≤ cap) (extra : pad ≤ 63) :
    (pos + pad ≤ n - width + pad ↔ pos + width ≤ n) ∧
    n + pad ≤ cap + 63 ∧
    (pos + width ≤ n → pos + pad + width ≤ cap + 63) := by
  omega

theorem stride (base x k i : Nat) (first : (base + x) % 64 = x % 16) :
    (base + x + i * (k * 64)) % 64 = x % 16 := by
  rw [← Nat.mul_assoc]
  omega

end WindowPadding
