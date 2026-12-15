import Init

namespace ClaimPair

/- The ordinary packet mapping ends at 135168. Index zero denotes an
   empty bucket. A nonzero index refers to an immutable 16-byte pair. -/
def slot (i : Nat) := 135168 + 4*i
def record (id : Nat) := 1183728 + 16*id

theorem regions (i j : Nat) (index : i < 262144) (lo : 0 < j) (hi : j ≤ 262144) :
    1152+8 ≤ 1216 ∧ 1216+4 ≤ 4096 ∧ 1216+4 ≤ slot i ∧ slot i % 4 = 0 ∧ slot i+4 ≤ record j ∧
    record j % 16 = 0 ∧ record j+16 ≤ 5378048 := by
  unfold slot record
  omega

theorem separate (i j : Nat) (h : i < j) :
    slot i+4 ≤ slot j ∧ record i+16 ≤ record j := by
  unfold slot record
  omega

theorem probe (start i j : Nat) (h : i < j) (last : j < 262144) :
    (start+i)%262144 ≠ (start+j)%262144 := by omega

theorem device (a b c d : Nat) (hb : b < 2^32) (hd : d < 2^32) :
    a*2^32+b = c*2^32+d ↔ a=c ∧ b=d := by omega

theorem blocks (n : Nat) :
    512*n < 2^63 ↔ n < 2^54 := by omega

abbrev Key := UInt64 × UInt64

/- Model successful operations in publication order. Assume one atomic
   empty-to-full transition per bucket, visibility of the immutable pair,
   and the same probe order for equal keys. -/
inductive Run : List Key → List Key → List Key → Prop where
  | nil (seen) : Run seen [] []
  | old {seen k input wins} : k ∈ seen → Run seen input wins →
      Run seen (k :: input) wins
  | fresh {seen k input wins} : k ∉ seen → Run (k :: seen) input wins →
      Run seen (k :: input) (k :: wins)

theorem exact (seen input wins : List Key) (h : Run seen input wins) (key : Key) :
    key ∈ wins ↔ key ∈ input ∧ key ∉ seen := by
  induction h with
  | nil => simp
  | @old seen k input wins mem _ ih =>
    by_cases he : key = k
    · subst key; simp [ih, mem]
    · simp [ih, he]
  | @fresh seen k input wins mem _ ih =>
    by_cases he : key = k
    · subst key; simp [mem]
    · simp [ih, he]

theorem unique (seen input wins : List Key) (h : Run seen input wins) : wins.Nodup := by
  induction h with
  | nil => simp
  | old _ _ ih => exact ih
  | @fresh seen k input wins _ tail ih =>
    exact List.nodup_cons.mpr ⟨by simp [exact _ _ _ tail], ih⟩

theorem oneWinner (input wins : List Key) (h : Run [] input wins) (key : Key) :
    key ∈ wins ↔ key ∈ input := by simp [exact _ _ _ h]

/- The loader may encounter aliases in different orders and may read a
   directory again. Only the set of file identities matters, provided
   that the measure for each identity is stable and both runs succeed. -/
theorem sameTotal (xs ys a b : List Key) (bytes : Key → Nat)
    (left : Run [] xs a) (right : Run [] ys b)
    (same : ∀ k, k ∈ xs ↔ k ∈ ys) :
    (a.map bytes).sum = (b.map bytes).sum := by
  have order : a.Perm b := by
    apply (List.perm_ext_iff_of_nodup (unique _ _ _ left) (unique _ _ _ right)).mpr
    intro k
    rw [oneWinner _ _ left, oneWinner _ _ right]
    exact same k
  exact (order.map bytes).sum_nat

end ClaimPair
