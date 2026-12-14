import Std

namespace Kern.Todo.Pixels

/- Arithmetic for the canvas reader. The last byte is a sentinel for
   oversized input, even if the stream has more data after it. -/
theorem countBound (bytes count : Nat) (lo : 64 ≤ bytes) (hi : bytes ≤ 5584)
    (exactSize : bytes = 4 + 60 * count) :
    1 ≤ count ∧ count ≤ 93 ∧ bytes < 5585 := by omega

theorem recordBound (count i : Nat) (cap : count ≤ 93) (valid : i < count) :
    let p := 4 + 60 * i
    p + 28 + 32 ≤ 4 + 60 * count ∧ p + 59 < 5584 := by
  dsimp
  omega

/- The loop inspects one more byte after ten digits. A rejected eleventh
   digit is never accumulated. The fixed prefix occupies five bytes. -/
theorem digitBound (offset n d : Nat) (len : offset ≤ 10)
    (partialNumber : n < 1000000000) (digit : d < 10) :
    5 + offset < 32 ∧ n * 10 + d < 10000000000 ∧ n * 10 + d < 2^63 := by omega

theorem quarter (pen : Nat) :
    ((pen + 4) / 8 + 32) / 64 = (pen + 260) / 512 := by omega

theorem advance (pen delta width : Int) (base : 70824 ≤ pen)
    (pair : -1547 ≤ delta ∧ delta ≤ 520) (step : 10829 ≤ width ∧ width ≤ 17199) :
    0 ≤ pen + delta ∧ pen < pen + delta + width ∧
    pen + delta + width ≤ pen + 17719 := by omega

theorem digitQuad (last digit pen : Nat) (prev : last < 10) (valid : digit < 10) :
    10 * last + digit < 100 ∧ 60 + 4 * digit + ((pen + 260) / 512) % 4 < 100 := by omega

/- An encoded mask stores the starting sample followed by two four-bit
   dimensions minus one. Both the builder and the proofs use inclusive
   dimensions from 1 to 16. -/
theorem unpack (base w h : Nat) (width : 1 ≤ w ∧ w ≤ 16) (height : 1 ≤ h ∧ h ≤ 16) :
    let m := base * 256 + (w-1)*16 + (h-1)
    m / 256 = base ∧ m / 16 % 16 + 1 = w ∧ m % 16 + 1 = h := by
  dsimp
  omega

theorem sample (base w h x y : Nat) (bounds : base + w*h ≤ 9668)
    (col : x < w) (row : y < h) :
    let k := base + w*y + x
    k < 9668 ∧ k / 7 < 1382 ∧ 8 * (k % 7) + 7 < 56 := by
  have full := Nat.mul_le_mul_left w row
  rw [Nat.mul_succ] at full
  dsimp
  omega

theorem chunk (i : Nat) (bound : i < 1382) :
    (i < 256) ∨ (256 ≤ i ∧ i - 256 < 256) ∨ (512 ≤ i ∧ i - 512 < 256) ∨
    (768 ≤ i ∧ i - 768 < 256) ∨ (1024 ≤ i ∧ i - 1024 < 256) ∨
    (1280 ≤ i ∧ i - 1280 < 102) := by omega

/- Even fully offscreen signed coordinates are safe before clipping.
   The same intersection is used for boxes and for individual glyphs. -/
theorem clipped (a extent lo hi limit i : Int)
    (clip : 0 ≤ lo ∧ hi ≤ limit)
    (start : max a lo ≤ i) (stop : i < min (a+extent) hi) :
    0 ≤ i ∧ i < limit ∧ 0 ≤ i-a ∧ i-a < extent := by
  rw [Int.max_def] at start
  rw [Int.min_def] at stop
  split at start <;> split at stop <;> omega

theorem frame (x y : Int) (col : 0 ≤ x ∧ x < 360) (row : 0 ≤ y ∧ y < 240) :
    let atByte := 4 * (360*y + x)
    0 ≤ atByte ∧ atByte + 3 < 345600 := by
  dsimp
  omega

theorem opaqueBackground (p : Nat) (inside : p < 345600) :
    ∃ x y lane : Nat, x < 360 ∧ y < 240 ∧ lane < 4 ∧
      p = 4 * (360*y + x) + lane := by
  exact ⟨p / 4 % 360, p / 1440, p % 4, by omega⟩

end Kern.Todo.Pixels
