import Init

namespace SelectionRows

-- Expand median into its four extrema. A local stands for its previously
-- computed expression. The scalar domain is signed and the lanes unsigned.
inductive Expr where
  | field (i : Nat)
  | low (a b : Expr)
  | high (a b : Expr)

def median (a b c : Expr) := Expr.high (.low a b) (.low (.high a b) c)

abbrev Input := Fin 4 → Nat → Nat

def scalar (row : Nat → Nat) : Expr → Int
  | .field i => row i
  | .low a b => min (scalar row a) (scalar row b)
  | .high a b => max (scalar row a) (scalar row b)

def packed (rows : Input) : Expr → Fin 4 → Nat
  | .field i => fun k => rows k i
  | .low a b => fun k => min (packed rows a k) (packed rows b k)
  | .high a b => fun k => max (packed rows a k) (packed rows b k)

theorem lane (rows : Input) (h : ∀ k i, rows k i < 2^32) (e : Expr) (k : Fin 4) :
    scalar (rows k) e = ↑(packed rows e k) ∧ packed rows e k < 2^32 := by
  induction e with
  | field i => exact ⟨rfl, h k i⟩
  | low a b ha hb => simp only [scalar, packed]; omega
  | high a b ha hb => simp only [scalar, packed]; omega

theorem clamp (r : Nat → Nat) (a b c : Expr) :
    scalar r (median a b c) =
    max (min (scalar r a) (scalar r b)) (min (max (scalar r a) (scalar r b)) (scalar r c)) :=
  rfl

theorem split (n : Nat) (hn : 8 ≤ n) :
    let first := 4 * ((n - 1) / 4)
    4 ≤ first ∧ first < n ∧ n ≤ first + 4 := by
  dsimp
  omega

theorem coverage (n i : Nat) (hi : i < 4 * ((n - 1) / 4)) :
    i / 4 < (n - 1) / 4 ∧ i % 4 < 4 ∧ i = 4 * (i / 4) + i % 4 := by omega

theorem gather (w field block lane : Nat) (hw : w ≤ 8) (hf : field < w) (hl : lane < 4) :
    4 * (lane * w + field) ≤ 124 ∧
    4 * ((4 * block + lane) * w + field) =
      4 * (4 * block * w) + 4 * (lane * w + field) := by
  have := Nat.mul_le_mul_right w (show lane ≤ 3 by omega)
  rw [Nat.add_mul]
  omega

theorem extent (n stride limit block lane : Nat)
    (h : (n - 1) * stride < limit) (hb : block < (n - 1) / 4) (hl : lane < 4) :
    (4 * block + lane) * stride < limit :=
  Nat.lt_of_le_of_lt (Nat.mul_le_mul_right stride (by omega)) h

end SelectionRows
