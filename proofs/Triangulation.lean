import Geometry

namespace Geometry

/- Search starts at slot zero after every deletion. The reversed prefix
   stores the rejected candidates. The first and last live points are
   neighbours across the seam, just as in mesh_caps. -/
def clearOf (a b c p : Point) : Bool :=
  turn c a p < 0 || turn a b p < 0 || turn b c p < 0 || p == a || p == c

def ear (a b c : Point) (live : List Point) : Bool :=
  0 < turn a b c && live.all (clearOf a b c)

def seek (seen : List Point) : List Point → Option (Triangle × List Point)
  | [] => none
  | b :: more =>
    let live := more ++ seen.reverse
    let a := live.getLastD b
    let c := live.headD b
    if ear a b c live then some ((a,b,c), seen.reverse ++ more)
    else seek (b :: seen) more

def replay (ring : List Point) : List Triangle → Bool
  | [] => false
  | t :: ts =>
    if ts.isEmpty then ring == [t.1, t.2.1, t.2.2] && 0 < twice t
    else match seek [] ring with
         | none => false
         | some (found, next) => found == t && replay next ts

def pairs {α} (test : α → α → Bool) : List α → Bool
  | [] => true
  | x :: xs => xs.all (test x) && pairs test xs

def gap (a b c d : Int) : Bool := max a b < min c d || max c d < min a b

def sameSide (a b c d : Point) : Bool :=
  let x := turn a b c
  let y := turn a b d
  (0 < x && 0 < y) || (x < 0 && y < 0)

def validPair (u v : Arc) : Bool :=
  let (a,b) := u
  let (c,d) := v
  if b == c then turn a b d != 0
  else if d == a then turn c d b != 0
  else gap a.1 b.1 c.1 d.1 || gap a.2 b.2 c.2 d.2 ||
       sameSide a b c d || sameSide c d a b

def behind (a b : Point) (t : Triangle) : Bool :=
  turn a b t.1 ≤ 0 && turn a b t.2.1 ≤ 0 && turn a b t.2.2 ≤ 0

def separates (t u : Triangle) : Bool :=
  behind t.2.2 t.1 u || behind t.1 t.2.1 u || behind t.2.1 t.2.2 u

def apart (t u : Triangle) : Bool := separates t u || separates u t


theorem pairs_iff {α} (test : α → α → Bool) (xs : List α) :
    pairs test xs = true ↔ xs.Pairwise (fun a b => test a b = true) := by
  induction xs with
  | nil => simp [pairs]
  | cons x xs ih => simp [pairs, List.all_eq_true, ih]

private theorem seam (a b c : Point) (rest : List Point) :
    boundary b c (rest ++ [a]) = boundary a c rest ++ [(a,b)] := by
  induction rest generalizing c with
  | nil => rfl
  | cons x xs ih => simp [boundary, ih]

theorem rotateContour (a : Point) (xs : List Point) :
    (contour (a :: xs)).Perm (contour (xs ++ [a])) := by
  cases xs with
  | nil => exact .refl _
  | cons b rest =>
    simp only [contour, boundary, List.cons_append, seam]
    exact List.perm_append_comm (l₁ := [(a,b)])

theorem exchange (xs ys : List Point) :
    (contour (xs ++ ys)).Perm (contour (ys ++ xs)) := by
  induction xs generalizing ys with
  | nil => simp
  | cons x xs ih =>
    rw [List.cons_append]
    exact (rotateContour x _).trans (by simpa [List.append_assoc] using ih (ys ++ [x]))

/- A replayed step changes exactly the two incident edges, up to a
   cyclic change of the starting vertex. -/
structure Removal (ring : List Point) (t : Triangle) (next : List Point) : Prop where
  size : next.length + 1 = ring.length
  positive : 0 < twice t
  clear : ∀ p ∈ next, clearOf t.1 t.2.1 t.2.2 p
  edges : ∃ rest : List Arc,
    (contour ring).Perm ((t.1,t.2.1) :: (t.2.1,t.2.2) :: rest) ∧
    (contour next).Perm ((t.1,t.2.2) :: rest)

private theorem endpoints (xs : List Point) (enough : 2 ≤ xs.length) :
    ∃ a c rest, xs = c :: rest ++ [a] := by
  cases xs with
  | nil => contradiction
  | cons c ys =>
    cases eq : ys.reverse with
    | nil => simp_all
    | cons a rest =>
      have h := congrArg List.reverse eq
      simp only [List.reverse_reverse, List.reverse_cons] at h
      exact ⟨a, c, rest.reverse, by rw [h, List.cons_append]⟩

theorem seek_sound (seen todo : List Point) (t : Triangle) (next : List Point)
    (enough : 4 ≤ (seen.reverse ++ todo).length)
    (found : seek seen todo = some (t,next)) :
    Removal (seen.reverse ++ todo) t next := by
  induction todo generalizing seen with
  | nil => contradiction
  | cons b more ih =>
    rw [seek] at found
    split at found
    next chosen =>
      obtain ⟨a,c,rest,live⟩ := endpoints (more ++ seen.reverse) (by simp at enough ⊢; omega)
      have big := exchange seen.reverse (b::more)
      have small := exchange seen.reverse more
      rw [List.cons_append,live] at big
      rw [live] at small
      rw [live, List.getLastD_concat, List.cons_append, List.headD_cons] at found chosen
      cases found
      have pos := (Bool.and_eq_true _ _).mp chosen
      refine ⟨by simp [Nat.add_assoc], of_decide_eq_true pos.1, ?_, boundary a c rest, ?_, ?_⟩
      · intro p hp
        exact List.all_eq_true.mp pos.2 p (by rw [← List.cons_append, ← live]; simpa [List.mem_append, or_comm] using hp)
      · exact big.trans ((rotateContour a (b::c::rest)).symm.trans (.refl _))
      · exact small.trans ((rotateContour a (c::rest)).symm.trans (.refl _))
    next =>
      simpa using ih (b :: seen) (by simpa using enough) found

/- Each cut introduces one diagonal. Its reverse closes the clipped
   triangle, while the forward copy bounds the remaining polygon. -/
private theorem diagonal (front back : Arc) (rest ds tail : List Arc) :
    (back :: front :: (rest ++ ds ++ tail)).Perm
      (rest ++ (front :: ds) ++ (back :: tail)) := by
  have p : (rest ++ (front :: ds) ++ (back :: tail)).Perm
      (back :: (rest ++ (front :: ds) ++ tail)) := List.perm_middle
  exact (p.trans (((List.perm_middle (a := front) (l₁ := rest) (l₂ := ds)).append_right tail).cons back)).symm

theorem Removal.balance {ring t next ts} (step : Removal ring t next)
    (ok : Balanced next ts) : Balanced ring (t :: ts) := by
  obtain ⟨ds, h⟩ := ok
  obtain ⟨rest, before, after⟩ := step.edges
  let f := (t.1,t.2.2)
  refine ⟨f :: ds, ?_⟩
  rw [List.flatMap_cons, List.map_cons]
  refine ((h.trans ((after.append_right ds).append_right _)).append_left (arcs t)).trans ?_
  apply List.Perm.trans _ (((before.append_right _).append_right _).symm)
  simp only [arcs, List.cons_append, List.nil_append, f, Prod.swap_prod_mk]
  exact ((diagonal _ _ rest ds _).cons _).cons _

inductive Clipped : List Point → List Triangle → Prop where
  | final {a b c : Point} : 0 < turn a b c → Clipped [a,b,c] [(a,b,c)]
  | step {ring next t ts} : seek [] ring = some (t,next) →
      Removal ring t next → Clipped next ts → Clipped ring (t :: ts)

theorem replay_sound {ring ts} (count : ts.length + 2 = ring.length)
    (ok : replay ring ts) : Clipped ring ts := by
  induction ts generalizing ring with
  | nil => contradiction
  | cons t ts ih =>
    rw [replay] at ok
    split at ok
    next empty =>
      simp only [List.isEmpty_iff] at empty
      simp only [Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at ok
      rw [empty, ok.1]
      exact .final ok.2
    next nonempty =>
      split at ok
      · contradiction
      next result nextRing found =>
        simp only [Bool.and_eq_true, beq_iff_eq] at ok
        rw [ok.1] at found
        have size : 4 ≤ ring.length := by
          cases ts <;> simp_all
          omega
        have step : Removal ring t nextRing := seek_sound [] ring t nextRing size found
        exact .step found step (ih (by have := step.size; simp at count; omega) ok.2)

theorem Clipped.invariants {ring ts} (run : Clipped ring ts) :
    ts.length + 2 = ring.length ∧ Balanced ring ts ∧ ∀ t ∈ ts, 0 < twice t := by
  induction run with
  | final h =>
    refine ⟨rfl, ⟨[], ?_⟩, ?_⟩
    · exact .refl _
    · simp [twice, h]
  | step _ cut _ ih =>
    refine ⟨by have := cut.size; simp; omega, cut.balance ih.2.1, ?_⟩
    exact List.forall_mem_cons.mpr ⟨cut.positive, ih.2.2⟩

/- Rational points share a positive denominator s. The edge parameter i
   ranges from 0 to s, including the endpoints. -/
def mix (s i a b : Int) := (s-i)*a + i*b
def along (u : Arc) (s i : Int) : Point :=
  (mix s i u.1.1 u.2.1, mix s i u.1.2 u.2.2)

def orient (s : Int) (a b p : Point) :=
  (b.1-a.1)*(p.2-s*a.2) - (b.2-a.2)*(p.1-s*a.1)

theorem interpolate (s i : Int) (a b c d : Point) :
    orient s a b (along (c,d) s i) = mix s i (turn a b c) (turn a b d) := by
  simp only [orient, along, mix, turn]
  grind

private theorem onLine (s i : Int) (a b : Point) :
    orient s a b (along (a,b) s i) = 0 := by
  rw [interpolate]
  unfold mix turn
  grind

private theorem inBounds {s i : Int} (a b : Int) (lo : 0 ≤ i) (hi : i ≤ s) :
    s * min a b ≤ mix s i a b ∧ mix s i a b ≤ s * max a b := by
  have h : 0 ≤ s-i := by omega
  have h₁ := Int.mul_le_mul_of_nonneg_left (Int.min_le_left a b) h
  have h₂ := Int.mul_le_mul_of_nonneg_left (Int.min_le_right a b) lo
  have h₃ := Int.mul_le_mul_of_nonneg_left (Int.le_max_left a b) h
  have h₄ := Int.mul_le_mul_of_nonneg_left (Int.le_max_right a b) lo
  simp only [Int.sub_mul] at h₁ h₃
  simp only [mix, Int.sub_mul]
  omega

private theorem gap_disjoint {s i j a b c d : Int}
    (pos : 0 < s) (il : 0 ≤ i) (ih : i ≤ s) (jl : 0 ≤ j) (jh : j ≤ s)
    (far : gap a b c d) : mix s i a b ≠ mix s j c d := by
  have h₁ := inBounds a b il ih
  have h₂ := inBounds c d jl jh
  simp only [gap, Bool.or_eq_true, decide_eq_true_eq] at far
  rcases far with h|h <;> have := Int.mul_lt_mul_of_pos_left h pos <;> omega

private theorem positiveMix {s i a b : Int} (pos : 0 < s) (lo : 0 ≤ i)
    (hi : i ≤ s) (ha : 0 < a) (hb : 0 < b) : 0 < mix s i a b := by
  have := Int.mul_pos pos (show 0 < min a b by omega)
  have := inBounds a b lo hi
  omega

private theorem side_disjoint {s i : Int} {a b c d : Point}
    (pos : 0 < s) (lo : 0 ≤ i) (hi : i ≤ s) (side : sameSide a b c d) :
    orient s a b (along (c,d) s i) ≠ 0 := by
  rw [interpolate]
  simp only [sameSide, Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq] at side
  rcases side with ⟨h,k⟩|⟨h,k⟩
  · have := positiveMix pos lo hi h k
    omega
  · have h' := positiveMix pos lo hi (Int.neg_pos_of_neg h) (Int.neg_pos_of_neg k)
    unfold mix at *
    rw [Int.mul_neg, Int.mul_neg] at h'
    omega

private theorem adjacent {s i j : Int} {a b d : Point}
    (corner : turn a b d ≠ 0) (eq : along (a,b) s i = along (b,d) s j) :
    i = s ∧ j = 0 := by
  have h := onLine s i a b
  have k := onLine s j b d
  rw [eq, interpolate] at h
  rw [← eq, interpolate] at k
  have ab : turn a b b = 0 := by unfold turn; grind
  have bd : turn b d b = 0 := by unfold turn; grind
  have rot : turn b d a = turn a b d := by unfold turn; grind
  simp only [mix, ab, bd, rot, Int.mul_zero, Int.zero_add, Int.add_zero] at h k
  have := (Int.mul_eq_zero.mp h).resolve_right corner
  have := (Int.mul_eq_zero.mp k).resolve_right corner
  omega

def OnlyEnds (u v : Arc) :=
  ∀ s i j : Int, 0 < s → 0 ≤ i → i ≤ s → 0 ≤ j → j ≤ s →
    along u s i = along v s j → (i = s ∧ j = 0) ∨ (i = 0 ∧ j = s)

theorem validPair_sound (u v : Arc) (ok : validPair u v) : OnlyEnds u v := by
  obtain ⟨a,b⟩ := u
  obtain ⟨c,d⟩ := v
  intro s i j pos il ih jl jh eq
  simp only [validPair, beq_iff_eq] at ok
  split at ok
  next bc =>
    subst c
    exact .inl (adjacent (by simpa using ok) eq)
  next =>
    split at ok
    next da =>
      subst d
      exact .inr (adjacent (by simpa using ok) eq.symm).symm
    next =>
      simp only [Bool.or_eq_true] at ok
      rcases ok with (((h|h)|h)|h)
      · exact False.elim (gap_disjoint pos il ih jl jh h (congrArg Prod.fst eq))
      · exact False.elim (gap_disjoint pos il ih jl jh h (congrArg Prod.snd eq))
      · exact False.elim (side_disjoint pos jl jh h (eq ▸ onLine s i a b))
      · exact False.elim (side_disjoint pos il ih h (eq.symm ▸ onLine s j c d))

def Simple (ring : List Point) :=
  ring.Nodup ∧ (contour ring).Pairwise OnlyEnds

theorem starts (ring : List Point) : (contour ring).map Prod.fst = ring := by
  have walk (a b : Point) (xs : List Point) :
      (boundary a b xs).map Prod.fst = b :: xs := by
    induction xs generalizing b with
    | nil => rfl
    | cons p ps ih => simp [boundary, ih]
  cases ring with
  | nil => rfl
  | cons p ps => exact walk _ _ _

theorem simple_of_pairs {ring} (ok : pairs validPair (contour ring)) : Simple ring := by
  have h := ((pairs_iff ..).mp ok).imp (fun {u v} => validPair_sound u v)
  refine ⟨?_, h⟩
  rw [← starts ring, List.nodup_iff_pairwise_ne, List.pairwise_map]
  apply h.imp
  intro u v only same
  have eq : along u 1 0 = along v 1 0 := by simp [along, mix, same]
  have := only 1 0 0 (by decide) (by decide) (by decide) (by decide) (by decide) eq
  omega

def contains (s : Int) (p : Point) (t : Triangle) : Bool :=
  decide (0 < orient s t.1 t.2.1 p ∧ 0 < orient s t.2.1 t.2.2 p ∧ 0 < orient s t.2.2 t.1 p)

/- Barycentric interpolation of an arbitrary separating line. The three
   positive weights are the query's signed subareas in the other triangle. -/
theorem linear (s : Int) (p a b x y z : Point) :
    turn x y z * orient s a b p =
      orient s x y p * turn a b z + orient s y z p * turn a b x +
      orient s z x p * turn a b y := by
  unfold turn orient
  grind

private theorem behind_sound (s : Int) (p a b : Point) (t : Triangle)
    (pos : 0 < twice t) (sep : behind a b t) (hit : contains s p t) :
    orient s a b p ≤ 0 := by
  simp only [behind, Bool.and_eq_true, decide_eq_true_eq] at sep
  simp only [contains, decide_eq_true_eq] at hit
  have nonpos := @Int.mul_nonpos_of_nonneg_of_nonpos
  have h₁ := nonpos (Int.le_of_lt hit.1) sep.2
  have h₂ := nonpos (Int.le_of_lt hit.2.1) sep.1.1
  have h₃ := nonpos (Int.le_of_lt hit.2.2) sep.1.2
  apply Int.le_of_mul_le_mul_left _ pos
  rw [twice, linear, Int.mul_zero]
  omega

theorem separated (s : Int) (p : Point) (t u : Triangle) (pos : 0 < twice u)
    (sep : separates t u) (hit : contains s p t) : ¬contains s p u := by
  intro both
  simp only [contains, decide_eq_true_eq] at hit
  simp only [separates, Bool.or_eq_true] at sep
  rcases sep with (h|h)|h
  · exact (Int.not_lt.mpr (behind_sound s p _ _ u pos h both)) hit.2.2
  · exact (Int.not_lt.mpr (behind_sound s p _ _ u pos h both)) hit.1
  · exact (Int.not_lt.mpr (behind_sound s p _ _ u pos h both)) hit.2.1

theorem disjoint {ts : List Triangle} (positive : ∀ t ∈ ts, 0 < twice t)
    (test : pairs apart ts) (s : Int) (p : Point) :
    (ts.filter (contains s p)).length ≤ 1 := by
  induction ts with
  | nil => simp
  | cons t ts ih =>
    simp only [pairs, Bool.and_eq_true, List.all_eq_true] at test
    simp only [List.forall_mem_cons] at positive
    by_cases h : contains s p t
    · have miss : ts.filter (contains s p) = [] := by
        apply List.filter_eq_nil_iff.mpr
        intro u hu
        rcases Bool.or_eq_true_iff.mp (test.1 u hu) with sep|sep
        · exact separated s p t u (positive.2 u hu) sep h
        · exact fun hu' => separated s p u t positive.1 sep hu' h
      simp [h,miss]
    · simpa [h] using ih positive.2 test.2

/- At a shared boundary, test the point infinitesimally to the right,
   then upwards. Integer coordinates in the checked range allow one fixed
   perturbation after clearing the query's positive denominator. -/
def coversEdge (s : Int) (p a b : Point) : Prop :=
  0 < orient s a b p ∨ (orient s a b p = 0 ∧
    (b.2 < a.2 ∨ (b.2 = a.2 ∧ a.1 < b.1)))

instance (s : Int) (p a b : Point) : Decidable (coversEdge s p a b) := by
  unfold coversEdge
  infer_instance

def covers (s : Int) (p : Point) (t : Triangle) : Bool :=
  decide (coversEdge s p t.1 t.2.1 ∧ coversEdge s p t.2.1 t.2.2 ∧ coversEdge s p t.2.2 t.1)

def ray (s : Int) (p a b : Point) : Int :=
  if s*a.2 ≤ p.2 ∧ p.2 < s*b.2 ∧ 0 < orient s a b p then 1
  else if s*b.2 ≤ p.2 ∧ p.2 < s*a.2 ∧ orient s a b p < 0 then -1 else 0

abbrev inBox (a : Point) := a.1.natAbs ≤ 1000000 ∧ a.2.natAbs ≤ 1000000
abbrev bounded (t : Triangle) := inBox t.1 ∧ inBox t.2.1 ∧ inBox t.2.2

def zoom (s : Int) := 10000000000000 * s
def probe (p : Point) : Point := (zoom p.1 + 3000000, zoom p.2 + 1)
def level (s : Int) (p a : Point) := zoom s * a.2 - (probe p).2

theorem shiftedY (s : Int) (p a : Point) :
    level s p a = 10000000000000 * (s*a.2 - p.2) - 1 := by
  simp only [level, zoom, probe]
  grind

theorem shiftedEdge (s : Int) (p a b : Point) (pos : 0 < s) (ha : inBox a) (hb : inBox b)
    (distinct : a ≠ b) :
    let k := orient (zoom s) a b (probe p)
    k ≠ 0 ∧ (0 < k ↔ coversEdge s p a b) ∧
    jump (level s p a) (level s p b) k = ray s p a b := by
  have k : orient (zoom s) a b (probe p) =
      10000000000000 * orient s a b p + (b.1-a.1) - 3000000*(b.2-a.2) := by
    unfold orient probe zoom
    grind
  have neq : a.1 ≠ b.1 ∨ a.2 ≠ b.2 := by
    by_cases e : a.1 = b.1
    · exact .inr (fun h => distinct (Prod.ext e h))
    · exact .inl e
  have sign : orient (zoom s) a b (probe p) ≠ 0 ∧
      (0 < orient (zoom s) a b (probe p) ↔ coversEdge s p a b) := by
    unfold inBox at ha hb
    rw [k, coversEdge]
    grind
  refine ⟨sign.1, sign.2, ?_⟩
  clear ha hb k neq distinct
  have up : s*a.2 < s*b.2 → a.2 < b.2 := fun h =>
    Int.lt_of_mul_lt_mul_left h (Int.le_of_lt pos)
  have down : s*b.2 < s*a.2 → b.2 < a.2 := fun h =>
    Int.lt_of_mul_lt_mul_left h (Int.le_of_lt pos)
  have below (x : Point) : level s p x < 0 ↔ s*x.2 ≤ p.2 := by rw [shiftedY]; omega
  have above (x : Point) : 0 < level s p x ↔ p.2 < s*x.2 := by rw [shiftedY]; omega
  simp only [jump, ray, below, above]
  unfold coversEdge at sign
  omega

private theorem oneTriangle (s : Int) (p : Point) (t : Triangle) (pos : 0 < s)
    (ccw : 0 < twice t) (box : bounded t) :
    (covers s p t = contains (zoom s) (probe p) t) ∧
    around (ray s p) t = if covers s p t then 1 else 0 := by
  obtain ⟨a,b,c⟩ := t
  change 0 < turn a b c at ccw
  have ab := shiftedEdge s p a b pos box.1 box.2.1 (by intro h; rw [h] at ccw; simp [turn] at ccw)
  have bc := shiftedEdge s p b c pos box.2.1 box.2.2 (by intro h; rw [h] at ccw; unfold turn at ccw; grind)
  have ca := shiftedEdge s p c a pos box.2.2 box.1 (by intro h; rw [h] at ccw; simp [turn] at ccw)
  have h (x : Point) : level s p x ≠ 0 := by rw [shiftedY]; omega
  have sum : 0 < orient (zoom s) a b (probe p) + orient (zoom s) b c (probe p) +
      orient (zoom s) c a (probe p) := by
    have z : 0 < zoom s := by unfold zoom; omega
    have := Int.mul_pos z ccw
    unfold orient turn at *
    grind
  have cancel : orient (zoom s) a b (probe p) * level s p c +
      orient (zoom s) b c (probe p) * level s p a +
      orient (zoom s) c a (probe p) * level s p b = 0 := by
    unfold level orient
    grind
  have count := jumpSum _ _ _ _ _ _ (h a) (h b) (h c) ab.1 bc.1 ca.1 sum cancel
  rw [ab.2.2, bc.2.2, ca.2.2] at count
  simp only [covers, contains, around, ab.2.1, bc.2.1, ca.2.1, decide_eq_true_eq] at count ⊢
  exact ⟨trivial,count⟩

theorem coverage {ts ring} (ok : Balanced ring ts) (positive : ∀ t ∈ ts, 0 < twice t)
    (bounds : ∀ t ∈ ts, bounded t) (sep : pairs apart ts) (s : Int) (p : Point) (pos : 0 < s) :
    ((ts.filter (covers s p)).length : Int) = ((contour ring).map (weight (ray s p))).sum ∧
      (ts.filter (covers s p)).length ≤ 1 := by
  have flip (a b : Point) : ray s p a b = -ray s p b a := by
    have rev : orient s a b p = -orient s b a p := by unfold orient; grind
    unfold ray
    omega
  constructor
  · rw [← balancedSum ok _ flip]
    clear ok sep
    induction ts with
    | nil => rfl
    | cons t ts ih =>
      simp only [List.forall_mem_cons] at positive bounds
      rw [List.map_cons, List.sum_cons, (oneTriangle s p t pos positive.1 bounds.1).2,
          ← ih positive.2 bounds.2]
      by_cases hit : covers s p t <;> simp [hit] <;> omega
  · have h : ts.filter (covers s p) = ts.filter (contains (zoom s) (probe p)) := by
      apply List.filter_congr
      exact fun t ht => (oneTriangle s p t pos (positive t ht) (bounds t ht)).1
    rw [h]
    exact disjoint positive sep _ _

/- An executable model computes the ordered triangles without reading the
   output. The fuel counts remaining removals before the last triangle. -/
def emit : Nat → List Point → Option (List Triangle)
  | 0, [a,b,c] => if 0 < turn a b c then some [(a,b,c)] else none
  | 0, _ => none
  | n+1, xs =>
    match seek [] xs with
    | none => none
    | some (t, next) => (emit n next).map (t :: ·)

def triangulate (ring : List Point) := emit (ring.length-3) ring

theorem Clipped.emitted {ring ts} (run : Clipped ring ts) :
    triangulate ring = some ts := by
  induction run with
  | final pos => simp [triangulate, emit, pos]
  | @step ring next t ts found step tail ih =>
    have h : 3 ≤ next.length := by
      have len := tail.invariants.1
      have ne : ts ≠ [] := by cases tail <;> simp
      have := List.length_pos_iff.mpr ne
      omega
    unfold triangulate at *
    rw [show ring.length-3 = next.length-3+1 by have := step.size; omega,
        emit, found]
    simp [ih]

theorem emit_sound (n : Nat) {ring ts} (size : ring.length = n+3)
    (result : emit n ring = some ts) : Clipped ring ts := by
  induction n generalizing ring ts with
  | zero =>
    match ring with
    | [a,b,c] =>
      rw [emit] at result
      split at result
      next h => cases result; exact .final h
      next => contradiction
    | [] | [_] | [_,_] | _::_::_::_::_ => simp at size
  | succ n ih =>
    rw [emit] at result
    split at result
    · contradiction
    next t nextRing found =>
      obtain ⟨rest, h, rfl⟩ := Option.map_eq_some_iff.mp result
      have step : Removal ring t nextRing := seek_sound [] ring t nextRing (by simpa using
        (show 4 ≤ ring.length by omega)) found
      exact .step found step (ih (by have := step.size; omega) h)

theorem triangulate_iff {ring ts} (size : 3 ≤ ring.length) :
    triangulate ring = some ts ↔ Clipped ring ts :=
  ⟨emit_sound (ring.length-3) (by omega), Clipped.emitted⟩

/- A strict counterclockwise convex profile has positive orientation
   for every triple in list order. For this whole class a first ear
   always exists. The output is a fan about the last vertex. -/
def Convex : List Point → Prop
  | [] => True
  | a :: xs => xs.Pairwise (fun b c => 0 < turn a b c) ∧ Convex xs

def fan (a b z : Point) : List Point → List Triangle
  | [] => [(a,b,z)]
  | c :: rest => (z,a,b) :: fan b c z rest

private theorem convexEar (a b z : Point) (xs : List Point)
    (h : Convex (a :: b :: (xs ++ [z]))) : ear z a b (b :: (xs ++ [z])) := by
  have start := (List.pairwise_cons.mp h.1).1 z (by simp)
  have left := (List.pairwise_append.mp h.2.1).2.2
  have pos : 0 < turn z a b := by
    change 0 < turn a b z at start
    unfold turn at *
    grind
  apply Bool.and_eq_true_iff.mpr
  refine ⟨decide_eq_true pos, List.all_eq_true.mpr ?_⟩
  intro p hp
  simp only [List.mem_cons, List.mem_append, List.not_mem_nil, or_false] at hp
  rcases hp with rfl|hmem|rfl
  · simp [clearOf]
  · have inside : 0 < turn b p z := left p hmem z (by simp)
    have outside : turn b z p < 0 := by unfold turn at *; grind
    simp [clearOf, outside]
  · simp [clearOf]

theorem convexFan (a b z : Point) (xs : List Point)
    (h : Convex (a :: b :: (xs ++ [z]))) :
    emit xs.length (a :: b :: (xs ++ [z])) = some (fan a b z xs) := by
  induction xs generalizing a b with
  | nil =>
    have turnPos : 0 < turn a b z := (List.pairwise_cons.mp h.1).1 z (by simp)
    simp [emit, turnPos, fan]
  | cons c rest ih =>
    have found : seek [] (a :: b :: ((c :: rest) ++ [z])) =
        some ((z,a,b), b :: ((c :: rest) ++ [z])) := by
      rw [seek]
      simp only [List.reverse_nil, List.append_nil, List.nil_append, List.headD_cons,
        List.getLastD_cons, List.getLastD_concat]
      rw [ite_eq_left (convexEar a b z (c :: rest) h)]
    rw [List.length_cons, emit, found]
    simpa [fan] using congrArg (Option.map ((z,a,b) :: ·)) (ih b c h.2)

private theorem behindFan (a b z x y : Point) (xs : List Point)
    (bound : ∀ p ∈ x :: y :: (xs ++ [z]), turn a b p ≤ 0) :
    ∀ t ∈ fan x y z xs, behind a b t := by
  induction xs generalizing x y with
  | nil => simp [fan, behind, bound x (by simp), bound y (by simp), bound z (by simp)]
  | cons p ps ih =>
    rw [fan, List.forall_mem_cons]
    refine ⟨?_, ih y p (fun q h => bound q (by simp [h]))⟩
    simp [behind, bound z (by simp), bound x (by simp), bound y (by simp)]

theorem fanSeparated (a b z : Point) (xs : List Point)
    (h : Convex (a :: b :: (xs ++ [z]))) : pairs apart (fan a b z xs) := by
  induction xs generalizing a b with
  | nil => rfl
  | cons c rest ih =>
    have left := (List.pairwise_append.mp h.2.1).2.2
    have side (p) (mem : p ∈ b :: c :: (rest ++ [z])) : turn b z p ≤ 0 := by
      simp only [List.mem_cons, List.mem_append, List.not_mem_nil, or_false] at mem
      rcases mem with rfl|h'|h'|rfl
      · simp [turn]
      · have v : 0 < turn b p z := left p (by simp [h']) z (by simp)
        unfold turn at *
        grind
      · have v : 0 < turn b p z := left p (by simp [h']) z (by simp)
        unfold turn at *
        grind
      · unfold turn; grind
    rw [fan, pairs]
    refine Bool.and_eq_true_iff.mpr ⟨List.all_eq_true.mpr ?_, ih b c h.2⟩
    intro u mem
    have sep := behindFan b z z b c rest side u mem
    simp [apart, separates, sep]

theorem convexComplete (ring : List Point) (size : 3 ≤ ring.length) (h : Convex ring) :
    ∃ ts, triangulate ring = some ts ∧ Clipped ring ts ∧ pairs apart ts := by
  cases ring with
  | nil => contradiction
  | cons a xs =>
    obtain ⟨z,b,rest,eq⟩ := endpoints xs (by simp at size; omega)
    rw [eq, List.cons_append] at h size ⊢
    have run : triangulate (a :: b :: (rest ++ [z])) = some (fan a b z rest) := by
      simpa [triangulate, Nat.add_assoc] using convexFan a b z rest h
    exact ⟨_, run, (triangulate_iff size).mp run, fanSeparated a b z rest h⟩

def minimumFirst : List Point → Bool
  | [] => false
  | a :: xs => xs.all fun b => a.1 < b.1 || (a.1 == b.1 && a.2 < b.2)

/- The decoded arrays themselves supply the ring and the cuts. The
   vertex and index equalities below also check the other cap and walls. -/
def baseRing (vs : List Vertex) := (vs.take (vs.length / 2)).map Prod.fst

def readCuts : Nat → List Face → List Face
  | n+1, f :: _ :: rest => (f.2.2,f.2.1,f.1) :: readCuts n rest
  | _, _ => []

def Verified (s : Extrusion) (vertices : List Vertex) (faces : List Face)
    (a whole half : Nat) : Prop :=
  let ring := baseRing vertices
  let cuts := readCuts (ring.length-2) faces
  let ts := cuts.map (liftFace ring)
  Certified s ring cuts vertices faces a whole half ∧
  Simple ring ∧ minimumFirst ring ∧ Clipped ring ts ∧ triangulate ring = some ts ∧
  ∀ scale p, 0 < scale →
    (ts.filter (contains scale p)).length ≤ 1 ∧
    ((ts.filter (covers scale p)).length : Int) =
      ((contour ring).map (weight (ray scale p))).sum ∧
    (ts.filter (covers scale p)).length ≤ 1

theorem verify (s : Extrusion) (vertices : List Vertex) (faces : List Face)
    (a whole half : Nat) :
    let ring := baseRing vertices
    let cuts := readCuts (ring.length-2) faces
    let ts := cuts.map (liftFace ring)
    (3 ≤ ring.length ∧ ring.length ≤ 128 ∧ cuts.length+2 = ring.length ∧ 0 < s.height) →
    (vertices = ring.map (lo s) ++ ring.map (hi s)) →
    (faces = indices ring.length cuts) →
    (faces.all (fun f => decide (inRange vertices.length f)) = true) →
    (cuts.all (fun f => decide (inRange ring.length f)) = true) →
    (vertices.all (fun v => decide (validVertex v)) = true) →
    (area ring = a ∧ 0 < a ∧ a ≤ 8000000000000 ∧ whole < 2^63 ∧ half ≤ 1) →
    ((a : Int)*s.height = 2*whole + half) →
    ((faces.map (determinant vertices)).sum = 3*(a : Int)*s.height) →
    minimumFirst ring →
    (ts.all (fun t => decide (bounded t)) = true) →
    pairs validPair (contour ring) →
    replay ring ts →
    pairs apart ts →
    Verified s vertices faces a whole half := by
  intro ring cuts ts sizes vs fs bounds base coords measure product total first box outline traceOK sep
  have run := replay_sound (by rw [List.length_map]; exact sizes.2.2.1) traceOK
  have good := run.invariants
  have m := certifyBalanced s _ _ vertices faces a whole half sizes vs fs bounds base coords
    good.2.1 good.2.2 measure product total
  refine ⟨m, simple_of_pairs outline, first, run, run.emitted, ?_⟩
  intro scale p pos
  exact ⟨disjoint good.2.2 sep scale p,
    coverage good.2.1 good.2.2 (fun t h => of_decide_eq_true (List.all_eq_true.mp box t h))
      sep scale p pos⟩

end Geometry
#print axioms Geometry.seek_sound
#print axioms Geometry.Clipped.invariants
#print axioms Geometry.simple_of_pairs
#print axioms Geometry.disjoint
#print axioms Geometry.coverage
#print axioms Geometry.triangulate_iff
#print axioms Geometry.convexComplete
#print axioms Geometry.verify
