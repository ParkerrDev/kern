import Init

namespace StripeDistance

-- Bits a,b encode the difference along the top edge of a cell.
-- Bits up,down encode the difference along the left edge.
def delta (p q : Bool) : Int := (if p then 1 else 0) - (if q then 1 else 0)

def valid (p q : Bool) := (p && q) = false

-- At bit zero the preceding stripe injects down into the seed.
-- Higher bits receive the same information from the addition carry.
def cell (first same a b up down : Bool) : Prop :=
  let x := same || (first && down)
  let carry := !first && down
  let sum := (x && a) ^^ a ^^ carry
  let next := (x && a) || (carry && a)
  let h := (sum ^^ a) || x
  let v := same || b
  let p := b || !(h || a)
  let q := a && h
  let u := down || !(v || up)
  let w := up && v
  let d := min (if same then 0 else 1) (min (delta a b + 1) (delta up down + 1))
  next = q ∧ valid p q ∧ valid u w ∧
    delta a b + delta p q = d ∧ delta up down + delta u w = d

instance (first same a b up down : Bool) : Decidable (cell first same a b up down) := by
  unfold cell valid
  infer_instance

theorem recurrence : ∀ first same a b up down : Bool,
    (a && b) = false → (up && down) = false → cell first same a b up down := by
  decide

theorem stripe (n i : Nat) (capacity : n ≤ 256) (start : i = 0 ∨ i = 64)
    (active : i < n / 2) :
    let stop := min (i + 64) (n / 2)
    1 ≤ stop - i ∧ stop - i - 1 < 64 ∧ (stop ≤ 64 ↔ i = 0) ∧
    (stop = n / 2 ∨ stop = 64) := by
  dsimp
  omega

-- Summing the right-edge differences recovers the final cell.
theorem recover (edge : Nat → Int) (n : Nat) :
    (List.range n).foldl (fun s j => s + (edge (j+1) - edge j)) (edge 0) = edge n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    rw [List.range_succ, List.foldl_append, ih]
    simp only [List.foldl_cons, List.foldl_nil]
    omega

end StripeDistance
