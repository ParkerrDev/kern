import Init

/- Model of native/stream/bridge.S and the publication gate in host.c.
   Addresses and lengths denote unsigned register values. The host supplies
   mapped, pairwise disjoint task, input and output regions. A transfer uses
   one stream and one compiler-owned task slice. The model assumes correct
   loads, stores and calling conventions. It excludes OS writes after the gate. -/
namespace KernStream

def align (endPos : Nat) := (endPos + 7) / 8 * 8

theorem nextAllocation (used bytes : Nat) (reserved : 80 ≤ used)
    (fits : align used + bytes ≤ 536870912) :
    80 ≤ align used ∧ used ≤ align used ∧ align used % 8 = 0 ∧
    align used + bytes < 2^63 := by
  unfold align at *
  omega

theorem headerSlot (i : Fin 10) : 8*i.val + 8 ≤ align 80 := by
  unfold align
  omega

/- The adapter subtracts offset before comparing the requested length.
   Interpret the result only if unsigned subtraction did not borrow. -/
theorem sliceGuard (cap off n : BitVec 64) :
    (off.toNat ≤ cap.toNat ∧ n.toNat ≤ (cap-off).toNat) ↔
    off.toNat + n.toNat ≤ cap.toNat := by
  rw [BitVec.toNat_sub]
  have a := cap.isLt
  have b := off.isLt
  omega

inductive Op where
  | read | write
  deriving DecidableEq

structure Region where
  base : Nat
  size : Nat

structure Request where
  op : Op
  fd : Nat
  task : Region
  off : Nat
  count : Nat

def valid (q : Request) (s : Region) (cursor : Nat) : Prop :=
  q.fd = (if q.op = .read then 0 else 1) ∧
  q.task.size < 2^63 ∧ q.task.base + q.task.size < 2^64 ∧
  q.off ≤ q.task.size ∧ q.count ≤ q.task.size - q.off ∧
  s.size < 2^63 ∧ s.base + s.size < 2^64 ∧ cursor ≤ s.size

instance (q : Request) (s : Region) (cursor : Nat) :
    Decidable (valid q s cursor) := by unfold valid; infer_instance

def amount (q : Request) (s : Region) (cursor : Nat) : Option Nat :=
  if valid q s cursor then
    match q.op with
    | .read => some (min q.count (s.size - cursor))
    | .write => if q.count ≤ s.size - cursor then some q.count else none
  else none

theorem readResult (q : Request) (s : Region) (cursor : Nat)
    (ok : valid q s cursor) (op : q.op = .read) :
    amount q s cursor = some (min q.count (s.size - cursor)) := by
  simp [amount, ok, op]

theorem writeResult (q : Request) (s : Region) (cursor : Nat)
    (ok : valid q s cursor) (op : q.op = .write) :
    amount q s cursor =
      if cursor + q.count ≤ s.size then some q.count else none := by
  simp only [amount, ok, op, ite_true]
  unfold valid at ok
  split <;> split <;> first | rfl | omega

theorem exactFit (q : Request) (s : Region) (cursor : Nat)
    (ok : valid q s cursor) (fits : cursor + q.count = s.size) :
    amount q s cursor = some q.count := by
  have eq : s.size - cursor = q.count := by omega
  cases h : q.op <;> simp [amount, ok, h, eq]

theorem atEOF (q : Request) (s : Region)
    (ok : valid q s s.size) (op : q.op = .read) :
    amount q s s.size = some 0 := by simp [readResult q s _ ok op]

theorem success (q : Request) (s : Region) (cursor n : Nat)
    (ok : amount q s cursor = some n) :
    valid q s cursor ∧ n ≤ q.count ∧ cursor + n ≤ s.size ∧
    n < 2^63 ∧ (q.op = .write → n = q.count) := by
  unfold amount at ok
  split at ok
  · rename_i good
    refine ⟨good, ?_⟩
    unfold valid at good
    cases h : q.op with
    | read =>
      simp [h] at ok ⊢
      omega
    | write =>
      simp only [h] at ok
      split at ok
      · simp only [Option.some.injEq] at ok
        refine ⟨?_, ?_, ?_, ?_⟩ <;> intros <;> omega
      · contradiction
  · contradiction

/- Applies to each 16-byte block on ARM64, each tail byte, and each
   byte of the x86-64 copy. Zero-length transfers have no such lane. -/
theorem copyLane (q : Request) (s : Region) (cursor n done width lane : Nat)
    (ok : amount q s cursor = some n)
    (room : done + width ≤ n) (inside : lane < width) :
    q.task.base + q.off + done + lane < q.task.base + q.task.size ∧
    q.task.base + q.task.size < 2^64 ∧
    s.base + cursor + done + lane < s.base + s.size ∧ s.base + s.size < 2^64 := by
  obtain ⟨bounds, taskCap, streamCap, _⟩ := success q s cursor n ok
  unfold valid at bounds
  omega

abbrev Memory := Nat → UInt8

/- Model the channel cursor separately from data bytes. Only the byte
   copy is forbidden to touch the entire header. A successful call also
   stores the cursor at offset 48 or 72 within that header. -/
def cursorSlot (op : Op) := (if op = .read then 32 else 56) + 16

theorem cursorIsolation (op : Op) :
    (cursorSlot op = 48 ∨ cursorSlot op = 72) ∧
    32 ≤ cursorSlot op ∧ cursorSlot op + 8 ≤ 80 := by
  cases op <;> decide

structure State where
  mem : Memory
  cursor : Nat

def copy (m : Memory) (src dst n : Nat) : Memory :=
  fun i => if dst ≤ i ∧ i < dst + n then m (src + (i - dst)) else m i

def failure (q : Request) (s : Region) (cursor : Nat) : Int :=
  if q.task.size < 2^63 ∧ q.task.base + q.task.size < 2^64 ∧
     q.off ≤ q.task.size ∧ q.count ≤ q.task.size - q.off then
    if q.fd ≠ (if q.op = .read then 0 else 1) then -9
    else if valid q s cursor then -28 else -22
  else -22

theorem negativeFailure (q : Request) (s : Region) (cursor : Nat) :
    failure q s cursor < 0 := by
  unfold failure
  repeat' split
  all_goals decide

def transfer (q : Request) (s : Region) (before : State) : Int × State :=
  match amount q s before.cursor with
  | none => (failure q s before.cursor, before)
  | some n =>
    let task := q.task.base + q.off
    let stream := s.base + before.cursor
    let bytes := match q.op with
      | .read => copy before.mem stream task n
      | .write => copy before.mem task stream n
    (n, ⟨bytes, before.cursor + n⟩)

theorem rejected (q : Request) (s : Region) (before : State)
    (bad : ¬valid q s before.cursor ∨
      (q.op = .write ∧ s.size < before.cursor + q.count)) :
    transfer q s before = (failure q s before.cursor, before) := by
  by_cases ok : valid q s before.cursor
  · obtain ⟨op, full⟩ := bad.resolve_left (fun no => no ok)
    simp [transfer, writeResult q s _ ok op, Nat.not_le.mpr full]
  · simp [transfer, amount, ok]

theorem rejectedSlice (q : Request) (s : Region) (before : State)
    (bad : q.task.size < q.off + q.count) :
    transfer q s before = (-22, before) := by
  have invalid : ¬valid q s before.cursor := by unfold valid; omega
  rw [rejected q s before (.inl invalid)]
  unfold failure
  split <;> first | rfl | omega

theorem rejectedDescriptor (q : Request) (s : Region) (before : State)
    (slice : q.task.size < 2^63 ∧ q.task.base + q.task.size < 2^64 ∧
      q.off ≤ q.task.size ∧ q.count ≤ q.task.size - q.off)
    (bad : q.fd ≠ (if q.op = .read then 0 else 1)) :
    transfer q s before = (-9, before) := by
  have invalid : ¬valid q s before.cursor := fun h => bad h.1
  rw [rejected q s before (.inl invalid)]
  simp [failure, slice.1, slice.2.1, slice.2.2.1, slice.2.2.2, bad]

theorem rejectedWrite (q : Request) (s : Region) (before : State)
    (ok : valid q s before.cursor) (op : q.op = .write)
    (full : s.size < before.cursor + q.count) :
    transfer q s before = (-28, before) := by
  rw [rejected q s before (.inr ⟨op, full⟩)]
  have ⟨fd, cap, addr, off, count, _⟩ := ok
  simp [failure, cap, addr, off, count, fd, ok]

theorem transferred (q : Request) (s : Region) (before : State) (n : Nat)
    (ok : amount q s before.cursor = some n) :
    let result := transfer q s before
    result.1 = n ∧ result.2.cursor = before.cursor + n ∧
    (∀ i, i < n →
      if q.op = .read then
        result.2.mem (q.task.base + q.off + i) = before.mem (s.base + before.cursor + i)
      else
        result.2.mem (s.base + before.cursor + i) = before.mem (q.task.base + q.off + i)) := by
  cases op : q.op <;> simp [transfer, ok, op, copy] <;>
    intro i lt <;> omega

theorem outsideCopy (m : Memory) (src dst n i : Nat) (out : i < dst ∨ dst + n ≤ i) :
    copy m src dst n i = m i := by
  unfold copy
  split <;> first | rfl | omega

theorem copyAvoidsHeader (q : Request) (s : Region) (before : State)
    (storage i : Nat) (header : storage ≤ i ∧ i < storage + 80)
    (taskData : storage + 80 ≤ q.task.base)
    (outside : s.base + s.size ≤ storage ∨ storage + 80 ≤ s.base) :
    (transfer q s before).2.mem i = before.mem i := by
  cases h : amount q s before.cursor with
  | none => simp [transfer, h]
  | some n =>
    have bound := (success q s before.cursor n h).2.2.1
    cases op : q.op <;> simp only [transfer, h, op] <;> apply outsideCopy <;> omega

theorem advances (q : Request) (s : Region) (before : State) (bound : before.cursor ≤ s.size) :
    before.cursor ≤ (transfer q s before).2.cursor ∧
    (transfer q s before).2.cursor ≤ s.size := by
  cases h : amount q s before.cursor with
  | none => simp [transfer, h, bound]
  | some n =>
    have enough := (success q s before.cursor n h).2.2.1
    simp [transfer, h, enough]

/- Fold one channel's calls in order, including any handled failures.
   The bound holds even without restricting the direction of calls. -/
def run (s : Region) (before : State) (calls : List Request) :=
  calls.foldl (fun state q => (transfer q s state).2) before

theorem boundedRun (s : Region) (before : State) (calls : List Request)
    (bound : before.cursor ≤ s.size) :
    before.cursor ≤ (run s before calls).cursor ∧ (run s before calls).cursor ≤ s.size := by
  induction calls generalizing before with
  | nil => exact ⟨Nat.le_refl _, bound⟩
  | cons q rest ih =>
    obtain ⟨start, cap⟩ := advances q s before bound
    obtain ⟨next, stop⟩ := ih _ cap
    exact ⟨Nat.le_trans start next, stop⟩

/- The host reserves one extra byte so a full input followed by EOF
   can be distinguished from an input longer than the configured bound.
   A successful OS read is assumed to respect its requested count. -/
theorem hostRead (limit length got : Nat) (cap : limit ≤ 536870912)
    (reading : length < limit + 1) (shortRead : got ≤ limit + 1 - length) :
    length + got < 2^32 ∧ (limit < length + got ↔ length + got = limit + 1) ∧
    (got > 0 → limit + 1 - (length + got) < limit + 1 - length) := by omega

def publish (status produced capacity : Nat) : Nat :=
  if status = 0 ∧ produced ≤ capacity then produced else 0

theorem failedTask (status produced capacity : Nat) (failed : status ≠ 0) :
    publish status produced capacity = 0 := by simp [publish, failed]

theorem committed (s : Region) (m : Memory) (calls : List Request) :
    let writes := calls.filter (fun q => q.op == .write)
    let produced := (run s ⟨m, 0⟩ writes).cursor
    publish 0 produced s.size = produced ∧ produced ≤ s.size := by
  let writes := calls.filter (fun q => q.op == .write)
  have bound := (boundedRun s ⟨m, 0⟩ writes (Nat.zero_le _)).2
  exact ⟨ite_eq_left ⟨rfl, bound⟩, bound⟩

/- In chunk mode the host fills a bounded block with short reads. An
   incomplete final block is dispatched before the zero-length EOF. -/
theorem fillBlock (cap used got : Nat) (room : used < cap) (bound : cap ≤ 536870912)
    (shortRead : got ≤ cap - used) :
    used + got ≤ cap ∧ used + got < 2^32 ∧
    (got > 0 → cap - (used + got) < cap - used) ∧
    (used + got = 0 ↔ used = 0 ∧ got = 0) := by omega

theorem directRead (q : Request) (s : Region)
    (ok : valid q s 0) (op : q.op = .read) (whole : q.count = s.size) :
    amount q s 0 = some s.size ∧ amount q s s.size = some 0 := by
  have last : valid q s s.size := by
    unfold valid at *
    obtain ⟨a,b,c,d,e,f,g,_⟩ := ok
    exact ⟨a,b,c,d,e,f,g,Nat.le_refl _⟩
  simp [readResult q s _ ok op, whole, atEOF q s last op]

/- A step reports its status and cursors. 'wrote' is the increase of
   the output cursor, which is monotone by boundedRun. Model the final
   main call separately, so empty input still checks the EOF result. -/
structure Step where
  size : Nat
  consumed : Nat
  status : Nat
  wrote : Nat

def complete (s : Step) : Prop := s.status = 0 ∧ s.consumed = s.size
instance (s : Step) : Decidable (complete s) := by unfold complete; infer_instance

def transaction (cap : Nat) (eof : Step) : Nat → List Step → Option Nat
  | used, [] =>
    if eof.size = 0 ∧ complete eof ∧ used + eof.wrote ≤ cap
    then some (used + eof.wrote) else none
  | used, s :: rest =>
    if s.size > 0 ∧ complete s ∧ used + s.wrote ≤ cap
    then transaction cap eof (used + s.wrote) rest else none

theorem publication (cap used total : Nat) (steps : List Step) (eof : Step) :
    transaction cap eof used steps = some total ↔
      (∀ s ∈ steps, s.size > 0 ∧ complete s) ∧ eof.size = 0 ∧ complete eof ∧
      total = used + (steps.map Step.wrote).sum + eof.wrote ∧ total ≤ cap := by
  induction steps generalizing used with
  | nil =>
    simp only [transaction, List.map_nil, List.sum_nil, Nat.add_zero, List.not_mem_nil,
      false_implies, implies_true, true_and]
    split <;> simp_all <;> omega
  | cons s rest ih =>
    simp only [transaction, List.map_cons, List.sum_cons, List.forall_mem_cons]
    split
    · rename_i good
      rw [ih]
      constructor
      · rintro ⟨a,b,c,d,e⟩
        exact ⟨⟨⟨good.1, good.2.1⟩, a⟩, b, c, by omega, e⟩
      · rintro ⟨a,b,c,d,e⟩
        exact ⟨a.2, b, c, by omega, e⟩
    · rename_i bad
      simp only [reduceCtorEq, false_iff]
      rintro ⟨⟨⟨hs, hc⟩, _⟩, _, _, h, t⟩
      exact bad ⟨hs, hc, by omega⟩

theorem discard (cap used : Nat) (steps : List Step) (eof : Step)
    (failed : ¬complete eof ∨ ∃ s ∈ steps, ¬complete s) :
    transaction cap eof used steps = none := by
  cases h : transaction cap eof used steps with
  | none => rfl
  | some n =>
    have ok := (publication _ _ _ _ _).mp h
    rcases failed with bad | ⟨s, mem, bad⟩
    · exact False.elim (bad ok.2.2.1)
    · exact False.elim (bad (ok.1 s mem).2)

/- The chunk formatter uses [sp, sp+20) and saves fd at sp+24.
   Count the sign separately from the magnitude, including INT64_MIN. -/
def decimalSize (v : BitVec 64) (signed : Bool) : Nat :=
  if signed then
    (Nat.toDigits 10 v.toInt.natAbs).length + (if v.toInt < 0 then 1 else 0)
  else (Nat.toDigits 10 v.toNat).length

theorem decimalBound (v : BitVec 64) (signed : Bool) :
    1 ≤ decimalSize v signed ∧ decimalSize v signed ≤ 20 := by
  unfold decimalSize
  split
  · have lo := BitVec.le_toInt v
    have hi := BitVec.toInt_lt (x := v)
    have pos := Nat.length_toDigits_pos (b := 10) (n := v.toInt.natAbs)
    have bound : (Nat.toDigits 10 v.toInt.natAbs).length ≤ 19 := by
      rw [Nat.length_toDigits_le_iff (by decide : 1 < 10) (by decide : 0 < 19)]
      omega
    split <;> omega
  · refine ⟨Nat.length_toDigits_pos, ?_⟩
    rw [Nat.length_toDigits_le_iff (by decide : 1 < 10) (by decide : 0 < 20)]
    have bound := v.isLt
    omega

theorem byteGuard (v : BitVec 64) :
    v.toNat ≤ 255 ↔ (v.truncate 8).toNat = v.toNat := by
  simp only [BitVec.truncate, BitVec.toNat_setWidth]
  omega

theorem formattedWrite (s : Region) (sp fd n used : Nat)
    (stack : sp + 32 < 2^64) (width : n ≤ 20)
    (mapped : s.base + s.size < 2^64) (bound : s.size < 2^63) (cursor : used ≤ s.size) :
    sp + n ≤ sp + 24 ∧
    amount ⟨.write, fd, ⟨sp, 20⟩, 0, n⟩ s used =
      if fd = 1 ∧ used + n ≤ s.size then some n else none := by
  simp only [amount, valid, reduceCtorEq, ite_false]
  constructor
  · omega
  · split
    · split <;> split <;> first | rfl | omega
    · split <;> first | rfl | omega

end KernStream
