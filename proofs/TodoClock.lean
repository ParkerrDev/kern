import Std

namespace Kern.Todo.Clock

/- Whole ticks are consumed only while the animation is moving.
   The fractional remainder belongs to the full elapsed interval. -/
def ticks (us carry : Nat) := (60 * us + carry) / 1000000
def fraction (us carry : Nat) := (60 * us + carry) % 1000000

theorem elapsed_bounds (us carry : Nat) (duration : us ≤ 1000000) (valid : carry < 1000000) :
    ticks us carry ≤ 60 ∧ fraction us carry < 1000000 ∧
    1000000 * ticks us carry + fraction us carry = 60 * us + carry := by
  unfold ticks fraction
  omega

variable {α : Type} (moving : α → Bool) (tick : α → α)

def advance : Nat → α → α
  | 0, s => s
  | n+1, s => if moving s then advance n (tick s) else s

/- The step checker supplies preservation and a unit increment whenever
   the signed clock has room. A stopped state need not be stepped. -/
theorem bounded_motion (valid : α → Prop) (now : α → Nat)
    (step : ∀ s, valid s → moving s = true → now s < 9223372036854775807 →
      valid (tick s) ∧ now (tick s) = now s + 1)
    (n : Nat) (s : α) (start : valid s) (room : now s + n ≤ 9223372036854775807) :
    let out := advance moving tick n s
    valid out ∧ now s ≤ now out ∧ now out ≤ now s + n ∧
      (now out = now s + n ∨ moving out = false) := by
  induction n generalizing s with
  | zero => simp [advance, start]
  | succ n ih =>
    cases active : moving s with
    | false => simp [advance, active, start]
    | true =>
      obtain ⟨ok, clock⟩ := step s start active (by omega)
      obtain ⟨final, lo, hi, stopped⟩ := ih (tick s) ok (by omega)
      simp only [advance, active, ite_true]
      refine ⟨final, by omega, by omega, ?_⟩
      exact stopped.imp_left (fun _ => by omega)

theorem advance_add (a b : Nat) (s : α) :
    advance moving tick (a+b) s =
      advance moving tick b (advance moving tick a s) := by
  induction a generalizing s with
  | zero => simp [advance]
  | succ a ih =>
    rw [Nat.succ_add]
    cases active : moving s with
    | true => simp [advance, active, ih]
    | false => cases b <;> simp [advance, active]

def elapse (us carry : Nat) (s : α) :=
  (advance moving tick (ticks us carry) s, fraction us carry)

/- Splitting time introduces no rounding drift, even with an early stop.
   There are no intervening changes to the animation state. -/
theorem split_interval (a b carry : Nat) (s : α) :
    let part := elapse moving tick a carry s
    elapse moving tick b part.2 part.1 = elapse moving tick (a+b) carry s := by
  have count : ticks (a+b) carry = ticks a carry + ticks b (fraction a carry) := by
    unfold ticks fraction
    omega
  have rest : fraction (a+b) carry = fraction b (fraction a carry) := by
    unfold fraction
    omega
  simp only [elapse, count, rest, advance_add]

end Kern.Todo.Clock

#print axioms Kern.Todo.Clock.elapsed_bounds
#print axioms Kern.Todo.Clock.bounded_motion
#print axioms Kern.Todo.Clock.advance_add
#print axioms Kern.Todo.Clock.split_interval
