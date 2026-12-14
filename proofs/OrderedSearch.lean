import SearchBridge
import Traversal

namespace OrderedSearch

open Search SearchBridge
open Traversal (cut chunk join_cut last_cut)

/- One pass over a slice starts with a private pattern cache. Repeated
   operands retain their positions and the original output flags. -/
def localRun (flags : Flags) (q : Query) (xs : List Input) (cap : Nat) : Bool × Bytes :=
  let result := files flags q xs (start q.patterns)
  (result.1, batch cap [] (result.2.map frameBytes))

def join (a b : Bool × Bytes) := (a.1 || b.1, a.2 ++ b.2)

theorem local_ok (f : Flags) (q : Query) (xs : List Input) (cap : Nat) :
    localRun f q xs cap = (anyFile q xs, (expected f q xs).flatMap frameBytes) := by
  unfold localRun
  rw [files_ok _ _ _ _ (initialized _ _)]
  simp [batch_ok, List.flatMap_def]

theorem any_append (q : Query) (xs ys : List Input) :
    anyFile q (xs ++ ys) = (anyFile q xs || anyFile q ys) := by
  unfold anyFile
  induction xs with
  | nil => rfl
  | cons x xs ih => simp [someHit, ih, Bool.or_assoc]

theorem expected_append (f : Flags) (q : Query) (xs ys : List Input) :
    expected f q (xs ++ ys) = expected f q xs ++ expected f q ys := by
  induction xs with
  | nil =>
    have empty : expected f q [] = [] := by
      cases h : f.quiet <;> cases k : f.names <;> cases m : f.counts <;>
        simp [expected, h, k, m, keep, collect]
    simp [empty]
  | cons x xs ih =>
    rw [List.cons_append,
        ← expected_cons f q x (xs ++ ys) _ (initialized _ _),
        ← expected_cons f q x xs _ (initialized _ _), ih, List.append_assoc]

theorem join_ok (f : Flags) (q : Query) (xs ys : List Input) (cap : Nat) :
    join (localRun f q xs cap) (localRun f q ys cap) = localRun f q (xs ++ ys) cap := by
  simp only [join, local_ok, any_append, expected_append, List.flatMap_append]

/- w is the actual number started. The parent accepts output in increasing
   index order. This model assumes complete streams and successful joins. -/
def joined (f : Flags) (q : Query) (xs : List Input) (cap w : Nat) : Nat → Bool × Bytes
  | 0 => (false, [])
  | i+1 => join (joined f q xs cap w i) (localRun f q (chunk xs w i) cap)

theorem prefix_ok (f : Flags) (q : Query) (xs : List Input) (cap w i : Nat) :
    joined f q xs cap w i = localRun f q (xs.take (cut xs.length w i)) cap := by
  induction i with
  | zero => simp [joined, cut, localRun, files, batch]
  | succ i ih => rw [joined, ih, join_ok, join_cut]

def grouped (f : Flags) (q : Query) (ops : List Operand) (cap w : Nat) : Nat × Bytes :=
  let result := joined f q (number 1 ops) cap w w
  (if result.1 then 0 else 1, result.2)

theorem identical (f : Flags) (q : Query) (ops : List Operand) (cap w : Nat) (pos : 0 < w) :
    grouped f q ops cap w = wire (SearchBridge.run f q ops) := by
  unfold grouped wire SearchBridge.run
  rw [prefix_ok, last_cut _ _ pos, List.take_length, local_ok, files_ok _ _ _ _ (initialized _ _)]

theorem refinement (f : Flags) (q : Query) (ops : List Operand) (cap w limit : Nat)
    (pos : 0 < w) (fit : ∀ x, x ∈ number 1 ops → (hits q x).length ≤ limit) :
    grouped f q ops cap w = wire (report f q ops limit) := by
  rw [identical _ _ _ _ _ pos, wire_refinement _ _ _ _ fit]

end OrderedSearch
