import Init

namespace Patterns

-- A compiler mask records previously encountered constructor indices.
def mask : List Nat → BitVec 64
  | [] => 0
  | a :: rest => (1#64 <<< a) ||| mask rest

theorem seen (xs : List Nat) (i : Nat) (hi : i < 64) :
    (mask xs).getLsbD i = true ↔ i ∈ xs := by
  induction xs with
  | nil => simp [mask]
  | cons a rest ih =>
    rw [mask, BitVec.getLsbD_or, BitVec.getLsbD_shiftLeft, BitVec.getLsbD_one,
      Bool.or_eq_true, ih, List.mem_cons]
    simp [hi]
    exact or_congr (by omega) Iff.rfl

-- Read the list from the most recent arm to the first.
def fresh : List Nat → Prop
  | [] => True
  | a :: rest => (mask rest).getLsbD a = false ∧ fresh rest

theorem unique (xs : List Nat) (small : ∀ i ∈ xs, i < 64) :
    fresh xs ↔ xs.Nodup := by
  induction xs with
  | nil => simp [fresh]
  | cons a rest ih =>
    have ha := small a (by simp)
    have tail : ∀ i ∈ rest, i < 64 := fun i h => small i (by simp [h])
    rw [fresh, List.nodup_cons, ih tail, ← seen rest a ha]
    simp

def accepts (n : Nat) (xs : List Nat) : Prop :=
  n ≤ 64 ∧ (∀ i ∈ xs, i < n) ∧ fresh xs ∧ xs.length = n

theorem exhaustive (n : Nat) (xs : List Nat) (valid : accepts n xs)
    (i : Nat) (hi : i < n) : i ∈ xs := by
  obtain ⟨limit, domain, ok, count⟩ := valid
  have nodup := (unique xs fun x h => Nat.lt_of_lt_of_le (domain x h) limit).mp ok
  by_cases present : i ∈ xs
  · exact present
  have extra := List.nodup_cons.mpr ⟨present, nodup⟩
  have bounded : i :: xs ⊆ List.range n := by
    intro x hx
    apply List.mem_range.mpr
    rcases List.mem_cons.mp hx with rfl | h
    · exact hi
    · exact domain x h
  have bad := extra.length_le_of_subset bounded
  simp [count] at bad
  omega

theorem extension (n : Nat) (xs : List Nat) (valid : accepts n xs) :
    ¬ accepts (n+1) xs := by
  intro changed
  have present := exhaustive (n+1) xs changed n (by omega)
  exact Nat.lt_irrefl _ (valid.2.1 n present)

-- Dispatch returns the chosen label. The last test is omitted in both
-- the native branch chain and the logical if-then-else expression.
def dispatch (i : Nat) : List Nat → Option Nat
  | [] => none
  | [a] => some a
  | a :: b :: rest => if i = a then some a else dispatch i (b :: rest)

theorem select (i : Nat) (xs : List Nat) (member : i ∈ xs) :
    dispatch i xs = some i := by
  induction xs with
  | nil => simp at member
  | cons a rest ih =>
    cases rest with
    | nil =>
      simp at member
      simp [dispatch, member]
    | cons b rest =>
      rw [dispatch]
      split
      · subst i
        rfl
      · exact ih ((List.mem_cons.mp member).resolve_left (by assumption))

theorem correct (n : Nat) (xs : List Nat) (valid : accepts n xs)
    (i : Nat) (hi : i < n) : dispatch i xs = some i :=
  select i xs (exhaustive n xs valid i hi)

end Patterns
