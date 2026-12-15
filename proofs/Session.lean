import Recheck

/- The key is modeled after reading the fixed-width little-endian words.
   Bytes are represented by their natural values. The fixed header contains
   policy presence, seventeen option words and the obligation count. The script
   and the source units are the exact snapshots, including white space. -/
namespace Session

abbrev Words := List Nat

def flagCount : Nat := 19

structure Batch where
  subject : Words
  laws : Words
  flags : {xs : Words // xs.length = flagCount}
  script : Words
  queries : Words

def chunk (xs tail : Words) := xs.length :: (xs ++ tail)

def key (c : Batch) :=
  chunk c.subject (chunk c.laws (c.flags.val ++ chunk c.script c.queries))

theorem cut {x y a b : Words} (size : x.length = y.length) (same : x ++ a = y ++ b) :
    x = y ∧ a = b := by
  have first := congrArg (List.take x.length) same
  have last := congrArg (List.drop x.length) same
  rw [List.take_left, size, List.take_left] at first
  rw [List.drop_left, size, List.drop_left] at last
  exact ⟨first, last⟩

theorem unchunk {x y a b : Words} (eq : chunk x a = chunk y b) :
    x = y ∧ a = b := by
  have h := List.cons.inj eq
  exact cut h.1 h.2

theorem injective {x y : Batch} (eq : key x = key y) : x = y := by
  obtain ⟨src, rest⟩ := unchunk eq
  obtain ⟨laws, rest⟩ := unchunk rest
  obtain ⟨flags, rest⟩ := cut (x.flags.property.trans y.flags.property.symm) rest
  obtain ⟨script, query⟩ := unchunk rest
  have opts := Subtype.ext flags
  cases x
  cases y
  simp_all

theorem invalidation {x y : Batch} {α : Type} (field : Batch → α)
    (changed : field x ≠ field y) : key x ≠ key y :=
  fun same => changed (congrArg field (injective same))

/- One session fixes the checker and interprets the same serialized inputs
   consistently. An entry records no user-supplied verdict. Only the fresh
   check transition can populate an empty slot. -/
abbrev Slot := Option (Words × Words)
def store (c : Batch) : Slot := some (key c, key c)

def Hit (slot : Slot) (c : Batch) : Prop := slot = store c

inductive Live (accepted : Batch → Prop) : Slot → Prop
  | empty : Live accepted none
  | verified (c : Batch) : accepted c → Live accepted (store c)
  | first (c : Batch) (fault : Words) :
      accepted c → Live accepted (some (fault, key c))
  | second (c : Batch) (fault : Words) :
      accepted c → Live accepted (some (key c, fault))

theorem provenance {ok : Batch → Prop} {s : Slot} {c : Batch}
    (live : Live ok s) (hit : Hit s c) : ok c := by
  unfold Hit store at hit
  cases live with
  | empty => cases hit
  | verified old valid =>
    have same := (Prod.mk.inj (Option.some.inj hit)).1
    exact (injective same) ▸ valid
  | first old _ valid =>
    have same := (Prod.mk.inj (Option.some.inj hit)).2
    exact (injective same) ▸ valid
  | second old _ valid =>
    have same := (Prod.mk.inj (Option.some.inj hit)).1
    exact (injective same) ▸ valid

theorem cannot_relabel {x y : Batch} {α : Type} (field : Batch → α)
    (changed : field x ≠ field y) : ¬ Hit (store x) y := by
  intro hit
  exact invalidation field changed (Prod.mk.inj (Option.some.inj hit)).1

theorem one_bad_copy {a b : Words} (different : a ≠ b) (c : Batch) :
    ¬ Hit (some (a,b)) c := by
  intro hit
  have both := Prod.mk.inj (Option.some.inj hit)
  exact different (both.1.trans both.2.symm)

inductive Outcome (ok : Batch → Prop) where
  | failed
  | untouched
  | checked (c : Batch) (valid : ok c)

def commit {ok : Batch → Prop} (old : Slot) : Outcome ok → Slot
  | .failed => none
  | .untouched => old
  | .checked c _ => store c

theorem preserved {ok : Batch → Prop} {old : Slot} (live : Live ok old)
    (step : Outcome ok) : Live ok (commit old step) := by
  cases step with
  | failed => exact .empty
  | untouched => exact live
  | checked c valid => exact .verified c valid

theorem failure_clears (ok : Batch → Prop) (s : Slot) (c : Batch) :
    ¬ Hit (commit (ok := ok) s .failed) c := by
  intro h
  cases h

theorem identical {ok : Batch → Prop} (s : Slot) (c : Batch) (checked : ok c) :
    Hit (commit s (.checked c checked)) c := rfl

/- Context reconstruction and provider identity are fixed for this session.
   Connect the previous fresh invocation to the exact Recheck transcript. -/
def accepted (engine : Recheck.Engine) (context : Batch → Recheck.Context) (c : Batch) :=
  ∃ p raw, engine.prepare (context c) = some p ∧ p.obligations ≠ [] ∧
    Recheck.check Recheck.profile engine (context c) p = some raw

theorem transcript {engine : Recheck.Engine} {context : Batch → Recheck.Context}
    {s : Slot} {c : Batch} (live : Live (accepted engine context) s) (hit : Hit s c) :
    ∃ p, engine.prepare (context c) = some p ∧ p.obligations ≠ [] ∧
      (engine.invoke (context c) p.script).cleanExit = true ∧
      (engine.invoke (context c) p.script).complete = true ∧
      (engine.invoke (context c) p.script).raw = Recheck.transcript p.obligations := by
  obtain ⟨p, raw, prepared, nonempty, checked⟩ := provenance live hit
  obtain ⟨_, exactBytes, evidence⟩ := Recheck.checked_reply rfl checked
  obtain ⟨clean, eof, reply, _, _⟩ := evidence nonempty
  exact ⟨p, prepared, nonempty, clean, eof, reply.symm.trans exactBytes⟩

/- The cache lookup, miss path and commit in both x86-64 compiler images.
   Addresses are read from the installed binary. The two comparisons branch
   to the same miss path, which calls verify before storing either copy. -/
open Recheck

structure Layout where
  start : Nat
  count : Nat
  page : Nat
  solver : Nat
  proof : Nat
  provider : Nat
  buildKey : Nat
  buffer : Nat

def restore : Bytes :=
  [0x41,0x5f,0x41,0x5e,0x41,0x5d,0x41,0x5c,0x5d,0x5b,0xc3]

def first : Bytes := [0x48,0x8d,0x7b,32]
def headerBytes : Nat := 8 * (flagCount + 2)
def second : Bytes :=
  [0x48,0x8d,0xbb] ++ le32 (2*(8*1024*1024+8) + 32*1024*1024 + 32768*32 + headerBytes + 32)

def transfer (a : Layout) (op : UInt8) : Bytes :=
  [0x48,0x8b,0x34,0x25] ++ le32 a.buffer ++ [0x4c,0x89,0xe9,0xf3,op]

def disposition (code : UInt8) : Bytes := [0x48,0xc7,0x43,16,code,0,0,0]

def routine (a : Layout) : Bytes :=
  [0x48,0x83,0x3c,0x25] ++ le32 a.count ++ [0,0x0f,0x84] ++ rel (a.start+15) a.proof ++
  [0x53,0x55,0x41,0x54,0x41,0x55,0x41,0x56,0x41,0x57,0x48,0x8b,0x1c,0x25] ++ le32 a.page ++
  [0x48,0x8b,0x04,0x25] ++ le32 a.count ++ [0x48,0x89,0x43,24] ++ disposition 1 ++
  [0x48,0x83,0x3c,0x25] ++ le32 a.solver ++ [0,0x0f,0x84] ++ le32 (252-68) ++
  [0xe8] ++ rel (a.start+73) a.provider ++ [0xe8] ++ rel (a.start+78) a.buildKey ++
  [0x4c,0x39,0x2b,0x75,0x4d,0x4c,0x89,0xe8,0x48,0xf7,0xd0,0x48,0x39,0x43,8,0x75,0x41] ++
  first ++ transfer a 0xa6 ++ [0x75,0x2e] ++ second ++ transfer a 0xa6 ++ [0x75,0x18] ++
  [0xe8] ++ rel (a.start+141) a.provider ++ disposition 3 ++ restore ++
  [0x48,0xc7,3,0,0,0,0,0x53,0x41,0x55,0xe8] ++ rel (a.start+175) a.proof ++
  [0x41,0x5d,0x5b,0xe8] ++ rel (a.start+183) a.provider ++
  first ++ transfer a 0xa4 ++ second ++ transfer a 0xa4 ++
  [0x4c,0x89,0xe8,0x48,0xf7,0xd0,0x48,0x89,0x43,8,0x4c,0x89,0x2b] ++ disposition 2 ++
  restore ++ [0xe8] ++ rel (a.start+257) a.proof ++ restore

end Session
