/- Structural paths through a single task procedure. Guards and checked
   operations choose either outcome independently. A missing else is a
   normal statement. Calls can return normally. The model ignores data,
   implicit traps and divergence. It does not verify machine code. -/
import Std

namespace TaskFlow

inductive Code where
  | normal
  | ret
  | fail
  | seq (first second : Code)
  | branch (yes no : Code)
  | loop (body : Code)
  | borrow (body : Code)
  | attempt (handler : Code)

/- The block scanner only accepts another statement after a false exit
   bit (E77). A checked operation requires a true handler bit (E78). -/
inductive Check : Code → Bool → Prop where
  | normal : Check .normal false
  | ret : Check .ret true
  | fail : Check .fail true
  | seq : Check a false → Check b y → Check (.seq a b) y
  | branch : Check a x → Check b y → Check (.branch a b) (x && y)
  | loop : Check body x → Check (.loop body) false
  | borrow : Check body x → Check (.borrow body) x
  | attempt : Check handler true → Check (.attempt handler) false

inductive Outcome where
  | next
  | returned
  | failed

inductive Run : Code → Outcome → Prop where
  | normal : Run .normal .next
  | ret : Run .ret .returned
  | fail : Run .fail .failed
  | seq : Run a .next → Run b r → Run (.seq a b) r
  | early : Run a r → r ≠ .next → Run (.seq a b) r
  | yes : Run a r → Run (.branch a b) r
  | no : Run b r → Run (.branch a b) r
  | zero : Run (.loop body) .next
  | more : Run body .next → Run (.loop body) r → Run (.loop body) r
  | leave : Run body r → r ≠ .next → Run (.loop body) r
  | borrow : Run body r → Run (.borrow body) r
  | success : Run (.attempt handler) .next
  | error : Run handler r → Run (.attempt handler) r

theorem fallthrough (checked : Check code bit) : Run code .next ↔ bit = false := by
  induction checked with
  | normal => exact ⟨fun _ => rfl, fun _ => .normal⟩
  | ret | fail => constructor <;> intro h <;> cases h
  | seq _ _ first second =>
    constructor
    · intro run
      cases run with
      | seq _ next => exact second.mp next
      | early _ exit => exact False.elim (exit rfl)
    · exact fun h => .seq (first.mpr rfl) (second.mpr h)
  | branch _ _ yes no =>
    refine Iff.trans ?_ Bool.and_eq_false_iff.symm
    constructor
    · intro run
      cases run with
      | yes path => exact Or.inl (yes.mp path)
      | no path => exact Or.inr (no.mp path)
    · exact fun h => h.elim (fun x => .yes (yes.mpr x)) (fun y => .no (no.mpr y))
  | loop => exact ⟨fun _ => rfl, fun _ => .zero⟩
  | borrow _ body =>
    constructor
    · intro run
      cases run with | borrow path => exact body.mp path
    · exact fun h => .borrow (body.mpr h)
  | attempt => exact ⟨fun _ => rfl, fun _ => .success⟩

theorem no_fallthrough (checked : Check code true) : ¬ Run code .next :=
  fun path => Bool.noConfusion ((fallthrough checked).mp path)

theorem handler_exits (checked : Check (.attempt handler) bit) : ¬ Run handler .next := by
  cases checked with | attempt h => exact no_fallthrough h

#print axioms fallthrough
#print axioms no_fallthrough
#print axioms handler_exits

end TaskFlow
