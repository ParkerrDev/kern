import Init

/- The valid-input branch of examples/anomaly.kn over mathematical integers.
   The paired Kern laws separately check the 32-bit domain and invalid status. -/
namespace Outlier

def median (a b c : Int) := max (min a b) (min (max a b) c)
def distance (a b : Int) := max a b - min a b

def spread (a b c : Int) :=
  let m := median a b c
  median (distance a m) (distance b m) (distance c m)

def accepts (a b c x : Int) := distance x (median a b c) ≤ 3 * spread a b c

theorem median_middle {a b c : Int} (ab : a ≤ b) (bc : b ≤ c) :
    median a b c = b := by
  unfold median
  omega

theorem gap {a b c : Int} (ab : a ≤ b) (bc : b ≤ c) :
    spread a b c = min (b-a) (c-b) := by
  unfold spread
  simp only [median_middle ab bc]
  unfold median distance
  omega

theorem interval {a b c : Int} (ab : a ≤ b) (bc : b ≤ c) (x : Int) :
    accepts a b c x ↔ b - 3 * min (b-a) (c-b) ≤ x ∧ x ≤ b + 3 * min (b-a) (c-b) := by
  unfold accepts
  rw [gap ab bc, median_middle ab bc]
  unfold distance
  omega

theorem pair_center (a b c : Int) :
    min a b ≤ median a b c ∧ median a b c ≤ max a b := by
  unfold median
  omega

theorem pair_spread (a b c : Int) : spread a b c ≤ max a b - min a b := by
  have center := pair_center a b c
  have step := pair_center (distance a (median a b c)) (distance b (median a b c))
    (distance c (median a b c))
  unfold spread
  apply Int.le_trans step.2
  unfold distance
  omega

/- An arbitrary third reading cannot expand the accepted interval without limit.
   The distance between the two trusted readings sets the bound. -/
theorem bounded {a b c x : Int} (h : accepts a b c x) :
    min a b - 3 * (max a b - min a b) ≤ x ∧ x ≤ max a b + 3 * (max a b - min a b) := by
  have center := pair_center a b c
  have radius := pair_spread a b c
  unfold accepts distance at h
  omega

theorem rotate (a b c x : Int) : accepts a b c x ↔ accepts b c a x := by
  have cycle (p q r : Int) : median p q r = median q r p := by
    unfold median
    omega
  unfold accepts spread
  simp only [cycle a b c]
  rw [cycle (distance a (median b c a)) (distance b (median b c a)) (distance c (median b c a))]

theorem tight {a b : Int} (ab : a ≤ b) :
    accepts (a-(b-a)) a b (a-3*(b-a)) ∧ accepts a b (b+(b-a)) (b+3*(b-a)) := by
  rw [interval (show a-(b-a) ≤ a by omega) ab,
      interval ab (show b ≤ b+(b-a) by omega)]
  omega

#print axioms interval
#print axioms bounded
#print axioms rotate
#print axioms tight

end Outlier
