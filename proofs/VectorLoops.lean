import Init

namespace VectorLoops

/- The signed guard can be replaced by unsigned tests only on the fast
   path. Negative indices and limits fail at least one entry condition. -/
theorem enter (start stop cap : Int) (lo : -(2^63) ≤ start) (hi : start < 2^63)
    (lo' : -(2^63) ≤ stop) (hi' : stop < 2^63) (small : cap ≤ 2^29) :
    (stop % 2^64 ≤ cap ∧ start % 2^64 < stop % 2^64) ↔
    (0 ≤ start ∧ start < stop ∧ stop ≤ cap) := by
  omega

theorem groups (start stop : Nat) (ok : start < stop) :
    let last := start + (stop - start) / 4 * 4
    last ≤ stop ∧ stop < last + 4 ∧
    ∀ k : Nat, k < (stop - start) / 4 → start + 4*k + 3 < last := by
  dsimp
  refine ⟨by omega, by omega, ?_⟩
  intro k hk
  omega

theorem doubling (s : Int) :
    (-(2^63) ≤ s+s ∧ s+s < 2^63) ↔ (-(2^62) ≤ s ∧ s < 2^62) := by
  omega

def union : List Nat → Nat
  | [] => 0
  | x :: xs => x ||| union xs

theorem highHalf (xs : List Nat) (ok : union xs >>> 32 = 0) :
    ∀ x ∈ xs, x < 2^32 := by
  rw [Nat.shiftRight_eq_div_pow] at ok
  have lt : union xs < 2^32 := by omega
  clear ok
  induction xs with
  | nil => simp
  | cons x xs ih =>
    rw [union] at lt
    have left := Nat.lt_of_le_of_lt Nat.left_le_or lt
    have right := Nat.lt_of_le_of_lt Nat.right_le_or lt
    intro y hy
    cases List.mem_cons.mp hy with
    | inl he => exact he ▸ left
    | inr he => exact ih right y he

def Small (xs : List Int) := ∀ x ∈ xs, -4294967295 ≤ x ∧ x ≤ 4294967295

theorem signedTerm (x : Nat) (small : x < 2^32) (minus : Bool) :
    let d : Int := if minus then -(x : Int) else (x : Int)
    (-4294967295 ≤ d ∧ d ≤ 4294967295) := by
  cases minus <;> simp <;> omega

theorem growth (xs : List Int) (bounded : Small xs) :
    -(xs.length : Int) * 4294967295 ≤ xs.sum ∧
    xs.sum ≤ (xs.length : Int) * 4294967295 := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have head := bounded x (by simp)
    have rest := ih (fun y hy => bounded y (List.mem_cons_of_mem x hy))
    rw [List.sum_cons, List.length_cons]
    omega

/- Count individual operations, including a subtraction after an addition.
   A final result in range alone cannot justify skipping the scalar traps. -/
theorem intermediates (s : Int) (xs : List Int) (seed : -(2^62) ≤ s ∧ s < 2^62)
    (count : xs.length ≤ 2 * 2^29) (bounded : Small xs) (i : Nat) :
    -(2^63) ≤ s + (xs.take i).sum ∧ s + (xs.take i).sum < 2^63 := by
  have len : (xs.take i).length = min i xs.length := List.length_take
  have bound := growth (xs.take i) (fun x hx => bounded x (List.mem_of_mem_take hx))
  omega

def lane : List Int → BitVec 64
  | [] => 0
  | d :: ds => BitVec.ofInt 64 d + lane ds

theorem subtraction (x y : Int) :
    BitVec.ofInt 64 x - BitVec.ofInt 64 y = BitVec.ofInt 64 (x + -y) := by
  rw [BitVec.sub_eq_add_neg, BitVec.ofInt_add, BitVec.ofInt_neg]

theorem modular (xs : List Int) : lane xs = BitVec.ofInt 64 xs.sum := by
  induction xs with
  | nil => rfl
  | cons x xs ih => rw [lane, ih, List.sum_cons, BitVec.ofInt_add]

theorem reorder (xs ys : List Int) (p : xs.Perm ys) : xs.sum = ys.sum := by
  induction p with
  | nil => rfl
  | cons x _ ih => rw [List.sum_cons, List.sum_cons, ih]
  | swap x y zs => simp only [List.sum_cons]; omega
  | trans _ _ h₁ h₂ => exact h₁.trans h₂

theorem commit (s : Int) (xs even odd : List Int) (order : (even ++ odd).Perm xs)
    (seed : -(2^62) ≤ s ∧ s < 2^62)
    (count : xs.length ≤ 2 * 2^29) (bounded : Small xs) :
    (BitVec.ofInt 64 s + (lane even + lane odd)).toInt = s + xs.sum := by
  have fits := intermediates s xs seed count bounded xs.length
  rw [List.take_length] at fits
  rw [modular, modular, ← BitVec.ofInt_add, ← List.sum_append, reorder _ _ order,
      ← BitVec.ofInt_add]
  exact BitVec.toInt_ofInt_eq_self (by decide) fits.1 fits.2

/- Reordering stores at distinct indices preserves even the case where
   the same array appears twice, provided order within each cell is kept. -/
def put (a : Nat → Int) (i : Nat) (x : Int) := fun j => if j = i then x else a j

theorem distinct (a : Nat → Int) (i j : Nat) (x y : Int) (ne : i ≠ j) :
    put (put a i x) j y = put (put a j y) i x := by
  funext k
  by_cases h : k = i
  · subst k; simp [put, ne]
  · simp [put, h]

end VectorLoops
