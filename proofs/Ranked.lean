import Init

namespace Ranked

/-- A lower rank is better. Assign ranks after comparing byte size in
    descending order, then complete path in ascending byte order. -/
def ahead (key : Nat) : List Nat → Nat
  | [] => 0
  | x :: xs => (if x < key then 1 else 0) + ahead key xs

/-- Every omitted row has at least k strictly better retained rows. -/
def Covers (k : Nat) (kept omitted : List Nat) : Prop :=
  ∀ x ∈ omitted, k ≤ ahead x kept

theorem append (key : Nat) (a b : List Nat) :
    ahead key (a ++ b) = ahead key a + ahead key b := by
  induction a with
  | nil => simp [ahead]
  | cons x xs ih => simp [ahead, ih, Nat.add_assoc]

theorem monotone {x y : Nat} (le : x ≤ y) (rows : List Nat) :
    ahead x rows ≤ ahead y rows := by
  induction rows with
  | nil => simp [ahead]
  | cons z zs ih =>
    simp only [ahead]
    split <;> split <;> omega

theorem allEarlier (x : Nat) (rows : List Nat) (early : ∀ y ∈ rows, y < x) :
    ahead x rows = rows.length := by
  induction rows with
  | nil => rfl
  | cons y ys ih =>
    have lt := early y (by simp)
    have rest := ih (fun z hz => early z (by simp [hz]))
    simp [ahead, lt, rest, Nat.add_comm]

theorem start (k : Nat) : Covers k [] [] := by
  intro x h
  contradiction

theorem insert {k : Nat} {kept omitted : List Nat} (h : Covers k kept omitted)
    (x : Nat) : Covers k (x :: kept) omitted := by
  intro y hy
  have := h y hy
  rw [ahead]
  omega

theorem reject {k : Nat} {kept omitted : List Nat} (h : Covers k kept omitted)
    (full : kept.length = k) (x : Nat) (later : ∀ y ∈ kept, y < x) :
    Covers k kept (x :: omitted) := by
  intro y hy
  rcases List.mem_cons.mp hy with eq | mem
  · rw [eq, allEarlier x kept later, full]
    exact Nat.le_refl k
  · exact h y mem

theorem replace {k worst x : Nat} {rest omitted : List Nat}
    (h : Covers k (worst :: rest) omitted) (full : rest.length + 1 = k)
    (earlier : x < worst) (last : ∀ y ∈ rest, y < worst) :
    Covers k (x :: rest) (worst :: omitted) := by
  apply reject _ (by simp [full]) worst
  · intro y hy
    rcases List.mem_cons.mp hy with eq | mem
    · exact eq.symm ▸ earlier
    · exact last y mem
  · intro y hy
    have := h y hy
    rw [ahead] at this ⊢
    split at this <;> split <;> omega

theorem merge {k : Nat} {a b c d : List Nat} (left : Covers k a b) (right : Covers k c d) :
    Covers k (a ++ c) (b ++ d) := by
  intro x hx
  rw [append]
  rcases List.mem_append.mp hx with first | second
  · exact Nat.le_trans (left x first) (Nat.le_add_right _ _)
  · exact Nat.le_trans (right x second) (Nat.le_add_left _ _)

/-- The parent may reduce worker winners again. It need never ask a
    worker for a discarded row, even if the subtrees have unequal sizes. -/
theorem noHiddenWinner {k key : Nat} {kept omitted : List Nat}
    (h : Covers k kept omitted) (wins : ahead key kept < k) :
    ahead key omitted = 0 := by
  induction omitted with
  | nil => rfl
  | cons x xs ih =>
    have later : ¬ x < key := by
      intro earlier
      have bound := h x (by simp)
      have le := monotone (Nat.le_of_lt earlier) kept
      omega
    have rest := ih (fun y hy => h y (by simp [hy]))
    simp [ahead, later, rest]

theorem sameTop {k : Nat} {kept omitted : List Nat} (h : Covers k kept omitted)
    (key : Nat) :
    (key ∈ kept ++ omitted ∧ ahead key (kept ++ omitted) < k) ↔
    (key ∈ kept ∧ ahead key kept < k) := by
  rw [append, List.mem_append]
  constructor
  · rintro ⟨ha | hb, lt⟩
    · exact ⟨ha, by omega⟩
    · have := h key hb
      omega
  · rintro ⟨ha, lt⟩
    rw [noHiddenWinner h lt]
    exact ⟨Or.inl ha, by omega⟩

theorem roundHalfUp (q r n : Nat) (valid : r < n) :
    q + (if n - r ≤ r then 1 else 0) = q + (r + n / 2) / n := by
  have step : (r + n / 2) / n = if n - r ≤ r then 1 else 0 := by
    split
    · apply Nat.div_eq_of_lt_le <;> omega
    · exact Nat.div_eq_of_lt (by omega)
  rw [step]


/-- One addition in the large-file path. Neither branch needs a
    machine sum above the denominator, even at the signed limit. -/
theorem residueStep (left step n : Nat) (a : left < n) (b : step < n) :
    let carry := if n - step ≤ left then 1 else 0
    let residue := if n - step ≤ left then left - (n - step) else left + step
    residue < n ∧ residue + n * carry = left + step := by
  dsimp
  split <;> simp <;> omega

theorem fastProduct (charge : Nat) (small : charge ≤ 922337203685477) :
    charge * 10000 ≤ 9223372036854775807 := by
  omega

/-- Every short or long name lives within the declared arena. -/
theorem nameBounds (id n : Nat) (slot : id < 8192) (size : n ≤ 8192) :
    (if n > 256 then 2097152 + id * 8192 else id * 256) + n ≤ 69206016 := by
  split <;> omega

theorem separate (i j n m : Nat) (first : i < j) (last : j < 8192)
    (left : n ≤ 8192) (right : m ≤ 8192) :
    let a := if n > 256 then 2097152 + i * 8192 else i * 256
    let b := if m > 256 then 2097152 + j * 8192 else j * 256
    a + n ≤ b ∨ b + m ≤ a := by
  dsimp
  split <;> split <;> omega

end Ranked
