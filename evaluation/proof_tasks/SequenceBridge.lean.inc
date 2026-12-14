theorem k_join_agrees {A : Type} (xs ys : List A) : k_join xs ys = join xs ys := by
  induction xs with
  | nil => rfl
  | cons x xs ih => exact congrArg (List.cons x) ih

theorem k_rev_agrees {A : Type} (xs : List A) : k_rev xs = rev xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    exact (k_join_agrees (k_rev xs) [x]).trans (congrArg (fun t => join t [x]) ih)

theorem k_map_agrees {A B : Type} (xs : List A) (f : A → B) :
    k_map xs f = applyAll f xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih => exact congrArg (List.cons (f x)) ih

theorem sequence_reverse_involution : PT004 := by
  intro A xs
  have h := k_reverse_twice xs
  rw [k_rev_agrees, k_rev_agrees] at h
  exact h

theorem sequence_map_length : PT005 := by
  intro A B f xs
  have h := k_map_length xs f
  rw [k_map_agrees] at h
  exact h

theorem sequence_append_associativity : PT006 := by
  intro A xs ys zs
  have h := k_append_assoc xs ys zs
  rw [k_join_agrees, k_join_agrees, k_join_agrees, k_join_agrees] at h
  exact h
