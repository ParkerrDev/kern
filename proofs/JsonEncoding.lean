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

/- In the scalar reference writer LF fits after a six-byte HTML entity, four-byte Base64 group or
   three-byte URI escape. The same flush rule handles empty records. -/
def reset (j : Nat) := if j > 131065 then 0 else j

theorem block (j width : Nat) (h : width ≤ 6) :
    reset j + width + 1 ≤ 131072 ∧ reset (reset j + width + 1) ≤ 131065 := by
  unfold reset
  split <;> split <;> omega

theorem decoded_fits (n width : Nat) (line : n ≤ 16777216) (decoded : width ≤ n - 2) :
    width < 33554432 := by
  omega

/- Index a two-symbol table with each half of a 24-bit group. -/
def hi (a b : Nat) := a * 16 + b / 16
def lo (b c : Nat) := b % 16 * 256 + c

theorem halves (a b c : Nat) (ha : a < 256) (hb : b < 256) (hc : c < 256) :
    hi a b < 4096 ∧ lo b c < 4096 ∧
    hi a b / 64 = a / 4 ∧ hi a b % 64 = second a b ∧
    lo b c / 64 = third b c ∧ lo b c % 64 = c % 64 := by
  unfold hi lo second third
  omega

def pair (a b : Nat) := a + 256 * b

theorem little_endian (a b c d : Nat) (ha : a < 256) (hb : b < 256)
    (hc : c < 256) (hd : d < 256) :
    let x := pair a b + 65536 * pair c d
    x < 4294967296 ∧ x % 256 = a ∧ x / 256 % 256 = b ∧
      x / 65536 % 256 = c ∧ x / 16777216 = d := by
  dsimp only [pair]
  omega

/- A stored word has a payload of one, three, four, five or six bytes.
   The next write starts right after that payload. Only the logical
   prefix of a block is ever sent to the file descriptor. -/
theorem logical_prefix (written payload extra : List Nat) :
    (written ++ (payload ++ extra)).take (written.length + payload.length) =
      written ++ payload := by
  rw [← List.append_assoc, ← List.length_append, List.take_left]

theorem scan_space (i j n stop : Nat) (more : i < n) (room : j ≤ 131064)
    (start : i ≤ stop) (finish : stop ≤ i + min (n - i) (131071 - j)) :
    stop ≤ n ∧ j + (stop - i) ≤ 131071 ∧
      (stop > i ∨ j + (stop - i) ≤ 131064) := by
  omega

/- One through 128 input bytes per batch, allowing the worst expansion
   and two scratch bytes beyond the last six-byte entity. -/
def batch (j n : Nat) := min (min ((131070 - j) / 6) 128) n

theorem batch_progress (j n : Nat) (room : j ≤ 131064) (more : 0 < n) :
    0 < batch j n ∧ batch j n ≤ n ∧ batch j n ≤ 128 := by
  unfold batch
  omega

theorem word_space (j n k used width : Nat) (step : k < batch j n)
    (prior : used ≤ 6 * k) (size : width ≤ 6) :
    j + used + 8 ≤ 131072 ∧ j + used + width + 1 ≤ 131072 := by
  unfold batch at step
  omega

theorem triple_space (j n k : Nat) (room : j ≤ 131067) (more : 3 ≤ n) :
    let limit := min n ((131071 - j) / 4 * 3)
    3 ≤ limit ∧ (3 * k + 3 ≤ limit →
      3 * k + 2 < n ∧ j + 4 * k + 4 + 1 ≤ 131072) := by
  dsimp only
  omega

/- The packed writer makes a separate room check for the padded tail.
   The common end-of-line rule bounds the start of the next record,
   including a sequence of empty strings. -/
theorem finish_line (j : Nat) (limit : j ≤ 131071) (tail : Bool) :
    let last := if tail then (if j > 131067 then 0 else j) + 4 else j
    last + 1 ≤ 131072 ∧ (if last + 1 > 131064 then 0 else last + 1) ≤ 131064 := by
  by_cases h : j > 131067 <;> cases tail <;> simp [h] <;> split <;> omega

end JsonEncoding
