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

/- The scanner has already validated the ASCII digits. The initialization
   loops store each digit under its decimal or both alphabetic spellings. -/
def digit (c : Nat) := if c ≤ 57 then c - 48 else c % 32 + 9

theorem spellings (d : Nat) (hd : d < 16) :
    (d < 10 → digit (48+d) = d) ∧
    (10 ≤ d → digit (55+d) = d ∧ digit (87+d) = d ∧ 87+d < 128) := by
  unfold digit
  split <;> split <;> split <;> omega

theorem four_digits (a b c d : Nat) (ha : a < 16) (hb : b < 16)
    (hc : c < 16) (hd : d < 16) :
    let u := a * 4096 + b * 256 + c * 16 + d
    u = ((a * 16 + b) * 16 + c) * 16 + d ∧ u < 65536 := by
  dsimp only
  omega

theorem surrogate_pair (hi lo : Nat) (h : 55296 ≤ hi ∧ hi < 56320)
    (l : 56320 ≤ lo ∧ lo < 57344) :
    let u := (hi - 55296) * 1024 + 65536 + lo - 56320
    65536 ≤ u ∧ u ≤ 1114111 ∧ (u - 65536) / 1024 + 55296 = hi ∧
      (u - 65536) % 1024 + 56320 = lo := by
  dsimp only
  omega

/- Strip the tag bits from each output byte to recover the input scalar. -/
def trail (n : Nat) := 128 + n % 64

theorem two_bytes (u : Nat) (h : 128 ≤ u ∧ u < 2048) :
    194 ≤ 192 + u / 64 ∧ 192 + u / 64 ≤ 223 ∧
    u / 64 * 64 + (trail u - 128) = u := by
  unfold trail
  omega

theorem three_bytes (u : Nat) (h : 2048 ≤ u ∧ u < 65536) :
    224 ≤ 224 + u / 4096 ∧ 224 + u / 4096 ≤ 239 ∧
    u / 4096 * 4096 + (trail (u / 64) - 128) * 64 + (trail u - 128) = u := by
  unfold trail
  omega

theorem four_bytes (u : Nat) (h : 65536 ≤ u ∧ u ≤ 1114111) :
    240 ≤ 240 + u / 262144 ∧ 240 + u / 262144 ≤ 244 ∧
    u / 262144 * 262144 + (trail (u / 4096) - 128) * 4096 +
      (trail (u / 64) - 128) * 64 + (trail u - 128) = u := by
  unfold trail
  omega

theorem continuation (u : Nat) : 128 ≤ trail u ∧ trail u ≤ 191 := by
  unfold trail
  omega

/- A full word may include bytes of an escape. Only advance by the
   plain prefix, so a flush never exposes the extra bytes. -/
theorem short_run (i n j cap width : Nat) (src : 8 ≤ n - i)
    (dst : 8 ≤ cap - j) (size : 0 < width ∧ width ≤ 8) :
    i + 8 ≤ n ∧ j + 8 ≤ cap ∧ i < i + width ∧ i + width ≤ n ∧
      j + width ≤ cap ∧ cap - (j + width) ≥ 8 - width := by
  omega

theorem scalar_room (j cap width : Nat) (capacity : 4 ≤ cap)
    (size : 2 ≤ width ∧ width ≤ 4) :
    let start := if cap - j < 4 then 0 else j
    start + width ≤ cap ∧ (6 ≤ cap - j → start = j) := by
  dsimp only
  split <;> omega

theorem escape_progress (i n j cap consumed written : Nat)
    (valid : consumed = 2 ∨ consumed = 6 ∨ consumed = 12)
    (src : i + consumed ≤ n) (dst : n - i ≤ cap - j)
    (size : written ≤ consumed) :
    i < i + consumed ∧ j + written ≤ cap ∧
      n - (i + consumed) ≤ cap - (j + written) := by
  omega

/- Four consecutive stores use the same batch reservation as single
   bytes. The last store needs all eight bytes even for a short entity. -/
theorem group_space (j n k used a b c d : Nat) (step : k + 4 ≤ batch j n)
    (prior : used ≤ 6 * k) (ha : a ≤ 6) (hb : b ≤ 6) (hc : c ≤ 6) (hd : d ≤ 6) :
    j + used + a + b + c + 8 ≤ 131072 ∧
    used + a + b + c + d ≤ 6 * (k + 4) ∧ k + 3 < n := by
  unfold batch at step
  omega

end JsonEncoding
