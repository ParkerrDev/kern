import Init

/- The counter is one less than the offset of the next byte from the end.
   The hardware add sets carry if the unsigned sum reaches 2^64. -/
namespace Checksum

abbrev modulus : Nat := 18446744073709551616

def counter (remaining : Nat) := modulus - 1 - remaining

theorem initial (start stop : Nat) (ordered : start ≤ stop) (fits : stop < modulus) :
    (modulus + start - stop - 1) % modulus = counter (stop - start) := by
  unfold counter
  unfold modulus at *
  omega

theorem carry (n : Nat) : modulus ≤ counter n + 8 ↔ n < 8 := by
  unfold counter
  unfold modulus at *
  omega

theorem word (stop n : Nat) (fits : stop < modulus) (within : n ≤ stop) (full : 8 ≤ n) :
    counter n + 8 = counter (n-8) ∧
    (stop + (counter n + 8) - 7) % modulus = stop - n ∧
    stop - n + 8 = stop - (n-8) ∧ n-8 < n := by
  unfold counter
  unfold modulus at *
  omega

theorem tail (n : Nat) (short : n < 8) :
    ((counter n + 8) % modulus + modulus - 7) % modulus = (modulus - n) % modulus := by
  unfold counter
  unfold modulus at *
  omega

theorem finished (n : Nat) (short : n < 8) :
    (modulus - n) % modulus = 0 ↔ n = 0 := by
  unfold modulus at *
  omega

theorem byte (stop n : Nat) (fits : stop < modulus) (within : n ≤ stop)
    (positive : 0 < n) (short : n < 8) :
    (stop + (modulus - n) % modulus) % modulus = stop - n ∧
    ((modulus - n) % modulus + 1) % modulus = (modulus - (n-1)) % modulus ∧
    stop - n < stop ∧ n-1 < n := by
  unfold modulus at *
  omega

end Checksum
