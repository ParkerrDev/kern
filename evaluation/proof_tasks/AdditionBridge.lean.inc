theorem k_agrees (x y : Nat) : k_plus x y = plus x y := by
  induction x with
  | zero => rfl
  | succ x ih => exact congrArg Nat.succ ih
theorem nat_add_zero : PT001 := by
  intro x
  exact (k_agrees x 0).symm.trans (k_right_zero x)
theorem nat_add_associativity : PT002 := by
  intro x y z
  have h := k_associative x y z
  rw [k_agrees x y, k_agrees y z, k_agrees, k_agrees] at h
  exact h
theorem nat_add_commutativity : PT003 := by
  intro x y
  exact (k_agrees x y).symm.trans ((k_commutative x y).trans (k_agrees y x))
