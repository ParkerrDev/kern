import Init

/- Mathematical model for Rune's triangle coverage. Pixel indices and
   vertices in the hard-edge model are integers. The soft-edge bounds
   start at the signed distance and the projection test, after computing
   a normal. The compiler, binary32 operations and ISA are trusted. -/
namespace Coverage

abbrev Point := Int × Int

def side (a b c : Point) : Int :=
  (b.1-a.1)*(c.2-a.2) - (b.2-a.2)*(c.1-a.1)

def sample (a b p : Point) : Int :=
  (b.1-a.1)*(2*p.2+1-2*a.2) - (b.2-a.2)*(2*p.1+1-2*a.1)

def swap (a b : Point) : Prop :=
  a.1 > b.1 ∨ (a.1 = b.1 ∧ a.2 > b.2)

instance (a b : Point) : Decidable (swap a b) := by
  unfold swap
  infer_instance

def owns (a b p : Point) (s : Int) : Prop :=
  if swap a b then (s < 0 ↔ sample a b p ≤ 0)
  else (0 < s ↔ 0 ≤ sample a b p)

def canonical (a b c p : Point) : Prop :=
  if swap a b then (0 < side b a c ↔ 0 ≤ sample b a p)
  else (0 < side a b c ↔ 0 ≤ sample a b p)

theorem flipSide (a b c : Point) : side b a c = -side a b c := by
  unfold side
  grind

theorem flipSample (a b p : Point) : sample b a p = -sample a b p := by
  unfold sample
  grind

theorem cyclic (a b c : Point) : side a b c = side b c a := by
  unfold side
  grind

theorem canonicalEdge (a b c p : Point) :
    owns a b p (side a b c) ↔ canonical a b c p := by
  unfold owns canonical
  rw [flipSide, flipSample]
  split <;> omega

theorem reversal (a b c p : Point) :
    canonical a b c p ↔ canonical b a c p := by
  by_cases eq : a = b
  · rw [eq]
  have ne : a.1 ≠ b.1 ∨ a.2 ≠ b.2 := by
    cases a
    cases b
    simp_all
    omega
  unfold canonical
  split <;> split <;> unfold swap at * <;> omega

/- Opposite vertices on strictly opposite sides ensure unique ownership
   of the shared edge, including a pixel exactly on its supporting line. -/
theorem shared (a b c d p : Point) (left : 0 < side a b c) (right : side a b d < 0) :
    owns a b p (side a b c) ↔ ¬ owns b a p (side b a d) := by
  rw [canonicalEdge, canonicalEdge, reversal b a d, ← canonicalEdge, ← canonicalEdge]
  unfold owns
  split <;> omega

def triangle (a b c p : Point) : Prop :=
  let s := side a b c
  owns a b p s ∧ owns b c p s ∧ owns c a p s

theorem triangleRule (a b c p : Point) :
    triangle a b c p ↔ canonical a b c p ∧ canonical b c a p ∧ canonical c a b p := by
  unfold triangle
  dsimp only
  rw [canonicalEdge, cyclic a b c, canonicalEdge, cyclic b c a, canonicalEdge]

theorem reorder (a b c p : Point) :
    (triangle a b c p ↔ triangle b c a p) ∧ (triangle a b c p ↔ triangle c b a p) := by
  simp only [triangleRule]
  rw [reversal c b a, reversal b a c, reversal a c b]
  grind

private theorem positiveScale (n x : Int) (hn : 0 < n) :
    (0 ≤ n*x ↔ 0 ≤ x) ∧ (n*x ≤ 0 ↔ x ≤ 0) := by
  by_cases h : 0 < x
  · have := Int.mul_pos hn h
    omega
  by_cases h' : x < 0
  · have := Int.mul_neg_of_pos_of_neg hn h'
    omega
  have hx : x = 0 := by omega
  simp [hx]

theorem square (n x y : Int) (hx : 0 ≤ x ∧ x < n) (hy : 0 ≤ y ∧ y < n) :
    (triangle (0,0) (n,0) (n,n) (x,y) ↔ y < x) ∧
    (triangle (n,n) (0,n) (0,0) (x,y) ↔ x ≤ y) := by
  have hn : 0 < n := by omega
  have big : 0 < n*n := Int.mul_pos hn hn
  have diag : sample (n,n) (0,0) (x,y) = n*(2*x-2*y) := by
    unfold sample
    grind
  have diag' : sample (0,0) (n,n) (x,y) = n*(2*y-2*x) := by
    unfold sample
    grind
  have top : sample (0,0) (n,0) (x,y) = n*(2*y+1) := by simp [sample]
  have right : sample (n,0) (n,n) (x,y) = n*(2*n-2*x-1) := by
    unfold sample
    grind
  have bottom : sample (n,n) (0,n) (x,y) = n*(2*n-2*y-1) := by
    unfold sample
    grind
  have left : sample (0,n) (0,0) (x,y) = n*(2*x+1) := by
    unfold sample
    grind
  have big' : side (n,n) (0,n) (0,0) = n*n := by
    unfold side
    grind
  have nz : n ≠ 0 := by omega
  have zn : ¬ 0 > n := by omega
  simp only [triangle, owns, diag, diag', top, right, bottom, left, big',
    (positiveScale n _ hn).1, (positiveScale n _ hn).2]
  simp [swap, side, hn, zn, nz, Ne.symm nz, big]
  omega

/- In the integer shader's 2048-pixel domain both products and their
   difference fit the 24 significant bits of binary32, even in half units.
   This bound does not extend to arbitrary fractional input vertices. -/
theorem determinant (dx dy u v : Int) (hx : dx.natAbs ≤ 2048) (hy : dy.natAbs ≤ 2048)
    (hu : u.natAbs ≤ 4095) (hv : v.natAbs ≤ 4095) :
    (dx*v).natAbs < 2^23 ∧ (dy*u).natAbs < 2^23 ∧ (dx*v-dy*u).natAbs < 2^24 := by
  have x : (dx*v).natAbs ≤ 2048*4095 := Int.natAbs_mul dx v ▸ Nat.mul_le_mul hx hv
  have y : (dy*u).natAbs ≤ 2048*4095 := Int.natAbs_mul dy u ▸ Nat.mul_le_mul hy hu
  omega

def inside (n : Int) (p : Point) := 0 ≤ p.1 ∧ p.1 ≤ n ∧ 0 ≤ p.2 ∧ p.2 ≤ n

theorem integerDomain (a b c p : Point)
    (ha : inside 2048 a) (hb : inside 2048 b) (hc : inside 2048 c) (hp : inside 2047 p) :
    (side a b c).natAbs < 2^24 ∧ (sample a b p).natAbs < 2^24 := by
  unfold inside at *
  have dx : (b.1-a.1).natAbs ≤ 2048 := by omega
  have dy : (b.2-a.2).natAbs ≤ 2048 := by omega
  exact ⟨(determinant _ _ (c.1-a.1) (c.2-a.2) dx dy (by omega) (by omega)).2.2,
    (determinant _ _ (2*p.1+1-2*a.1) (2*p.2+1-2*a.2) dx dy (by omega) (by omega)).2.2⟩

/- Use units of 2^-149, the smallest binary32 subnormal. Every finite
   binary32 value has such an encoding. Intermediate expressions here
   use exact integers and carry their powers of the scale explicitly. -/
def unit : Int := 2^149
def half : Int := 2^148
def normalized (v : Int) := 0 ≤ v ∧ v ≤ unit

def soften (d t : Int) : Int :=
  if t < 0 ∨ t > unit then (if d ≥ 0 then unit else 0)
  else max 0 (min unit (d + half))

theorem softBounds (d t : Int) : normalized (soften d t) := by
  unfold normalized soften unit half
  split
  · split <;> omega
  · omega

theorem softPair (d t : Int) (inside : normalized t) :
    soften d t + soften (-d) t = unit := by
  unfold normalized unit at inside
  unfold soften unit half
  split <;> omega

theorem pastEndpoint (d t : Int) (outside : ¬normalized t) :
    soften d t = if d ≥ 0 then unit else 0 := by
  unfold normalized at outside
  unfold soften
  split <;> omega

/- Exact edge products for three normalized factors. The hard-edge
   factors are either 0 or unit. The same bound covers every mask. -/
theorem opacityProduct (a b c opacity : Int)
    (ha : normalized a) (hb : normalized b) (hc : normalized c) (hs : normalized opacity) :
    0 ≤ a*b*c*opacity ∧ a*b*c*opacity ≤ unit*unit*unit*unit := by
  have ab := Int.mul_nonneg ha.1 hb.1
  have abc := Int.mul_nonneg ab hc.1
  have upper := Int.mul_le_mul ha.2 hb.2 hb.1 (show 0 ≤ unit by decide)
  have upper' := Int.mul_le_mul upper hc.2 hc.1 (by decide)
  exact ⟨Int.mul_nonneg abc hs.1, Int.mul_le_mul upper' hs.2 hs.1 (by decide)⟩

/- Source-over combines a premultiplied source alpha s with destination
   alpha d. In exact arithmetic the result cannot reduce either opacity. -/
def over (s d : Int) := s*unit + d*(unit-s)

theorem overBounds (s d : Int) (hs : normalized s) (hd : normalized d) :
    s*unit ≤ over s d ∧ d*unit ≤ over s d ∧ over s d ≤ unit*unit := by
  have lhs := Int.mul_nonneg hd.1 (Int.sub_nonneg.mpr hs.2)
  have rhs := Int.mul_nonneg hs.1 (Int.sub_nonneg.mpr hd.2)
  have top := Int.mul_nonneg (Int.sub_nonneg.mpr hs.2) (Int.sub_nonneg.mpr hd.2)
  unfold over
  grind

/- The final conversion starts with the already rounded, clamped alpha
   times 255. Adding 2^23 puts that sum in a binade with spacing one.
   We assume the biased addition chooses a nearest representable value
   and subtraction of the bias recovers its integral offset n. Either
   choice at a tie works, so this includes ties to even. -/
def bias : Int := 8388608
def nearest (v n : Int) : Prop :=
  -half ≤ bias*unit + v - (bias+n)*unit ∧ bias*unit + v - (bias+n)*unit ≤ half

def byte (v n : Int) : Int := if v - n*unit = half then n+1 else n

theorem biasedRange (v n : Int) (bounded : 0 ≤ v ∧ v ≤ 255*unit) (rounded : nearest v n) :
    2^23 ≤ bias+n ∧ bias+n < 2^24 ∧ 0 ≤ n ∧ n ≤ 255 := by
  unfold nearest bias half unit at *
  omega

/- For n > 0 the two operands are within a factor of two (Sterbenz's
   condition). For n = 0 the subtraction is the identity. This is the
   arithmetic precondition for testing the residual exactly. -/
theorem residualRange (v n : Int) (bounded : 0 ≤ v ∧ v ≤ 255*unit) (rounded : nearest v n) :
    n = 0 ∨ (n*unit ≤ 2*v ∧ v ≤ 2*(n*unit)) := by
  unfold nearest bias half unit at *
  omega

theorem byteCorrect (v n : Int) (bounded : 0 ≤ v ∧ v ≤ 255*unit) (rounded : nearest v n) :
    byte v n = (v+half)/unit ∧ 0 ≤ byte v n ∧ byte v n ≤ 255 := by
  unfold byte
  unfold nearest bias half unit at *
  split <;> omega

/- Both first_center and the sRGB threshold search split the half-open
   interval at its midpoint. The caller supplies a monotone comparison
   with a cut k, including the cases where no entry or every entry passes. -/
def lowerBound (before : Nat → Bool) (lo hi : Nat) : Nat :=
  if lo < hi then
    let mid := (lo + hi) / 2
    if before mid then lowerBound before (mid+1) hi else lowerBound before lo mid
  else lo
termination_by hi - lo
decreasing_by all_goals omega

theorem lowerBoundCorrect (before : Nat → Bool) (k lo hi : Nat)
    (left : lo ≤ k) (right : k ≤ hi)
    (cut : ∀ i, lo ≤ i → i < hi → (before i = true ↔ i < k)) :
    lowerBound before lo hi = k := by
  rw [lowerBound]
  split
  · dsimp only
    have h := cut ((lo + hi) / 2) (by omega) (by omega)
    split
    · rename_i hit
      have pass := h.mp hit
      exact lowerBoundCorrect before k _ _ (by omega) right
        (fun i a b => cut i (by omega) b)
    · rename_i miss
      have fail := mt h.mpr miss
      exact lowerBoundCorrect before k _ _ left (by omega)
        (fun i a b => cut i a (by omega))
  · omega
termination_by hi - lo
decreasing_by all_goals omega

theorem frameChannel (w h x y channel : Nat)
    (width : w ≤ 4096) (height : h ≤ 4096)
    (column : x < w) (row : y < h) (rgba : channel < 4) :
    4 * (y*w + x) + channel < 4 * (w*h) ∧ 4 * (w*h) ≤ 67108864 := by
  have next := Nat.mul_le_mul_right w row
  change (y + 1) * w ≤ h * w at next
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm h w] at next
  have capacity := Nat.mul_le_mul width height
  omega

theorem budgetFits (w h count : Nat)
    (width : w ≤ 4096) (height : h ≤ 4096) (limit : count ≤ 65536) :
    w*h*count < 2^63 := by
  have bound := Nat.mul_le_mul (Nat.mul_le_mul width height) limit
  omega

end Coverage
