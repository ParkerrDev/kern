import Init

namespace RowState

def cell (diag old prev cost : Nat) : Nat :=
  min (min (diag + cost) (old + 1)) (prev + 1)

-- The written portion is in reverse order. Its head is the most recent store.
def stored (written : List Nat) (diag : Nat) : List (Nat × Nat) → List Nat
  | [] => written
  | (old, cost) :: rest =>
    stored (cell diag old (written.headD 0) cost :: written) old rest

def held (written : List Nat) (diag prev : Nat) : List (Nat × Nat) → List Nat
  | [] => written
  | (old, cost) :: rest =>
    let v := cell diag old prev cost
    held (v :: written) old v rest

theorem carried (xs : List (Nat × Nat)) (written : List Nat) (diag prev : Nat)
    (h : written.headD 0 = prev) :
    stored written diag xs = held written diag prev xs := by
  induction xs generalizing written diag prev with
  | nil => rfl
  | cons pair rest ih =>
    obtain ⟨old, cost⟩ := pair
    simp only [stored, held, h]
    exact ih _ _ _ rfl

theorem boundary (i : Nat) (xs : List (Nat × Nat)) :
    stored [i+1] i xs = held [i+1] ((i+1)-1) (i+1) xs :=
  carried xs _ _ _ rfl

theorem offsets (size half i j : Int) (hs : size ≤ 256) (hh : half = size / 2)
    (hi : 1 ≤ i ∧ i ≤ half) (hj : 1 ≤ j ∧ j ≤ size - half) :
    0 ≤ i-1 ∧ i-1 < half ∧ half ≤ half-1+j ∧ half-1+j < size ∧
    half-1+j = half+j-1 ∧ j < 257 := by omega

end RowState
