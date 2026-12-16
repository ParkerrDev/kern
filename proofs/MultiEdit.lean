import Init

namespace MultiEdit

/- A normalized paste partitions the snapshot into gaps, removed spans
   and a final suffix. The caller supplies UTF-8 boundaries and the
   replacement bytes for each span. This model checks the output walk
   after normalization, independently of the sorting and the codecs. -/
abbrev Bytes := List UInt8

structure Part where
  gap : Bytes
  removed : Bytes
  inserted : Bytes

def before (tail : Bytes) : List Part → Bytes
  | [] => tail
  | p :: ps => p.gap ++ p.removed ++ before tail ps

def afterEdit (tail : Bytes) : List Part → Bytes
  | [] => tail
  | p :: ps => p.gap ++ p.inserted ++ afterEdit tail ps

def removed : List Part → Nat
  | [] => 0
  | p :: ps => p.removed.length + removed ps

def inserted : List Part → Nat
  | [] => 0
  | p :: ps => p.inserted.length + inserted ps

theorem extent (tail : Bytes) (ps : List Part) :
    removed ps ≤ (before tail ps).length ∧
    (afterEdit tail ps).length = (before tail ps).length - removed ps + inserted ps := by
  induction ps with
  | nil => simp [before, afterEdit, removed, inserted]
  | cons p ps ih =>
    simp only [before, afterEdit, removed, inserted, List.length_append]
    constructor <;> omega

/- The clipboard is either repeated at each caret or separated by one
   LF between successive lines. No separator follows the final line. -/
def joined : List Part → Bytes
  | [] => []
  | p :: ps => p.inserted ++ (if ps.isEmpty then [] else [10]) ++ joined ps

theorem split_size (ps : List Part) :
    (joined ps).length = inserted ps + (ps.length - 1) := by
  induction ps with
  | nil => rfl
  | cons p ps ih =>
    rw [joined, inserted, List.length_append, List.length_append, ih]
    cases ps <;> simp <;> omega

theorem repeat_size (clip : Bytes) (ps : List Part)
    (same : ∀ p ∈ ps, p.inserted = clip) :
    inserted ps = clip.length * ps.length := by
  induction ps with
  | nil => simp [inserted]
  | cons p ps ih =>
    rw [inserted, same p (by simp), ih (by intro q h; exact same q (by simp [h]))]
    simp [Nat.mul_succ, Nat.add_comm]

def budget (n size groups deleted : Nat) (split : Bool) : Nat :=
  n - deleted + if split then size - (groups - 1) else size * groups

theorem preflight (tail clip : Bytes) (ps : List Part) (split : Bool)
    (route : if split then clip = joined ps else ∀ p ∈ ps, p.inserted = clip) :
    budget (before tail ps).length clip.length ps.length (removed ps) split =
      (afterEdit tail ps).length := by
  rw [(extent tail ps).2]
  cases split
  · simp only [Bool.false_eq_true, ite_false] at route
    simp [budget, repeat_size clip ps route]
  · simp only [ite_true] at route
    simp [budget, route, split_size]

/- The task allocation limit also bounds each byte length and the
   number of groups. Even a rejected broadcast fits signed arithmetic. -/
theorem budget_i64 (n size groups deleted : Nat) (split : Bool)
    (hn : n ≤ 536870912) (hs : size ≤ 536870912) (hg : groups ≤ 536870912) :
    budget n size groups deleted split ≤ 9223372036854775807 := by
  have prod := Nat.mul_le_mul hs hg
  unfold budget
  split <;> omega

/- Copy and cut skip empty selections. The size pass uses the running
   byte count to decide whether to insert a separator. -/
def copied (acc : Bytes) : List Part → Bytes
  | [] => acc
  | p :: ps =>
    if p.removed.isEmpty then copied acc ps
    else copied (acc ++ (if acc.isEmpty then [] else [10]) ++ p.removed) ps

def copyBudget (written : Nat) : List Part → Nat
  | [] => written
  | p :: ps =>
    let width := p.removed.length
    let sep := if width > 0 ∧ written > 0 then 1 else 0
    copyBudget (written + sep + width) ps

theorem copy_size (acc : Bytes) (ps : List Part) :
    copyBudget acc.length ps = (copied acc ps).length := by
  induction ps generalizing acc with
  | nil => rfl
  | cons p ps ih =>
    rw [copyBudget, copied]
    cases p with
    | mk gap removed inserted =>
      cases removed <;> cases acc <;> simp [← ih]
      congr 1
      omega

def stops (dst : Nat) : List Part → List Nat
  | [] => []
  | p :: ps =>
    let pos := dst + p.gap.length + p.inserted.length
    pos :: stops pos ps

theorem bounded (tail : Bytes) (ps : List Part) (dst cap : Nat)
    (fit : dst + (afterEdit tail ps).length ≤ cap) :
    ∀ pos ∈ stops dst ps, dst ≤ pos ∧ pos ≤ cap := by
  induction ps generalizing dst with
  | nil => simp [stops]
  | cons p ps ih =>
    simp only [afterEdit, List.length_append] at fit
    intro pos h
    rw [stops] at h
    rcases List.mem_cons.mp h with eq | rest
    · constructor <;> omega
    · have b := ih (dst + p.gap.length + p.inserted.length) (by omega) pos rest
      constructor <;> omega

/- A caret after the next replacement lies exactly at the end of
   the emitted prefix. It duplicates its predecessor precisely when
   no intervening bytes were emitted. -/
theorem caret (dst : Nat) (p : Part) (ps : List Part) (tail : Bytes) :
    let pos := dst + p.gap.length + p.inserted.length
    pos + (afterEdit tail ps).length = dst + (afterEdit tail (p :: ps)).length ∧
    (pos = dst ↔ p.gap = [] ∧ p.inserted = []) := by
  simp only [afterEdit, List.length_append, ← List.length_eq_zero_iff]
  constructor
  · omega
  · constructor
    · intro h
      constructor <;> omega
    · intro h
      omega

end MultiEdit
