import Init

/- Rune layer blur. Exact rational scaling describes the intended filter.
   The storage proofs use the checked integer dimensions alone, so they
   do not require an exact floating-point division or tap weight. They
   assume the renderer uses the modeled pass order, bounds and offsets. -/
namespace Blur

def ceilDiv (n d : Nat) := (n + d - 1) / d

theorem ceilSpec (n d : Nat) (positive : 0 < d) :
    n ≤ ceilDiv n d * d ∧ ceilDiv n d * d < n + d := by
  have lo := Nat.div_mul_le_self (n + d - 1) d
  have hi := Nat.lt_mul_div_succ (n + d - 1) positive
  rw [Nat.mul_add, Nat.mul_one, Nat.mul_comm d] at hi
  unfold ceilDiv
  omega

/- For a scale num/den in [1,8], rounding up the reduced extent never
   loses the last texel or asks for a larger destination. -/
theorem reducedExtent (n num den : Nat) (size : 0 < n) (denom : 0 < den)
    (lower : den ≤ num) (upper : num ≤ 8 * den) :
    let r := ceilDiv (n * den) num
    1 ≤ r ∧ r ≤ n ∧ n ≤ 8 * r := by
  let r := ceilDiv (n * den) num
  have pos : 0 < num := by omega
  have spec : n * den ≤ r * num ∧ r * num < n * den + num := ceilSpec _ _ pos
  have small : r ≤ n := by
    have bound := Nat.mul_le_mul_left n lower
    apply Nat.le_of_lt_add_one
    apply Nat.lt_of_mul_lt_mul_right (a := num)
    rw [Nat.add_mul, Nat.one_mul]
    omega
  have cover : n ≤ 8 * r := by
    have bound := Nat.mul_le_mul_left r upper
    rw [← Nat.mul_assoc, Nat.mul_comm r 8] at bound
    exact Nat.le_of_mul_le_mul_right (Nat.le_trans spec.1 bound) denom
  exact ⟨show 1 ≤ r by omega, small, cover⟩

/- An area-prefilter sample at i covers [i*n/r, (i+1)*n/r).
   Fractional endpoints can touch one extra source texel. -/
theorem areaInterval (n r i : Nat) (small : r ≤ n) (cover : n ≤ 8 * r) (hit : i < r) :
    let lo := i * n / r
    let hi := ceilDiv ((i + 1) * n) r
    lo < hi ∧ hi ≤ n ∧ hi ≤ lo + 9 := by
  have pos : 0 < r := by omega
  have spec := ceilSpec ((i + 1) * n) r pos
  have ends := Nat.mul_le_mul_right n hit
  change (i + 1) * n ≤ r * n at ends
  rw [Nat.mul_comm r n] at ends
  have floor := Nat.div_mul_le_self (i * n) r
  have next := Nat.lt_mul_div_succ (i * n) pos
  rw [Nat.mul_add, Nat.mul_one, Nat.mul_comm r] at next
  have gap : (i + 1) * n = i * n + n := by rw [Nat.add_mul, Nat.one_mul]
  dsimp
  constructor
  · apply Nat.lt_of_mul_lt_mul_right (a := r)
    omega
  constructor
  · apply Nat.le_of_lt_add_one
    apply Nat.lt_of_mul_lt_mul_right (a := r)
    rw [Nat.add_mul n 1 r, Nat.one_mul]
    omega
  · apply Nat.le_of_lt_add_one
    apply Nat.lt_of_mul_lt_mul_right (a := r)
    rw [Nat.add_mul _ 1 r, Nat.one_mul, Nat.add_mul _ 9 r]
    omega

structure Size where
  w : Nat
  h : Nat
  deriving DecidableEq

def Size.area (s : Size) := s.w * s.h

def Size.fits (s full : Size) := s.w ≤ full.w ∧ s.h ≤ full.h

theorem areaMonotone {s full : Size} (fits : s.fits full) : s.area ≤ full.area :=
  Nat.mul_le_mul fits.1 fits.2

def Size.inside (s : Size) (x y : Int) : Prop :=
  0 ≤ x ∧ x < s.w ∧ 0 ≤ y ∧ y < s.h

instance (s : Size) (x y : Int) : Decidable (s.inside x y) := by
  unfold Size.inside
  infer_instance

def pixel (s : Size) (x y : Int) := y.toNat * s.w + x.toNat

theorem pixelBound (s : Size) (x y : Int) (hit : s.inside x y) :
    pixel s x y < s.area := by
  unfold Size.inside at hit
  have row : y.toNat + 1 ≤ s.h := by omega
  have upper := Nat.mul_le_mul_right s.w row
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm s.h] at upper
  unfold pixel Size.area
  omega

structure View where
  start : Nat
  size : Size

def View.stop (v : View) := v.start + v.size.area

def channel (v : View) (x y : Int) (k : Fin 4) :=
  16 * (v.start + pixel v.size x y) + 4 * k.val

theorem channelBounds (v : View) (x y : Int) (k : Fin 4) (hit : v.size.inside x y) :
    let a := channel v x y k
    16 * v.start ≤ a ∧ a + 4 ≤ 16 * v.stop ∧ a % 4 = 0 := by
  have bound := pixelBound _ _ _ hit
  dsimp [channel, View.stop]
  omega

/- Zero extension checks both coordinates before flattening a tap.
   A negative column must not wrap onto the preceding row. -/
def tap (v : View) (x y : Int) (k : Fin 4) : Option Nat :=
  if v.size.inside x y then some (channel v x y k) else none

theorem tapBounds (v : View) (x y : Int) (k : Fin 4) (room : v.stop ≤ 1048576) :
    (¬v.size.inside x y ∧ tap v x y k = none) ∨
    ∃ a, tap v x y k = some a ∧ 16 * v.start ≤ a ∧ a + 4 ≤ 16777216 := by
  by_cases hit : v.size.inside x y
  · have safe := channelBounds _ _ _ k hit
    exact .inr ⟨_, ite_eq_left hit, safe.1, by omega⟩
  · exact .inl ⟨hit, ite_eq_right hit⟩

/- The vertical pass swaps dimensions, pitch and stride. The same address
   rule covers a center tap, each checked neighbor and the output store. -/
def axisByte (v : View) (vertical : Bool) (line i : Nat) (k : Fin 4) :=
  let pitch := if vertical then 16 else v.size.w * 16
  let stride := if vertical then v.size.w * 16 else 16
  16 * v.start + line * pitch + i * stride + 4 * k.val

theorem axisAddress (v : View) (vertical : Bool) (line i : Nat) (k : Fin 4)
    (row : line < if vertical then v.size.w else v.size.h)
    (col : i < if vertical then v.size.h else v.size.w) :
    let a := axisByte v vertical line i k
    16 * v.start ≤ a ∧ a + 4 ≤ 16 * v.stop ∧ a % 4 = 0 := by
  cases vertical
  · have safe := channelBounds v i line k (by simp [Size.inside]; simp_all)
    have eq : axisByte v false line i k = channel v i line k := by
      simp [channel, pixel, axisByte, Nat.mul_add, ← Nat.mul_assoc line]
      omega
    dsimp only
    rw [eq]
    exact safe
  · have safe := channelBounds v line i k (by simp [Size.inside]; simp_all)
    have eq : axisByte v true line i k = channel v line i k := by
      simp [channel, pixel, axisByte, Nat.mul_add, ← Nat.mul_assoc i]
      omega
    dsimp only
    rw [eq]
    exact safe

def apart (src dst : View) :=
  src.stop ≤ dst.start ∨ dst.stop ≤ src.start

theorem separateChannels (src dst : View) (x y u v : Int) (k j : Fin 4)
    (sep : apart src dst) (read : src.size.inside x y) (write : dst.size.inside u v) :
    let a := channel src x y k
    let b := channel dst u v j
    a + 4 ≤ b ∨ b + 4 ≤ a := by
  have left := channelBounds _ _ _ k read
  have right := channelBounds _ _ _ j write
  unfold apart at sep
  dsimp
  omega

def safePass (base : Nat) (src dst : View) :=
  base ≤ src.start ∧ base ≤ dst.start ∧
  src.stop ≤ 1048576 ∧ dst.stop ≤ 1048576 ∧ apart src dst

/- The previous pass's destination becomes the next source. The final
   view must be the original full-resolution surface for composition. -/
def schedule (base : Nat) (src restored : View) : List View → Prop
  | [] => src = restored
  | dst :: rest => safePass base src dst ∧ schedule base dst restored rest

def outputs (base : Nat) (full reduced : Size) : List View :=
  let tmp := base + full.area
  if reduced = full then [⟨tmp, full⟩, ⟨base, full⟩]
  else [⟨tmp, reduced⟩, ⟨base, reduced⟩, ⟨tmp, reduced⟩, ⟨base, full⟩]

/- The first pass must store every reduced pixel after the live source.
   Later passes can reuse the source prefix, so this bound is exact. -/
theorem pipelineTight (base : Nat) (full reduced : Size) (fits : reduced.fits full) :
    schedule base ⟨base, full⟩ ⟨base, full⟩ (outputs base full reduced) ↔
      base + full.area + reduced.area ≤ 1048576 := by
  have bound := areaMonotone fits
  by_cases eq : reduced = full
  · subst reduced
    simp [outputs, schedule, safePass, apart, View.stop]
    omega
  · simp [outputs, eq, schedule, safePass, apart, View.stop]
    omega

theorem pipeline (base : Nat) (full reduced : Size)
    (fits : reduced.fits full) (room : base + full.w * full.h + reduced.w * reduced.h ≤ 1048576) :
    schedule base ⟨base, full⟩ ⟨base, full⟩ (outputs base full reduced) :=
  (pipelineTight base full reduced fits).mpr room

/- At the top of a pairing loop iteration x is the next odd distance.
   Underflow can remove a pair. Either way x advances by two. -/
inductive Pairing (radius : Nat) : Nat → Nat → Prop where
  | first : Pairing radius 1 1
  | skip {x n} : Pairing radius x n → x ≤ radius → Pairing radius (x + 2) n
  | keep {x n} : Pairing radius x n → x ≤ radius → Pairing radius (x + 2) (n + 1)

theorem pairInvariant {radius x n : Nat} (state : Pairing radius x n) :
    x % 2 = 1 ∧ x ≤ radius + 2 ∧ 1 ≤ n ∧ 2 * n ≤ x + 1 := by
  induction state <;> omega

theorem tapCapacity {radius x n : Nat} (state : Pairing radius x n) (limit : radius ≤ 192) :
    1 ≤ n ∧ n ≤ 1 + ceilDiv radius 2 ∧ n ≤ 97 ∧ n < 128 := by
  have bound := pairInvariant state
  unfold ceilDiv
  omega

theorem tapAppend {radius x n : Nat} (state : Pairing radius x n)
    (live : x ≤ radius) (limit : radius ≤ 192) :
    n < 97 ∧ n + 1 ≤ 97 ∧ radius + 1 - (x + 2) < radius + 1 - x := by
  have bound := pairInvariant state
  omega

/- A paired tap samples two neighbors at each of two opposite offsets.
   The center is one more sample. Charges count RGBA texels as units. -/
def axisCost (s : Size) (n : Nat) := s.area * (1 + 4 * (n - 1))

theorem axisBudget {s full : Size} (base n : Nat) (fits : s.fits full)
    (room : base + full.area + s.area ≤ 1048576) (taps : 1 ≤ n ∧ n ≤ 97) :
    s.area ≤ axisCost s n ∧ axisCost s n ≤ 201850880 := by
  have bound := areaMonotone fits
  have size : s.area ≤ 524288 := by omega
  have factor : 1 + 4 * (n - 1) ≤ 385 := by omega
  unfold axisCost
  exact ⟨Nat.le_mul_of_pos_right _ (by omega), Nat.mul_le_mul size factor⟩

/- Prefilter loops are clamped at the upper edge. Their lower endpoints
   come from flooring nonnegative products. The byte bound only needs
   those signs and the clamp, even if a rounded interval gains a texel. -/
theorem prefilterHit (s : Size) (x y first last top stop : Int)
    (left : 0 ≤ first) (above : 0 ≤ top)
    (column : first ≤ x ∧ x < min (s.w : Int) last)
    (row : top ≤ y ∧ y < min (s.h : Int) stop) : s.inside x y := by
  unfold Size.inside
  omega

theorem otherCosts (base : Nat) (full reduced : Size) (first last start stop : Nat)
    (room : base + full.area + reduced.area ≤ 1048576)
    (x : last ≤ full.w) (y : stop ≤ full.h) :
    (last - first) * (stop - start) ≤ full.area ∧ full.area ≤ 1048576 ∧
    full.area * 4 ≤ 4194304 ∧
    (full = reduced → full.area ≤ 524288 ∧ full.area * 4 ≤ 2097152) := by
  refine ⟨Nat.mul_le_mul (by omega) (by omega), by omega, by omega, ?_⟩
  intro eq
  subst reduced
  omega

theorem chargeFits (spent cost : Nat) (prior : spent ≤ 134217728) (bound : cost ≤ 201850880) :
    spent + cost < 2^63 ∧
    (spent + cost ≤ 134217728 ↔ cost ≤ 134217728 - spent) := by omega

/- An accepted sequence of charges retains exactly the requested work
   in pixel_work. A sequence that would exceed the limit fails. -/
def reserve (spent : Nat) : List Nat → Option Nat
  | [] => some spent
  | cost :: rest =>
    if spent + cost ≤ 134217728 then reserve (spent + cost) rest else none

theorem charges (costs : List Nat) (spent : Nat) (prior : spent ≤ 134217728) :
    reserve spent costs =
      if spent + costs.sum ≤ 134217728 then some (spent + costs.sum) else none := by
  induction costs generalizing spent with
  | nil => simp [reserve, prior]
  | cons cost rest ih =>
    by_cases ok : spent + cost ≤ 134217728
    · simp only [reserve, ok, ite_true, ih (spent + cost) ok, List.sum_cons, Nat.add_assoc]
      rfl
    · have tooMuch : ¬spent + (cost + rest.sum) ≤ 134217728 := by omega
      simp [reserve, ok, tooMuch]

end Blur
