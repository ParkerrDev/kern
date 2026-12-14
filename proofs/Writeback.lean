/- Projection onto one reserved scalar, from the declaration to block exit.
   Values are opaque identities. An indirect writer has no admission rule.
   A stop denotes a procedure return. Traps and divergence have no derivation.
   A branch or a loop body is checked with direct stores disabled. -/
import Std

namespace Writeback

inductive Code where
  | skip
  | store (value : Nat)
  | indirect (value : Nat)
  | stop (without : Bool)
  | seq (left right : Code)
  | branch (left right : Code)
  | loop (body : Code)

/- True means that the direct store has already been seen. -/
inductive Check (v : Nat) : Bool → Code → Bool → Bool → Prop where
  | skip : Check v d .skip s s
  | store : Check v true (.store v) false true
  | stop : Check v d (.stop (!s)) s s
  | seq : Check v d a s t → Check v d b t u → Check v d (.seq a b) s u
  | branch : Check v false a s s → Check v false b s s → Check v d (.branch a b) s s
  | loop : Check v false a s s → Check v d (.loop a) s s

/- Dynamic traces retain every write. None is fallthrough, some is a return. -/
inductive Run : Code → List Nat → Option Bool → Prop where
  | skip : Run .skip [] none
  | store : Run (.store x) [x] none
  | indirect : Run (.indirect x) [x] none
  | stop : Run (.stop cancel) [] (some cancel)
  | next : Run a xs none → Run b ys r → Run (.seq a b) (xs ++ ys) r
  | early : Run a xs (some c) → Run (.seq a b) xs (some c)
  | left : Run a xs r → Run (.branch a b) xs r
  | right : Run b xs r → Run (.branch a b) xs r
  | zero : Run (.loop a) [] none
  | more : Run a xs none → Run (.loop a) ys r → Run (.loop a) (xs ++ ys) r
  | leave : Run a xs (some c) → Run (.loop a) xs (some c)

def log (v : Nat) (s : Bool) : List Nat := if s then [v] else []
def finish (s : Bool) : Option Bool → Bool
  | none => s
  | some c => !c

theorem trace (run : Run code xs r) (check : Check v d code s t) :
    log v s ++ xs = log v (finish t r) := by
  induction run generalizing d s t with
  | skip => cases check; exact List.append_nil _
  | store => cases check; rfl
  | indirect => cases check
  | stop => cases check; cases s <;> rfl
  | next _ _ ih jh =>
    cases check with
    | seq a b => rw [← List.append_assoc, ih a]; exact jh b
  | early _ ih => cases check with | seq a _ => have h := ih a; exact h
  | left _ ih => cases check with | branch a _ => exact ih a
  | right _ ih => cases check with | branch _ b => exact ih b
  | zero => cases check; exact List.append_nil _
  | more _ _ ih jh =>
    cases check with
    | loop body =>
      rw [← List.append_assoc, ih body]
      exact jh (.loop (d := false) body)
  | leave _ ih => cases check with | loop a => exact ih a

theorem exactly_once (check : Check v true code false true) (run : Run code xs r) :
    xs = if r = some true then [] else [v] := by
  have h := trace run check
  cases r with
  | none => exact h
  | some c => cases c <;> exact h

theorem committed (check : Check v true code false true) (run : Run code xs none) :
    xs = [v] := exactly_once check run

theorem cancelled (check : Check v true code false true) (run : Run code xs (some true)) :
    xs = [] := exactly_once check run

end Writeback
