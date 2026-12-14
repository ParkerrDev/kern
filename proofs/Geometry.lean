import Init

/- Arithmetic and indexing model for the two rings in src/mesh.s. The
   hypotheses describe normalized corners and the output of a successful
   triangulation. Simplicity, ear selection and the assembly remain trusted. -/
namespace Geometry

theorem capacities (n : Nat) (lo : 3 ≤ n) (hi : n ≤ 128) :
    2 * n ≤ 256 ∧ 2 * (n - 2) + 2 * n = 4 * n - 4 ∧
    8 ≤ 4 * n - 4 ∧ 4 * n - 4 ≤ 508 := by omega

def nextCorner (i n : Nat) := if i + 1 = n then 0 else i + 1

theorem sideIndices (i n : Nat) (hi : n ≤ 128) (index : i < n) :
    i < 2*n ∧ nextCorner i n < n ∧ n+i < 2*n ∧
    n+nextCorner i n < 2*n ∧ n+nextCorner i n ≤ 255 := by
  unfold nextCorner
  split <;> omega

def trace (ring : Nat → Int × Int) (n i : Nat) := ring (if i = n then 0 else i)

theorem closed (ring : Nat → Int × Int) (n : Nat) (hi : n < 256) :
    n+1 ≤ 256 ∧ trace ring n n = trace ring n 0 ∧
    ∀ i, i < n → trace ring n i = ring i := by
  refine ⟨by omega, by simp [trace], ?_⟩
  intro i lt
  simp [trace, Nat.ne_of_lt lt]

def coord (x : Int) := x.natAbs ≤ 1000000

theorem productBound (a b : Int) (ha : a.natAbs ≤ 2000000) (hb : b.natAbs ≤ 2000000) :
    (a*b).natAbs ≤ 4000000000000 := by
  rw [Int.natAbs_mul]
  exact Nat.mul_le_mul ha hb

theorem turnBound (x y u v p q : Int)
    (hx : coord x) (hy : coord y) (hu : coord u) (hv : coord v)
    (hp : coord p) (hq : coord q) :
    ((u-x)*(q-y)-(v-y)*(p-x)).natAbs ≤ 8000000000000 := by
  unfold coord at *
  have h₁ := productBound (u-x) (q-y) (by omega) (by omega)
  have h₂ := productBound (v-y) (p-x) (by omega) (by omega)
  omega

/- Each edge contributes two signed products. Bound the intermediate
   sum after every add and subtract, even if no signs cancel. -/
theorem areaStep (i : Nat) (hi : i < 128) (acc x y u v : Int)
    (bounded : acc.natAbs ≤ i * 2000000000000)
    (hx : coord x) (hy : coord y) (hu : coord u) (hv : coord v) :
    (acc + x*v).natAbs ≤ 256000000000000 ∧
    (acc + x*v - y*u).natAbs ≤ (i+1) * 2000000000000 ∧
    (acc + x*v - y*u).natAbs < 9223372036854775808 := by
  have h₁ : (x*v).natAbs ≤ 1000000000000 := by
    rw [Int.natAbs_mul]
    exact Nat.mul_le_mul hx hv
  have h₂ : (y*u).natAbs ≤ 1000000000000 := by
    rw [Int.natAbs_mul]
    exact Nat.mul_le_mul hy hu
  omega

/- Signed area for every completed sequence of ear removals. A rotation
   changes which corner is inspected next. The remaining boundary can
   have any length and need not be convex. All areas below are doubled. -/
abbrev Point := Int × Int
def edge (a b : Point) := a.1 * b.2 - a.2 * b.1

def chain (last : Point) : Point → List Point → Int
  | a, [] => edge a last
  | a, b :: rest => edge a b + chain last b rest

def area : List Point → Int
  | [] => 0
  | a :: rest => chain a a rest

def turn (a b c : Point) :=
  (b.1-a.1)*(c.2-a.2) - (b.2-a.2)*(c.1-a.1)

theorem triangle (a b c : Point) :
    edge a b + edge b c - edge a c = turn a b c := by
  unfold edge turn
  grind

theorem rotateChain (a b c : Point) (rest : List Point) :
    chain b c (rest ++ [a]) = chain a c rest + edge a b := by
  induction rest generalizing c with
  | nil => simp [chain]
  | cons d ds ih => simp [chain, ih, Int.add_assoc]

inductive Caps : List Point → List Int → Prop where
  | last (a b c : Point) : Caps [a,b,c] [turn a b c]
  | rotate {a b rest ts} : Caps (b :: rest ++ [a]) ts → Caps (a :: b :: rest) ts
  | clip {a b c rest ts} : 0 < turn a b c → Caps (a :: c :: rest) ts →
      Caps (a :: b :: c :: rest) (turn a b c :: ts)

theorem capAccounting {ring ts} (run : Caps ring ts) :
    ts.length + 2 = ring.length ∧ ts.sum = area ring := by
  induction run with
  | last a b c =>
    have rev : edge c a = -edge a c := by unfold edge; grind
    simp [area, chain, rev, ← triangle]
    omega
  | @rotate a b rest ts _ ih =>
    simp [area, chain, rotateChain] at ih ⊢
    omega
  | @clip a b c rest ts _ _ ih =>
    simp [area, chain] at ih ⊢
    have := triangle a b c
    omega

def panel : List Point := [(0,0),(8,0),(8,3),(5,3),(5,6),(0,6)]

theorem panelCaps : Caps panel [48,9,6,15] := by
  unfold panel
  apply Caps.rotate
  apply Caps.rotate
  apply Caps.rotate
  apply Caps.rotate
  apply Caps.rotate
  apply Caps.clip (by decide)
  apply Caps.rotate
  apply Caps.clip (by decide)
  apply Caps.rotate
  apply Caps.rotate
  apply Caps.rotate
  apply Caps.clip (by decide)
  apply Caps.rotate
  exact Caps.last _ _ _

theorem panelArea : area panel = 2 * 39 := by
  rw [← (capAccounting panelCaps).2]
  decide

/- The determinant of each oriented face contributes six times its
   signed tetrahedron volume relative to the origin. A wall contributes
   two faces. Horizontal displacement matters on each wall individually. -/
abbrev Vertex := Point × Int
abbrev Triangle := Point × Point × Point

structure Extrusion where
  z : Int
  height : Int
  shift : Point

def lo (s : Extrusion) (p : Point) : Vertex := (p, s.z)
def hi (s : Extrusion) (p : Point) : Vertex :=
  ((p.1 + s.shift.1, p.2 + s.shift.2), s.z + s.height)

def det (a b c : Vertex) :=
  a.2 * edge b.1 c.1 + b.2 * edge c.1 a.1 + c.2 * edge a.1 b.1

def projected (a b c : Vertex) := turn a.1 b.1 c.1
def lateral (a b c : Vertex) : Point :=
  ((b.1.2-a.1.2)*(c.2-a.2) - (b.2-a.2)*(c.1.2-a.1.2),
   (b.2-a.2)*(c.1.1-a.1.1) - (b.1.1-a.1.1)*(c.2-a.2))

theorem capNormals (s : Extrusion) (a b c : Point) (positive : 0 < turn a b c) :
    projected (lo s c) (lo s b) (lo s a) < 0 ∧
    0 < projected (hi s a) (hi s b) (hi s c) := by
  simp only [projected, hi, lo, turn] at *
  constructor <;> grind

/- Both horizontal components of the cross product equal the right
   normal to the boundary edge times height. The tilt cancels. -/
theorem wallNormals (s : Extrusion) (a b : Point) :
    let right := ((b.2-a.2)*s.height, (a.1-b.1)*s.height)
    lateral (lo s a) (lo s b) (hi s b) = right ∧
    lateral (lo s a) (hi s b) (hi s a) = right := by
  simp only [lateral, hi, lo, Prod.mk.injEq]
  grind

def capPair (s : Extrusion) (t : Triangle) :=
  det (lo s t.2.2) (lo s t.2.1) (lo s t.1) +
  det (hi s t.1) (hi s t.2.1) (hi s t.2.2)

def twice (t : Triangle) := turn t.1 t.2.1 t.2.2

theorem capVolume (s : Extrusion) (ts : List Triangle) :
    (ts.map (capPair s)).sum = s.height * (ts.map twice).sum := by
  induction ts with
  | nil => simp
  | cons t ts ih =>
    have pair : capPair s t = s.height * twice t := by
      simp only [capPair, lo, hi, det, twice, turn, edge]
      grind
    simp [ih, pair, Int.mul_add]

def wall (s : Extrusion) (a b : Point) :=
  det (lo s a) (lo s b) (hi s b) + det (lo s a) (hi s b) (hi s a)

def walls (s : Extrusion) (last : Point) : Point → List Point → Int
  | a, [] => wall s a last
  | a, b :: rest => wall s a b + walls s last b rest

theorem wallVolume (s : Extrusion) (last a : Point) (rest : List Point) :
    walls s last a rest =
      2 * (s.height * chain last a rest + s.z * (edge last s.shift - edge a s.shift)) := by
  have pair (p q : Point) : wall s p q =
      2 * (s.height * edge p q + s.z * (edge q s.shift - edge p s.shift)) := by
    simp only [wall, lo, hi, det, edge]
    grind
  induction rest generalizing a with
  | nil => exact pair a last
  | cons b rest ih =>
    rw [walls, pair, ih, chain]
    grind

def sides (s : Extrusion) : List Point → Int
  | [] => 0
  | a :: rest => walls s a a rest

theorem volumeOfArea (s : Extrusion) (ring : List Point) (ts : List Triangle)
    (caps : (ts.map twice).sum = area ring) :
    (ts.map (capPair s)).sum + sides s ring = 3 * (area ring * s.height) := by
  rw [capVolume, caps]
  cases ring with
  | nil => simp [area, sides]
  | cons a rest =>
    rw [sides, wallVolume, area]
    grind

/- The compiler explicitly checks both bounds before splitting the
   unsigned product into a signed integer and one half-unit bit. -/
theorem splitVolume (a h : Nat) (ha : a ≤ 8000000000000) (hh : h ≤ 2000000) :
    a*h < 2^64 ∧ a*h/2 < 2^63 ∧ a*h%2 ≤ 1 ∧
    6*(a*h/2) + 3*(a*h%2) = 3*(a*h) := by
  have bound : a*h ≤ 16000000000000000000 := Nat.mul_le_mul ha hh
  omega

/- Three terms per face, with the partial sums counted before cancellation. -/
theorem determinantStep (i : Nat) (hi : i < 3*508) (acc z : Int) (a b : Point)
    (bounded : acc.natAbs ≤ i * 2000000000000000000) (hz : coord z)
    (hx : coord a.1) (hy : coord a.2) (hu : coord b.1) (hv : coord b.2) :
    (acc + z * edge a b).natAbs ≤ (i+1) * 2000000000000000000 ∧
    (acc + z * edge a b).natAbs < 2^127 := by
  have p : (a.1*b.2).natAbs ≤ 1000000000000 := by
    rw [Int.natAbs_mul]
    exact Nat.mul_le_mul hx hv
  have q : (a.2*b.1).natAbs ≤ 1000000000000 := by
    rw [Int.natAbs_mul]
    exact Nat.mul_le_mul hy hu
  have minor : (edge a b).natAbs ≤ 2000000000000 := by unfold edge; omega
  have term : (z * edge a b).natAbs ≤ 2000000000000000000 := by
    rw [Int.natAbs_mul]
    exact Nat.mul_le_mul hz minor
  omega

/- An independent characterization of a cap by its directed edges.
   The interior diagonals each occur in both directions. This uses the
   emitted triangles, without any hypothesis about the ear selection. -/
abbrev Arc := Point × Point

def boundary (last : Point) : Point → List Point → List Arc
  | a, [] => [(a,last)]
  | a, b :: rest => (a,b) :: boundary last b rest

def contour : List Point → List Arc
  | [] => []
  | a :: rest => boundary a a rest

def arcs (t : Triangle) : List Arc := [(t.1,t.2.1), (t.2.1,t.2.2), (t.2.2,t.1)]

def Balanced (ring : List Point) (ts : List Triangle) :=
  ∃ ds : List Arc, (ts.flatMap arcs).Perm (contour ring ++ ds ++ ds.map Prod.swap)

def weight (f : Point → Point → Int) (a : Arc) := f a.1 a.2

def around (f : Point → Point → Int) (t : Triangle) :=
  f t.1 t.2.1 + f t.2.1 t.2.2 + f t.2.2 t.1

theorem balancedSum {ring ts} (ok : Balanced ring ts) (f : Point → Point → Int)
    (flip : ∀ a b, f a b = -f b a) :
    (ts.map (around f)).sum = ((contour ring).map (weight f)).sum := by
  have triangles (us : List Triangle) :
      (us.map (around f)).sum = ((us.flatMap arcs).map (weight f)).sum := by
    induction us with
    | nil => rfl
    | cons t us ih => simp [arcs, around, weight, ih, Int.add_assoc]
  have cancel (ds : List Arc) :
      ((ds.map Prod.swap).map (weight f)).sum = -(ds.map (weight f)).sum := by
    induction ds with
    | nil => rfl
    | cons a ds ih =>
      rw [List.map_cons, List.map_cons, List.sum_cons, ih, List.map_cons, List.sum_cons]
      simp only [weight, Prod.fst_swap, Prod.snd_swap]
      have := flip a.2 a.1
      omega
  have reorder {xs ys : List Arc} (perm : xs.Perm ys) :
      (xs.map (weight f)).sum = (ys.map (weight f)).sum := by
    induction perm with
    | nil => rfl
    | cons _ _ ih => simp [ih]
    | swap => simp only [List.map_cons, List.sum_cons]; omega
    | trans _ _ a b => exact a.trans b
  obtain ⟨ds, perm⟩ := ok
  rw [triangles, reorder perm, List.map_append, List.map_append, List.sum_append,
      List.sum_append, cancel]
  omega

theorem balancedArea {ring ts} (ok : Balanced ring ts) :
    (ts.map twice).sum = area ring := by
  have flip (a b : Point) : edge a b = -edge b a := by unfold edge; grind
  have t : twice = around edge := by
    funext p
    unfold twice around
    have := triangle p.1 p.2.1 p.2.2
    have := flip p.2.2 p.1
    omega
  have c (a b : Point) (xs : List Point) :
      ((boundary a b xs).map (weight edge)).sum = chain a b xs := by
    induction xs generalizing b with
    | nil => simp [weight, boundary, chain]
    | cons x xs ih => simp [weight, boundary, chain, ih]
  rw [t, balancedSum ok edge flip]
  cases ring with
  | nil => rfl
  | cons a rest => exact c a a rest

/- Winding with a horizontal ray. Query coordinates and vertices can
   share a common positive scale. The coverage theorem below excludes
   queries on edge lines or at a vertex's height. -/
def jump (x y t : Int) : Int :=
  if x < 0 ∧ y > 0 ∧ t > 0 then 1 else if x > 0 ∧ y < 0 ∧ t < 0 then -1 else 0

def crossing (p a b : Point) := jump (a.2-p.2) (b.2-p.2) (turn a b p)

def inside (p : Point) (t : Triangle) : Bool :=
  decide (0 < turn t.1 t.2.1 p ∧ 0 < turn t.2.1 t.2.2 p ∧ 0 < turn t.2.2 t.1 p)

def regular (p : Point) (t : Triangle) :=
  (t.1.2-p.2 ≠ 0 ∧ t.2.1.2-p.2 ≠ 0 ∧ t.2.2.2-p.2 ≠ 0) ∧
  turn t.1 t.2.1 p ≠ 0 ∧ turn t.2.1 t.2.2 p ≠ 0 ∧ turn t.2.2 t.1 p ≠ 0

theorem jumpSum (x y z u v w : Int)
    (hx : x ≠ 0) (hy : y ≠ 0) (hz : z ≠ 0)
    (hu : u ≠ 0) (hv : v ≠ 0) (hw : w ≠ 0)
    (positive : 0 < u+v+w) (cancel : u*z + v*x + w*y = 0) :
    jump x y u + jump y z v + jump z x w =
      if 0 < u ∧ 0 < v ∧ 0 < w then 1 else 0 := by
  have sign (a b : Int) :
      (0 < a → 0 < b → 0 < a*b) ∧ (a < 0 → b < 0 → 0 < a*b) ∧
      (0 < a → b < 0 → a*b < 0) ∧ (a < 0 → 0 < b → a*b < 0) :=
    ⟨Int.mul_pos, Int.mul_pos_of_neg_of_neg, Int.mul_neg_of_pos_of_neg, Int.mul_neg_of_neg_of_pos⟩
  have s := sign u z
  have t := sign v x
  have r := sign w y
  by_cases ax : x < 0 <;> by_cases ay : y < 0 <;> by_cases az : z < 0 <;>
    simp only [jump, ax, ay, az] <;> grind

theorem winding {ring ts} (p : Point) (ok : Balanced ring ts)
    (positive : ∀ t ∈ ts, 0 < twice t) (valid : ∀ t ∈ ts, regular p t) :
    ((ts.filter (inside p)).length : Int) = ((contour ring).map (weight (crossing p))).sum := by
  have flip (a b : Point) : crossing p a b = -crossing p b a := by
    have rev : turn a b p = -turn b a p := by unfold turn; grind
    unfold crossing jump
    omega
  rw [← balancedSum ok _ flip]
  clear ok
  induction ts with
  | nil => rfl
  | cons t ts ih =>
    obtain ⟨⟨hx,hy,hz⟩,hu,hv,hw⟩ := valid t (by simp)
    have pos := positive t (by simp)
    have one := jumpSum _ _ _ _ _ _ hx hy hz hu hv hw
      (by unfold twice turn at *; grind) (by unfold turn; grind)
    have tail := ih (fun q h => positive q (by simp [h])) (fun q h => valid q (by simp [h]))
    rw [List.map_cons, List.sum_cons, ← tail]
    simp only [around, crossing, one, List.filter_cons, inside, decide_eq_true_eq]
    split <;> simp <;> omega

theorem volume (s : Extrusion) {ring ts} (ok : Balanced ring ts) :
    (ts.map (capPair s)).sum + sides s ring = 3 * (area ring * s.height) :=
  volumeOfArea s ring ts (balancedArea ok)

def panelTriangles : List Triangle :=
  [((0,6), (0,0), (8,0)), ((8,0), (8,3), (5,3)),
   ((0,6), (8,0), (5,3)), ((5,3), (5,6), (0,6))]

theorem panelBalance : Balanced panel panelTriangles := by
  refine ⟨[((8,0),(0,6)), ((8,0),(5,3)), ((5,3),(0,6))], ?_⟩
  decide +kernel

theorem panelVolume (z : Int) (shift : Point) :
    let s : Extrusion := ⟨z, 4, shift⟩
    (panelTriangles.map (capPair s)).sum + sides s panel = 6*156 := by
  dsimp only
  rw [volume _ panelBalance, panelArea]
  rfl

end Geometry
#print axioms Geometry.winding
#print axioms Geometry.volume
#print axioms Geometry.panelVolume

/- A certificate is about the decoded zero-based arrays. The lists of
   indices for the upper and lower caps must be paired exactly. -/
namespace Geometry

abbrev Face := Nat × Nat × Nat

def liftFace (ring : List Point) (f : Face) : Triangle :=
  (ring.getD f.1 (0,0), ring.getD f.2.1 (0,0), ring.getD f.2.2 (0,0))

abbrev inRange (n : Nat) (f : Face) :=
  f.1 < n ∧ f.2.1 < n ∧ f.2.2 < n

def paired (n : Nat) (f : Face) : List Face :=
  [(f.2.2, f.2.1, f.1), (n+f.1, n+f.2.1, n+f.2.2)]

def panelSide (n i : Nat) : List Face :=
  let j := nextCorner i n
  [(i, j, n+j), (i, n+j, n+i)]

def indices (n : Nat) (cuts : List Face) :=
  cuts.flatMap (paired n) ++ (List.range n).flatMap (panelSide n)

def determinant (vs : List Vertex) (f : Face) :=
  let v := fun i => vs.getD i ((0,0),0)
  det (v f.1) (v f.2.1) (v f.2.2)

abbrev validVertex (v : Vertex) :=
  v.1.1.natAbs ≤ 1000000 ∧ v.1.2.natAbs ≤ 1000000 ∧ v.2.natAbs ≤ 1000000

def Certified (s : Extrusion) (ring : List Point) (cuts : List Face)
    (vertices : List Vertex) (faces : List Face) (a whole half : Nat) : Prop :=
  let ts := cuts.map (liftFace ring)
  (3 ≤ ring.length ∧ ring.length ≤ 128 ∧ cuts.length+2 = ring.length ∧ 0 < s.height) ∧
  vertices = ring.map (lo s) ++ ring.map (hi s) ∧
  faces = indices ring.length cuts ∧
  (∀ f ∈ faces, inRange vertices.length f) ∧
  (∀ f ∈ cuts, inRange ring.length f) ∧
  (∀ v ∈ vertices, validVertex v) ∧
  Balanced ring ts ∧ (∀ t ∈ ts, 0 < twice t) ∧
  area ring = a ∧ 0 < a ∧ a ≤ 8000000000000 ∧ whole < 2^63 ∧ half ≤ 1 ∧
  (faces.map (determinant vertices)).sum = 6*(whole : Int) + 3*(half : Int) ∧
  (ts.map (capPair s)).sum + sides s ring = 6*(whole : Int) + 3*(half : Int) ∧
  ∀ p, (∀ t ∈ ts, regular p t) →
    ((ts.filter (inside p)).length : Int) = ((contour ring).map (weight (crossing p))).sum

/- Each mask stably partitions the list of edges by one bit. Even malicious
   masks can only permute the list. Nine passes suffice for 378 edges. -/
def bucket (bit : Bool) : List Arc → Nat → List Arc
  | [], _ => []
  | a :: xs, m =>
    let tail := bucket bit xs (m/2)
    if decide (m%2 = 1) = bit then a :: tail else tail

theorem bucketPerm (xs : List Arc) (m : Nat) :
    xs.Perm (bucket false xs m ++ bucket true xs m) := by
  induction xs generalizing m with
  | nil => exact .nil
  | cons a xs ih =>
    have step := (ih (m/2)).cons a
    by_cases bit : m%2 = 1
    · simp only [bucket, bit, decide_true, Bool.true_eq_false, ite_false, ite_true]
      exact step.trans List.perm_middle.symm
    · simp only [bucket, bit, decide_false, Bool.false_eq_true, ite_false, ite_true]
      exact step

def shuffle : List Nat → List Arc → List Arc
  | [], xs => xs
  | m :: ms, xs => shuffle ms (bucket false xs m ++ bucket true xs m)

theorem shufflePerm (ms : List Nat) (xs : List Arc) : xs.Perm (shuffle ms xs) := by
  induction ms generalizing xs with
  | nil => exact .refl _
  | cons m ms ih => exact (bucketPerm xs m).trans (ih _)

theorem certifyBalanced (s : Extrusion) (ring : List Point) (cuts : List Face)
    (vertices : List Vertex) (faces : List Face) (a whole half : Nat)
    (sizes : 3 ≤ ring.length ∧ ring.length ≤ 128 ∧ cuts.length+2 = ring.length ∧ 0 < s.height)
    (vs : vertices = ring.map (lo s) ++ ring.map (hi s))
    (fs : faces = indices ring.length cuts)
    (bounds : faces.all (fun f => decide (inRange vertices.length f)) = true)
    (base : cuts.all (fun f => decide (inRange ring.length f)) = true)
    (coords : vertices.all (fun v => decide (validVertex v)) = true)
    (topology : Balanced ring (cuts.map (liftFace ring)))
    (pos : ∀ t ∈ cuts.map (liftFace ring), 0 < twice t)
    (measure : area ring = a ∧ 0 < a ∧ a ≤ 8000000000000 ∧ whole < 2^63 ∧ half ≤ 1)
    (product : (a : Int)*s.height = 2*whole + half)
    (total : (faces.map (determinant vertices)).sum = 3*(a : Int)*s.height) :
    Certified s ring cuts vertices faces a whole half := by
  obtain ⟨areaEq, lower, upper, fits, remainder⟩ := measure
  refine ⟨sizes, vs, fs, ?_, ?_, ?_, topology, pos, areaEq, lower, upper, fits, remainder, ?_, ?_, ?_⟩
  · exact fun f mem => of_decide_eq_true (List.all_eq_true.mp bounds f mem)
  · exact fun f mem => of_decide_eq_true (List.all_eq_true.mp base f mem)
  · exact fun v mem => of_decide_eq_true (List.all_eq_true.mp coords v mem)
  · rw [total, Int.mul_assoc, product]
    omega
  · rw [volume s topology, areaEq, product]
    omega
  · exact fun p => winding p topology pos

/- Compatibility with the first exported files. For new certificates
   Triangulation derives balance by replaying each ear selection. -/
theorem certify (s : Extrusion) (ring : List Point) (cuts : List Face) (ds : List Arc) (masks : List Nat)
    (vertices : List Vertex) (faces : List Face) (a whole half : Nat)
    (sizes : 3 ≤ ring.length ∧ ring.length ≤ 128 ∧ cuts.length+2 = ring.length ∧ 0 < s.height)
    (vs : vertices = ring.map (lo s) ++ ring.map (hi s))
    (fs : faces = indices ring.length cuts)
    (bounds : faces.all (fun f => decide (inRange vertices.length f)) = true)
    (base : cuts.all (fun f => decide (inRange ring.length f)) = true)
    (coords : vertices.all (fun v => decide (validVertex v)) = true)
    (edges : shuffle masks ((cuts.map (liftFace ring)).flatMap arcs) =
      contour ring ++ ds ++ ds.map Prod.swap)
    (turns : (cuts.map (liftFace ring)).all (fun t => decide (0 < twice t)) = true)
    (measure : area ring = a ∧ 0 < a ∧ a ≤ 8000000000000 ∧ whole < 2^63 ∧ half ≤ 1)
    (product : (a : Int)*s.height = 2*whole + half)
    (total : (faces.map (determinant vertices)).sum = 3*(a : Int)*s.height) :
    Certified s ring cuts vertices faces a whole half := by
  let ts := cuts.map (liftFace ring)
  have topology : Balanced ring ts :=
    ⟨ds, (shufflePerm masks _).trans (List.Perm.of_eq edges)⟩
  have pos (t) (mem : t ∈ ts) := of_decide_eq_true (List.all_eq_true.mp turns t mem)
  exact certifyBalanced s ring cuts vertices faces a whole half sizes vs fs bounds base coords
    topology pos measure product total

end Geometry
#print axioms Geometry.certify
