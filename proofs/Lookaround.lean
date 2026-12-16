import Init

namespace Lookaround

/-- A relation on gaps in a fixed byte row. Its implementation can consult
    the whole row at either endpoint. Spans are half open. -/
abbrev Pattern := Nat → Nat → Prop

def seq (p q : Pattern) : Pattern :=
  fun i j => ∃ k, i ≤ k ∧ k ≤ j ∧ p i k ∧ q k j

def occurs (n : Nat) (p : Pattern) : Prop :=
  ∃ i j, i ≤ j ∧ j ≤ n ∧ p i j

def behind (p : Pattern) (i : Nat) : Prop :=
  ∃ k, k ≤ i ∧ p k i

def ahead (n : Nat) (q : Pattern) (i : Nat) : Prop :=
  ∃ k, i ≤ k ∧ k ≤ n ∧ q i k

def mirror (n : Nat) (p : Pattern) : Pattern :=
  fun i j => p (n-j) (n-i)

/-- A leading positive lookbehind can consume its witness if the query
    asks for occurrence anywhere on a row. The start of the returned span would change. -/
theorem leading (n : Nat) (p q : Pattern) :
    occurs n (fun i j => behind p i ∧ q i j) ↔ occurs n (seq p q) := by
  constructor
  · rintro ⟨k,j,le,last,⟨i,first,left⟩,right⟩
    exact ⟨i,j,Nat.le_trans first le,last,k,first,le,left,right⟩
  · rintro ⟨i,j,_,last,k,first,le,left,right⟩
    exact ⟨k,j,le,last,⟨i,first,left⟩,right⟩

theorem trailing (n : Nat) (p q : Pattern) :
    occurs n (fun i j => p i j ∧ ahead n q j) ↔ occurs n (seq p q) := by
  constructor
  · rintro ⟨i,k,le,_,left,j,last,bound,right⟩
    exact ⟨i,j,Nat.le_trans le last,bound,k,le,last,left,right⟩
  · rintro ⟨i,j,_,last,k,first,le,left,right⟩
    exact ⟨i,k,first,Nat.le_trans le last,left,j,le,last,right⟩

theorem reverse_seq (n i j : Nat) (p q : Pattern) (ordered : i ≤ j) (bound : j ≤ n) :
    mirror n (seq p q) i j ↔ seq (mirror n q) (mirror n p) i j := by
  simp only [mirror, seq]
  constructor
  · rintro ⟨k,lo,hi,left,right⟩
    refine ⟨n-k, ?_, ?_, ?_, ?_⟩
    · omega
    · omega
    · rwa [show n-(n-k) = k by omega]
    · rwa [show n-(n-k) = k by omega]
  · rintro ⟨k,lo,hi,left,right⟩
    exact ⟨n-k, by omega, by omega, right, left⟩

/-- All possible ends on the right become starts on the reversed row,
    including the empty suffix at the last gap. -/
theorem reverse_ahead (n i : Nat) (p : Pattern) (bound : i ≤ n) :
    ahead n p i ↔ behind (mirror n p) (n-i) := by
  unfold ahead behind mirror
  rw [show n-(n-i) = i by omega]
  constructor
  · rintro ⟨k,lo,hi,hit⟩
    exact ⟨n-k, by omega, by rwa [show n-(n-k) = k by omega]⟩
  · rintro ⟨k,lo,hit⟩
    exact ⟨n-k, by omega, by omega, hit⟩

def hit (data pat : Nat → UInt8) (offset width : Nat) : Prop :=
  ∀ j, j < width → data (offset+j) = pat j

/-- If no later byte of a literal equals its first byte, a second hit
    cannot start inside it, even when a guard rejects the first. -/
theorem disjoint (data pat : Nat → UInt8) (i j width : Nat)
    (unique : ∀ k, 0 < k → k < width → pat k ≠ pat 0)
    (a : hit data pat i width) (b : hit data pat j width) (later : i < j) :
    i + width ≤ j := by
  by_cases done : i + width ≤ j
  · exact done
  · have left := a (j-i) (by omega)
    rw [show i+(j-i) = j by omega] at left
    exact False.elim (unique (j-i) (by omega) (by omega) (left.symm.trans (b 0 (by omega))))

/-- At the end of a whole match a positive lookahead has no room to
    consume input. Only a zero-width witness can pass. -/
theorem end_ahead (n : Nat) (q : Pattern) : ahead n q n ↔ q n n := by
  constructor
  · rintro ⟨k, lo, hi, h⟩
    exact (Nat.le_antisymm lo hi).symm ▸ h
  · exact fun h => ⟨n, Nat.le_refl _, Nat.le_refl _, h⟩

theorem start_behind (p : Pattern) : behind p 0 ↔ p 0 0 := by
  constructor
  · rintro ⟨k, le, h⟩
    exact Nat.eq_zero_of_le_zero le ▸ h
  · exact fun h => ⟨0, Nat.le_refl _, h⟩

end Lookaround
