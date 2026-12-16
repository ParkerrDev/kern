import Init

namespace WordShift

-- On entry, a failed positive test skips even the source read.
-- Otherwise a nonnegative predecessor fits precisely up to capacity.
theorem source (j n : Int) (pos : 0 < j) :
    (0 ≤ j - 1 ∧ j - 1 < n) ↔ j ≤ n := by omega

theorem backEdge (j n : Int) (pos : 0 < j) (fits : j ≤ n) :
    0 ≤ j - 1 ∧ j - 1 < j ∧ (j - 1 ≠ 0 → 0 < j - 1 ∧ j - 1 ≤ n) := by
  omega

inductive Step where
  | stop
  | trap
  | store (index value : Int)
  deriving DecidableEq

-- The memory function describes the current iteration, including all
-- earlier stores. The destination may alias the source or be shorter.
def checked (read : Int → Int) (j n m v : Int) : Step :=
  if j ≤ 0 then .stop
  else if 0 ≤ j - 1 ∧ j - 1 < n then
    if read (j - 1) > v then
      if 0 ≤ j - 1 ∧ j - 1 < n then
        if 0 ≤ j ∧ j < m then .store j (read (j - 1)) else .trap
      else .trap
    else .stop
  else .trap

def fused (read : Int → Int) (j n m v : Int) : Step :=
  if j ≤ 0 then .stop
  else if j ≤ n then
    let x := read (j - 1)
    if x > v then
      if j < m then .store j x else .trap
    else .stop
  else .trap

theorem sameStep (read : Int → Int) (j n m v : Int) :
    checked read j n m v = fused read j n m v := by
  by_cases h : j ≤ 0
  · simp [checked, fused, h]
  · have pos : 0 < j := by omega
    have nn : 0 ≤ j := by omega
    simp only [checked, fused, h, source j n pos, nn, true_and, ite_false]
    split <;> simp_all

end WordShift
