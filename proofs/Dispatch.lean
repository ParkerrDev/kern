import Dependencies

namespace Dispatch
open Dependencies

/- The decoder supplies a common body and an exact first parameter
   for a direct call. A recognized guard depends only on that parameter.
   The leaf at which decoding stops includes the entire remaining term,
   including both sides of any unrecognized guard. -/
inductive Body where
  | term (bytes : Bytes)
  | branch (guard : Nat → Bool) (yes no : Body)

def select (op : Nat) : Body → Bytes
  | .term t => t
  | .branch guard yes no => if guard op then select op yes else select op no

variable {V : Type}
abbrev Input (V : Type) := Env V → V
abbrev Eval (V : Type) := Bytes → Nat → List V → List V → V

def run (m : Meaning V) (eval : Eval V) (op : Nat) (args : List V)
    (env : Env V) : Body → V
  | .term t => eval t op args ((m.tokens t).map env)
  | .branch guard yes no =>
      if guard op then run m eval op args env yes else run m eval op args env no

theorem selected (m : Meaning V) (eval : Eval V) (op : Nat) (args : List V)
    (a : Env V) (body : Body) :
    run m eval op args a body =
      eval (select op body) op args ((m.tokens (select op body)).map a) := by
  induction body with
  | term => rfl
  | branch g y n iy ino => cases h : g op <;> simp [run, select, h, iy, ino]

/- An input can be a name, a nested call or a compound expression.
   Every argument needs its own justification even when a branch is dead. -/
def Stable (d : Dirty) (input : Input V) :=
  ∀ a b, Agree d a b → input a = input b

def readAll (inputs : List (Input V)) (env : Env V) :=
  inputs.map (fun f => f env)

variable {d : Dirty} {a b : Env V} {inputs : List (Input V)}

theorem name (n : Bytes) (clean : d (fingerprint n) = false) :
    Stable d (fun a : Env V => a n) :=
  fun _ _ agree => agree n clean

theorem arguments (safe : ∀ i ∈ inputs, Stable d i) (agree : Agree d a b) :
    readAll inputs a = readAll inputs b := by
  exact List.map_congr_left (fun i hi => safe i hi a b agree)

theorem expression (f : List V → V) (safe : ∀ i ∈ inputs, Stable d i) :
    Stable d (fun a => f (readAll inputs a)) :=
  fun _ _ agree => congrArg f (arguments safe agree)

theorem literal (m : Meaning V) (eval : Eval V) (op : Nat) (body : Body)
    (clean : clear d (m.tokens (select op body)) = true)
    (safe : ∀ i ∈ inputs, Stable d i) :
    Stable d (fun a => run m eval op (readAll inputs a) a body) := by
  intro a b agree
  dsimp only
  rw [selected, selected, arguments safe agree, visible agree clean]

/- For identical local scripts the same predicate consumes the inputs.
   This supplies a previously checked proof even when a full scan of
   the unspecialized names alone would request a fresh check. -/
theorem reuse (m : Meaning V) (x y : Bytes) (same : x = y)
    (predicate : List V → Prop)
    (prior : holds m a x ↔ predicate (readAll inputs a))
    (current : holds m b x ↔ predicate (readAll inputs b))
    (safe : ∀ i ∈ inputs, Stable d i) (agree : Agree d a b) (old : holds m a x) :
    holds m b y := by
  subst y
  rw [current, ← arguments safe agree]
  exact prior.mp old

end Dispatch
