import Init

namespace ChoiceSearch

abbrev Bytes := List UInt8

/-- A step can emit several literal bytes or no bytes at all. A state
    can include the input position used to check assertions. -/
inductive Run {S : Type} (step : S → Bytes → S → Prop) : S → Bytes → S → Prop
  | done (s) : Run step s [] s
  | more {s t u a b} : step s a t → Run step t b u → Run step s (a ++ b) u

def candidate (keys : List Bytes) (row : Bytes) : Prop :=
  ∃ key ∈ keys, ∃ pre post, row = pre ++ key ++ post

theorem enclosing {keys : List Bytes} {row : Bytes} (hit : candidate keys row)
    (left right : Bytes) : candidate keys (left ++ row ++ right) := by
  obtain ⟨k, hk, pre, post, rfl⟩ := hit
  exact ⟨k, hk, left ++ pre, post ++ right, by simp [List.append_assoc]⟩

/-- Local obligations for a filter. Before finding a key, each edge
    must preserve a pending suffix. No such state can accept. -/
structure Cover {S : Type} (step : S → Bytes → S → Prop)
    (finish : S → Prop) (keys : List Bytes) where
  pending : S → Bytes → Prop
  incomplete : ∀ {s p}, pending s p → ¬ finish s
  advance : ∀ {s t p bytes}, pending s p → step s bytes t →
    candidate keys (p ++ bytes) ∨ ∃ left next, p ++ bytes = left ++ next ∧ pending t next

variable {S : Type} {step : S → Bytes → S → Prop} {finish : S → Prop}
    {keys : List Bytes} (cover : Cover step finish keys)

theorem covered {s t : S} {row partialKey : Bytes} (path : Run step s row t)
    (start : cover.pending s partialKey) (accepted : finish t) :
    candidate keys (partialKey ++ row) := by
  induction path generalizing partialKey with
  | done s => exact False.elim (cover.incomplete start accepted)
  | @more s t u a b h _ ih =>
    rw [← List.append_assoc]
    rcases cover.advance start h with hit | ⟨left, next, eq, hp⟩
    · simpa using enclosing hit [] b
    · rw [eq, List.append_assoc]
      simpa using enclosing (ih hp accepted) left []

/-- Finite successful runs can visit a shared node any number of times.
    A checked cover still permits skipping a row without any key. -/
theorem no_match {s t : S} {pre mid post : Bytes} (start : cover.pending s [])
    (miss : ¬candidate keys (pre ++ mid ++ post)) (accepted : finish t) :
    ¬Run step s mid t := by
  intro path
  have hit : candidate keys mid := by simpa using covered cover path start accepted
  exact miss (enclosing hit pre post)

/-- A delimiter outside a class fixes the endpoint of a class run. -/
theorem unique_end (byte : Nat → UInt8) (member : UInt8 → Prop) (stop : UInt8)
    (outside : ¬member stop) (i a b : Nat) (ia : i ≤ a) (ib : i ≤ b)
    (left : ∀ j, i ≤ j → j < a → member (byte j))
    (right : ∀ j, i ≤ j → j < b → member (byte j))
    (ea : byte a = stop) (eb : byte b = stop) : a = b := by
  apply Nat.le_antisymm
  · apply Nat.le_of_not_gt
    intro lt
    exact outside (eb ▸ left b ib lt)
  · apply Nat.le_of_not_gt
    intro lt
    exact outside (ea ▸ right a ia lt)

/-- If a class excludes the last byte of the literal, a second hit
    cannot end inside the following class run. -/
theorem separated (byte : Nat → UInt8) (member : UInt8 → Prop) (last : UInt8)
    (outside : ¬member last) (i j stop : Nat) (later : i < j)
    (run : ∀ k, i < k → k < stop → member (byte k)) (hit : byte j = last) :
    stop ≤ j := by
  apply Nat.le_of_not_gt
  intro lt
  exact outside (hit ▸ run j later lt)

end ChoiceSearch
