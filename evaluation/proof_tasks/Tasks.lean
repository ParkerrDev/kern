import Init

namespace ProofTasks

def plus : Nat → Nat → Nat
  | 0, y => y
  | x+1, y => (plus x y).succ

def PT001 : Prop := ∀ x, plus x 0 = x
def PT002 : Prop := ∀ x y z, plus (plus x y) z = plus x (plus y z)
def PT003 : Prop := ∀ x y, plus x y = plus y x

def join {α : Type} : List α → List α → List α
  | [], ys => ys
  | x :: rest, ys => x :: join rest ys

def rev {α : Type} : List α → List α
  | [] => []
  | x :: rest => join (rev rest) [x]

def applyAll {α β : Type} (f : α → β) : List α → List β
  | [] => []
  | x :: rest => f x :: applyAll f rest

def PT004 : Prop := ∀ (α : Type) (xs : List α), rev (rev xs) = xs
def PT005 : Prop := ∀ (α β : Type) (f : α → β) (xs : List α),
  (applyAll f xs).length = xs.length
def PT006 : Prop := ∀ (α : Type) (xs ys zs : List α),
  join (join xs ys) zs = join xs (join ys zs)

abbrev Bits := List Bool

def union : Bits → Bits → Bits
  | [], b => b
  | a :: xs, [] => a :: xs
  | a :: xs, b :: ys => (a || b) :: union xs ys

def member : Nat → Bits → Bool
  | _, [] => false
  | 0, bit :: _ => bit
  | i+1, _ :: rest => member i rest

def PT007 : Prop := ∀ xs, union xs xs = xs
def PT008 : Prop := ∀ xs ys i, member i (union xs ys) = true ↔
  member i xs = true ∨ member i ys = true

def ins (a : Nat) : List Nat → List Nat
  | [] => [a]
  | b :: xs => if a ≤ b then a :: b :: xs else b :: ins a xs

def sorted : List Nat → List Nat
  | [] => []
  | a :: xs => ins a (sorted xs)

def lower (a : Nat) : List Nat → Prop
  | [] => True
  | b :: rest => a ≤ b ∧ lower a rest

def ordered : List Nat → Prop
  | [] => True
  | a :: rest => lower a rest ∧ ordered rest

def PT009 : Prop := ∀ xs, (sorted xs).Perm xs ∧ ordered (sorted xs)
def PT010 : Prop := ∀ xs, sorted (sorted xs) = sorted xs

def halves : Nat → Nat × Nat
  | 0 => (0, 0)
  | n+1 => ((halves n).2, (halves n).1 + 1)

def search (values : Nat → Nat) (key : Nat) : Nat → Nat → Nat → Bool
  | 0, _, _ => false
  | _+1, _, 0 => false
  | fuel+1, lo, n+1 =>
    let split := halves n
    let pivot := lo + split.1
    if values pivot = key then true
    else if key < values pivot then search values key fuel lo split.1
    else search values key fuel (pivot+1) split.2

def PT011 : Prop := ∀ (values : Nat → Nat) (key lo len : Nat),
  (∀ i j, i ≤ j → values i ≤ values j) →
  (search values key len lo len = true ↔
    ∃ i, lo ≤ i ∧ i < lo + len ∧ values i = key)

def checkedSub : Nat → Nat → Option Nat
  | n, 0 => some n
  | 0, _+1 => none
  | x+1, y+1 => checkedSub x y

def PT012 : Prop := ∀ x y, (∀ z, checkedSub x y = some z ↔ x = y + z) ∧
  (checkedSub x y = none ↔ x < y)

def sumWords {w : Nat} : List (BitVec w) → BitVec w
  | [] => 0
  | x :: xs => x + sumWords xs

def sumMod (w : Nat) : List Nat → Nat
  | [] => 0
  | x :: xs => (x + sumMod w xs) % 2^w

def PT013 : Prop := ∀ (w : Nat) (xs : List (BitVec w)),
  (sumWords xs).toNat = sumMod w (applyAll BitVec.toNat xs)

abbrev Memory := Nat → BitVec 8

def copy (src dst : Memory) (base : Nat) : Nat → Memory
  | 0 => dst
  | n+1 => fun i => if i = base + n then src n else copy src dst base n i

def PT014 : Prop := ∀ src dst base n,
  (∀ j, j < n → copy src dst base n (base+j) = src j) ∧
  (∀ i, (∀ j, j < n → i ≠ base+j) → copy src dst base n i = dst i)

def sumLoop : List Nat → Nat → Nat
  | [], acc => acc
  | x :: rest, acc => sumLoop rest (acc + x)

def total : List Nat → Nat
  | [] => 0
  | x :: rest => x + total rest

def PT015 : Prop := ∀ xs rest acc,
  sumLoop (join xs rest) acc = acc + total xs + total rest

def change : Bool → Int → Int
  | true, k => k + 1
  | false, 0 => 0
  | false, k => k - 1

def counter : List Bool → Int → Int
  | [], k => k
  | b :: rest, k => counter rest (change b k)

def PT016 : Prop := ∀ steps n, 0 ≤ counter steps (Int.ofNat n)

inductive Action where
  | login (valid : Bool)
  | revoke
  | read

def authorized : List Action → Bool
  | [] => false
  | .login b :: _ => b
  | .revoke :: _ => false
  | .read :: earlier => authorized earlier

inductive Grant : List Action → Prop where
  | initial (earlier) : Grant (.login true :: earlier)
  | keep {earlier} : Grant earlier → Grant (.read :: earlier)

def PT017 : Prop := ∀ history, authorized history = true ↔ Grant history

def queueStep (limit : Nat) (q : List Nat) : Option Nat → List Nat
  | none => q.tail
  | some x => if q.length < limit then join q [x] else q

def queue (limit : Nat) : List (Option Nat) → List Nat → List Nat
  | [], q => q
  | op :: rest, q => queue limit rest (queueStep limit q op)

def PT018 : Prop := ∀ limit q, q.length ≤ limit →
  (∀ commands, (queue limit commands q).length ≤ limit) ∧
  (q.length = limit → ∀ x, queueStep limit q (some x) = q)

def encode : Bits → Bits
  | [] => [false]
  | b :: xs => true :: b :: encode xs

def decode : Bits → Option (Bits × Bits)
  | [] => none
  | false :: tail => some ([], tail)
  | [true] => none
  | true :: b :: rest =>
    match decode rest with
    | none => none
    | some (data, tail) => some (b :: data, tail)

def PT019 : Prop := ∀ data tail, decode (join (encode data) tail) = some (data, tail)
def PT020 : Prop := ∀ input data tail, decode input = some (data, tail) →
  (input = join (encode data) tail ∧ tail.length < input.length)

def PT021 : Prop := ∀ deadline early late : Nat, early ≤ late →
  deadline - late ≤ deadline - early ∧ (deadline ≤ early → deadline - late = 0)

def paint (base n : Nat) (value : BitVec 8) (mem : Memory) (i : Nat) : BitVec 8 :=
  if base ≤ i ∧ i < base + n then value else mem i

def PT022 : Prop := ∀ a m b n x y mem,
  (a + m ≤ b ∨ b + n ≤ a) → ∀ i,
  paint a m x (paint b n y mem) i = paint b n y (paint a m x mem) i

def parity : Bits → Bool
  | [] => false
  | b :: xs => if b then !(parity xs) else parity xs

def PT023 : Prop :=
  (∀ data, parity (join data [parity data]) = false) ∧
  (∀ pre bit post, parity (join pre (bit :: post)) = false →
    parity (join pre ((!bit) :: post)) = true)

abbrev Record := Nat × Nat

structure Store where
  active : Record
  first : Option Nat
  second : Option Nat

inductive Event where
  | putFirst
  | putSecond
  | commit
  | crash

def step (new : Record) (s : Store) : Event → Store
  | .putFirst => {s with first := some new.1}
  | .putSecond => {s with second := some new.2}
  | .crash => ⟨s.active, none, none⟩
  | .commit =>
    match s.first with
    | none => s
    | some a =>
      match s.second with
      | none => s
      | some b => ⟨(a, b), none, none⟩

def run (new : Record) : List Event → Store → Store
  | [], s => s
  | e :: rest, s => run new rest (step new s e)

def PT024 : Prop := ∀ old new,
  (∀ events, let result := run new events ⟨old, none, none⟩
             result.active = old ∨ result.active = new) ∧
  (run new [.putFirst, .putSecond, .commit, .crash] ⟨old, none, none⟩).active = new

end ProofTasks
