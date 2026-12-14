import Init

/- Model the flag-preserving moves in select_word. Values denote the signed
   interpretations of the words loaded from stable slots or immediates.
   Instruction decoding, valid stack slots and the x86 flag semantics are
   assumptions. Clamp.lean also checks an emitted instance. -/
namespace Select

inductive Op where
  | eq | ne | lt | ge | le | gt

def setCode : Op → Nat
  | .eq => 0x94
  | .ne => 0x95
  | .lt => 0x9c
  | .ge => 0x9d
  | .le => 0x9e
  | .gt => 0x9f

def holds (a b : Int) : Op → Bool
  | .eq => decide (a = b)
  | .ne => decide (a ≠ b)
  | .lt => decide (a < b)
  | .ge => decide (a ≥ b)
  | .le => decide (a ≤ b)
  | .gt => decide (a > b)

def cmov (a b ax cx : Int) : Nat → Option Int
  | 0x44 => some (if a = b then cx else ax)
  | 0x45 => some (if a ≠ b then cx else ax)
  | 0x4c => some (if a < b then cx else ax)
  | 0x4d => some (if a ≥ b then cx else ax)
  | 0x4e => some (if a ≤ b then cx else ax)
  | 0x4f => some (if a > b then cx else ax)
  | _ => none

/- A cached register can be reused only for the same operand. A comparison
   with an immediate leaves no cached right operand. -/
def select (op : Op) (a b : Int) (flip : Bool) (ax cx : Int) :=
  cmov a b ax cx (((setCode op) ^^^ (if flip then 1 else 0)) - 0x50)

theorem exactResult (op : Op) (a b yes no ax cx : Int) (flip : Bool)
    (left : ax = if flip then yes else no)
    (right : cx = if flip then no else yes) :
    select op a b flip ax cx = some (if holds a b op then yes else no) := by
  subst ax cx
  cases flip <;> cases op <;> simp [select, setCode, cmov, holds] <;>
    split <;> split <;> first | rfl | omega

/- Distinct instruction words may denote equal values. Reuse requires
   identical words. The right register is invalid after an immediate CMP. -/
def emitted (op : Op) (value : Nat → Int) (a b yes no : Nat) (immediate : Bool) :=
  let flip := decide (yes = a ∨ no = b)
  let l := if flip then yes else no
  let r := if flip then no else yes
  let ax := if l = a then value a else value l
  let cx := if !immediate && r == b then value b else value r
  select op (value a) (value b) flip ax cx

theorem cachedResult (op : Op) (value : Nat → Int) (a b yes no : Nat) (immediate : Bool) :
    emitted op value a b yes no immediate =
      some (if holds (value a) (value b) op then value yes else value no) := by
  unfold emitted
  dsimp only
  apply exactResult
  · split <;> split <;> simp_all
  · split <;> split <;> simp_all

theorem compactOffset (d : Int) (lo : -128 ≤ d) (hi : d < 128) :
    (if d % 256 < 128 then d % 256 else d % 256 - 256) = d := by
  split <;> omega

/- The launch study chains one equality test per key. A successful match
   produces a negative result, outside the domain of every later key. -/
def chain : List Int → Int → Int
  | [], x => x
  | k :: ks, x => chain ks (if holds x k .eq then -k-1 else x)

theorem chainResult (keys : List Int) (valid : ∀ k ∈ keys, 0 ≤ k) (x : Int) :
    chain keys x = if x ∈ keys then -x-1 else x := by
  induction keys generalizing x with
  | nil => simp [chain]
  | cons k ks ih =>
    have hk := valid k (by simp)
    have tail : ∀ z ∈ ks, 0 ≤ z := fun z hz => valid z (by simp [hz])
    have miss : -k-1 ∉ ks := by
      intro hin
      have := tail _ hin
      omega
    by_cases h : x = k
    · subst x
      simp [chain, holds, ih tail, miss]
    · simp [chain, holds, h, ih tail]

theorem completeChain (keys : List Int) (n : Nat)
    (covers : ∀ k : Int, k ∈ keys ↔ 0 ≤ k ∧ k < n) (x : Int) :
    chain keys x = if 0 ≤ x ∧ x < n then -x-1 else x := by
  simp only [chainResult keys (fun k h => ((covers k).mp h).1), covers x]

theorem inRange {keys : List Int} {n : Nat}
    (covers : ∀ k : Int, k ∈ keys ↔ 0 ≤ k ∧ k < n)
    (x : Int) (lo : -9223372036854775808 ≤ x) (hi : x ≤ 9223372036854775807) :
    -9223372036854775808 ≤ chain keys x ∧ chain keys x ≤ 9223372036854775807 := by
  rw [completeChain keys n covers]
  split <;> omega

#print axioms inRange
#print axioms completeChain
#print axioms cachedResult
#print axioms compactOffset

end Select
