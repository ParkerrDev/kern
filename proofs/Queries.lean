import Init

/- Model a single sum column and a stable ordering pass on group indices.
   The parser, grouping keys, signed comparisons and machine code are trusted. -/
namespace IntegerQuery

def fits (v : Int) := -(2^63) ≤ v ∧ v < 2^63
instance (v : Int) : Decidable (fits v) := by unfold fits; infer_instance

def checked (acc : Int) : List Int → Option Int
  | [] => some acc
  | x :: xs => if fits (acc + x) then checked (acc + x) xs else none

def safe (acc : Int) (xs : List Int) :=
  ∀ n : Nat, 0 < n → n ≤ xs.length → fits (acc + (xs.take n).sum)

theorem safe_step (a x : Int) (xs : List Int) :
    safe a (x :: xs) ↔ fits (a+x) ∧ safe (a+x) xs := by
  constructor
  · intro h
    constructor
    · simpa using h 1 (by decide) (by simp)
    · intro n hn hi
      simpa [Int.add_assoc] using h (n+1) (by omega) (by simpa using hi)
  · rintro ⟨first, rest⟩ n hn hi
    cases n with
    | zero => omega
    | succ n =>
      by_cases hz : n = 0
      · simpa [hz] using first
      · simpa [Int.add_assoc] using rest n (by omega) (by simpa using hi)

theorem sum_exact (a r : Int) (xs : List Int) :
    checked a xs = some r ↔ safe a xs ∧ a + xs.sum = r := by
  induction xs generalizing a with
  | nil =>
    have h : safe a [] := by
      intro n hn hi
      simp at hi
      omega
    simp [checked, h]
  | cons x xs ih =>
    rw [checked, safe_step]
    split
    · rename_i h
      simp [ih, h, Int.add_assoc]
    · rename_i h
      simp [h]

/- The mask can only remove rows. Group updates see the matching
   values in their original order, including values of opposite signs. -/
def update (keep : Nat → Bool) (word : Nat → Int) (a : Int) : List Nat → Option Int
  | [] => some a
  | i :: is =>
      if keep i then
        if fits (a + word i) then update keep word (a + word i) is else none
      else update keep word a is

theorem filter_sum (keep : Nat → Bool) (word : Nat → Int) (a : Int) (rows : List Nat) :
    update keep word a rows = checked a ((rows.filter keep).map word) := by
  induction rows generalizing a with
  | nil => rfl
  | cons i is ih =>
    cases h : keep i <;> simp [update, h, checked, ih]

variable (key : Nat → Int)

def place (i : Nat) : List Nat → List Nat
  | [] => [i]
  | j :: js => if key i < key j then i :: j :: js else j :: place i js

theorem place_perm (i : Nat) (rows : List Nat) :
    (place key i rows).Perm (i :: rows) := by
  induction rows with
  | nil => exact .refl _
  | cons j js ih =>
    rw [place]
    split
    · exact .refl _
    · exact (ih.cons j).trans (.swap _ _ _)

def ordered (rows : List Nat) := rows.Pairwise (fun i j => key i ≤ key j)

theorem place_sorted (i : Nat) (rows : List Nat) (h : ordered key rows) :
    ordered key (place key i rows) := by
  induction rows with
  | nil => simp [ordered, place]
  | cons j js ih =>
    obtain ⟨head, tail⟩ := List.pairwise_cons.mp h
    rw [place]
    split
    · rename_i lt
      refine List.pairwise_cons.mpr ⟨?_, h⟩
      intro k hk
      rcases List.mem_cons.mp hk with rfl | mem
      · exact Int.le_of_lt lt
      · exact Int.le_trans (Int.le_of_lt lt) (head k mem)
    · rename_i ge
      refine List.pairwise_cons.mpr ⟨?_, ih tail⟩
      intro k hk
      rcases List.mem_cons.mp ((place_perm key i js).mem_iff.mp hk) with rfl | mem
      · omega
      · exact head k mem

def ties (k : Int) (rows : List Nat) := rows.filter (fun j => key j == k)

theorem stable (k : Int) (i : Nat) (rows : List Nat) (h : ordered key rows) :
    ties key k (place key i rows) = ties key k rows ++ ties key k [i] := by
  induction rows with
  | nil => simp [place, ties]
  | cons j js ih =>
    obtain ⟨head, tail⟩ := List.pairwise_cons.mp h
    rw [place]
    split
    · rename_i lt
      by_cases hi : key i = k
      · have later : ties key k (j :: js) = [] := by
          apply List.filter_eq_nil_iff.mpr
          intro p hp
          have gt : k < key p := by
            rcases List.mem_cons.mp hp with rfl | mem
            · omega
            · exact Int.lt_of_lt_of_le (by omega) (head p mem)
          simp [Int.ne_of_gt gt]
        unfold ties at *
        simp [hi, later]
      · simp [ties, List.filter_cons, hi]
    · specialize ih tail
      unfold ties at *
      cases hj : key j == k <;> simp [List.filter_cons, hj, ih]

theorem order_pass (k : Int) (rows acc : List Nat) (h : ordered key acc) :
    let result := rows.foldl (fun a i => place key i a) acc
    ordered key result ∧ result.Perm (acc ++ rows) ∧
    ties key k result = ties key k (acc ++ rows) := by
  induction rows generalizing acc with
  | nil => simp [h]
  | cons i rows ih =>
    obtain ⟨sorted, perm, equal⟩ := ih _ (place_sorted key i acc h)
    refine ⟨sorted, perm.trans ?_, equal.trans ?_⟩
    · have step : (place key i acc).Perm (acc ++ [i]) :=
        (place_perm key i acc).trans (List.perm_append_singleton i acc).symm
      simpa using step.append_right rows
    · have step := stable key k i acc h
      unfold ties at *
      simp [List.filter_append, step, List.append_assoc]
      exact (List.filter_append (l₁ := [i]) (l₂ := rows)).symm

end IntegerQuery
