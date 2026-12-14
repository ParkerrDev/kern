/- Lexical permissions for whole task storage. Names denote compiler
   bindings. A negative child count suspends the parent, a positive
   count freezes writes. Accesses are checked before code generation. -/
import Std

namespace Borrows

structure Node where
  root : Nat
  mutable : Bool
  loans : Int

def read (n : Node) : Prop := 0 ≤ n.loans
def write (n : Node) : Prop := n.mutable = true ∧ n.loans = 0

abbrev Env := Nat → Option Node

def safe (s : Env) : Prop :=
  ∀ i j x y, s i = some x → s j = some y → write x → read y → x.root = y.root → i = j

def initial (size : Nat) : Env :=
  fun k => if k < size then some ⟨k, true, 0⟩ else none

theorem initial_safe (size : Nat) : safe (initial size) := by
  intro i j x y ax by_ _ _ same
  unfold initial at ax by_
  split at ax <;> simp at ax
  split at by_ <;> simp at by_
  subst x y
  exact same

def parent (p : Node) (exclusive : Bool) : Node :=
  {p with loans := if exclusive then -1 else p.loans + 1}

def child (p : Node) (exclusive : Bool) : Node :=
  ⟨p.root, exclusive, 0⟩

def admit (p : Node) (exclusive : Bool) : Prop :=
  if exclusive then write p else read p

def enter (s : Env) (fromId toId : Nat) (p : Node) (ex : Bool) : Env :=
  fun i => if i = toId then some (child p ex)
           else if i = fromId then some (parent p ex) else s i

theorem admitted_read {p : Node} {ex : Bool} (h : admit p ex) : read p := by
  cases ex <;> simp [admit, write, read] at * <;> omega

theorem parent_frozen {p : Node} {ex : Bool} (h : admit p ex) :
    ¬write (parent p ex) := by
  have hr := admitted_read h
  cases ex <;> simp [parent, write, read] at * <;> omega

theorem exclusive_suspends (p : Node) : ¬read (parent p true) := by
  simp [read, parent]

theorem parent_weaker {p : Node} {ex : Bool} (h : admit p ex) :
    read (parent p ex) → read p := fun _ => admitted_read h

/- Any continuing writer had the same permission before the loan. -/
theorem old_writer {s : Env} {i j k : Nat} {p n : Node} {ex : Bool}
    (h : admit p ex) (ne : k ≠ j) (get : enter s i j p ex k = some n)
    (w : write n) : k ≠ i ∧ s k = some n := by
  by_cases eq : k = i
  · simp only [enter, ne, ite_false] at get
    simp [eq] at get
    exact False.elim (parent_frozen h (get.symm ▸ w))
  · simpa [enter, ne, eq] using get

theorem old_reader {s : Env} {i j k : Nat} {p n : Node} {ex : Bool}
    (src : s i = some p) (h : admit p ex) (ne : k ≠ j)
    (get : enter s i j p ex k = some n) (r : read n) :
    ∃ m, s k = some m ∧ read m ∧ m.root = n.root ∧ (ex = true → k ≠ i) := by
  simp only [enter, ne, ite_false] at get
  by_cases eq : k = i
  · simp [eq] at get
    subst n
    refine ⟨p, eq.symm ▸ src, parent_weaker h r, rfl, ?_⟩
    intro e
    subst ex
    exact False.elim (exclusive_suspends p r)
  · simp [eq] at get
    exact ⟨n, get, r, rfl, fun _ => eq⟩

theorem enter_safe {s : Env} {i j : Nat} {p : Node} {ex : Bool} (ok : safe s)
    (src : s i = some p) (h : admit p ex) :
    safe (enter s i j p ex) := by
  intro a b x y ax by_ wx ry root
  by_cases aNew : a = j
  · by_cases bNew : b = j
    · exact aNew.trans bNew.symm
    · simp [enter, aNew] at ax
      subst x
      have ew : ex = true := wx.1
      obtain ⟨m, sm, rm, same, suspended⟩ := old_reader src h bNew by_ ry
      have wp : write p := by simpa [admit, ew] using h
      exact False.elim (suspended ew (ok i b p m src sm wp rm (root.trans same.symm)).symm)
  · obtain ⟨aNe, old⟩ := old_writer h aNew ax wx
    by_cases bNew : b = j
    · simp [enter, bNew] at by_
      subst y
      exact False.elim (aNe (ok a i x p old src wx (admitted_read h) root))
    · obtain ⟨m, sm, rm, same, _⟩ := old_reader src h bNew by_ ry
      exact ok a b x m old sm wx rm (root.trans same.symm)

def release (s : Env) (i j : Nat) (p : Node) : Env :=
  fun k => if k = j then none else if k = i then some p else s k

theorem leave_exact {s : Env} {i j : Nat} {p : Node} (src : s i = some p)
    (fresh : s j = none) (ex : Bool) : release (enter s i j p ex) i j p = s := by
  funext k
  by_cases a : k = j
  · simp [release, a, fresh]
  by_cases b : k = i
  · simp only [release, a, ite_false]
    simp [b, src]
  simp [release, enter, a, b]

/- A word covers 32 roots. Bit 2i records read and bit 2i+1
   records write. An exclusive borrow forbids either access. -/
abbrev Word := BitVec 64

def mask (slot : Nat) (ex : Bool) : Word :=
  (if ex then (3 : Word) else (2 : Word)) <<< (2*slot)

theorem mask_pair (i : Nat) (hi : i < 32) (ex : Bool) :
    (mask i ex).getLsbD (2*i) = ex ∧ (mask i ex).getLsbD (2*i+1) = true := by
  have a : 2*i < 64 := by omega
  have b : 2*i+1 < 64 := by omega
  have c : ¬2*i+1 < 2*i := by omega
  cases ex <;> simp [mask, a, b, c]

inductive Reaches (bit : Nat) : Word → Prop where
  | direct {w} : BitVec.getLsbD w bit = true → Reaches bit w
  | caller {localBits callee : Word} : Reaches bit callee → Reaches bit (localBits ||| callee)
  | more {earlier later : Word} : Reaches bit earlier → Reaches bit (earlier ||| later)

theorem transitive_bit {bit : Nat} {w : Word} (path : Reaches bit w) :
    w.getLsbD bit = true := by
  induction path with
  | direct h => exact h
  | caller _ ih | more _ ih => simp [BitVec.getLsbD_or, ih]

theorem conflict {bit : Nat} {callee denied : Word} (path : Reaches bit callee)
    (blocked : denied.getLsbD bit = true) : callee &&& denied ≠ 0 := by
  intro clear
  have hit := congrArg (fun w : Word => w.getLsbD bit) clear
  simp [BitVec.getLsbD_and, transitive_bit path, blocked] at hit

theorem nested_mask {bit : Nat} {prior : Word} (added : Word)
    (blocked : prior.getLsbD bit = true) : (prior ||| added).getLsbD bit = true := by
  simp [BitVec.getLsbD_or, blocked]

theorem call_denied {slot : Nat} (h : slot < 32) {ex : Bool} {callee : Word}
    (outer inner : Word)
    (path : Reaches (2*slot+1) callee ∨ (ex = true ∧ Reaches (2*slot) callee)) :
    callee &&& (outer ||| mask slot ex ||| inner) ≠ 0 := by
  have bits := mask_pair slot h ex
  rcases path with w | ⟨e, r⟩
  · apply conflict w
    apply nested_mask
    simp [BitVec.getLsbD_or, bits.2]
  · apply conflict r
    apply nested_mask
    simp [BitVec.getLsbD_or, bits.1.trans e]

end Borrows
