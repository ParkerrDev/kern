import Std

namespace Transport

/- A pending step stores the signed displacement as hi * 2^64 + lo.
   The algorithm computes 2^64 mod n without materializing 2^64 in a word. -/
def radix : Int := 18446744073709551616

def digit (n : Int) := ((radix - 1) % n + 1) % n

def resolve (i hi lo n : Int) := (i + hi % n * digit n + lo % n) % n

theorem digitExact (n : Int) : digit n = radix % n := by
  unfold digit
  rw [Int.emod_add_emod]
  congr 1

theorem resolveExact (i hi lo n : Int) :
    resolve i hi lo n = (i + hi * radix + lo) % n := by
  unfold resolve
  rw [digitExact, Int.add_emod_emod]
  rw [Int.add_emod _ lo, Int.add_emod (i + hi * radix) lo]
  rw [Int.add_emod i, Int.add_emod i (hi * radix)]
  rw [← Int.mul_emod hi radix n]

theorem inRange (i hi lo n : Int) (positive : 0 < n) :
    0 ≤ resolve i hi lo n ∧ resolve i hi lo n < n := by
  exact ⟨Int.emod_nonneg _ (by omega), Int.emod_lt_of_pos _ positive⟩

theorem normalized (hi n : Int) (positive : 0 < n) :
    (hi.tmod n + n).tmod n = hi % n := by
  have lower := Int.tmod_lt_of_pos (-hi) positive
  rw [Int.neg_tmod] at lower
  rw [Int.tmod_eq_emod_of_nonneg (by omega), Int.add_emod_right]
  have eq := Int.add_mul_emod_self_left (hi.tmod n) n (hi.tdiv n)
  rwa [Int.tmod_add_mul_tdiv, eq_comm] at eq

theorem forward (i delta n : Int) :
    (i + delta % n) % n = (i + delta) % n :=
  Int.add_emod_emod _ _ _

theorem backward (i magnitude n : Int) :
    (i + n - magnitude % n) % n = (i - magnitude) % n := by
  rw [Int.sub_emod, Int.emod_emod, Int.sub_emod i magnitude]
  simp

/- The actual reducer normalizes the signed remainder into [0,n).
   All intermediate products and sums fit even when n = 65536. -/
theorem productBound (i a b c : Nat) (x : i < 65536) (y : a < 65536)
    (z : b < 65536) (w : c < 65536) :
    i + a * b + c ≤ 4294967295 := by
  have bound := Nat.mul_le_mul (show a ≤ 65535 by omega) (show b ≤ 65535 by omega)
  omega

theorem carry (hi lo change : Int) :
    (hi + (lo + change) / radix) * radix + (lo + change) % radix =
      hi * radix + lo + change := by
  rw [Int.add_mul, Int.add_assoc, Int.mul_comm ((lo + change) / radix)]
  have h := Int.emod_add_mul_ediv (lo + change) radix
  omega

/- Exact elapsed ticks between two paints. Changes to rate and looping
   can spend the remaining extrapolation budget, never replenish it. -/
def charged (remaining : Nat) : List Nat → Nat
  | [] => 0
  | dt :: edits => min remaining dt + charged (remaining - min remaining dt) edits

theorem chargeExact (edits : List Nat) (budget : Nat) :
    charged budget edits = min budget edits.sum := by
  induction edits generalizing budget with
  | nil => simp [charged]
  | cons dt rest ih =>
    rw [charged, ih, List.sum_cons]
    omega

theorem maxGap (edits : List Nat) :
    charged 250000000 edits ≤ 250000000 := by
  rw [chargeExact]
  omega

theorem frozen (edits : List Nat) : charged 0 edits = 0 := by
  rw [chargeExact]
  omega

end Transport
