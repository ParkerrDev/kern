import Std

namespace Kern

/- Model a keep read as an exact match between full replicas. -/
def recover (x y z : UInt64) : Option UInt64 :=
  if x == y then some x else if x == z then some x else if y == z then some y else none

theorem oneWordFault (v damaged : UInt64) :
    recover damaged v v = some v ∧ recover v damaged v = some v ∧
    recover v v damaged = some v := by
  by_cases h : damaged = v <;> simp [recover, h, Ne.symm]

theorem noAgreement (a b c : UInt64) (ab : a ≠ b) (ac : a ≠ c) (bc : b ≠ c) :
    recover a b c = none := by
  simp [recover, ab, ac, bc]

theorem commonFault (v wrong : UInt64) (h : wrong ≠ v) :
    recover wrong wrong v ≠ some v := by
  simp [recover, h]

def median (a b c : Int) := max (min a b) (min (max a b) c)

theorem outlier (a b c : Int) :
    min a b ≤ median a b c ∧ median a b c ≤ max a b := by
  unfold median
  omega

theorem quorum (a bad : Int) :
    median bad a a = a ∧ median a bad a = a ∧ median a a bad = a := by
  unfold median
  omega

end Kern
