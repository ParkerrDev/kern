import Std

/- A list model of the storage in rune/todo/scene.h and the count updates
   in view.kn. A step assumes the host supplies the selected row's own bit
   and applies all fields from one snapshot. Timing does not change rows. -/
namespace Kern.Todo

structure Row where
  key : Nat
  checked : Bool

structure State where
  rows : List Row
  count : Nat
  completed : Nat
  next : Nat

def initial : State := ⟨[⟨0, true⟩, ⟨1, false⟩, ⟨2, false⟩], 3, 1, 3⟩

structure Valid (s : State) : Prop where
  count : s.count = s.rows.length
  completed : s.completed = s.rows.countP Row.checked
  capacity : s.count ≤ 65536
  allocated : s.count ≤ s.next
  limit : s.next ≤ 4294967295
  unique : (s.rows.map Row.key).Nodup
  fresh : ∀ k ∈ s.rows.map Row.key, k < s.next

/- Splitting at the selected row allows any position and any list length.
   No index selection or valid edit is restricted to the test fixtures. -/
inductive Edit : State → State → Prop where
  | add (s : State) (room : s.count < 65536) (available : s.next < 4294967295) :
      Edit s ⟨s.rows ++ [⟨s.next, false⟩], s.count+1, s.completed, s.next+1⟩
  | toggle (xs ys : List Row) (k n d serial : Nat) (bit : Bool) :
      Edit ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩
           ⟨xs ++ ⟨k, !bit⟩ :: ys, n, d - bit.toNat + (1 - bit.toNat), serial⟩
  | remove (xs ys : List Row) (k n d serial : Nat) (bit : Bool) :
      Edit ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩
           ⟨xs ++ ys, n-1, d - bit.toNat, serial⟩

inductive History (s : State) : State → Prop where
  | start : History s s
  | step {a b : State} : History s a → Edit a b → History s b

theorem initial_valid : Valid initial := by
  constructor <;> simp [initial, List.nodup_cons]

theorem preserve {a b : State} (h : Valid a) (edit : Edit a b) : Valid b := by
  cases edit with
  | add s room available =>
    refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
    · simp [h.count]
    · simp [h.completed]
    · exact room
    · exact Nat.succ_le_succ h.allocated
    · exact available
    · rw [List.map_append, List.nodup_append]
      refine ⟨h.unique, by simp, ?_⟩
      intro x hx y hy
      have smaller := h.fresh x hx
      simp at hy
      omega
    · simp only [List.map_append, List.map_cons, List.map_nil, List.mem_append, List.mem_singleton]
      rintro k (hk | rfl)
      · exact Nat.lt_succ_of_lt (h.fresh k hk)
      · exact Nat.lt_succ_self _
  | toggle xs ys k n d serial bit =>
    rcases h with ⟨count, completed, capacity, allocated, limit, unique, fresh⟩
    refine ⟨by simpa using count, ?_, capacity, allocated, limit, ?_, ?_⟩
    · cases bit <;> simp at completed ⊢ <;> omega
    · simpa using unique
    · simpa using fresh
  | remove xs ys k n d serial bit =>
    rcases h with ⟨count, completed, capacity, allocated, limit, unique, fresh⟩
    have sub := (List.sublist_cons_self (⟨k, bit⟩ : Row) ys).append_left xs
    refine ⟨?_, ?_, Nat.le_trans (Nat.sub_le _ _) capacity,
            Nat.le_trans (Nat.sub_le _ _) allocated, limit, unique.sublist (sub.map Row.key), ?_⟩
    · simp at count ⊢
      omega
    · cases bit <;> simp at completed ⊢ <;> omega
    · exact fun x hx => fresh x ((sub.map Row.key).subset hx)

theorem all_histories {s : State} (h : History initial s) : Valid s := by
  induction h with
  | start => exact initial_valid
  | step _ e ih => exact preserve ih e

theorem bounds {s : State} (h : History initial s) :
    s.completed ≤ s.count ∧ s.count ≤ 65536 ∧ s.count ≤ s.next ∧ s.next ≤ 4294967295 := by
  have v := all_histories h
  refine ⟨?_, v.capacity, v.allocated, v.limit⟩
  rw [v.count, v.completed]
  exact List.countP_le_length

/- The model guard accepts the actual selected bit. In particular the
   decrements of both the row count and completed count are well defined. -/
theorem selected_bit (xs ys : List Row) (k n d serial : Nat) (bit : Bool)
    (h : History initial ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩) :
    0 < n ∧ bit.toNat ≤ d ∧ 1 - bit.toNat ≤ n - d := by
  have count := (all_histories h).count
  have completed := (all_histories h).completed
  have left : xs.countP Row.checked ≤ xs.length := List.countP_le_length
  have right : ys.countP Row.checked ≤ ys.length := List.countP_le_length
  cases bit <;> simp at count completed ⊢ <;> omega

def Retired (k : Nat) (s : State) : Prop :=
  k < s.next ∧ k ∉ s.rows.map Row.key

theorem stays_retired {k : Nat} {a b : State} (old : Retired k a) (h : History a b) :
    Retired k b := by
  induction h with
  | start => exact old
  | step _ edit ih =>
    cases edit with
    | add s _ _ =>
      exact ⟨Nat.lt_succ_of_lt ih.1, by simpa [Nat.ne_of_lt ih.1] using ih.2⟩
    | toggle => simpa [Retired] using ih
    | remove xs ys key n d serial bit =>
      have sub := (List.sublist_cons_self (⟨key, bit⟩ : Row) ys).append_left xs
      exact ⟨ih.1, fun hk => ih.2 ((sub.map Row.key).subset hk)⟩

/- A release cannot target a replacement at the same slot if it checks
   the original key. This holds even after any number of later edits. -/
theorem deleted_key_never_returns (xs ys : List Row) (k n d serial : Nat) (bit : Bool)
    (before : History initial ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩)
    {later : State} (after : History ⟨xs ++ ys, n-1, d - bit.toNat, serial⟩ later) :
    k ∉ later.rows.map Row.key := by
  have valid := all_histories before
  have old : Retired k ⟨xs ++ ys, n-1, d - bit.toNat, serial⟩ := by
    refine ⟨valid.fresh k (by simp), ?_⟩
    have unique := valid.unique
    simp only [List.map_append, List.map_cons, List.nodup_append, List.nodup_cons] at unique
    rw [List.map_append, List.mem_append]
    rintro (hx | hy)
    · exact unique.2.2 k hx k (List.mem_cons_self ..) rfl
    · exact unique.2.1.1 hy
  exact (stays_retired old after).2

end Kern.Todo
