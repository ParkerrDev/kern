import Init

namespace WideScan

/- Regions use offsets in the already validated slice. A group of four
   32-byte comparisons contributes at most four hits per byte lane. -/
def groups (n : Nat) := min 63 (n / 128)

theorem progress (n : Nat) (enough : 128 ≤ n) :
    0 < groups n ∧ 128 * groups n ≤ n ∧ n - 128 * groups n < n := by
  unfold groups
  constructor
  · omega
  constructor <;> omega

theorem lane (n a b : Nat) (left : a ≤ 2 * groups n) (right : b ≤ 2 * groups n) :
    a + b < 256 := by
  unfold groups at *
  omega

theorem stripe (n group vec byte : Nat) (g : group < groups n)
    (v : vec < 4) (b : byte < 32) : group * 128 + vec * 32 + byte < n := by
  unfold groups at *
  omega

theorem remainder (n : Nat) (last : n < 8064) : n - 128 * groups n < 128 := by
  unfold groups
  omega

/- The exclusive end of legal starts leaves exactly width bytes for
   the last candidate. The first, middle and last tests are necessary
   for a match. A successful mask can still require scalar verification. -/
def occurs (hay needle : Nat → UInt8) (start width : Nat) :=
  ∀ j, j < width → hay (start+j) = needle j

def passes (hay needle : Nat → UInt8) (start width : Nat) :=
  hay start = needle 0 ∧ hay (start + width/2) = needle (width/2) ∧
  hay (start + (width-1)) = needle (width-1)

theorem loads (n pos width lane index : Nat) (fits : width ≤ n)
    (window : pos+32 ≤ n-width+1) (l : lane < 32) (j : index < width) :
    pos+lane+index < n := by omega

theorem necessary {hay needle : Nat → UInt8} {pos width : Nat} (w : 0 < width)
    (hit : occurs hay needle pos width) : passes hay needle pos width := by
  exact ⟨hit 0 w, hit (width/2) (by omega), hit (width-1) (by omega)⟩

theorem short {hay needle : Nat → UInt8} {pos width : Nat} (tiny : width ≤ 3)
    (mask : passes hay needle pos width) : occurs hay needle pos width := by
  intro j valid
  rcases mask with ⟨first,middle,last⟩
  have cases : j = 0 ∨ j = width/2 ∨ j = width-1 := by omega
  rcases cases with h | h | h
  · rw [h, Nat.add_zero]
    exact first
  · rw [h]
    exact middle
  · rw [h]
    exact last

theorem skip {hay needle : Nat → UInt8} {pos width lanes : Nat} (w : 0 < width)
    (clear : ∀ j, j < lanes → ¬ passes hay needle (pos+j) width) :
    ∀ j, j < lanes → ¬ occurs hay needle (pos+j) width := by
  intro j earlier hit
  exact clear j earlier (necessary w hit)

theorem rebase (limit pos lane : Nat) (fits : pos+32 ≤ limit) (bit : lane < 32) :
    (limit-32)+16 = limit-16 ∧ pos+lane+1 ≤ limit := by
  constructor <;> omega

/-- Four vectors of candidate starts can probe both outside bytes
    without crossing the end of the validated input. -/
theorem triple_bounds (n pos vec lane : Nat) (enough : pos + 130 ≤ n)
    (v : vec < 4) (l : lane < 32) :
    pos + 32 * vec + lane + 2 < n := by omega

/-- A clear endpoint mask excludes all 128 starts. A nonempty mask
    only requests a replay by the ordered three-byte comparison. -/
theorem triple_clear {hay needle : Nat → UInt8} {pos : Nat}
    (clear : ∀ i, i < 128 → ¬(hay (pos+i) = needle 0 ∧ hay (pos+i+2) = needle 2)) :
    ∀ i, i < 128 → ¬occurs hay needle (pos+i) 3 := by
  intro i bound hit
  have h := necessary (by decide) hit
  exact clear i bound ⟨h.1, h.2.2⟩

/-- All lanes in both windows are inside the same checked slice. -/
theorem pair_bounds (n gap start lanes i : Nat)
    (room : start + lanes + gap ≤ n) (valid : i < lanes) :
    start + i < n ∧ start + i + gap < n := by
  have last := Nat.lt_of_lt_of_le (Nat.add_lt_add_right (Nat.add_lt_add_left valid start) gap) room
  exact ⟨Nat.lt_of_le_of_lt (Nat.le_add_right _ _) last, last⟩

/-- A zero mask of matching lanes lets the search advance to the
    next group without passing the earliest matching pair. -/
theorem pair_advance (hit : Nat → Prop) (start lanes best : Nat)
    (before : start ≤ best) (found : hit best)
    (clear : ∀ i, i < lanes → ¬ hit (start+i)) :
    start + lanes ≤ best := by
  by_cases h : best - start < lanes
  · have miss := clear _ h
    rw [Nat.add_sub_of_le before] at miss
    exact False.elim (miss found)
  · omega

/-- A partial tail after a clear window still advances the scan.
    The final window covers every remaining start without reading past it. -/
theorem finalWindow (pos limit : Nat) (remaining : pos+16 < limit)
    (partialTail : limit < pos+32) :
    pos < limit-16 ∧ limit-16 ≤ pos+16 ∧ limit-16+16 = limit := by
  refine ⟨?_, ?_, ?_⟩ <;> omega

theorem overlap {hay needle : Nat → UInt8} {pos width limit j : Nat}
    (w : 0 < width) (full : pos+16 ≤ limit)
    (clear : ∀ i, i < 16 → ¬ passes hay needle (pos+i) width)
    (earlier : limit-16+j < pos+16) :
    ¬ occurs hay needle (limit-16+j) width := by
  have eq : limit-16+j = pos + (limit-16+j-pos) := by omega
  rw [eq]
  exact skip w clear _ (by omega)

theorem prefixBounds (n pos width : Nat) (fits : width ≤ n)
    (legal : pos < n-width+1) (two : 2 ≤ width) : pos+1 < n := by omega

theorem prefixMatch {hay needle : Nat → UInt8} {pos width : Nat} (two : 2 ≤ width) :
    occurs hay needle pos width ↔
    hay pos = needle 0 ∧ hay (pos+1) = needle 1 ∧
    ∀ j, 2 ≤ j → j < width → hay (pos+j) = needle j := by
  constructor
  · intro hit
    exact ⟨hit 0 (by omega), hit 1 (by omega), fun j _ h => hit j h⟩
  · rintro ⟨first, second, rest⟩ j h
    match j with
    | 0 => exact first
    | 1 => exact second
    | j+2 => exact rest _ (by omega) h

end WideScan
