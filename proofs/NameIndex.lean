import Init

/- The nonempty crit-bit tree in src/bindings.s. Key bits are read from
   high to low and zero extended. The model takes the first differing bit
   as input. Encoding, addresses and finding that bit are outside the model. -/
namespace NameIndex

abbrev Key := Nat → Bool
inductive Tree where
  | leaf (key : Key)
  | fork (bit : Nat) (child : Bool → Tree)
open Tree

def walk : Tree → Key → Key
  | leaf a, _ => a
  | fork i c, x => walk (c (x i)) x

def member : Tree → Key → Prop
  | leaf a, x => a = x
  | fork _ c, x => ∃ b, member (c b) x

def agree (d : Nat) (x y : Key) := ∀ j, j < d → x j = y j

structure First (d : Nat) (x y : Key) : Prop where
  prior : agree d x y
  diff : x d ≠ y d

def Good : Nat → Tree → Prop
  | _, leaf _ => True
  | lo, fork i c =>
    lo ≤ i ∧ (∀ b, Good (i+1) (c b)) ∧
    (∀ b x, member (c b) x → x i = b) ∧
    (∀ b x, member (c b) x → ∀ e y, member (c e) y → agree i x y)

theorem reached (t : Tree) (x : Key) : member t (walk t x) := by
  induction t with
  | leaf => rfl
  | fork i c ih => exact ⟨x i, ih (x i)⟩

theorem exact_lookup {lo : Nat} {t : Tree} (ok : Good lo t) (x : Key) :
    walk t x = x ↔ member t x := by
  constructor
  · intro h
    exact h ▸ reached t x
  · induction t generalizing lo with
    | leaf => exact fun h => h
    | fork i c ih =>
      obtain ⟨_, sub, route, _⟩ := ok
      rintro ⟨b, h⟩
      rw [walk, route b x h]
      exact ih b (sub b) h

theorem common {lo : Nat} {t : Tree} (ok : Good lo t) {x y : Key}
    (a : member t x) (b : member t y) : agree lo x y := by
  cases t with
  | leaf z =>
    change z = x at a
    change z = y at b
    rw [← a, ← b]
    exact fun _ _ => rfl
  | fork i c =>
    obtain ⟨u, hu⟩ := a
    obtain ⟨v, hv⟩ := b
    exact fun j lt => ok.2.2.2 u x hu v y hv j (Nat.lt_of_lt_of_le lt ok.1)

def splice (t : Tree) (k : Key) (d : Nat) :=
  fork d (fun b => if b = k d then leaf k else t)

def insert (k : Key) (d : Nat) : Tree → Tree
  | leaf a => splice (leaf a) k d
  | fork i c =>
    if i < d then fork i (fun b => if b = k i then insert k d (c b) else c b)
    else splice (fork i c) k d

def Added (lo : Nat) (t u : Tree) (k : Key) :=
  Good lo u ∧ ∀ x, member u x ↔ x = k ∨ member t x

theorem splice_correct {lo d : Nat} {t : Tree} {k : Key} (le : lo ≤ d)
    (ok : Good (d+1) t) (first : First d k (walk t k)) :
    Added lo t (splice t k d) k := by
  let c := fun b => if b = k d then leaf k else t
  have desc (b : Bool) (x : Key) (h : member (c b) x) :
      x d = b ∧ agree d x (walk t k) := by
    by_cases eq : b = k d
    · simp [c, eq, member] at h
      subst x
      exact ⟨eq.symm, first.prior⟩
    · simp [c, eq] at h
      have same := common ok h (reached t k)
      have atD := same d (Nat.lt_succ_self d)
      have ne := first.diff
      exact ⟨by cases hb : b <;> cases hk : k d <;> simp_all,
             fun j lt => same j (by omega)⟩
  constructor
  · refine ⟨le, ?_, fun b x h => (desc b x h).1, ?_⟩
    · intro b
      change Good (d+1) (c b)
      unfold c
      split
      · trivial
      · exact ok
    · intro b x hx e y hy j lt
      exact ((desc b x hx).2 j lt).trans ((desc e y hy).2 j lt).symm
  · intro x
    constructor
    · rintro ⟨b,h⟩
      by_cases eq : b = k d
      · left
        simpa [eq, member, eq_comm] using h
      · right
        simpa [eq] using h
    · rintro (rfl | h)
      · exact ⟨x d, by simp [member]⟩
      · exact ⟨!(k d), by simpa using h⟩

theorem insert_correct {lo d : Nat} {t : Tree} {k : Key} (le : lo ≤ d)
    (ok : Good lo t) (first : First d k (walk t k)) :
    Added lo t (insert k d t) k := by
  induction t generalizing lo with
  | leaf => exact splice_correct le (by trivial) first
  | fork i c ih =>
    obtain ⟨order, sub, route, prefixEq⟩ := ok
    rw [insert]
    split
    next lt =>
      have step := ih (k i) (Nat.succ_le_of_lt lt) (sub (k i)) first
      let f := fun b => if b = k i then insert k d (c b) else c b
      have mem (b : Bool) (x : Key) :
          member (f b) x ↔ (b = k i ∧ x = k) ∨ member (c b) x := by
        by_cases eq : b = k i
        · subst b
          simpa [f] using step.2 x
        · simp [f, eq]
      have same (b : Bool) (x : Key) (h : member (f b) x) :
          agree i x (walk (fork i c) k) := by
        rcases (mem b x).mp h with ⟨_,rfl⟩ | old
        · exact fun j hj => first.prior j (by omega)
        · exact prefixEq b x old (k i) _ (reached (c (k i)) k)
      constructor
      · refine ⟨order, ?_, ?_, ?_⟩
        · intro b
          by_cases h : b = k i
          · subst b
            simpa using step.1
          · simpa [h] using sub b
        · intro b x h
          rcases (mem b x).mp h with ⟨rfl,rfl⟩ | old
          · rfl
          · exact route b x old
        · intro b x hx e y hy j hj
          exact ((same b x hx) j hj).trans ((same e y hy) j hj).symm
      · intro x
        constructor
        · rintro ⟨b,h⟩
          rcases (mem b x).mp h with ⟨_,eq⟩ | old
          · exact Or.inl eq
          · exact Or.inr ⟨b,old⟩
        · rintro (eq | ⟨b,h⟩)
          · exact ⟨k i, (mem _ _).mpr (.inl ⟨rfl,eq⟩)⟩
          · exact ⟨b, (mem _ _).mpr (.inr h)⟩
    next ge =>
      have ne : i ≠ d := by
        intro eq
        subst i
        exact first.diff (route (k d) _ (reached (c (k d)) k)).symm
      exact splice_correct le ⟨by omega, sub, route, prefixEq⟩ first

theorem publish {t : Tree} {d : Nat} {k : Key} (ok : Good 0 t)
    (first : First d k (walk t k)) (x : Key) :
    walk (insert k d t) x = x ↔ x = k ∨ walk t x = x := by
  have step := insert_correct (Nat.zero_le d) ok first
  rw [exact_lookup step.1, step.2, exact_lookup ok]

/- Undo exactly the last insertion by restoring its old branch. The
   concrete index retains a pointer to this slot instead of searching. -/
def undo (k : Key) (d : Nat) : Tree → Tree
  | leaf a => leaf a
  | fork i c =>
    if i < d then fork i (fun b => if b = k i then undo k d (c b) else c b)
    else c (!(k d))

theorem restore (t : Tree) (k : Key) (d : Nat) :
    undo k d (insert k d t) = t := by
  induction t with
  | leaf => simp [insert, splice, undo]
  | fork i c ih =>
    by_cases lt : i < d
    · rw [insert, ite_eq_left lt, undo, ite_eq_left lt]
      congr 1
      funext b
      by_cases eq : b = k i <;> simp [eq, ih]
    · simp [insert, lt, splice, undo]

#print axioms restore
#print axioms publish
end NameIndex
