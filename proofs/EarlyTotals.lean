import Init

namespace EarlyTotals

abbrev Ids := List Nat
abbrev Mask := Nat → Bool
abbrev Totals := Nat → Nat

/-- Start with every owner that might still receive a hard-link charge.
    A marked directory defers its parent when visited in reverse ID order. -/
def mark (p : Nat → Nat) : Ids → Mask → Mask
  | [], m => m
  | i :: rest, m => mark p rest (fun k => m k || (k == p i && m i))

theorem seeded (p : Nat → Nat) (xs : Ids) (m : Mask) (i : Nat) (h : m i = true) :
    mark p xs m i = true := by
  induction xs generalizing m with
  | nil => exact h
  | cons x xs ih =>
    rw [mark]
    exact ih _ (by simp [h])

theorem stable (p : Nat → Nat) (xs : Ids) (m : Mask) (i : Nat)
    (h : ∀ j ∈ xs, p j < i) : mark p xs m i = m i := by
  induction xs generalizing m with
  | nil => rfl
  | cons x xs ih =>
    rw [mark, ih _ (fun j hj => h j (List.mem_cons_of_mem _ hj))]
    simp [Nat.ne_of_gt (h x (by simp))]

theorem closed (p : Nat → Nat) (xs : Ids) (m : Mask)
    (ordered : xs.Pairwise (· > ·)) (earlier : ∀ i ∈ xs, p i < i)
    (i : Nat) (inList : i ∈ xs) (h : mark p xs m i = true) :
    mark p xs m (p i) = true := by
  induction xs generalizing m with
  | nil => simp at inList
  | cons x xs ih =>
    obtain ⟨lt, rest⟩ := List.pairwise_cons.mp ordered
    rw [mark] at h ⊢
    rcases List.mem_cons.mp inList with rfl | tail
    · rw [stable _ _ _ _ (fun j hj =>
        Nat.lt_trans (earlier j (List.mem_cons_of_mem _ hj)) (lt j hj))] at h
      have ne := Nat.ne_of_gt (earlier i (by simp))
      simp [ne] at h
      exact seeded _ _ _ _ (by simp [h])
    · exact ih _ rest (fun j hj => earlier j (List.mem_cons_of_mem _ hj)) tail h

def step (p : Nat → Nat) (i : Nat) (f : Totals) : Totals :=
  fun k => if k = p i then f k + f i else f k

def roll (p : Nat → Nat) : Ids → Totals → Totals
  | [], f => f
  | i :: rest, f => roll p rest (step p i f)

def early (m : Mask) (xs : Ids) := xs.filter (fun i => !m i)
def late (m : Mask) (xs : Ids) := xs.filter m

/-- Swapping two transfers is valid even if they credit the same parent. -/
theorem swap (p : Nat → Nat) (i j : Nat) (f : Totals)
    (a : i ≠ p j) (b : j ≠ p i) :
    step p j (step p i f) = step p i (step p j f) := by
  funext k
  simp only [step, ite_eq_right a, ite_eq_right b]
  split <;> split <;> omega

theorem commute (p : Nat → Nat) (m : Mask) (xs : Ids) (i : Nat) (f : Totals)
    (first : ∀ j ∈ xs, i > j) (earlier : ∀ j ∈ xs, p j < j) (keep : m (p i) = true) :
    roll p (early m xs) (step p i f) = step p i (roll p (early m xs) f) := by
  induction xs generalizing f with
  | nil => rfl
  | cons j xs ih =>
    have tail := fun g => ih g (fun k hk => first k (List.mem_cons_of_mem _ hk))
      (fun k hk => earlier k (List.mem_cons_of_mem _ hk))
    cases mj : m j with
    | true => simpa [early, mj] using tail f
    | false =>
      have a := Nat.ne_of_gt (Nat.lt_trans (earlier j (by simp)) (first j (by simp)))
      have b : j ≠ p i := by intro eq; rw [eq, keep] at mj; contradiction
      simp only [early, List.filter_cons, mj, Bool.not_false, ite_true, roll]
      rw [swap p i j f a b]
      exact tail (step p j f)

theorem reorder (p : Nat → Nat) (m : Mask) (xs : Ids) (f : Totals)
    (ordered : xs.Pairwise (· > ·)) (earlier : ∀ i ∈ xs, p i < i)
    (keep : ∀ i ∈ xs, m i = true → m (p i) = true) :
    roll p xs f = roll p (late m xs) (roll p (early m xs) f) := by
  induction xs generalizing f with
  | nil => rfl
  | cons i xs ih =>
    obtain ⟨lt, rest⟩ := List.pairwise_cons.mp ordered
    have down := fun j hj => earlier j (List.mem_cons_of_mem i hj)
    rw [roll, ih _ rest down (fun j hj => keep j (List.mem_cons_of_mem _ hj))]
    cases mi : m i with
    | false => simp [early, late, mi, roll]
    | true =>
      rw [commute p m xs i f lt down (keep i (by simp) mi)]
      simp [early, late, mi, roll]

def add (f debt : Totals) : Totals := fun i => f i + debt i

theorem delay (p : Nat → Nat) (m : Mask) (xs : Ids) (f debt : Totals)
    (support : ∀ i ∈ xs, m i = false → debt i = 0) :
    roll p (early m xs) (add f debt) = add (roll p (early m xs) f) debt := by
  induction xs generalizing f with
  | nil => rfl
  | cons i xs ih =>
    have more := fun g => ih g (fun j hj => support j (List.mem_cons_of_mem _ hj))
    cases mi : m i with
    | true => simpa [early, mi] using more f
    | false =>
      have move : step p i (add f debt) = add (step p i f) debt := by
        funext k
        simp only [add, step, support i (by simp) mi]
        split <;> omega
      simp only [early, List.filter_cons, mi, Bool.not_false, ite_true, roll]
      rw [move]
      exact more _

/-- Debt is the eventual charge from the parent for unresolved identities.
    It can be delivered after local completion without changing any total. -/
theorem twoPhase (p : Nat → Nat) (seed : Mask) (xs : Ids) (f debt : Totals)
    (ordered : xs.Pairwise (· > ·)) (earlier : ∀ i ∈ xs, p i < i)
    (support : ∀ i ∈ xs, seed i = false → debt i = 0) :
    let m := mark p xs seed
    roll p xs (add f debt) = roll p (late m xs) (add (roll p (early m xs) f) debt) := by
  dsimp only
  rw [reorder p (mark p xs seed) xs _ ordered earlier (closed p xs seed ordered earlier), delay]
  intro i hi unmarked
  apply support i hi
  cases h : seed i with
  | false => rfl
  | true => rw [seeded p xs seed i h] at unmarked; contradiction

theorem unchanged (p : Nat → Nat) (m : Mask) (xs : Ids) (f : Totals) (k : Nat)
    (keep : ∀ i ∈ xs, m i = true → m (p i) = true) (done : m k = false) :
    roll p (late m xs) f k = f k := by
  induction xs generalizing f with
  | nil => rfl
  | cons i xs ih =>
    have more := fun g => ih g (fun j hj => keep j (List.mem_cons_of_mem _ hj))
    cases mi : m i with
    | false => simpa [late, mi] using more f
    | true =>
      have ne : k ≠ p i := by
        intro eq
        rw [eq, keep i (by simp) mi] at done
        contradiction
      simp only [late, List.filter_cons, mi, ite_true, roll]
      exact (more _).trans (ite_eq_right ne)

/-- A sent directory gets the number of kept IDs below it. Include the
    original prefix in the mask. Only new descendants move past records
    already received from earlier workers. -/
def dense (m : Mask) : Nat → Nat
  | 0 => 0
  | i + 1 => dense m i + if m i then 1 else 0

def translate (m : Mask) (base delta i : Nat) :=
  if i < base then i else dense m i + delta

theorem prefixCount (m : Mask) (base : Nat) (kept : ∀ i < base, m i = true) :
    dense m base = base := by
  induction base with
  | zero => rfl
  | succ n ih =>
    have prior := ih (fun i hi => kept i (Nat.lt_succ_of_lt hi))
    simp [dense, prior, kept n (Nat.lt_succ_self n)]

theorem monotone (m : Mask) (i j : Nat) (le : i ≤ j) : dense m i ≤ dense m j := by
  induction j with
  | zero => simp [Nat.eq_zero_of_le_zero le]
  | succ n ih =>
    by_cases last : i = n+1
    · simp [last]
    · rw [dense]
      exact Nat.le_trans (ih (by omega)) (Nat.le_add_right _ _)

theorem increasing (m : Mask) (base delta : Nat) (kept : ∀ i < base, m i = true)
    (i j : Nat) (live : m i = true) (lt : i < j) :
    translate m base delta i < translate m base delta j := by
  have next := monotone m (i+1) j lt
  rw [dense, ite_eq_left live] at next
  have first := prefixCount m base kept
  unfold translate
  split <;> split
  · exact lt
  · have := monotone m base j (by omega)
    omega
  · omega
  · omega

theorem unique (m : Mask) (base delta : Nat) (kept : ∀ i < base, m i = true)
    (i j : Nat) (left : m i = true) (right : m j = true) :
    translate m base delta i = translate m base delta j ↔ i = j := by
  constructor
  · intro eq
    rcases Nat.lt_trichotomy i j with lt | same | gt
    · exact False.elim ((Nat.ne_of_lt (increasing m base delta kept i j left lt)) eq)
    · exact same
    · exact False.elim ((Nat.ne_of_lt (increasing m base delta kept j i right gt)) eq.symm)
  · exact congrArg _

/-- A transfer between retained endpoints has the same effect after
    remapping. The receiver must restore each parent edge and initial
    charge using the transmitted IDs. -/
theorem remap (p q : Nat → Nat) (xs : Ids) (m : Mask) (base delta : Nat)
    (kept : ∀ i < base, m i = true) (f g : Totals)
    (edges : ∀ i ∈ xs, m i = true ∧ m (p i) = true ∧
      q (translate m base delta i) = translate m base delta (p i))
    (values : ∀ k, m k = true → g (translate m base delta k) = f k) :
    ∀ k, m k = true →
      roll q (xs.map (translate m base delta)) g (translate m base delta k) = roll p xs f k := by
  induction xs generalizing f g with
  | nil => exact values
  | cons i xs ih =>
    obtain ⟨source, target, edge⟩ := edges i (by simp)
    rw [List.map_cons, roll, roll]
    apply ih _ _ (fun j hj => edges j (List.mem_cons_of_mem _ hj))
    intro k hk
    simp only [step, edge, unique m base delta kept k (p i) hk target, values k hk, values i source]

end EarlyTotals
