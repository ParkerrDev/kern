import Init

/- Finite abstraction for refutations in src/order.s. A slot is either a
   literal (including both signed endpoints) or an unbounded integer input.
   This models the order argument. It does not verify the assembly parser. -/
namespace OrderProof

def below (xs : List Int) (v : Int) : Nat :=
  (xs.filter (· < v)).length

theorem bounded (xs : List Int) (v : Int) : below xs v ≤ xs.length :=
  List.length_filter_le _ _

theorem mono (xs : List Int) {x y : Int} (h : x < y) : below xs x ≤ below xs y := by
  induction xs with
  | nil => exact Nat.le_refl _
  | cons a xs ih =>
    unfold below at *
    by_cases h₁ : a < x
    · simp [h₁, Int.lt_trans h₁ h, ih]
    · by_cases h₂ : a < y <;> simp [h₁, h₂] <;> omega

theorem strict (xs : List Int) {x y : Int} (mem : x ∈ xs) (h : x < y) :
    below xs x < below xs y := by
  induction xs with
  | nil => contradiction
  | cons a xs ih =>
    rcases List.mem_cons.mp mem with h₁ | h₁
    · subst a
      have := mono xs h
      simp [below, h] at *
      omega
    · specialize ih h₁
      unfold below at *
      by_cases h₂ : a < x
      · simp [h₂, Int.lt_trans h₂ h, ih]
      · by_cases h₃ : a < y <;> simp [h₂, h₃] <;> omega

theorem room (xs : List Int) {x : Int} (mem : x ∈ xs) : below xs x < xs.length :=
  Nat.lt_of_lt_of_le (strict xs mem (show x < x+1 by omega)) (bounded xs _)

def base (n : Nat) (cs : List Int) (v : Int) : Nat :=
  below cs v * (n + 1)

def rank (cs xs : List Int) (v : Int) : Nat :=
  base xs.length cs v + if v ∈ cs then xs.length else below xs v

def size (cs : List Int) (n : Nat) := cs.length * (n + 1) + n

theorem inRange (cs xs : List Int) {x : Int} (mem : x ∈ xs) :
    rank cs xs x < size cs xs.length := by
  have h := Nat.mul_le_mul_right (xs.length+1) (bounded cs x)
  unfold rank size base
  split
  · next hc =>
      have := Nat.mul_le_mul_right (xs.length+1) (room cs hc)
      rw [Nat.succ_mul] at this
      omega
  · have := room xs mem
    omega

theorem preserves (cs xs : List Int) {x y : Int}
    (mx : x ∈ cs ∨ x ∈ xs) (h : x < y) : rank cs xs x < rank cs xs y := by
  have hb := Nat.mul_le_mul_right (xs.length+1) (mono cs h)
  unfold rank base
  by_cases hc : x ∈ cs
  · have := Nat.mul_le_mul_right (xs.length+1) (strict cs hc h)
    rw [Nat.succ_mul] at this
    simp only [ite_eq_left hc]
    omega
  · have mem := mx.resolve_left hc
    have := room xs mem
    have := strict xs mem h
    simp only [ite_eq_right hc]
    split <;> omega

/- Comparison and selection suffice for min, max and ordered branches.
   Negation and conjunction suffice for all Boolean combinations. -/
inductive Term (ι : Type) where
  | atom (i : ι)
  | select (left right yes no : Term ι)

inductive Formula (ι : Type) where
  | less (left right : Term ι)
  | neg (p : Formula ι)
  | conj (p q : Formula ι)

variable {ι : Type}

def value (env : ι → Int) : Term ι → Int
  | .atom i => env i
  | .select a b t e => if value env a < value env b then value env t else value env e

def holds (env : ι → Int) : Formula ι → Prop
  | .less a b => value env a < value env b
  | .neg p => ¬ holds env p
  | .conj p q => holds env p ∧ holds env q

/- A median uses only selections, so the finite refutation argument below
   also applies to nested medians. The native paths receive c, b, a. -/
def smaller (a b : Term ι) : Term ι := .select a b a b
def larger (a b : Term ι) : Term ι := .select a b b a
def middle (a b c : Term ι) : Term ι :=
  larger (smaller a b) (smaller (larger a b) c)

def median (a b c : Int) : Int := max (min a b) (min (max a b) c)

theorem middle_value (env : ι → Int) (a b c : Term ι) :
    value env (middle a b c) = median (value env a) (value env b) (value env c) := by
  have lo (p q : Term ι) : value env (smaller p q) = min (value env p) (value env q) := by
    simp only [smaller, value]
    split <;> omega
  have hi (p q : Term ι) : value env (larger p q) = max (value env p) (value env q) := by
    simp only [larger, value]
    split <;> omega
  simp only [middle, median, lo, hi]

theorem reverse_arguments (a b c : Int) : median c b a = median a b c := by
  unfold median
  omega

theorem median_monotone {a b c x y z : Int} (ax : a ≤ x) (by' : b ≤ y) (cz : c ≤ z) :
    median a b c ≤ median x y z := by
  unfold median
  omega

theorem one_outlier (a b c : Int) :
    min a b ≤ median a b c ∧ median a b c ≤ max a b := by
  unfold median
  omega

theorem clamp_contract (x lo hi : Int) (ordered : lo ≤ hi) :
    let y := min (max x lo) hi
    lo ≤ y ∧ y ≤ hi ∧ (y = x ↔ lo ≤ x ∧ x ≤ hi) ∧ y = median x lo hi := by
  unfold median
  omega

theorem boolean_integer (p : Bool) :
    let y : Int := if p then 1 else 0
    0 ≤ y ∧ y ≤ 1 ∧ (y = 1 ↔ p = true) := by
  cases p <;> decide

theorem invariant (env image : ι → Int)
    (same : ∀ i j, image i < image j ↔ env i < env j) (p : Formula ι) :
    holds image p ↔ holds env p := by
  have pair (t : Term ι) : ∃ i, value image t = image i ∧ value env t = env i := by
    induction t with
    | atom i => exact ⟨i, rfl, rfl⟩
    | select a b t e ha hb ht he =>
      obtain ⟨i, hi, hi'⟩ := ha
      obtain ⟨j, hj, hj'⟩ := hb
      simp only [value, hi, hi', hj, hj', same]
      split <;> assumption
  induction p with
  | less a b =>
    obtain ⟨i, hi, hi'⟩ := pair a
    obtain ⟨j, hj, hj'⟩ := pair b
    simp only [holds, hi, hi', hj, hj', same]
  | neg _ h => exact not_congr h
  | conj _ _ h k => exact and_congr h k

abbrev Slot (cs : List Int) (n : Nat) := Fin cs.length ⊕ Fin n

def original (cs : List Int) {n : Nat} (args : Fin n → Int) : Slot cs n → Int :=
  Sum.elim cs.get args

def abstractEnv (cs : List Int) {n : Nat} (args : Fin n → Fin (size cs n)) : Slot cs n → Int :=
  Sum.elim (fun i => ↑(base n cs (cs.get i) + n)) (fun i => ↑(args i).val)

theorem refutation (cs : List Int) {n : Nat} (p : Formula (Slot cs n))
    (checked : ∀ args, ¬ holds (abstractEnv cs args) p) :
    ∀ env, ¬ holds (original cs env) p := by
  intro env counterexample
  let xs := List.ofFn env
  have len : xs.length = n := List.length_ofFn
  have mem (i : Fin n) : env i ∈ xs := List.mem_ofFn.mpr ⟨i, rfl⟩
  let ranks : Fin n → Fin (size cs n) := fun i =>
    ⟨rank cs xs (env i), by simpa only [len] using inRange cs xs (mem i)⟩
  have slot (i : Slot cs n) : original cs env i ∈ cs ∨ original cs env i ∈ xs := by
    cases i with
    | inl k => exact Or.inl (List.get_mem cs k)
    | inr k => exact Or.inr (mem k)
  have image (i : Slot cs n) :
      abstractEnv cs ranks i = ↑(rank cs xs (original cs env i)) := by
    cases i with
    | inl k => simp [abstractEnv, original, rank, len]
    | inr k => rfl
  apply checked ranks
  refine (invariant _ _ ?_ p).mpr counterexample
  intro i j
  rw [image, image, Int.ofNat_lt]
  constructor
  · intro h
    by_cases e : original cs env i = original cs env j
    · rw [e] at h
      omega
    · by_cases hn : original cs env i < original cs env j
      · exact hn
      have := preserves cs xs (slot j) (y := original cs env i) (by omega)
      omega
  · exact preserves cs xs (slot i)

/- Existential challenges use one interpretation throughout the formula.
   A total function of the first argument also defines a total function
   of any nonempty argument tuple by ignoring the remaining arguments. -/
def fits (v : Int) : Prop := -9223372036854775808 ≤ v ∧ v ≤ 9223372036854775807

inductive Witness where
  | fixed (v : Int) (bounded : fits v)
  | toggle

def evaluate : Witness → Int → Int
  | .fixed v _, _ => v
  | .toggle, x => if x = 0 then 1 else 0

def wrap (v : Int) : Int :=
  if -9223372036854775808 ≤ v ∧ v ≤ 9223372036854775807 then v else 0

theorem witness {Args : Type} (first : Args → Int) (w : Witness)
    (challenge : (Args → Int) → Prop)
    (found : challenge (fun args => evaluate w (first args))) :
    ∃ f : Args → Int, challenge (fun args => wrap (f args)) := by
  refine ⟨fun args => evaluate w (first args), ?_⟩
  have unchanged (x : Int) : wrap (evaluate w x) = evaluate w x := by
    cases w with
    | fixed v bounded => exact ite_eq_left bounded
    | toggle => by_cases h : x = 0 <;> simp [evaluate, h, wrap]
  simp only [unchanged]
  exact found

end OrderProof
