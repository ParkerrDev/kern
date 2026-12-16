import Init

namespace FirstRow

def prior (i : Nat) (stored : Int) : Int :=
  if i > 0 then stored else 0

theorem initial (stored : Int) : prior 0 stored = 0 := rfl

theorem later (i : Nat) (stored : Int) :
    prior (i + 1) stored = stored := by simp [prior]

theorem written (n i j : Nat) (hi : 0 < i ∧ i < n / 2)
    (hj : n / 2 ≤ j ∧ j < n) (hn : n ≤ 256) :
    i - 1 < n / 2 ∧ i - 1 + 1 = i ∧ n / 2 ≤ j ∧ j < 256 ∧ i < j := by omega

def update (d u l : Int) (same : Bool) : Int :=
  let diag := d - if same then 1 else 0
  let next := if u < diag then u + 1 else diag
  if next < l then next else l

theorem cell (d u l j : Int) (same : Bool) :
    update (d - j) (u - (j + 1)) (l - j) same =
      min (min (d + if same then 0 else 1) (u + 1)) (l + 1) - (j + 1) := by
  unfold update
  cases same <;> simp only [Bool.false_eq_true, ite_false, ite_true] <;>
    split <;> split <;> omega

theorem finish (n : Nat) (v : Int) (h : n / 2 = 0 → v = ↑(n / 2)) :
    v + n - ↑(n / 2) = if n < 2 then (n : Int) else v + ↑(n - n / 2) := by
  split <;> omega

end FirstRow
