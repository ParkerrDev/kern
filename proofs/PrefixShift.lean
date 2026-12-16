import Init

namespace PrefixShift

abbrev Data := Nat → UInt8

def agrees (a : Data) (i len : Nat) : Prop :=
  ∀ j, j < len → a (i+j) = a j

def valid (a : Data) (n i : Nat) : Prop :=
  0 < i ∧ i ≤ n ∧ agrees a i (n-i)

/- Only the exclusion and range properties of findbytes are needed.
   An extra candidate is harmless because cmpbytes checks it in full. -/
structure Search (a : Data) (n : Nat) where
  hit : Nat → Nat
  range : ∀ k, k+4 ≤ n → k ≤ hit k ∧ (hit k = n ∨ hit k+4 ≤ n)
  first : ∀ k j, k ≤ j → j+4 ≤ n → agrees a j 4 → hit k ≤ j

variable {a : Data} {n : Nat}

def advance (s : Search a n) (k : Nat) : Nat :=
  if k+4 ≤ n then if s.hit k = n then n-3 else s.hit k else k

theorem bounds (s : Search a n) (k : Nat) (hk : k ≤ n) :
    k ≤ advance s k ∧ advance s k ≤ n := by
  unfold advance
  split
  · rename_i room
    have := s.range k room
    split <;> omega
  · omega

theorem preserve (s : Search a n) (k j : Nat) (hj : valid a n j) (after : k ≤ j) :
    advance s k ≤ j := by
  obtain ⟨_,_,eq⟩ := hj
  unfold advance
  split
  · rename_i room
    have := s.range k room
    by_cases full : j+4 ≤ n
    · have := s.first k j after full (fun i h => eq i (by omega))
      split <;> omega
    · split <;> omega
  · exact after

open Classical in
noncomputable def walk (s : Search a n) (i : Nat) : Nat → Nat
  | 0 => i
  | fuel+1 =>
    if i < n ∧ (i = 0 ∨ ¬ agrees a i (n-i)) then
      walk s (advance s (i+1)) fuel
    else i

theorem least (s : Search a n) (hn : 0 < n) (i fuel : Nat) (hi : i ≤ n)
    (room : n ≤ i+fuel) (prior : ∀ j, valid a n j → i ≤ j) :
    valid a n (walk s i fuel) ∧ ∀ j, valid a n j → walk s i fuel ≤ j := by
  induction fuel generalizing i with
  | zero =>
    rw [walk]
    exact ⟨⟨by omega, hi, by intro j hj; omega⟩, prior⟩
  | succ fuel ih =>
    rw [walk]
    split
    · rename_i go
      have h := bounds s (i+1) (by omega)
      refine ih _ h.2 (by omega) ?_
      intro j hj
      apply preserve s _ _ hj
      have ne : i ≠ j := by
        rintro rfl
        rcases go.2 with zero | mismatch
        · have := hj.1
          omega
        · exact mismatch hj.2.2
      exact Nat.lt_of_le_of_ne (prior j hj) ne
    · rename_i stop
      refine ⟨⟨?_, hi, ?_⟩, prior⟩
      · apply Classical.byContradiction
        intro z
        exact stop ⟨by omega, Or.inl (by omega)⟩
      · by_cases last : i = n
        · intro j hj
          omega
        · exact Classical.byContradiction (fun bad => stop ⟨by omega, Or.inr bad⟩)

/- Repeating the first i bytes up to n is equivalent to a shift by i.
   No assumption that i divides n is needed. -/
theorem repeats (i : Nat) (pos : 0 < i) :
    agrees a i (n-i) ↔ ∀ j, j < n → a j = a (j%i) := by
  constructor
  · intro eq j
    induction j using Nat.strongRecOn with
    | ind j ih =>
      intro hj
      by_cases small : j < i
      · rw [Nat.mod_eq_of_lt small]
      · rw [Nat.mod_eq_sub_mod (by omega)]
        exact (show a j = a (j-i) from by
          simpa [Nat.add_sub_of_le (by omega : i ≤ j)] using eq (j-i) (by omega)).trans
            (ih (j-i) (by omega) (by omega))
  · intro eq j hj
    rw [eq (i+j) (by omega), Nat.add_mod_left]
    exact (eq j (by omega)).symm

theorem answers (s : Search a n) (hn : 0 < n) :
    let i := walk s 0 n
    valid a n i ∧ (∀ j, valid a n j → i ≤ j) ∧
      n-i < n ∧ ∀ len, len < n → agrees a (n-len) len → len ≤ n-i := by
  obtain ⟨ok, best⟩ := least s hn 0 n (by omega) (by omega) (by intros; omega)
  refine ⟨ok, best, Nat.sub_lt hn ok.1, ?_⟩
  intro len small eq
  have := best (n-len) ⟨by omega, by omega, by rwa [Nat.sub_sub_self (by omega : len ≤ n)]⟩
  omega

theorem period (s : Search a n) (hn : 0 < n) :
    let i := walk s 0 n
    (∀ k, k < n → a k = a (k%i)) ∧
      ∀ j, 0 < j → (∀ k, k < n → a k = a (k%j)) → i ≤ j := by
  obtain ⟨ok, best, _⟩ := answers s hn
  refine ⟨(repeats _ ok.1).mp ok.2.2, ?_⟩
  intro j pos eq
  by_cases h : j ≤ n
  · exact best j ⟨pos, h, (repeats _ pos).mpr eq⟩
  · exact Nat.le_trans ok.2.1 (by omega)

theorem empty (s : Search a 0) : walk s 0 0 = 0 := rfl

end PrefixShift
