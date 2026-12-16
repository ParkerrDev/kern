import Std

/- Semantics of one output relation at a time. The input type may be
   any tuple of signed words. Existence is supplied by a checked program. -/
namespace Kern.LawCoverage

def Fits (n : Int) : Prop := -(2^63) ≤ n ∧ n < 2^63

variable {Input : Type} (law : Input → Int → Prop)

def Admits (x : Input) (n : Int) : Prop := Fits n ∧ law x n

def Accepts (program : Input → Int) : Prop := ∀ x, Admits law x (program x)

def Ambiguous : Prop :=
  ∃ x a b, Admits law x a ∧ Admits law x b ∧ a < b

theorem unique_iff : ¬ Ambiguous law ↔
    ∀ x a b, Admits law x a → Admits law x b → a = b := by
  constructor
  · intro none x a b ha hb
    rcases (show a < b ∨ a = b ∨ b < a by omega) with less | same | more
    · exact False.elim (none ⟨x, a, b, ha, hb, less⟩)
    · exact same
    · exact False.elim (none ⟨x, b, a, hb, ha, more⟩)
  · rintro unique ⟨x, a, b, ha, hb, lt⟩
    have := unique x a b ha hb
    omega

theorem exact_iff (program : Input → Int) (checked : Accepts law program) :
    ¬ Ambiguous law ↔ ∀ x n, Admits law x n ↔ n = program x := by
  constructor
  · intro none x n
    constructor
    · exact fun ok => (unique_iff law).mp none x n (program x) ok (checked x)
    · intro eq
      rw [eq]
      exact checked x
  · intro spec
    apply (unique_iff law).mpr
    intro x a b ha hb
    exact ((spec x a).mp ha).trans ((spec x b).mp hb).symm

/- An ambiguity witness permits two total functions that differ on that
   input alone. This requires the laws to depend on only one call tuple. -/
theorem alternate [DecidableEq Input] (program : Input → Int)
    (checked : Accepts law program) (x : Input) (n : Int) (ok : Admits law x n) :
    Accepts law (fun y => if y = x then n else program y) := by
  intro y
  by_cases same : y = x
  · simpa [same] using ok
  · simpa [same] using checked y

theorem different_programs [DecidableEq Input] (program : Input → Int)
    (checked : Accepts law program) (witness : Ambiguous law) :
    ∃ f g, Accepts law f ∧ Accepts law g ∧ f ≠ g := by
  obtain ⟨x, a, b, ha, hb, lt⟩ := witness
  refine ⟨_, _, alternate law program checked x a ha, alternate law program checked x b hb, ?_⟩
  intro same
  have eq : a = b := by simpa using congrFun same x
  omega

end Kern.LawCoverage

#print axioms Kern.LawCoverage.unique_iff
#print axioms Kern.LawCoverage.exact_iff
#print axioms Kern.LawCoverage.alternate
#print axioms Kern.LawCoverage.different_programs

/- A strict law can call the same program on several arguments. The law's
   variables and the input type of main need not coincide. -/
namespace Kern.LawCoverage.Strict

variable {Args Vars : Type}
variable (requires holds : (Args → Int) → Vars → Prop)

def Challenge (program : Args → Int) : Prop :=
  ∃ x replacement, (∀ a, Fits (replacement a)) ∧
    requires program x ∧ requires replacement x ∧ ¬ holds replacement x

theorem forced_by_premise (program : Args → Int)
    (forced : ∀ f x, (∀ a, Fits (f a)) → requires f x → holds f x) :
    ¬ Challenge requires holds program := by
  rintro ⟨x, f, fits, _, active, fails⟩
  exact fails (forced f x fits active)

theorem different_on_some_call (program : Args → Int)
    (checked : ∀ x, requires program x → holds program x)
    (witness : Challenge requires holds program) :
    ∃ x f, requires program x ∧ requires f x ∧ holds program x ∧
      ¬ holds f x ∧ ∃ a, program a ≠ f a := by
  obtain ⟨x, f, _, active, eligible, fails⟩ := witness
  refine ⟨x, f, active, eligible, checked x active, fails, ?_⟩
  apply Classical.byContradiction
  intro same
  have eq : program = f := funext fun a => Classical.byContradiction fun h => same ⟨a, h⟩
  exact fails (eq ▸ checked x active)

end Kern.LawCoverage.Strict

#print axioms Kern.LawCoverage.Strict.forced_by_premise
#print axioms Kern.LawCoverage.Strict.different_on_some_call
