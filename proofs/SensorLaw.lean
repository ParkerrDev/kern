import Median

/- Two readings in a closed interval suffice. The third input may be
   arbitrary, and each protected read allows a fresh word fault. -/
namespace Kern.SensorLaw
open ArithmeticReplay

def twoInside (e : Inputs) (lo hi : Int) : Prop :=
  let good := fun i => lo ≤ e i ∧ e i ≤ hi
  (good 0 ∧ good 1) ∨ (good 0 ∧ good 2) ∨ (good 1 ∧ good 2)

theorem bounded (e : Inputs) (lo hi v : Int) (h : twoInside e lo hi)
    (answer : result e 3 rule v) : lo ≤ v ∧ v ≤ hi := by
  simp [rule, result, allowed, eval, twoInside] at h answer
  omega

theorem sensor (args : Inputs) (a b lo hi : Int)
    (domain : ∀ i, i < 3 → fits (args i)) (ha : fits a) (hb : fits b)
    (h : twoInside args lo hi) :
    LinuxCertified .x86 image0 linuxBody0 source names 3 body0 rule ∧
    LinuxCertified .arm image1 linuxBody1 source names 3 body0 rule ∧
    runs args 3 3 (pushes body0) body0 ⟨a,b,[],[]⟩
      (fun s => s.stack = [] ∧ lo ≤ s.a ∧ s.a ≤ hi) := by
  refine ⟨linux0, linux1, ?_⟩
  apply consequence (p := fun s => s.stack = [] ∧ result args 3 rule s.a)
  · exact fun s hs => ⟨hs.1, bounded args lo hi s.a h hs.2⟩
  · exact (checked0.2.2 args a b domain ha hb).2

theorem agreement (args : Inputs) (a b v : Int)
    (domain : ∀ i, i < 3 → fits (args i)) (ha : fits a) (hb : fits b)
    (h : (args 0 = v ∧ args 1 = v) ∨ (args 0 = v ∧ args 2 = v) ∨
      (args 1 = v ∧ args 2 = v)) :
    runs args 3 3 (pushes body0) body0 ⟨a,b,[],[]⟩
      (fun s => s.stack = [] ∧ s.a = v) := by
  have good : twoInside args v v := by unfold twoInside; dsimp; omega
  apply consequence (p := fun s => s.stack = [] ∧ v ≤ s.a ∧ s.a ≤ v)
  · exact fun s hs => ⟨hs.1, Int.le_antisymm hs.2.2 hs.2.1⟩
  · exact (sensor args a b v v domain ha hb good).2.2

end Kern.SensorLaw

#print axioms Kern.SensorLaw.sensor
#print axioms Kern.SensorLaw.agreement
