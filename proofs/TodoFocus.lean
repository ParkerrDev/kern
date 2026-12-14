import Todo

namespace Kern.Todo

/- Fix a list during navigation. Each row has two controls, followed by
   two footer controls. The one-step equation is the navigation law. -/
def advance (n k : Nat) := if k = 2*n+1 then 0 else k+1

def walk (n k : Nat) : Nat → Nat
  | 0 => k
  | d+1 => advance n (walk n k d)

theorem one_round {n k d : Nat} (valid : k < 2*n+2) (steps : d ≤ 2*n+2) :
    walk n k d = if k+d < 2*n+2 then k+d else k+d-(2*n+2) := by
  induction d with
  | zero => simp [walk, valid]
  | succ d ih =>
    rw [walk, advance, ih (by omega)]
    split <;> split <;> split <;> omega

theorem exact_period {n k : Nat} (valid : k < 2*n+2) :
    walk n k (2*n+2) = k ∧ ∀ d, 0 < d → d < 2*n+2 → walk n k d ≠ k := by
  constructor
  · rw [one_round valid (by omega)]
    split <;> omega
  · intro d pos small
    rw [one_round valid (by omega)]
    split <;> omega

theorem reachable {s : State} (h : History initial s) {k j : Nat}
    (start : k < 2*s.count+2) (dest : j < 2*s.count+2) :
    ∃ d, d < 2*s.count+2 ∧ d ≤ 131073 ∧ walk s.count k d = j := by
  have cap := (bounds h).2.1
  let d := if k ≤ j then j-k else 2*s.count+2-k+j
  refine ⟨d, ?_, ?_, ?_⟩
  · unfold d
    split <;> omega
  · unfold d
    split <;> omega
  · unfold d
    split <;> rw [one_round start (by omega)] <;> split <;> omega

/- A row present at release cannot supply the key of a deleted row.
   The two permanent footer keys are negative. -/
theorem stale_key (xs ys : List Row) (k n d serial : Nat) (bit : Bool)
    (before : History initial ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩)
    {later : State} (after : History ⟨xs ++ ys, n-1, d - bit.toNat, serial⟩ later)
    (current : Int) (source : current < 0 ∨ ∃ r ∈ later.rows, current = (r.key : Int)) :
    (k : Int) ≠ current := by
  rcases source with neg | ⟨r, mem, eq⟩
  · omega
  · intro same
    apply deleted_key_never_returns xs ys k n d serial bit before after
    exact List.mem_map.mpr ⟨r, mem, by omega⟩

/- A nonnegative hit gives a pair index and a button. The two footer
   buttons follow the last row. A miss cannot issue an edit. -/
def controlKey (s : State) (slot : Nat) : Int :=
  if i : slot/2 < s.rows.length then s.rows[slot/2].key
  else if slot/2 = s.rows.length then -2 - (slot%2 : Nat) else -1

def Fires (s : State) (held : Nat) (key : Int) (slot : Nat) : Prop :=
  held ≤ 131073 ∧ slot ≤ 2*s.count+1 ∧ key ≠ -1 ∧ key = controlKey s slot ∧ held%2 = slot%2

theorem capture_key {s : State} (hist : History initial s) {slot : Nat}
    (hit : slot ≤ 2*s.count+1) :
    -3 ≤ controlKey s slot ∧ controlKey s slot ≠ -1 ∧ controlKey s slot ≤ 4294967294 := by
  have valid := all_histories hist
  have count := valid.count
  unfold controlKey
  split
  · rename_i i
    have fresh := valid.fresh s.rows[slot/2].key
      (List.mem_map.mpr ⟨_, List.getElem_mem i, rfl⟩)
    have limit := valid.limit
    omega
  · split <;> omega

/- The original key and button can name at most one control in any
   reachable state, even if every row index has changed. -/
theorem unique_release {s : State} (hist : History initial s) {held a b : Nat} {key : Int}
    (left : Fires s held key a) (right : Fires s held key b) : a = b := by
  have valid := all_histories hist
  have count := valid.count
  rcases left with ⟨_, _, _, ka, _⟩
  rcases right with ⟨_, _, _, kb, _⟩
  unfold controlKey at ka kb
  split at ka <;> split at kb
  · rename_i i j
    have eq : a/2 = b/2 := by
      apply valid.unique.eq_of_getElem_eq (by simpa using i) (by simpa using j)
      simp only [List.getElem_map]
      omega
    omega
  · split at kb <;> omega
  · split at ka <;> omega
  · omega

theorem following_row {before later : State} (hist : History initial before)
    (next : History initial later) {held slot : Nat}
    (i : held/2 < before.rows.length) (j : slot/2 < later.rows.length) :
    Fires later held (controlKey before held) slot ↔
    before.rows[held/2].key = later.rows[slot/2].key ∧ held%2 = slot%2 := by
  have count := (all_histories hist).count
  have bound := (all_histories hist).capacity
  have size := (all_histories next).count
  simp only [Fires, controlKey, dite_eq_left i, dite_eq_left j]
  omega

theorem retired_release (xs ys : List Row) (k n d serial : Nat) (bit : Bool)
    (before : History initial ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩)
    {later : State} (after : History ⟨xs ++ ys, n-1, d - bit.toNat, serial⟩ later)
    (held slot : Nat) : ¬ Fires later held k slot := by
  intro fire
  apply stale_key xs ys k n d serial bit before after (controlKey later slot) _ fire.2.2.2.1
  unfold controlKey
  split
  · rename_i i
    exact Or.inr ⟨_, List.getElem_mem i, rfl⟩
  · left
    split <;> omega

end Kern.Todo

#print axioms Kern.Todo.exact_period
#print axioms Kern.Todo.reachable
#print axioms Kern.Todo.stale_key
#print axioms Kern.Todo.capture_key
#print axioms Kern.Todo.unique_release
#print axioms Kern.Todo.following_row
#print axioms Kern.Todo.retired_release
