theorem k_union_agrees (xs ys : Bits) : k_union xs ys = union xs ys := by
  induction xs generalizing ys with
  | nil => rfl
  | cons a xs ih =>
    cases ys with
    | nil => rfl
    | cons b ys => exact congrArg (List.cons (a || b)) (ih ys)

theorem k_member_agrees (xs : Bits) (i : Nat) : k_member xs i = member i xs := by
  induction xs generalizing i with
  | nil => cases i <;> rfl
  | cons a xs ih =>
    cases i with
    | zero => rfl
    | succ j => exact ih j

theorem finite_set_union_idempotence : PT007 := by
  intro xs
  exact (k_union_agrees xs xs).symm.trans (k_idempotent xs)

theorem finite_set_membership : PT008 := by
  intro xs ys i
  have h := k_membership xs ys i
  rw [k_member_agrees, k_union_agrees, k_member_agrees, k_member_agrees] at h
  rw [h]
  have either : ∀ p q : Bool, (p || q) = true ↔ p = true ∨ q = true := by decide
  exact either _ _
