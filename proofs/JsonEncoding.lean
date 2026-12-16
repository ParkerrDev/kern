import Init

namespace JsonEncoding

/- Model the indices before the alphabet lookup. A short final group
   substitutes zero for each missing byte and omits its trailing index. -/
def second (a b : Nat) := a % 4 * 16 + b / 16
def third (b c : Nat) := b % 16 * 4 + c / 64

theorem sextets (a b c : Nat) (ha : a < 256) (hb : b < 256) (hc : c < 256) :
    a / 4 < 64 ∧ second a b < 64 ∧ third b c < 64 ∧ c % 64 < 64 := by
  unfold second third
  omega

theorem recover (a b c : Nat) (hb : b < 256) (hc : c < 256) :
    (a / 4 * 4 + second a b / 16,
     second a b % 16 * 16 + third b c / 4,
     third b c % 4 * 64 + c % 64) = (a, b, c) := by
  unfold second third
  simp only [Prod.mk.injEq]
  omega

theorem padding (a b : Nat) :
    second a 0 % 16 = 0 ∧ third 0 0 = 0 ∧ third b 0 % 4 = 0 := by
  unfold second third
  omega

theorem advance (i n : Nat) (more : i < n) :
    let left := n - (i + 1)
    let next := i + 1 + (if left > 0 then 1 else 0) + (if left > 1 then 1 else 0)
    next = min (i + 3) n ∧ i < next := by
  dsimp only
  split <;> split <;> omega

theorem percent (c : Nat) (hc : c < 256) :
    c / 16 < 16 ∧ c % 16 < 16 ∧ c / 16 * 16 + c % 16 = c := by
  omega

/- LF fits after a six-byte HTML entity, four-byte Base64 group or
   three-byte URI escape. The same flush rule handles empty records. -/
def reset (j : Nat) := if j > 131065 then 0 else j

theorem block (j width : Nat) (h : width ≤ 6) :
    reset j + width + 1 ≤ 131072 ∧ reset (reset j + width + 1) ≤ 131065 := by
  unfold reset
  split <;> split <;> omega

theorem decoded_fits (n width : Nat) (line : n ≤ 16777216) (decoded : width ≤ n - 2) :
    width < 33554432 := by
  omega

end JsonEncoding
