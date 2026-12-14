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

end Kern.Todo

#print axioms Kern.Todo.exact_period
#print axioms Kern.Todo.reachable
#print axioms Kern.Todo.stale_key
