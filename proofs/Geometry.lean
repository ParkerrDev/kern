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

end Geometry
