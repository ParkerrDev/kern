import Init

namespace RegisterReuse

abbrev Word := BitVec 64
abbrev State := Nat → Word

/- An entry contains the identifier's bucket and the end of its token.
   A hash collision contributes another upper bound. -/
def last (bucket : Nat) : List (Nat × Nat) → Nat
  | [] => 0
  | (key, pos) :: xs => max (if key = bucket then pos else 0) (last bucket xs)

theorem covered {key pos : Nat} {xs : List (Nat × Nat)}
    (hit : (key, pos) ∈ xs) : pos ≤ last key xs := by
  induction xs with
  | nil => simp at hit
  | cons x xs ih =>
    rcases List.mem_cons.mp hit with h | h
    · subst x
      simp [last]
      exact Nat.le_max_left _ _
    · exact Nat.le_trans (ih h) (Nat.le_max_right _ _)

/- Until the next execution of the old declaration, a remaining use
   either follows the new declaration or is reached through a back edge
   nested strictly inside the old binding's block. -/
def pending (level depth here pos : Nat) : Prop := here ≤ pos ∨ level < depth

theorem retire {key pos depth level here : Nat} {xs : List (Nat × Nat)}
    (hit : (key, pos) ∈ xs) (past : last key xs < here) (scope : depth ≤ level) :
    ¬pending level depth here pos := by
  intro h
  cases h with
  | inl later => exact (Nat.not_le_of_lt past) (Nat.le_trans later (covered hit))
  | inr inner => exact (Nat.not_le_of_lt inner) scope

def write (r : State) (d : Nat) (value : Word) : State :=
  fun i => if i = d then value else r i

def agrees (live : Nat → Prop) (place : Nat → Nat) (values regs : State) : Prop :=
  ∀ i, live i → regs (place i) = values i

theorem acquire (live : Nat → Prop) (place : Nat → Nat) (values regs : State)
    (i d : Nat) (value : Word) (matchOld : agrees live place values regs)
    (free : ∀ x, live x → place x ≠ d) :
    agrees (fun x => x = i ∨ live x) (fun x => if x = i then d else place x)
      (write values i value) (write regs d value) := by
  intro x hx
  by_cases eq : x = i
  · simp [eq, write]
  · have h := hx.resolve_left eq
    simp [write, eq, free x h, matchOld x h]

theorem update (live : Nat → Prop) (place : Nat → Nat) (values regs : State)
    (i : Nat) (value : Word) (matchOld : agrees live place values regs)
    (unique : ∀ x, live x → place x = place i → x = i) :
    agrees live place (write values i value) (write regs (place i) value) := by
  intro x hx
  by_cases eq : x = i
  · simp [eq, write]
  · have ne : place x ≠ place i := fun h => eq (unique x hx h)
    simp [write, eq, ne, matchOld x hx]

/- The initial move can read the destination. Subsequent instructions
   can read other sources and their own accumulator. -/
inductive Op where
  | inv
  | binary (f : Word → Word → Word) (src : Nat)

def step (regs : State) (a : Word) : Op → Word
  | .inv => ~~~a
  | .binary f src => f a (regs src)

def independent (d : Nat) : Op → Prop
  | .inv => True
  | .binary _ src => src ≠ d

theorem source_ok (op : Op) (regs : State) (d : Nat) (a : Word)
    (h : independent d op) : step (write regs d a) a op = step regs a op := by
  cases op with
  | inv => rfl
  | binary f src =>
    change src ≠ d at h
    simp [step, write, h]

def inPlace (d : Nat) (regs : State) : List Op → State
  | [] => regs
  | op :: ops => inPlace d (write regs d (step regs (regs d) op)) ops

theorem chain (ops : List Op) (regs : State) (d : Nat) (a : Word)
    (h : ∀ op ∈ ops, independent d op) :
    inPlace d (write regs d a) ops = write regs d (ops.foldl (step regs) a) := by
  induction ops generalizing a with
  | nil => rfl
  | cons op ops ih =>
    have hd : write regs d a d = a := by simp [write]
    rw [inPlace, hd, source_ok op regs d a (h op (by simp))]
    have overwrite (b : Word) : write (write regs d a) d b = write regs d b := by
      funext i
      by_cases eq : i = d <;> simp [write, eq]
    rw [overwrite, List.foldl_cons]
    exact ih _ (fun x hx => h x (List.mem_cons_of_mem op hx))

theorem retarget (ops : List Op) (regs : State) (d src : Nat)
    (h : ∀ op ∈ ops, independent d op) :
    inPlace d (write regs d (regs src)) ops =
      write regs d (ops.foldl (step regs) (regs src)) :=
  chain ops regs d (regs src) h

end RegisterReuse
