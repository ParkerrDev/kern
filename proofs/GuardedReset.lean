import Init

namespace GuardedReset

abbrev Word := BitVec 64
abbrev State := Fin 10 → Word

def put (s : State) (dst : Fin 10) (v : Word) : State :=
  fun i => if i = dst then v else s i

-- The condition has already run. A failed condition never reaches
-- the write. On success, a 32-bit zero write clears the entire slot.
def branch (s : State) (dst : Fin 10) : Option Bool → Option State
  | none => none
  | some b => some (if b then put s dst ((0 : BitVec 32).zeroExtend 64) else s)

def selectZero (s : State) (dst : Fin 10) : Option Bool → Option State
  | none => none
  | some b => some (put s dst (if b then 0 else s dst))

theorem equivalent (s : State) (dst : Fin 10) (result : Option Bool) :
    selectZero s dst result = branch s dst result := by
  cases result with
  | none => rfl
  | some b =>
    cases b
    · apply congrArg some
      funext i
      by_cases h : i = dst <;> simp [put, h]
    · rfl

-- A run has length zero before the first byte. Its initial comparison
-- with the placeholder cannot affect the result.
def nextRun (n : Nat) (reset : Bool) := (if reset then 0 else n) + 1

theorem first (reset : Bool) : nextRun 0 reset = 1 := by
  cases reset <;> rfl

theorem update (n : Nat) (reset : Bool) :
    nextRun n reset = if reset then 1 else n + 1 := by
  cases reset <;> rfl

theorem bounded (n i : Nat) (h : n ≤ i) (hi : i < 256) (reset : Bool) :
    nextRun n reset ≤ i+1 ∧ nextRun n reset ≤ 256 := by
  rw [update]
  split <;> omega

-- The original recurrence tests whether a preceding byte exists.
-- Carrying an arbitrary placeholder removes this test on the first step.
def original (breaks : Nat → Nat → Bool) (prev : Option Nat) (n best : Nat) :
    List Nat → Nat
  | [] => best
  | x :: xs =>
    let k := match prev with
      | none => 1
      | some p => if breaks p x then 1 else n+1
    original breaks (some x) k (max best k) xs

def carried (breaks : Nat → Nat → Bool) (prev n best : Nat) : List Nat → Nat
  | [] => best
  | x :: xs =>
    let k := nextRun n (breaks prev x)
    carried breaks x k (max best k) xs

theorem suffix (xs : List Nat) (breaks : Nat → Nat → Bool) (p n best : Nat) :
    carried breaks p n best xs = original breaks (some p) n best xs := by
  induction xs generalizing p n best with
  | nil => rfl
  | cons x xs ih =>
    simp only [carried, original, update]
    exact ih _ _ _

theorem runs (xs : List Nat) (breaks : Nat → Nat → Bool) (seed : Nat) :
    carried breaks seed 0 0 xs = original breaks none 0 0 xs := by
  cases xs with
  | nil => rfl
  | cons x xs =>
    simp only [carried, original, first]
    exact suffix xs breaks _ _ _

end GuardedReset
