import Init

namespace PairDistance

variable {A : Type}

/- An alignment consumes each input in order. An unchanged element is
   free. A replacement, insertion or deletion costs one. -/
inductive Script : List A → List A → Nat → Prop where
  | empty : Script [] [] 0
  | keep {xs ys n} (a : A) : Script xs ys n → Script (a :: xs) (a :: ys) n
  | replace {xs ys n} (a b : A) : Script xs ys n → Script (a :: xs) (b :: ys) (n+1)
  | insert {xs ys n} (b : A) : Script xs ys n → Script xs (b :: ys) (n+1)
  | erase {xs ys n} (a : A) : Script xs ys n → Script (a :: xs) ys (n+1)

def Distance (xs ys : List A) (n : Nat) :=
  Script xs ys n ∧ ∀ m, Script xs ys m → n ≤ m

theorem reverse_script {xs ys : List A} {n : Nat} (h : Script xs ys n) :
    Script ys xs n := by
  induction h with
  | empty => exact .empty
  | keep a _ ih => exact .keep a ih
  | replace a b _ ih => exact .replace b a ih
  | insert b _ ih => exact .erase b ih
  | erase a _ ih => exact .insert a ih

theorem reverse_distance {xs ys : List A} {n : Nat} (h : Distance xs ys n) :
    Distance ys xs n :=
  ⟨reverse_script h.1, fun m e => h.2 m (reverse_script e)⟩

theorem same_result {xs ys : List A} {n m : Nat}
    (forward : Distance xs ys n) (backward : Distance ys xs m) : n = m :=
  Nat.le_antisymm (forward.2 m (reverse_script backward.1))
                  (backward.2 n (reverse_script forward.1))

/- Construct a minimum by taking the cheapest first step. The diagonal
   candidate costs nothing extra for equal heads, and one otherwise. -/
theorem min_script {xs ys : List A} {p q : Nat}
    (a : Script xs ys p) (b : Script xs ys q) : Script xs ys (min p q) := by
  rw [Nat.min_def]
  split
  · exact a
  · exact b

theorem empty_cost (ys : List A) : Distance [] ys ys.length := by
  induction ys with
  | nil =>
    exact ⟨.empty, fun _ _ => Nat.zero_le _⟩
  | cons b ys ih =>
    refine ⟨.insert b ih.1, ?_⟩
    intro m h
    cases h with
    | insert _ e => exact Nat.succ_le_succ (ih.2 _ e)

theorem min_bounds (a b : Nat) : min a b ≤ a ∧ min a b ≤ b := by
  rw [Nat.min_def]
  split
  · next ab => exact ⟨Nat.le_refl _,ab⟩
  · next notAB =>
      cases Nat.le_total a b with
      | inl ab => exact False.elim (notAB ab)
      | inr ba => exact ⟨ba,Nat.le_refl _⟩

theorem step [DecidableEq A] {a b : A} {xs ys : List A} {d i e : Nat}
    (diag : Distance xs ys d) (ins : Distance (a::xs) ys i)
    (del : Distance xs (b::ys) e) :
    Distance (a::xs) (b::ys) (min (if a=b then d else d+1) (min (i+1) (e+1))) := by
  constructor
  · refine min_script ?_ (min_script (.insert b ins.1) (.erase a del.1))
    split
    · next eq =>
        subst b
        exact .keep a diag.1
    · exact .replace a b diag.1
  · intro m h
    cases h with
    | keep _ s =>
      apply Nat.le_trans ((min_bounds _ _).1)
      split
      case isFalse ne => exact False.elim (ne rfl)
      exact diag.2 _ s
    | replace _ _ s =>
      apply Nat.le_trans ((min_bounds _ _).1)
      split
      · exact Nat.le_succ_of_le (diag.2 _ s)
      · exact Nat.succ_le_succ (diag.2 _ s)
    | insert _ s =>
      exact Nat.le_trans ((min_bounds _ _).2)
        (Nat.le_trans ((min_bounds _ _).1) (Nat.succ_le_succ (ins.2 _ s)))
    | erase _ s =>
      exact Nat.le_trans ((min_bounds _ _).2)
        (Nat.le_trans ((min_bounds _ _).2) (Nat.succ_le_succ (del.2 _ s)))

theorem exists_minimum [DecidableEq A] (xs ys : List A) : ∃ n, Distance xs ys n := by
  induction xs generalizing ys with
  | nil => exact ⟨_,empty_cost ys⟩
  | cons a xs prev =>
    induction ys with
    | nil => exact ⟨_,reverse_distance (empty_cost (a::xs))⟩
    | cons b ys left =>
      obtain ⟨d,diag⟩ := prev ys
      obtain ⟨e,del⟩ := prev (b::ys)
      obtain ⟨i,ins⟩ := left
      exact ⟨_,step diag ins del⟩

/- Replacing until one list is empty, then inserting or erasing the
   remainder, gives a script within the larger of the two lengths. -/
theorem script_limit {limit : Nat} {xs ys : List A}
    (x : xs.length ≤ limit) (y : ys.length ≤ limit) :
    ∃ n, Script xs ys n ∧ n ≤ limit := by
  induction xs generalizing ys limit with
  | nil => exact ⟨_,(empty_cost ys).1,y⟩
  | cons a xs ih =>
    cases ys with
    | nil => exact ⟨_,reverse_script (empty_cost (a::xs)).1,x⟩
    | cons b ys =>
      cases limit with
      | zero => exact False.elim (Nat.not_succ_le_zero _ x)
      | succ k =>
        obtain ⟨n,s,h⟩ := ih (ys:=ys) (limit:=k)
          (Nat.le_of_succ_le_succ x) (Nat.le_of_succ_le_succ y)
        exact ⟨n+1,.replace a b s,Nat.succ_le_succ h⟩

theorem stored_distance {xs ys : List UInt8} {n : Nat}
    (x : xs.length ≤ 1024) (y : ys.length ≤ 1024) (h : Distance xs ys n) :
    n ≤ 1024 ∧ (UInt16.ofNat n).toNat = n := by
  obtain ⟨m,s,bound⟩ := script_limit x y
  have small := Nat.le_trans (h.2 m s) bound
  refine ⟨small,?_⟩
  cases n with
  | zero => rfl
  | succ k =>
    change (if 65536 ≤ k+1 then (k+1).modCore 65536 else k+1) = k+1
    split
    · next big =>
        exact False.elim (Nat.not_le_of_lt (by decide : 1024 < 65536) (Nat.le_trans big small))
    · rfl

/- Choose a direction using the number of inner block iterations.
   The index breaks ties, even when both arguments are empty. -/
def owns (i j a b : Nat) : Prop := i ≠ j ∧ (a < b ∨ (a = b ∧ i < j))

theorem exclusive {i j a b : Nat} (h : owns i j a b) : ¬ owns j i b a := by
  intro k
  cases h.2 with
  | inl lt =>
    cases k.2 with
    | inl gt => exact Nat.lt_asymm lt gt
    | inr eq => exact (Nat.ne_of_lt lt) eq.1.symm
  | inr eq =>
    cases k.2 with
    | inl gt => exact (Nat.ne_of_lt gt) eq.1.symm
    | inr other => exact Nat.lt_asymm eq.2 other.2

theorem complete {i j : Nat} (ne : i ≠ j) (a b : Nat) :
    owns i j a b ∨ owns j i b a := by
  cases Nat.lt_trichotomy a b with
  | inl lt => exact .inl ⟨ne, .inl lt⟩
  | inr h =>
    cases h with
    | inr gt => exact .inr ⟨ne.symm, .inl gt⟩
    | inl eq =>
      cases Nat.lt_or_gt_of_ne ne with
      | inl lt => exact .inl ⟨ne, .inr ⟨eq,lt⟩⟩
      | inr gt => exact .inr ⟨ne.symm, .inr ⟨eq.symm,gt⟩⟩

def work (m n : Nat) := ((m + 63) / 64) * n

theorem cheapest {i j m n : Nat} (h : owns i j (work m n) (work n m)) :
    work m n ≤ work n m := by
  cases h.2 with
  | inl lt => exact Nat.le_of_lt lt
  | inr eq => exact Nat.le_of_eq eq.1

/- The storage layout is independent of traversal order. The first
   column is empty and column j reserves exactly j consecutive slots. -/
def start : Nat → Nat
  | 0 => 0
  | j+1 => start j + j

theorem twice (j : Nat) : 2 * start j = j * (j-1) := by
  induction j with
  | zero => rfl
  | succ j ih =>
    rw [start, Nat.mul_add, ih, Nat.succ_sub_one, Nat.succ_mul j j]
    cases j with
    | zero => rfl
    | succ k =>
      rw [Nat.succ_sub_one, Nat.mul_succ (k+1) k, Nat.two_mul, ← Nat.add_assoc]

def slot (i j : Nat) := j * (j-1) / 2 + i

/- Kernel reduction checks the actual division for every supported column.
   This keeps the division lemma independent of propositional extensionality. -/
set_option maxRecDepth 4096 in
set_option maxHeartbeats 2500000 in
theorem columns : ∀ j : Fin 128, j.val * (j.val-1) / 2 = start j.val := by decide +kernel

theorem offset (i j : Nat) (h : j < 128) : slot i j = start j + i :=
  congrArg (fun n => n + i) (columns ⟨j,h⟩)

theorem monotone {i j : Nat} (h : i ≤ j) : start i ≤ start j := by
  induction h with
  | refl => exact Nat.le_refl _
  | step h ih => exact Nat.le_trans ih (Nat.le_add_right _ _)

theorem below {i j k : Nat} (hi : i < j) (hj : j < k) (limit : k ≤ 128) :
    slot i j < start k := by
  rw [offset i j (Nat.lt_of_lt_of_le hj limit)]
  have p : start j + i < start (j+1) := Nat.add_lt_add_left hi _
  exact Nat.lt_of_lt_of_le p (monotone hj)

theorem bounded {i j : Nat} (hi : i < j) (hj : j < 128) : slot i j < 8128 :=
  below hi hj (Nat.le_refl 128)

theorem separate {i j k l : Nat} (hi : i < j) (hj : j < l) (limit : l < 128) :
    slot i j < slot k l := by
  rw [offset k l limit]
  exact Nat.lt_of_lt_of_le (below hi hj (Nat.le_of_lt limit)) (Nat.le_add_right _ _)

theorem injective {i j k l : Nat} (h : i < j) (g : k < l) (u : j < 128) (v : l < 128)
    (e : slot i j = slot k l) :
    i = k ∧ j = l := by
  cases Nat.lt_trichotomy j l with
  | inl lt => exact False.elim (Nat.ne_of_lt (separate h lt v) e)
  | inr rest =>
    cases rest with
    | inr gt => exact False.elim (Nat.ne_of_lt (separate g gt u) e.symm)
    | inl eq =>
      subst l
      rw [offset i j u, offset k j u] at e
      refine ⟨?_,rfl⟩
      cases Nat.lt_trichotomy i k with
      | inl lt => exact False.elim (Nat.ne_of_lt (Nat.add_lt_add_left lt _) e)
      | inr other =>
        cases other with
        | inl equal => exact equal
        | inr gt => exact False.elim (Nat.ne_of_lt (Nat.add_lt_add_left gt _) e.symm)

end PairDistance
