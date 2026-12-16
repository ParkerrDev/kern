import Init

namespace ShiftLoops

/- A single unsigned test rejects an invalid count and any magnitude
   that would overflow the result. Negative signed powers have one
   additional bit available because -2^63 is a valid signed value. -/
theorem magnitude (k n width : Nat) (hw : width ≤ 64) :
    n < width - k ↔ n < 64 ∧ 2^k * 2^n < 2^width := by
  rw [← Nat.pow_add, Nat.pow_lt_pow_iff_right (by decide)]
  omega

theorem positive (k n : Nat) :
    n < 63 - k ↔ n < 64 ∧ -(2^63) ≤ ((2^k * 2^n : Nat) : Int) ∧
      ((2^k * 2^n : Nat) : Int) < 2^63 := by
  rw [magnitude k n 63 (by decide)]
  omega

theorem negative (k n : Nat) :
    n < 64 - k ↔ n < 64 ∧ -(2^63) ≤ -((2^k * 2^n : Nat) : Int) ∧
      -((2^k * 2^n : Nat) : Int) < 2^63 := by
  have h : 2^(k+n) ≤ (2^63 : Nat) ↔ k+n ≤ 63 := Nat.pow_le_pow_iff_right (by decide)
  rw [← Nat.pow_add]
  have pos : (0:Int) ≤ ((2^(k+n) : Nat) : Int) := Int.natCast_nonneg _
  omega

theorem unsigned (k n : Nat) :
    n < 64 - k ↔ n < 64 ∧ 2^k * 2^n < 2^64 :=
  magnitude k n 64 (by decide)

theorem effectiveCount (w : BitVec 64) (k : Nat) (ok : w.toNat < 64 - k) :
    0 ≤ w.toInt ∧ w.toInt < 64 ∧
    (w.toNat+k) % 64 = w.toNat+k ∧ (w.toNat+k) % 2^32 = w.toNat+k := by
  rw [BitVec.toInt_eq_toNat_cond]
  split <;> omega

theorem shiftPower (sign : BitVec 64) (k n : Nat) :
    (sign <<< k) <<< n = sign <<< (n+k) := by
  rw [Nat.add_comm n k, BitVec.shiftLeft_add]

/- A checked index with bound at most 64 fits the hardware shift.
   Conversely, a checked shift suffices for a table of at least 64
   elements. Both facts refer to the same unchanged local. -/
theorem countBound (n : Int) (fits : -(2^63) ≤ n ∧ n < 2^63)
    (cap : Nat) (small : cap ≤ 64) (ok : n % 2^64 < cap) :
    0 ≤ n ∧ n < 64 ∧ n % 64 = n ∧ ∀ size : Nat, 64 ≤ size → n < size := by
  have h : 0 ≤ n ∧ n < 64 := by omega
  rw [Int.emod_eq_of_lt h.1 h.2]
  refine ⟨h.1, h.2, rfl, ?_⟩
  intro size bound
  omega

/- The entry checks for the versioned loop do not touch storage.
   An unsuccessful check dispatches to the original scalar loop. -/
theorem counter (start stop cap : Int) (a : -(2^63) ≤ start ∧ start < 2^63)
    (b : -(2^63) ≤ stop ∧ stop < 2^63) (c : cap ≤ 2^31)
    (ok : stop % 2^64 ≤ cap ∧ start % 2^64 < stop % 2^64) :
    0 ≤ start ∧ start < stop ∧ stop ≤ cap := by omega

theorem step (i stop cap : Nat) (range : i < stop) (limit : stop ≤ cap) (small : cap < 2^31) :
    i < cap ∧ i + 1 < 2^63 ∧ (i + 1 ≠ stop ↔ i + 1 < stop) := by omega

theorem table (base cap byte : Int) (fits : -(2^63) ≤ base ∧ base < 2^63)
    (limit : 256 ≤ cap ∧ cap ≤ 2^29) (input : 0 ≤ byte ∧ byte < 256)
    (entry : base % 2^64 ≤ cap - 256) :
    0 ≤ base ∧ base + byte < cap ∧ base + byte < 2^63 := by omega

theorem address (root offset base byte : Nat) :
    root + (base + byte)*8 + offset = (root + base*8 + offset) + byte*8 := by omega

/- Peel away the hardware scratch registers. For each i in range, a
   promoted step refines the checked step on any live state, including
   intermediate writes. Induction supplies the complete loop equality. -/
def run {α : Type} (body : Nat → α → α) (start : Nat) (state : α) : Nat → α
  | 0 => state
  | n+1 => run body (start+1) (body start state) n

theorem version {α : Type} (old fast : Nat → α → α) (start count : Nat) (s : α)
    (ok : ∀ i x, start ≤ i → i < start + count → old i x = fast i x) :
    run old start s count = run fast start s count := by
  induction count generalizing start s with
  | zero => rfl
  | succ n ih =>
    rw [run, run, ok start s (by omega) (by omega)]
    apply ih
    intro i x lo hi
    exact ok i x (by omega) (by omega)

end ShiftLoops
