import Init

namespace SparseFields

/- The plan inserts each zero-based request before the first greater
   entry, leaving an equal entry alone. The request list is unchanged. -/
def add (k : Nat) : List Nat → List Nat
  | [] => [k]
  | x :: xs =>
    if x < k then x :: add k xs
    else if x = k then x :: xs else k :: x :: xs

theorem member (k i : Nat) (xs : List Nat) :
    i ∈ add k xs ↔ i = k ∨ i ∈ xs := by
  induction xs with
  | nil => simp [add]
  | cons x xs ih =>
    by_cases lt : x < k
    · simp only [add, lt, ite_true, List.mem_cons, ih]
      exact or_left_comm
    by_cases eq : x = k
    · subst x
      simp [add]
    · simp [add, lt, eq]

theorem sorted (k : Nat) (xs : List Nat) (h : xs.Pairwise (· < ·)) :
    (add k xs).Pairwise (· < ·) := by
  induction xs with
  | nil => simp [add]
  | cons x xs ih =>
    obtain ⟨first, rest⟩ := List.pairwise_cons.mp h
    rw [add]
    split
    · refine List.pairwise_cons.mpr ⟨?_, ih rest⟩
      intro i hi
      rcases (member k i xs).mp hi with rfl | hold
      · assumption
      · exact first i hold
    split
    · exact h
    · refine List.pairwise_cons.mpr ⟨?_, h⟩
      intro i hi
      rcases List.mem_cons.mp hi with rfl | hold
      · omega
      · have := first i hold
        omega

theorem size (k : Nat) (xs : List Nat) : (add k xs).length ≤ xs.length + 1 := by
  induction xs with
  | nil => simp [add]
  | cons x xs ih =>
    rw [add]
    split
    · simpa using ih
    · split <;> simp

def plan (requests initial : List Nat) := requests.foldl (fun xs k => add k xs) initial

theorem planned (requests initial : List Nat) (ordered : initial.Pairwise (· < ·)) :
    (plan requests initial).Pairwise (· < ·) ∧
    (plan requests initial).length ≤ initial.length + requests.length ∧
    ∀ i, i ∈ plan requests initial ↔ i ∈ initial ∨ i ∈ requests := by
  induction requests generalizing initial with
  | nil => simp [plan, ordered]
  | cons k requests ih =>
    change (plan requests (add k initial)).Pairwise (· < ·) ∧ _
    obtain ⟨order, count, elements⟩ := ih (add k initial) (sorted k initial ordered)
    refine ⟨order, ?_, ?_⟩
    · change (plan requests (add k initial)).length ≤ _
      have := size k initial
      rw [List.length_cons]
      omega
    · intro i
      change i ∈ plan requests (add k initial) ↔ _
      rw [elements, member, List.mem_cons, or_assoc, or_left_comm]

/- A correct field lookup gives the span at k when k < width. The
   first absent column ends the scan. Earlier rows may have left
   arbitrary data in every slot. -/
structure State where
  seen : Nat
  slots : Nat → Nat

def scan (width : Nat) (span : Nat → Nat) : List Nat → State → State
  | [], state => state
  | k :: rest, state =>
    if k < width then
      scan width span rest ⟨k+1, fun i => if i = k then span k else state.slots i⟩
    else state

def read (s : State) (i : Nat) := if i < s.seen then some (s.slots i) else none

theorem fresh (width : Nat) (span : Nat → Nat) (xs : List Nat) (s : State)
    (order : xs.Pairwise (· < ·)) (next : ∀ k ∈ xs, s.seen ≤ k) (i : Nat)
    (live : i ∈ xs ∨ (i < s.seen ∧ s.slots i = span i ∧ i < width)) :
    read (scan width span xs s) i = if i < width then some (span i) else none := by
  induction xs generalizing s with
  | nil =>
    simp only [List.not_mem_nil, false_or] at live
    simp [scan, read, live.1, live.2.1, live.2.2]
  | cons k xs ih =>
    obtain ⟨first, tail⟩ := List.pairwise_cons.mp order
    have start := next k (by simp)
    rw [scan]
    split
    · refine ih _ tail (fun j hj => first j hj) ?_
      rcases live with found | old
      · rcases List.mem_cons.mp found with rfl | later
        · right
          simp [*]
        · exact Or.inl later
      · right
        have lt : i < k := Nat.lt_of_lt_of_le old.1 start
        simp [Nat.ne_of_lt lt, old.2.1, old.2.2, Nat.lt_succ_of_lt lt]
    · rcases live with found | old
      · have bound := next i found
        have after : k ≤ i := by
          rcases List.mem_cons.mp found with rfl | later
          · exact Nat.le_refl _
          · exact Nat.le_of_lt (first i later)
        simp [read, Nat.not_lt.mpr bound, show ¬ i < width by omega]
      · simp [read, old.1, old.2.1, old.2.2]

theorem projection (requests : List Nat) (width : Nat) (span old : Nat → Nat)
    (cap : requests.length ≤ 64) :
    (plan requests []).length ≤ 64 ∧
    ∀ i ∈ requests, read (scan width span (plan requests []) ⟨0, old⟩) i =
      if i < width then some (span i) else none := by
  obtain ⟨order, count, elements⟩ := planned requests [] (by simp)
  refine ⟨Nat.le_trans (by simpa using count) cap, ?_⟩
  intro i selected
  exact fresh width span _ _ order (fun _ _ => Nat.zero_le _) i
    (Or.inl ((elements i).mpr (Or.inr selected)))

end SparseFields
