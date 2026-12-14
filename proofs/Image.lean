import Init

/- Integer image taps for Rune kind 7. The input is a decoded, nonempty
   atlas slot and the signed local indices after flooring. The model
   leaves floating-point coordinates, filtering and color to separate tests. -/
namespace Image

def phase (k p : Int) :=
  let m := k.tmod p
  if m < 0 then m + p else m

theorem phaseEq (k p : Int) (pos : 0 < p) : phase k p = k % p := by
  have lo := Int.emod_nonneg k (by omega : p ≠ 0)
  have hi := Int.emod_lt_of_pos k pos
  have h := Int.emod_eq_tmod (a := k) (b := p)
  dsimp [phase]
  split at h <;> split <;> omega

theorem phaseBounds (k p : Int) (pos : 0 < p) :
    -p < k.tmod p ∧ k.tmod p < p ∧ 0 ≤ phase k p ∧ phase k p < p := by
  have lo := Int.emod_nonneg k (by omega : p ≠ 0)
  have hi := Int.emod_lt_of_pos k pos
  have h := Int.emod_eq_tmod (a := k) (b := p)
  rw [phaseEq k p pos]
  split at h
  · omega
  · rename_i neg
    have nz : k % p ≠ 0 := fun zero => neg (.inr (Int.dvd_of_emod_eq_zero zero))
    omega

/- The GPU variant folds a negative index around -1/2 before taking its
   remainder. Both inputs of a GPU select must fit even if one is discarded. -/
def foldedPhase (k p : Int) :=
  let t := if k < 0 then -1 - k else k
  let r := t % p
  if k < 0 then p - 1 - r else r

theorem foldedPhaseEq (k p : Int) (pos : 0 < p) :
    foldedPhase k p = phase k p := by
  rw [phaseEq k p pos]
  by_cases neg : k < 0
  · simp only [foldedPhase, ite_eq_left neg]
    have lo := Int.emod_nonneg k (by omega : p ≠ 0)
    have hi := Int.emod_lt_of_pos k pos
    have flip : (-1 - k) % p = p - 1 - k % p := by
      calc
        _ = (p - 1 - k) % p := by
          rw [show p - 1 - k = -1 - k + p by omega, Int.add_emod_right]
        _ = _ := by rw [← Int.sub_emod_emod, Int.emod_eq_of_lt (by omega) (by omega)]
    rw [flip]
    omega
  · simp [foldedPhase, neg]

theorem foldFits (k p : Int) (lower : -(2^31) ≤ k) (upper : k < 2^31)
    (pos : 0 < p) (size : p ≤ 4096) :
    -(2^31) ≤ -1 - k ∧ -1 - k < 2^31 ∧
    0 ≤ (if k < 0 then -1 - k else k) ∧
    0 ≤ foldedPhase k p ∧ foldedPhase k p < 4096 := by
  have bound := phaseBounds k p pos
  rw [foldedPhaseEq k p pos]
  split <;> omega

def wrap (k n mode : Int) :=
  if mode = 3 then phase k n
  else if mode = 4 then
    let m := phase k (2 * n)
    if n ≤ m then 2 * n - 1 - m else m
  else min (max k 0) (n - 1)

theorem wrapBounds (k n mode : Int) (pos : 0 < n) :
    0 ≤ wrap k n mode ∧ wrap k n mode < n := by
  have one := phaseBounds k n pos
  have two := phaseBounds k (2 * n) (by omega)
  unfold wrap
  split
  · exact one.2.2
  split
  · dsimp; split <;> omega
  · omega

theorem inRange (k n mode : Int) (lo : 0 ≤ k) (hi : k < n) :
    wrap k n mode = k := by
  have one : phase k n = k := by rw [phaseEq k n (by omega), Int.emod_eq_of_lt lo hi]
  have two : phase k (2 * n) = k := by
    rw [phaseEq k _ (by omega), Int.emod_eq_of_lt lo (by omega)]
  simp only [wrap, one, two]
  split <;> first | rfl | split <;> omega

theorem extendEdges (k n mode : Int) (pos : 0 < n) (clamp : mode < 3) :
    (k < 0 → wrap k n mode = 0) ∧ (n ≤ k → wrap k n mode = n - 1) := by
  unfold wrap
  split <;> first | omega | split <;> omega

theorem repeatPeriod (k n times : Int) (pos : 0 < n) :
    wrap (k + times * n) n 3 = wrap k n 3 := by
  simp [wrap, phaseEq _ n pos]

theorem mirrorPeriod (k n times : Int) (pos : 0 < n) :
    wrap (k + times * (2 * n)) n 4 = wrap k n 4 := by
  simp [wrap, phaseEq _ (2 * n) (by omega)]

/- The fold lies between two texel centers, so -1 and 0 both sample 0.
   The same reflection repeats at the far edge between n - 1 and n. -/
theorem mirrorReflection (k n : Int) (pos : 0 < n) :
    wrap (2 * n - 1 - k) n 4 = wrap k n 4 := by
  have p : 0 < 2 * n := by omega
  have lo := Int.emod_nonneg k (by omega : 2 * n ≠ 0)
  have hi := Int.emod_lt_of_pos k p
  have reverse : (2 * n - 1 - k) % (2 * n) = 2 * n - 1 - k % (2 * n) := by
    rw [← Int.sub_emod_emod, Int.emod_eq_of_lt (by omega) (by omega)]
  simp [wrap, phaseEq _ _ p, reverse]
  split <;> split <;> omega

theorem mirrorOrigin (k n : Int) (pos : 0 < n) :
    wrap (-1 - k) n 4 = wrap k n 4 := by
  rw [← mirrorPeriod (-1 - k) n 1 pos,
      show -1 - k + 1 * (2 * n) = 2 * n - 1 - k by omega, mirrorReflection k n pos]

structure Axis where
  origin : Nat
  count : Nat
  extent : Nat
  positive : 0 < count
  fits : origin + count ≤ extent
  limit : extent ≤ 2048

def Axis.atTexel (a : Axis) (k mode : Int) :=
  a.origin + (wrap k a.count mode).toNat

theorem axisBounds (a : Axis) (k mode : Int) :
    let i := a.atTexel k mode
    a.origin ≤ i ∧ i < a.origin + a.count ∧ i < a.extent := by
  have pos := a.positive
  have fit := a.fits
  have bound := wrapBounds k a.count mode (by omega)
  dsimp [Axis.atTexel]
  omega

structure Slot where
  x : Axis
  y : Axis

def Slot.inside (s : Slot) (x y : Nat) :=
  s.x.origin ≤ x ∧ x < s.x.origin + s.x.count ∧
  s.y.origin ≤ y ∧ y < s.y.origin + s.y.count

def Slot.offset (s : Slot) (x y : Nat) := 4 * (y * s.x.extent + x)

theorem tapInside (s : Slot) (u v mode : Int) :
    s.inside (s.x.atTexel u mode) (s.y.atTexel v mode) := by
  have hx := axisBounds s.x u mode
  have hy := axisBounds s.y v mode
  exact ⟨hx.1, hx.2.1, hy.1, hy.2.1⟩

theorem payloadLimit (s : Slot) : 4 * (s.y.extent * s.x.extent) ≤ 16777216 :=
  Nat.mul_le_mul_left 4 (Nat.mul_le_mul s.y.limit s.x.limit)

theorem loadBounds (s : Slot) (x y : Nat) (hit : s.inside x y) :
    let a := s.offset x y
    a % 4 = 0 ∧ a + 4 ≤ 4 * (s.y.extent * s.x.extent) ∧ a + 4 ≤ 16777216 := by
  unfold Slot.inside at hit
  have fx := s.x.fits
  have fy := s.y.fits
  have row := Nat.mul_le_mul_right s.x.extent (show y + 1 ≤ s.y.extent by omega)
  rw [Nat.add_mul, Nat.one_mul] at row
  have limit := payloadLimit s
  dsimp [Slot.offset]
  omega

/- Each tap uses the original atlas stride even if its slot spans
   only part of a row. A distinct pixel cannot alias one of its bytes. -/
theorem disjoint (s : Slot) (x y x' y' : Nat) (first : x < s.x.extent)
    (second : x' < s.x.extent) (diff : x ≠ x' ∨ y ≠ y') :
    s.offset x y + 4 ≤ s.offset x' y' ∨ s.offset x' y' + 4 ≤ s.offset x y := by
  unfold Slot.offset
  by_cases up : y < y'
  · have order := Nat.mul_le_mul_right s.x.extent (show y + 1 ≤ y' from up)
    rw [Nat.add_mul, Nat.one_mul] at order
    omega
  by_cases down : y' < y
  · have order := Nat.mul_le_mul_right s.x.extent (show y' + 1 ≤ y from down)
    rw [Nat.add_mul, Nat.one_mul] at order
    omega
  have eq : y = y' := by omega
  subst y'
  omega

theorem noBleed (s : Slot) (u v mode : Int) (x y : Nat)
    (column : x < s.x.extent) (outside : ¬s.inside x y) :
    let a := s.offset (s.x.atTexel u mode) (s.y.atTexel v mode)
    a + 4 ≤ s.offset x y ∨ s.offset x y + 4 ≤ a := by
  apply disjoint s _ _ _ _ (axisBounds s.x u mode).2.2 column
  by_cases same : s.x.atTexel u mode = x
  · right
    intro also
    rw [← same, ← also] at outside
    exact outside (tapInside s u v mode)
  · exact .inl same

/- The nearest tap uses zero offsets. The two independent bits cover
   all four bilinear taps, even when adding one crosses a slot seam. -/
theorem sampleBounds (s : Slot) (u v mode : Int) (dx dy : Fin 2) (channel : Fin 4) :
    let x := s.x.atTexel (u + dx.val) mode
    let y := s.y.atTexel (v + dy.val) mode
    let a := s.offset x y
    s.inside x y ∧ a % 4 = 0 ∧
      a + channel.val < 4 * (s.y.extent * s.x.extent) ∧ a + channel.val < 16777216 := by
  have hit := tapInside s (u + dx.val) (v + dy.val) mode
  have bound := loadBounds s _ _ hit
  refine ⟨hit, bound.1, ?_⟩
  dsimp at bound ⊢
  omega

end Image
