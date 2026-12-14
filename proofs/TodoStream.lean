import Std

namespace Kern.Todo.Stream

/- A complete event is four signed words. The state includes both the
   allocation and any bytes already handed to the output callback. -/
variable {State Event : Type} (dispatch : State → Event → Int × State)

/- The final read supplies fewer than 16 bytes. Its size is zero at EOF.
   A failure returns the state at that event, before reading any more. -/
def run (first : Bool) (s : State) (remaining : List Event) (tail : Nat) : Int × State :=
  match remaining with
  | [] => (if first || tail != 0 then 64 else 0, s)
  | event :: rest =>
    let step := dispatch s event
    if step.1 = 0 then run false step.2 rest tail else step

/- Successful prefixes account for each state change in order. -/
inductive Prefix : State → List Event → State → Prop where
  | empty (s) : Prefix s [] s
  | next {s t u event rest} :
      dispatch s event = (0, t) → Prefix t rest u → Prefix s (event :: rest) u

theorem prefix_append {s t : State} {events : List Event}
    (success : Prefix dispatch s events t) (rest : List Event) (tail : Nat) :
    run dispatch false s (events ++ rest) tail = run dispatch false t rest tail := by
  induction success with
  | empty => rfl
  | next step _ ih => simp [run, step, ih]

theorem complete_prefix {s t : State} {events : List Event}
    (success : Prefix dispatch s events t) (nonempty : events ≠ []) (tail : Nat) :
    run dispatch true s events tail = (if tail = 0 then 0 else 64, t) := by
  have h := prefix_append dispatch success [] tail
  cases events with
  | nil => contradiction
  | cons first rest =>
    rw [List.append_nil] at h
    rw [run] at h ⊢
    rw [h]
    by_cases clean : tail = 0 <;> simp [run, clean]

theorem first_failure {s t u : State} {events : List Event}
    (success : Prefix dispatch s events t) (bad : Event) (status : Int)
    (step : dispatch t bad = (status, u)) (error : status ≠ 0)
    (rest : List Event) (tail : Nat) :
    run dispatch true s (events ++ bad :: rest) tail = (status, u) := by
  have h := prefix_append dispatch success (bad :: rest) tail
  have seen : run dispatch true s (events ++ bad :: rest) tail =
      run dispatch false s (events ++ bad :: rest) tail := by
    cases events <;> rfl
  rw [seen, h]
  simp [run, step, error]

/- A successful update returns the header and exactly the live row prefix
   that fits in the sample. The rows command can return the entire list. -/
theorem output_bounds (rows : Nat) (capacity : rows ≤ 65536) :
    let sample := min rows 12
    56 + 16 * sample ≤ 248 ∧ 16 * sample ≤ 16 * rows ∧ 16 * rows ≤ 1048576 ∧
    (∀ i : Nat, 16 * i < 16 * sample ↔ i < rows ∧ i < 12) := by
  dsimp
  refine ⟨?_, ?_, ?_, ?_⟩
  · omega
  · omega
  · omega
  · intro i
    omega

end Kern.Todo.Stream

#print axioms Kern.Todo.Stream.prefix_append
#print axioms Kern.Todo.Stream.complete_prefix
#print axioms Kern.Todo.Stream.first_failure
#print axioms Kern.Todo.Stream.output_bounds
