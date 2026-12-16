import Init

namespace EditCompose

abbrev Bytes := List UInt8

/- The document includes all selections and history. A failed storage
   reservation returns none. An input that does not fit the user's limit
   succeeds with the original document. -/
variable {Doc : Type}

structure State (Doc : Type) where
  doc : Doc
  mark : Bytes

def commit (write : Doc → Bytes → Option Doc) (s : State Doc) (input : Bytes) : State Doc :=
  match write s.doc input with
  | none => s
  | some doc => ⟨doc, []⟩

def finish (write : Doc → Bytes → Option Doc) (s : State Doc) : State Doc :=
  if s.mark.isEmpty then s else commit write s s.mark

variable (write : Doc → Bytes → Option Doc) (s : State Doc)

theorem retry (failed : write s.doc s.mark = none) : finish write s = s := by
  simp [finish, commit, failed]

theorem once (active : s.mark ≠ []) (doc : Doc) (ok : write s.doc s.mark = some doc) :
    finish write s = ⟨doc, []⟩ ∧ finish write (finish write s) = ⟨doc, []⟩ := by
  have first : finish write s = ⟨doc, []⟩ := by simp [finish, active, commit, ok]
  rw [first]
  exact ⟨rfl, rfl⟩

theorem finish_twice : finish write (finish write s) = finish write s := by
  by_cases active : s.mark = []
  · simp [finish, active]
  cases h : write s.doc s.mark with
  | none => simp only [retry write s h]
  | some next =>
    obtain ⟨a, b⟩ := once write s active next h
    exact b.trans a.symm

theorem full_rejection (active : s.mark ≠ []) (full : write s.doc s.mark = some s.doc) :
    finish write s = ⟨s.doc, []⟩ :=
  (once write s active s.doc full).1

/- During a composition a selection event is ignored. The first undo
   or redo closes the typing run but does not move either stack. -/
def select (change : Doc → Doc) (state : State Doc) : State Doc :=
  if state.mark.isEmpty then ⟨change state.doc, []⟩ else state

def history (close move : Doc → Doc) (state : State Doc) : State Doc :=
  ⟨if state.mark.isEmpty then move state.doc else close state.doc, []⟩

theorem selection_ignored (change : Doc → Doc) (active : s.mark ≠ []) :
    select change s = s := by simp [select, active]

theorem cancel_first (close move : Doc → Doc) (active : s.mark ≠ []) :
    history close move s = ⟨close s.doc, []⟩ ∧
    history close move (history close move s) = ⟨move (close s.doc), []⟩ := by
  simp [history, active]

/- Finish temporarily exchanges the marked bytes and the equally sized
   input prefix. The write path reads the input without modifying it. -/
def exchange (mark input : Bytes) : Bytes × Bytes :=
  (input.take mark.length, mark ++ input.drop mark.length)

theorem exchange_twice (mark input : Bytes) (room : mark.length ≤ input.length) :
    let pair := exchange mark input
    exchange pair.1 pair.2 = (mark, input) := by
  simp [exchange, Nat.min_eq_left room]

/- Inside a validated UTF-8 string, only continuation bytes can have
   a nonzero offset within their scalar. Model the backward scan using
   the set of known boundaries, including the end of the buffer. -/
def floorAt (boundary : Nat → Bool) : Nat → Nat
  | 0 => 0
  | n + 1 => if boundary (n+1) then n+1 else floorAt boundary n

theorem floor_spec (boundary : Nat → Bool) (zero : boundary 0) (pos : Nat) :
    floorAt boundary pos ≤ pos ∧ boundary (floorAt boundary pos) ∧
    ∀ i, i ≤ pos → boundary i → i ≤ floorAt boundary pos := by
  induction pos with
  | zero => simp [floorAt, zero]
  | succ n ih =>
    rw [floorAt]
    split
    · exact ⟨Nat.le_refl _, by assumption, fun _ hi _ => hi⟩
    · refine ⟨Nat.le.step ih.1, ih.2.1, ?_⟩
      intro i hi bi
      have ne : i ≠ n+1 := by intro eq; subst i; contradiction
      exact ih.2.2 i (by omega) bi

end EditCompose
