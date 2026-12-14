import Odd

/- The specification in examples/specs/odd.kn uses three mathematical
   cases. Connect the two certified modules to the signed residue and
   rule out an even result for every signed input. -/
namespace Kern.OddLaw
open ArithmeticReplay

def signed (x : Int) : Int := (x + 2^63) % (2^64) - 2^63

theorem value (args : Inputs) (h : fits (args 0)) :
    (∀ v, result args 1 rule v ↔ v = signed (2 * args 0 + 1)) ∧
    fits (signed (2 * args 0 + 1)) ∧ signed (2 * args 0 + 1) % 2 ≠ 0 := by
  simp [rule, result, eval, fits, signed] at *
  simp [selectIf]
  constructor
  · intro v
    repeat' split
    all_goals omega
  repeat' split
  all_goals omega

theorem both (args : Inputs) (a b : Int) (h : fits (args 0)) (ha : fits a) (hb : fits b) :
    Certified .x86 image0 source names 2 body0 rule ∧
    Certified .arm image1 source names 2 body0 rule ∧
    runs args 1 2 (pushes body0) body0 ⟨a,b,[],[]⟩
      (fun s => s.stack = [] ∧ s.a = signed (2 * args 0 + 1)) ∧
    fits (signed (2 * args 0 + 1)) ∧ signed (2 * args 0 + 1) % 2 ≠ 0 := by
  have domain : ∀ i : Nat, i < 1 → fits (args i) := by
    intro i hi
    have eq : i = 0 := by omega
    exact eq.symm ▸ h
  obtain ⟨eq, bounds, parity⟩ := value args h
  have execution := (checked0.2.2 args a b domain ha hb).2
  change runs args 1 2 (pushes body0) body0 ⟨a,b,[],[]⟩ (fun s => s.stack = [] ∧ result args 1 rule s.a) at execution
  simp only [eq] at execution
  exact ⟨checked0, checked1, execution, bounds, parity⟩

end Kern.OddLaw
#print axioms Kern.OddLaw.both
