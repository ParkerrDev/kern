import Init

/- Packed Rune RGBA8 mip levels. Offsets start at the first pixel byte.
   The model excludes stream headers, color calculations and floating-point
   rounding of sampling coordinates. -/
namespace MipChain

structure Size where
  w : Nat
  h : Nat
  deriving DecidableEq

def one : Size := ⟨1, 1⟩
def half (n : Nat) := max 1 (n / 2)
def Size.next (s : Size) : Size := ⟨half s.w, half s.h⟩
def Size.bytes (s : Size) := 4 * (s.w * s.h)
def Fits (s : Size) (d : Nat) :=
  1 ≤ s.w ∧ s.w ≤ 2^d ∧ 1 ≤ s.h ∧ s.h ≤ 2^d

def level (s : Size) : Nat → Size
  | 0 => s
  | i+1 => level s.next i

def offset (s : Size) : Nat → Nat
  | 0 => 0
  | i+1 => s.bytes + offset s.next i

/- Use the exponent of the maximum side as fuel. The proof below rules
   out exhausting it before the first 1×1 level, including thin images. -/
def count (s : Size) : Nat → Nat
  | 0 => 1
  | d+1 => if s = one then 1 else count s.next d + 1

def capacity (d : Nat) := 4 * (4^(d+1) - 1) / 3

theorem stepBound (s : Size) (d : Nat) (ok : Fits s (d+1)) : Fits s.next d := by
  have pos : 0 < 2^d := Nat.pow_pos (by decide)
  simp only [Fits, Size.next, half, Nat.pow_succ 2 d] at *
  omega

theorem levelBound (s : Size) (d : Nat) (ok : Fits s d) : s.bytes ≤ 4 * 4^d := by
  have area := Nat.mul_le_mul ok.2.1 ok.2.2.2
  rw [← Nat.mul_pow] at area
  exact Nat.mul_le_mul_left 4 area

theorem nextCapacity (d : Nat) : capacity (d+1) = 4 * 4^(d+1) + capacity d := by
  have pos : 0 < 4^(d+1) := Nat.pow_pos (by decide)
  unfold capacity
  rw [Nat.pow_succ 4 (d+1)]
  omega

theorem complete (s : Size) (d : Nat) (ok : Fits s d) :
    1 ≤ count s d ∧ count s d ≤ d+1 ∧
    level s (count s d - 1) = one ∧
    (∀ i, i+1 < count s d → level s i ≠ one) ∧
    offset s (count s d) ≤ capacity d := by
  induction d generalizing s with
  | zero =>
    have eq : s = one := by
      cases s
      simp only [Fits, Nat.pow_zero] at ok
      unfold one
      congr 1 <;> omega
    subst s
    simp [count, level, offset, one, Size.bytes, capacity]
  | succ d ih =>
    rw [count, nextCapacity]
    split
    · subst s
      have pos : 0 < 4^(d+1) := Nat.pow_pos (by decide)
      simp only [offset, Size.bytes, one]
      refine ⟨by omega, by omega, rfl, ?_, by omega⟩
      intro i h
      omega
    · rename_i larger
      obtain ⟨pos, depth, last, unique, tail⟩ := ih s.next (stepBound s d ok)
      refine ⟨by omega, by omega, ?_, ?_, ?_⟩
      · rw [Nat.add_sub_cancel, show count s.next d = (count s.next d - 1) + 1 by omega]
        exact last
      · intro i hi
        cases i with
        | zero => exact larger
        | succ i => exact unique i (by omega)
      · rw [offset]
        exact Nat.add_le_add (levelBound s (d+1) ok) tail

theorem full (s : Size) (ok : Fits s 13) :
    count s 13 ≤ 14 ∧ offset s (count s 13) ≤ 357913940 :=
  ⟨(complete s 13 ok).2.1, (complete s 13 ok).2.2.2.2⟩

theorem compact (s : Size) (ok : Fits s 10) :
    count s 10 ≤ 11 ∧ offset s (count s 10) ≤ 5592404 :=
  ⟨(complete s 10 ok).2.1, (complete s 10 ok).2.2.2.2⟩

theorem tight :
    let a : Size := ⟨8192, 8192⟩
    let b : Size := ⟨1024, 1024⟩
    count a 13 = 14 ∧ offset a (count a 13) = 357913940 ∧
    count b 10 = 11 ∧ offset b (count b 10) = 5592404 := by decide

theorem contiguous (s : Size) (i : Nat) :
    offset s (i+1) = offset s i + (level s i).bytes := by
  induction i generalizing s with
  | zero => simp [offset, level]
  | succ i ih =>
    rw [offset, ih, offset, level, Nat.add_assoc]

theorem ordered (s : Size) (i j : Nat) (le : i ≤ j) : offset s i ≤ offset s j := by
  induction j with
  | zero => simp [show i = 0 by omega]
  | succ j ih =>
    by_cases eq : i = j+1
    · exact eq ▸ Nat.le_refl _
    · rw [contiguous]
      exact Nat.le_trans (ih (by omega)) (Nat.le_add_right _ _)

def contains (s : Size) (i a : Nat) :=
  offset s i ≤ a ∧ a < offset s i + (level s i).bytes

theorem disjoint (s : Size) (i j a b : Nat) (lt : i < j)
    (ha : contains s i a) (hb : contains s j b) : a < b := by
  have sep := ordered s (i+1) j lt
  rw [contiguous] at sep
  exact Nat.lt_of_lt_of_le ha.2 (Nat.le_trans sep hb.1)

theorem covered (s : Size) (n a : Nat) (ha : a < offset s n) :
    ∃ i, i < n ∧ contains s i a := by
  induction n with
  | zero => simp [offset] at ha
  | succ n ih =>
    by_cases prev : a < offset s n
    · obtain ⟨i, hi, atLevel⟩ := ih prev
      exact ⟨i, by omega, atLevel⟩
    · rw [contiguous] at ha
      exact ⟨n, by omega, by omega, ha⟩

def address (base width x y : Nat) (c : Fin 4) :=
  base + 4 * (y * width + x) + c.val

theorem pixel (s : Size) (base x y : Nat) (hx : x < s.w) (hy : y < s.h) (c : Fin 4) :
    base ≤ address base s.w x y c ∧ address base s.w x y c < base + s.bytes := by
  have row := Nat.mul_le_mul_right s.w hy
  change (y + 1) * s.w ≤ s.h * s.w at row
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm s.h] at row
  unfold address Size.bytes
  omega

theorem stored (s : Size) (d i x y : Nat) (ok : Fits s d) (live : i < count s d)
    (hx : x < (level s i).w) (hy : y < (level s i).h) (c : Fin 4) :
    let a := address (offset s i) (level s i).w x y c
    contains s i a ∧ a < capacity d := by
  have hit := pixel (level s i) (offset s i) x y hx hy c
  have span := ordered s (i+1) (count s d) live
  rw [contiguous] at span
  exact ⟨hit, Nat.lt_of_lt_of_le hit.2 (Nat.le_trans span (complete s d ok).2.2.2.2)⟩

theorem evenTap (s : Size) (base x y : Nat) (hx : x < s.w / 2) (hy : y < s.h / 2)
    (u v : Fin 2) (c : Fin 4) :
    let a := address base s.w (2*x + u.val) (2*y + v.val) c
    base ≤ a ∧ a < base + s.bytes :=
  pixel s base _ _ (by omega) (by omega) c

/- An area tap lies between the floor of the lower edge and the ceiling
   of the upper edge, exclusive at the top. Both refer to the source grid. -/
def first (n i : Nat) := i * n / half n
def stop (n i : Nat) := ((i+1) * n + half n - 1) / half n

theorem window (n i : Nat) (pos : 0 < n) (hi : i < half n) :
    first n i < stop n i ∧ stop n i ≤ n := by
  have m : 0 < half n := by unfold half; omega
  have upper : (i+1) * n ≤ half n * n := Nat.mul_le_mul_right n hi
  have lower : half n * first n i ≤ i * n := Nat.mul_div_le _ _
  rw [Nat.mul_comm (half n) n] at upper
  have same : (i+1) * n = i*n + n := by rw [Nat.add_mul, Nat.one_mul]
  unfold stop
  constructor
  · apply (Nat.le_div_iff_mul_le m).mpr
    rw [Nat.succ_mul, Nat.mul_comm (first n i)]
    omega
  · apply (Nat.div_le_iff_le_mul m).mpr
    omega

theorem areaTap (s : Size) (base x y u v : Nat) (w : 0 < s.w) (h : 0 < s.h)
    (hx : x < half s.w) (hy : y < half s.h) (c : Fin 4)
    (ix : first s.w x ≤ u ∧ u < stop s.w x)
    (iy : first s.h y ≤ v ∧ v < stop s.h y) :
    base ≤ address base s.w u v c ∧ address base s.w u v c < base + s.bytes :=
  pixel s base u v (Nat.lt_of_lt_of_le ix.2 (window _ _ w hx).2)
    (Nat.lt_of_lt_of_le iy.2 (window _ _ h hy).2) c

theorem noDroppedTexels (n u : Nat) (hu : u < n) :
    ∃ i, i < half n ∧ first n i ≤ u ∧ u < stop n i := by
  have pos : 0 < n := by omega
  have m : 0 < half n := by unfold half; omega
  let i := u * half n / n
  have left : n * i ≤ u * half n := Nat.mul_div_le _ _
  have right : u * half n < (i+1) * n :=
    (Nat.div_lt_iff_lt_mul pos).mp (Nat.lt_succ_self i)
  refine ⟨i, (Nat.div_lt_iff_lt_mul pos).mpr ?_, ?_, ?_⟩
  · rw [Nat.mul_comm (half n) n]
    exact Nat.mul_lt_mul_of_pos_right hu m
  · unfold first
    apply (Nat.div_le_iff_le_mul m).mpr
    rw [Nat.mul_comm i]
    omega
  · unfold stop
    apply (Nat.le_div_iff_mul_le m).mpr
    rw [Nat.succ_mul]
    omega

theorem threeTaps (n i : Nat) (pos : 0 < n) (hi : i < half n) :
    stop n i ≤ first n i + 3 := by
  by_cases single : n = 1
  · have bound := (window n i pos hi).2
    omega
  have m : 0 < half n := by unfold half; omega
  have lo : 2 * half n ≤ n := by unfold half; omega
  have high : n ≤ 2 * half n + 1 := by unfold half; omega
  have a : i*2 ≤ first n i := by
    apply (Nat.le_div_iff_mul_le m).mpr
    rw [Nat.mul_assoc]
    exact Nat.mul_le_mul_left i lo
  have b := Nat.mul_le_mul_left (i+1) high
  rw [Nat.mul_add, Nat.mul_one, ← Nat.mul_assoc, Nat.add_mul i 1 2, Nat.one_mul,
    Nat.add_mul (i*2) 2] at b
  have lower := Nat.mul_le_mul_right (half n) a
  unfold stop
  apply (Nat.div_le_iff_le_mul m).mpr
  rw [Nat.add_mul (first n i) 3]
  omega

/- The loop clamps its exclusive right and bottom indices. Even inexact
   rounded endpoints cannot extend a nonnegative read past the source. -/
theorem clampedTap (s : Size) (base x y right bottom : Nat) (c : Fin 4)
    (hx : x < min s.w right) (hy : y < min s.h bottom) :
    base ≤ address base s.w x y c ∧ address base s.w x y c < base + s.bytes :=
  pixel s base x y (by omega) (by omega) c

/- The box loop increments p by eight bytes per output column. Its four
   sources begin at p, p+4, q=p+4*w and q+4. -/
theorem boxAddress (base w x y : Nat) (c : Fin 4) (u v : Fin 2) :
    base + y*w*8 + x*8 + v.val*(4*w) + 4*u.val + c.val =
    address base w (2*x + u.val) (2*y + v.val) c := by
  unfold address
  rw [Nat.add_mul, Nat.mul_assoc 2 y w, Nat.mul_left_comm v.val 4 w]
  omega

theorem linearAverage (r g b t : Fin 65536) (a c d e : Fin 256) :
    let biased := r.val*a.val + g.val*c.val + b.val*d.val + t.val*e.val + 510
    biased < 2^32 ∧ biased / 1020 ≤ 65535 ∧
      (r.val + g.val + b.val + t.val + 2) / 4 ≤ 65535 ∧
      (a.val + c.val + d.val + e.val + 2) / 4 ≤ 255 := by
  have bound (x : Fin 65536) (y : Fin 256) : x.val * y.val ≤ 65535 * 255 :=
    Nat.mul_le_mul (by omega) (by omega)
  have h1 := bound r a
  have h2 := bound g c
  have h3 := bound b d
  have h4 := bound t e
  dsimp
  omega

end MipChain
