import Init

namespace JobSum

/- Each successful callback publishes one nonnegative i64 in a separate
   aligned word. The 16 packet headers end at 1024, payloads start at
   4096. These bounds concern the model of the shared layout. -/
def offset (i : Fin 16) := 1024 + i.val * 8

theorem inside (i : Fin 16) :
    1024 ≤ offset i ∧ offset i + 8 ≤ 4096 ∧ offset i % 8 = 0 := by
  unfold offset
  refine ⟨by omega, by omega, ?_⟩
  simp [Nat.add_mod]

theorem disjoint (i j : Fin 16) (h : i < j) : offset i + 8 ≤ offset j := by
  unfold offset
  omega

def limit : Nat := 9223372036854775807

/- The join checks all worker statuses before consuming results.
   The operational fold rejects a partial sum as soon as it overflows. -/
def checked (acc : Nat) : List Nat → Option Nat
  | [] => some acc
  | x :: xs => if acc + x ≤ limit then checked (acc + x) xs else none

theorem exact_sum (xs : List Nat) (acc : Nat) (fits : acc ≤ limit) :
    checked acc xs = if acc + xs.sum ≤ limit then some (acc + xs.sum) else none := by
  induction xs generalizing acc with
  | nil => simp [checked, fits]
  | cons x xs ih =>
    rw [checked, List.sum_cons, ← Nat.add_assoc]
    by_cases h : acc + x ≤ limit
    · rw [ite_eq_left h, ih _ h]
    · rw [ite_eq_right h, ite_eq_right (by omega)]

theorem different_orders (xs : List Nat) :
    checked 0 xs.reverse = checked 0 xs := by
  rw [exact_sum _ _ (Nat.zero_le _), exact_sum xs _ (Nat.zero_le _), List.sum_reverse]

theorem unused_slots (xs : List Nat) (n : Nat) :
    checked 0 (xs ++ List.replicate n 0) = checked 0 xs := by
  rw [exact_sum _ _ (Nat.zero_le _), exact_sum xs _ (Nat.zero_le _), List.sum_append]
  simp

theorem combine (localSum : Nat) (parts : List Nat) (start : localSum ≤ limit) :
    checked localSum parts = some (localSum + parts.sum) ↔ localSum + parts.sum ≤ limit := by
  rw [exact_sum _ _ start]
  split <;> simp_all

end JobSum
