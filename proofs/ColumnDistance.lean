import Init

namespace ColumnDistance

def ordinary (d u l : Int) (same : Bool) : Int :=
  min (min (d + if same then 0 else 1) (u + 1)) (l + 1)

def shifted (d u l : Int) (same : Bool) : Int :=
  min (min (d - if same then 1 else 0) (u + 1)) l

theorem step (j d u l : Int) (same : Bool) :
    shifted (d - j) (u - (j + 1)) (l - j) same =
    ordinary d u l same - (j + 1) := by
  unfold shifted ordinary
  cases same <;> simp only [Bool.false_eq_true, ite_false, ite_true] <;> omega

-- j counts the finished columns. Each pair supplies the previous row's
-- next cell and whether the two bytes match.
def finish (d l : Int) : List (Int × Bool) → Int
  | [] => l
  | (u, same) :: xs => finish u (ordinary d u l same) xs

def relative (j d l : Int) : List (Int × Bool) → Int
  | [] => l + j
  | (u, same) :: xs =>
    let old := u - (j + 1)
    relative (j + 1) old (shifted d old l same) xs

theorem advance (xs : List (Int × Bool)) (j d l : Int) :
    relative j (d - j) (l - j) xs = finish d l xs := by
  induction xs generalizing j d l with
  | nil => simp [relative, finish]
  | cons pair xs ih =>
    obtain ⟨u, same⟩ := pair
    simp only [relative, finish, step]
    exact ih _ _ _

theorem row (xs : List (Int × Bool)) (i : Int) :
    relative 0 (i-1) i xs = finish (i-1) i xs := by
  simpa using advance xs 0 (i-1) i

theorem initial (j : Int) : j - j = 0 ∧ 0 + j = j := by omega

theorem bounds (j d u l : Int) (same : Bool) (hj : 0 ≤ j ∧ j < 128)
    (hd : 0 ≤ d ∧ d ≤ 128) (hu : 0 ≤ u ∧ u ≤ 128) (hl : 0 ≤ l ∧ l ≤ 128) :
    -128 ≤ d - j - (if same then 1 else 0) ∧ d - j ≤ 128 ∧
    -128 ≤ u - (j+1) ∧ u - (j+1) + 1 ≤ 128 ∧ -128 ≤ l - j ∧ l - j ≤ 128 := by
  split <;> omega

-- Column k+1 of the relative row is stored at the same offset as
-- the byte used by that cell. Only the suffix is initialized or read.
theorem sharedIndex (n k : Nat) (hn : 2 ≤ n ∧ n ≤ 256) (hk : k < n - n/2) :
    n/2 + k = (n/2 - 1) + (k + 1) ∧ n/2 + k < n ∧ n/2 + k < 256 ∧
    k < 128 ∧ (n/2 + k + 1 = n ↔ k + 1 = n - n/2) := by omega

theorem recover (n : Nat) (v : Int) (hn : 2 ≤ n ∧ n ≤ 256) :
    n/2 + (n - n/2 - 1) = n - 1 ∧
    v + (n : Int) - ↑(n/2) = v + ↑(n - n/2) := by omega

end ColumnDistance
