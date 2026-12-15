import Init

namespace RecursiveSearch

/-- One candidate per matching rule. Larger ranks take precedence.
    The stack is newest first, with the visibility default at rank zero. -/
structure Candidate where
  rank : Nat
  allow : Bool

def prefer (a b : Candidate) : Candidate :=
  if a.rank ≥ b.rank then a else b

def winner (rules : List Candidate) (fallback : Candidate) : Candidate :=
  rules.foldr prefer fallback

/-- A scan through older rules only replaces the current decision at
    strictly higher priority. -/
theorem associative (a b c : Candidate) :
    prefer (prefer a b) c = prefer a (prefer b c) := by
  by_cases ab : a.rank ≥ b.rank
  · by_cases bc : b.rank ≥ c.rank
    · have ac : a.rank ≥ c.rank := Nat.le_trans bc ab
      simp [prefer, ab, bc, ac]
    · simp [prefer, ab, bc]
  · by_cases bc : b.rank ≥ c.rank
    · simp [prefer, ab, bc]
    · have ac : ¬a.rank ≥ c.rank := Nat.not_le.mpr (Nat.lt_trans (Nat.lt_of_not_ge ab) (Nat.lt_of_not_ge bc))
      simp [prefer, ab, bc, ac]

theorem scan (rules : List Candidate) (first fallback : Candidate) :
    prefer (rules.foldl prefer first) fallback = prefer first (winner rules fallback) := by
  induction rules generalizing first with
  | nil => rfl
  | cons r rs ih =>
    rw [List.foldl_cons, ih, associative]
    rfl

theorem ranked (rules : List Candidate) (fallback r : Candidate) (h : r ∈ rules) :
    r.rank ≤ (winner rules fallback).rank := by
  induction rules with
  | nil => simp at h
  | cons a rs ih =>
    change r.rank ≤ (prefer a (winner rs fallback)).rank
    rcases List.mem_cons.mp h with e | m
    · subst r
      unfold prefer
      split <;> omega
    · have := ih m
      unfold prefer
      split <;> omega

theorem latest (r fallback : Candidate) (older : List Candidate)
    (h : (winner older fallback).rank ≤ r.rank) :
    winner (r :: older) fallback = r := by
  change prefer r (winner older fallback) = r
  simp [prefer, h]

theorem restore (parent child : List Candidate) :
    (child ++ parent).drop child.length = parent := by simp

/-- The ordered queue can be partitioned into contiguous groups before
    checking file visibility and rendering all selected records. -/
theorem ordered {Path Row : Type} (groups : List (List Path))
    (visible : Path → Bool) (render : Path → List Row) :
    (groups.map (fun paths => (paths.filter visible).flatMap render)).flatten =
    (groups.flatten.filter visible).flatMap render := by
  induction groups with
  | nil => rfl
  | cons head rest ih => simp [ih, List.filter_append, List.flatMap_append]

end RecursiveSearch
