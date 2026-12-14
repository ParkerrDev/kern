import Std

namespace Adam7

/- Each tuple gives x and y origins followed by horizontal and vertical
   strides. The replay checks these against the four Kern lists. -/
abbrev Pass := Nat × Nat × Nat × Nat

def passes : List Pass :=
  [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
   (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]

def span (n start step : Nat) : Nat :=
  if n ≤ start then 0 else 1 + (n - 1 - start) / step

def stride (s : Nat) := s = 1 ∨ s = 2 ∨ s = 4 ∨ s = 8

theorem loopBounds (n a s i : Nat) (valid : stride s) :
    i < span n a s ↔ a + i * s < n := by
  unfold span
  rcases valid with h | h | h | h <;> subst s <;> split <;> omega

theorem axis (n a s x : Nat) (valid : stride s) (low : a < s) :
    (x < n ∧ x % s = a) ↔ ∃ i, i < span n a s ∧ x = a + i * s := by
  constructor
  · intro within
    refine ⟨x / s, (loopBounds _ _ _ _ valid).mpr ?_, ?_⟩ <;>
      rcases valid with h | h | h | h <;> subst s <;> omega
  · rintro ⟨i, hi, hx⟩
    have bound := (loopBounds _ _ _ _ valid).mp hi
    rcases valid with h | h | h | h <;> subst s <;> omega

theorem uniqueIndex (a s i j : Nat) (valid : stride s)
    (same : a + i*s = a + j*s) : i = j := by
  rcases valid with h | h | h | h <;> subst s <;> omega

def hits (x y : Nat) : Nat :=
  (passes.map fun (a,b,s,t) => if x % s = a ∧ y % t = b then 1 else 0).sum

theorem geometry : ∀ p ∈ passes,
    stride p.2.2.1 ∧ stride p.2.2.2 ∧ p.1 < p.2.2.1 ∧ p.2.1 < p.2.2.2 := by
  intro p member
  simp only [passes, List.mem_cons, List.not_mem_nil, or_false] at member
  rcases member with rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> unfold stride <;> decide

theorem coverage (x y : Nat) : hits x y = 1 := by
  have tile : ∀ i j : Fin 8, hits i.val j.val = 1 := by decide
  have periodic : hits (x % 8) (y % 8) = hits x y := by
    have x4 : x % 8 % 4 = x % 4 := by omega
    have y4 : y % 8 % 4 = y % 4 := by omega
    have x2 : x % 8 % 2 = x % 2 := by omega
    have y2 : y % 8 % 2 = y % 2 := by omega
    simp [hits, passes, x4, y4, x2, y2]
  rw [← periodic]
  exact tile ⟨x % 8, by omega⟩ ⟨y % 8, by omega⟩

/- For an empty reduced row this overcounts a filter byte. At maximum
   width all seven passes are nonempty and the bound is exact. -/
def size (w h bits : Nat) (p : Pass) : Nat :=
  let (a,b,s,t) := p
  span h b t * (1 + (span w a s * bits + 7) / 8)

theorem monoSpan (lo hi a s : Nat) (order : lo ≤ hi) :
    span lo a s ≤ span hi a s := by
  unfold span
  split
  · exact Nat.zero_le _
  split
  · omega
  exact Nat.add_le_add_left (Nat.div_le_div_right (by omega)) 1

theorem sizeBound (w h bits : Nat) (width : w ≤ 2048) (height : h ≤ 2048)
    (depth : bits ≤ 32) (ps : List Pass) :
    (ps.map (size w h bits)).sum ≤ (ps.map (size 2048 2048 32)).sum := by
  induction ps with
  | nil => exact Nat.le_refl _
  | cons p ps ih =>
    rcases p with ⟨a,b,s,t⟩
    simp only [List.map_cons, List.sum_cons]
    apply Nat.add_le_add _ ih
    apply Nat.mul_le_mul (monoSpan _ _ b t height)
    exact Nat.add_le_add_left (Nat.div_le_div_right
      (Nat.add_le_add_right (Nat.mul_le_mul (monoSpan _ _ a s width) depth) 7)) 1

theorem inflatedBound (w h bits : Nat) (width : w ≤ 2048) (height : h ≤ 2048)
    (depth : bits ≤ 32) : (passes.map (size w h bits)).sum ≤ 16781056 := by
  exact Nat.le_trans (sizeBound w h bits width height depth passes) (by decide)

theorem packedByte (col cols depth : Nat) (inside : col < cols) (valid : stride depth) :
    col * depth / 8 < (cols * depth + 7) / 8 ∧ depth + col * depth % 8 ≤ 8 := by
  rcases valid with h | h | h | h <;> subst depth <;> omega

theorem pitchBound (i w screen h : Nat) (fits : w ≤ screen) (inside : i < w * h) :
    i / screen * w + i % screen < w * h := by
  have bounded := Nat.mul_le_mul_left (i / screen) fits
  have total := Nat.div_add_mod i screen
  rw [Nat.mul_comm screen] at total
  omega

end Adam7
