import Stream

namespace KernStream.Native

/- The bridge owns disjoint task and stream allocations. The two copies in
   this equation each take their source bytes from memory at their own entry. -/
def Apart (src dst n : Nat) := src + n ≤ dst ∨ dst + n ≤ src

theorem splitCopy (m : Memory) (src dst a b : Nat) (sep : Apart src dst (a+b)) :
    copy (copy m src dst a) (src+a) (dst+a) b = copy m src dst (a+b) := by
  unfold Apart at sep
  funext i
  by_cases hi : dst + a ≤ i ∧ i < dst + a + b
  · have outside : src+a+(i-(dst+a)) < dst ∨ dst+a ≤ src+a+(i-(dst+a)) := by omega
    have inside : dst ≤ i ∧ i < dst + (a+b) := by omega
    unfold copy
    rw [ite_eq_left hi, ite_eq_left inside]
    rw [ite_eq_right (by omega : ¬(dst ≤ src+a+(i-(dst+a)) ∧ src+a+(i-(dst+a)) < dst+a))]
    congr 1
    omega
  · unfold copy
    rw [ite_eq_right hi]
    have same : (dst ≤ i ∧ i < dst + a) ↔ (dst ≤ i ∧ i < dst + (a+b)) := by omega
    simp only [same]

/- x86 rep movsb advances one byte. ARM takes a 16-byte pair while one
   fits, then runs a byte loop. Zero bytes never require a memory access. -/
def width (arm : Bool) (n : Nat) : Nat := if arm ∧ 16 ≤ n then 16 else 1

theorem stepSize (arm : Bool) (n : Nat) (positive : 0 < n) :
    0 < width arm n ∧ width arm n ≤ n ∧ n - width arm n < n := by
  unfold width
  split <;> omega

def forward (arm : Bool) (m : Memory) (src dst n : Nat) : Memory :=
  if _h : 0 < n then
    let k := width arm n
    forward arm (copy m src dst k) (src+k) (dst+k) (n-k)
  else m
termination_by n
decreasing_by exact (stepSize arm n _h).2.2

theorem loopCopy (arm : Bool) (m : Memory) (src dst n : Nat) (sep : Apart src dst n) :
    forward arm m src dst n = copy m src dst n := by
  induction n using Nat.strongRecOn generalizing m src dst with
  | ind n ih =>
    rw [forward]
    split
    · rename_i h
      let k := width arm n
      obtain ⟨_, fits, less⟩ := stepSize arm n h
      have total : k + (n-k) = n := Nat.add_sub_of_le fits
      have rest : Apart (src+k) (dst+k) (n-k) := by
        unfold Apart at *
        omega
      rw [ih (n-k) less _ _ _ rest, splitCopy _ _ _ _ _ (by rwa [total]), total]
    · funext i
      rw [outsideCopy _ _ _ _ _ (by omega)]

/- A failed call performs no writes. A successful call runs the decoded loop
   in the selected direction and stores only the updated channel cursor. -/
def execute (arm : Bool) (q : Request) (s : Region) (before : State) : Int × State :=
  match amount q s before.cursor with
  | none => (failure q s before.cursor, before)
  | some n =>
    let task := q.task.base + q.off
    let channel := s.base + before.cursor
    let m := match q.op with
      | .read => forward arm before.mem channel task n
      | .write => forward arm before.mem task channel n
    (n, ⟨m, before.cursor + n⟩)

theorem implements (arm : Bool) (q : Request) (s : Region) (before : State)
    (sep : q.task.base + q.task.size ≤ s.base ∨ s.base + s.size ≤ q.task.base) :
    execute arm q s before = transfer q s before := by
  cases ok : amount q s before.cursor with
  | none => simp [execute, transfer, ok]
  | some n =>
    obtain ⟨validity, requested, room, _⟩ := success q s before.cursor n ok
    unfold valid at validity
    cases op : q.op <;> simp only [execute, transfer, ok, op] <;>
      rw [loopCopy _ _ _ _ _ (by unfold Apart; omega)]

end KernStream.Native

#print axioms KernStream.Native.splitCopy
#print axioms KernStream.Native.stepSize
#print axioms KernStream.Native.loopCopy
#print axioms KernStream.Native.implements
#print axioms KernStream.sliceGuard
#print axioms KernStream.rejectedSlice
#print axioms KernStream.rejectedDescriptor
#print axioms KernStream.rejectedWrite
#print axioms KernStream.transferred
#print axioms KernStream.copyLane
#print axioms KernStream.copyAvoidsHeader
#print axioms KernStream.boundedRun
