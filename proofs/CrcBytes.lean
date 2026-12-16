import Init

namespace CrcBytes

/-- Reflected IEEE polynomial division on an arbitrarily long bit string.
    The low bit enters the recurrence first. -/
def step (x : Nat) :=
  (x >>> 1) ^^^ (if x.testBit 0 then 0xedb88320 else 0)

def advance : Nat → Nat → Nat
  | 0, x => x
  | n+1, x => advance n (step x)

theorem linear (x y : Nat) : step (x ^^^ y) = step x ^^^ step y := by
  have h : (x ^^^ y) >>> 1 = (x >>> 1) ^^^ (y >>> 1) := by
    apply Nat.eq_of_testBit_eq
    intro i
    simp [Nat.testBit_shiftRight]
  unfold step
  rw [h, Nat.testBit_xor]
  have swap (i j k : Nat) : i ^^^ (j ^^^ k) = j ^^^ (i ^^^ k) := by
    rw [← Nat.xor_assoc, Nat.xor_comm i j, Nat.xor_assoc]
  cases x.testBit 0 <;> cases y.testBit 0 <;>
    simp [Nat.xor_assoc, swap, Nat.xor_comm]

theorem distribute (k x y : Nat) :
    advance k (x ^^^ y) = advance k x ^^^ advance k y := by
  induction k generalizing x y with
  | zero => rfl
  | succ k ih => simp only [advance, linear, ih]

theorem compose (k n x : Nat) :
    advance k (advance n x) = advance (k+n) x := by
  induction n generalizing x with
  | zero => rfl
  | succ n ih => exact ih (step x)

theorem cancel_shift (k n x : Nat) :
    advance (k+n) (x <<< n) = advance k x := by
  induction n with
  | zero => simp
  | succ n ih =>
    have back (v : Nat) : step (v <<< 1) = v := by
      simp [step]
    rw [Nat.shiftLeft_add, Nat.add_succ, advance, back, ih]

/-- A little-endian word after mixing in the running state. The four
    tables advance the low byte by 32 bits and the high byte by 8. -/
theorem word (a b c d : Nat) :
    advance 32 (a ^^^ (b <<< 8) ^^^ (c <<< 16) ^^^ (d <<< 24)) =
    advance 32 a ^^^ advance 24 b ^^^ advance 16 c ^^^ advance 8 d := by
  rw [distribute, distribute, distribute, cancel_shift 24 8, cancel_shift 16 16,
      cancel_shift 8 24]

theorem lookup (base lane index : Nat) (l : lane < 4) (i : index < 256) :
    base + 1024 * (3 - lane) + 4 * index + 4 ≤ base + 4096 := by
  omega

/-- The low bit of the multiplier is the head of the list. -/
def product (a : Nat) : List Bool → Nat
  | [] => 0
  | b::bs => (if b then a else 0) ^^^ (product a bs <<< 1)

/-- Each term in a carryless product moves the same number of steps.
    The remaining reduction has enough room for the highest term. -/
theorem multiply (bits : List Bool) (k s : Nat) (room : bits.length ≤ k) :
    advance k (product (advance s 1) bits) = advance (k+s) (product 1 bits) := by
  have zeros (n : Nat) : advance n 0 = 0 := by
    induction n with
    | zero => rfl
    | succ n ih => exact ih
  induction bits generalizing k with
  | nil => simp [product, zeros]
  | cons b bs ih =>
    cases k with
    | zero => simp at room
    | succ k =>
      rw [product, product, distribute, distribute, Nat.succ_add,
          cancel_shift k 1, cancel_shift (k+s) 1, ih k (by simpa using room)]
      cases b <;> simp [zeros, compose, Nat.succ_add]

/-- Each 128-bit lane is two 64-bit polynomials. A stride of 512 bits
    folds four interleaved lanes. A stride of 128 then merges them. -/
theorem fold (low high : List Bool) (a : low.length = 64) (b : high.length = 64)
    (k s next : Nat) (room : 128 ≤ k) (stride : 64 ≤ s) :
    advance k (product (advance s 1) low ^^^ product (advance (s-64) 1) high ^^^ next) =
    advance (k+s) (product 1 low ^^^ (product 1 high <<< 64)) ^^^ advance k next := by
  rw [distribute, distribute, multiply low k s (by omega),
      multiply high k (s-64) (by omega), distribute (k+s)]
  have shift := cancel_shift (k+(s-64)) 64 (product 1 high)
  rw [show k + (s-64) + 64 = k+s by omega] at shift
  rw [shift]

set_option maxRecDepth 32000 in
set_option maxHeartbeats 4000000 in
theorem multipliers :
    advance 512 1 = 0x8f352d95 ∧ advance 448 1 = 0x1d9513d7 ∧
    advance 128 1 = 0xae689191 ∧ advance 64 1 = 0xccaa009e := by decide +kernel

theorem batch (capacity start n : Nat) (fits : n ≤ capacity-start) (wide : 128 ≤ n) :
    start + 128 ≤ capacity ∧ start + 64 + (n-64) = start + n ∧ 64 ≤ n-64 := by
  exact ⟨by omega, by omega, by omega⟩

end CrcBytes
