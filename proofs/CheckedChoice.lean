import Init

namespace CheckedChoice

-- A matched expression has a fixed register source followed by a list
-- of deterministic checked steps. Absence denotes the original trap.
inductive Step where
  | offset (k : Int)
  | load (capacity : Nat) (buffer : Nat → Int)

def step (x : Int) : Step → Option Int
  | .offset k => if -(2^63) ≤ x + k ∧ x + k < 2^63 then some (x + k) else none
  | .load n mem => if 0 ≤ x ∧ x < n then some (mem x.toNat) else none

def eval (x : Int) : List Step → Option Int
  | [] => some x
  | op :: rest => (step x op).bind (fun y => eval y rest)

-- Both observations precede the only write. The first trap is retained,
-- and successful computation has the same result on the selected edge.
theorem reuse (ops : List Step) (source old : Int) (take : Int → Int → Bool) :
    ((eval source ops).bind fun v =>
      if take v old then eval source ops else some old) =
    ((eval source ops).map fun v => if take v old then v else old) := by
  cases h : eval source ops with
  | none => rfl
  | some v => cases ht : take v old <;> simp [ht]

theorem lower (x y : Int) :
    (if x < y then x else y) = min x y ∧
    (if x ≤ y then x else y) = min x y := by omega

theorem upper (x y : Int) :
    (if x > y then x else y) = max x y ∧
    (if x ≥ y then x else y) = max x y := by omega

end CheckedChoice
