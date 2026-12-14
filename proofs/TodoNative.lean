import TodoRows

/- The decoded forward path in copyrows. REP MOVSB copies one byte at
   a time with DF clear. The ARM loop reads both words before storing
   either. A short nonzero ARM tail is excluded by the row size. -/
namespace Kern.Todo
open ByteCopy

def blocks (w : Nat) : Nat → Memory → Nat → Nat → Nat → Option Memory
  | 0, m, _, _, left => if left = 0 then some m else none
  | fuel + 1, m, dst, src, left =>
    if left = 0 then some m
    else if left < w then none
    else blocks w fuel (move m dst src w) (dst+w) (src+w) (left-w)

theorem block_move (m : Memory) (dst src steps w : Nat) (positive : 0 < w)
    (order : dst ≤ src) :
    blocks w steps m dst src (steps*w) = some (move m dst src (steps*w)) := by
  induction steps generalizing m dst src with
  | zero =>
    have empty : move m dst src 0 = m := by
      funext j
      simp only [move]
      split <;> first | omega | rfl
    simp [blocks, empty]
  | succ steps ih =>
    rw [Nat.succ_mul, blocks, ite_eq_right (by omega), ite_eq_right (by omega), Nat.add_sub_cancel]
    rw [ih _ _ _ (by omega), forward _ _ _ _ _ order, Nat.add_comm w]

theorem copy_direction (ptr : BitVec 64) (size : Nat) (h : size ≤ 65536 * 16) :
    size < (ptr - (ptr + 16)).toNat := by
  have delta : ptr - (ptr + 16) = 18446744073709551600 := by
    rw [← BitVec.sub_sub, BitVec.sub_self]
    decide
  rw [delta]
  change size < 18446744073709551600
  omega

/- An arbitrary physical record, including spare capacity, after either loop. -/
theorem native_shift (m : Memory) (base i n j : Nat) :
    let dst := base+i*16
    let src := base+(i+1)*16
    let len := (n-i)*16
    let after := shift m base i n
    blocks 1 len m dst src len = some after ∧
    blocks 16 (n-i) m dst src len = some after ∧
    record after base j = record m base (if i ≤ j ∧ j < n then j+1 else j) := by
  dsimp only
  refine ⟨?_, block_move _ _ _ _ _ (by decide) (by omega), ?_⟩
  · simpa [shift] using block_move m (base+i*16) (base+(i+1)*16) ((n-i)*16) 1
        (by decide) (by omega)
  · by_cases inside : j < n
    · rw [shift_bytes _ _ _ _ _ inside]
      congr 1
      split <;> split <;> omega
    · rw [ite_eq_right (by omega : ¬ (i ≤ j ∧ j < n))]
      funext k
      have bound := k.isLt
      simp only [record, shift, move]
      split <;> first | omega | rfl

/- The edit checker tests these field and frame conditions at a symbolic
   index. They suffice for the two edits that do not move a suffix. -/
theorem append_stored (m out : Memory) (base : Nat) (s : State)
    (hist : History initial s) (before : stored m base s.rows)
    (room : s.count < 65536) (available : s.next < 4294967295)
    (added : represents (record out base s.count) ⟨s.next, false⟩)
    (keep : ∀ j, j < s.count → record out base j = record m base j) :
    stored out base (s.rows ++ [⟨s.next, false⟩]) ∧
    History initial ⟨s.rows ++ [⟨s.next, false⟩], s.count+1, s.completed, s.next+1⟩ := by
  refine ⟨?_, .step hist (.add s room available)⟩
  intro j hj
  have count := (all_histories hist).count
  simp only [List.length_append, List.length_cons, List.length_nil] at hj
  by_cases h : j < s.rows.length
  · rw [List.getElem?_append_left h, keep j (by omega)]
    exact before j h
  · have last : j = s.count := by omega
    refine ⟨⟨s.next, false⟩, ?_, last.symm ▸ added⟩
    rw [List.getElem?_append_right (by omega : s.rows.length ≤ j)]
    simp [show j-s.rows.length = 0 by omega]

theorem toggle_stored (m out : Memory) (base : Nat) (xs ys : List Row)
    (k n d serial : Nat) (bit : Bool)
    (hist : History initial ⟨xs ++ ⟨k, bit⟩ :: ys, n, d, serial⟩)
    (before : stored m base (xs ++ ⟨k, bit⟩ :: ys))
    (toggled : represents (record out base xs.length) ⟨k, !bit⟩)
    (keep : ∀ j, j ≠ xs.length → record out base j = record m base j) :
    stored out base (xs ++ ⟨k, !bit⟩ :: ys) ∧
    History initial ⟨xs ++ ⟨k, !bit⟩ :: ys, n, d - bit.toNat + (1 - bit.toNat), serial⟩ := by
  refine ⟨?_, .step hist (.toggle xs ys k n d serial bit)⟩
  intro j hj
  by_cases h : j = xs.length
  · subst j
    refine ⟨⟨k, !bit⟩, ?_, toggled⟩
    simp
  have prior := before j (by simpa using hj)
  rw [keep j h]
  by_cases lt : j < xs.length
  · rw [List.getElem?_append_left lt] at prior ⊢
    exact prior
  · rw [List.getElem?_append_right (by omega : xs.length ≤ j),
        show j-xs.length = (j-xs.length-1)+1 by omega, List.getElem?_cons_succ] at prior ⊢
    exact prior

#print axioms block_move
#print axioms copy_direction
#print axioms native_shift
#print axioms append_stored
#print axioms toggle_stored
end Kern.Todo
