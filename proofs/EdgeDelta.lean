import Init

namespace EdgeDelta

def flag (b : Bool) : BitVec 64 := if b then 1 else 0

theorem change : ∀ up down : Bool,
    (flag up - flag down).toInt = (flag up).toInt - (flag down).toInt := by
  decide

theorem limits : ∀ up down : Bool,
    -1 ≤ (flag up - flag down).toInt ∧ (flag up - flag down).toInt ≤ 1 := by
  decide

theorem swap (q y x b : BitVec 64) :
    ~~~(x ||| b) ||| ((q + q) ||| y) = ((q + q) ||| y) ||| ~~~(x ||| b) := by
  rw [BitVec.or_comm]

theorem low (x : BitVec 64) : x &&& 1#64 = flag (x.getLsbD 0) := by
  rw [BitVec.and_one_eq_setWidth_ofBool_getLsbD]
  cases x.getLsbD 0 <;> rfl

theorem projected (p q : BitVec 64) (k : Nat) :
    let up := (p >>> k) &&& 1#64
    let down := (q >>> k) &&& 1#64
    (up - down).toInt = up.toInt - down.toInt := by
  dsimp
  rw [low, low, change]

end EdgeDelta
