import Init

namespace PrefixCoins

/-- Each coin is one plus zero, one or two groups of three.
    With k coins, at most 2k groups can be used. -/
theorem minimum (n ones fours sevens : Nat)
    (value : n = ones + 4*fours + 7*sevens) :
    n - 3*(2*n/7) ≤ ones + fours + sevens := by omega

/-- Pair groups into sevens, use a four for an odd group,
    and make up the remaining count with ones. -/
theorem attainable (n : Nat) :
    ∃ ones fours sevens : Nat,
      n = ones + 4*fours + 7*sevens ∧
      n - 3*(2*n/7) = ones + fours + sevens := by
  let g := 2*n/7
  refine ⟨n - 3*g - g%2 - g/2, g%2, g/2, ?_, ?_⟩ <;> unfold g <;> omega

/-- Before digit i the index is positive, so slot zero is never
    written. The last lookup may use either endpoint. -/
theorem step (n i s d : Nat) (limit : n ≤ 256) (inside : i < n)
    (low : 5*(n-i) ≤ s) (high : s ≤ 5*n+4*i) (digit : d ≤ 9) :
    0 < s ∧ s ≤ 9*n ∧ 5*(n-(i+1)) ≤ s+d-5 ∧
    s+d-5 ≤ 5*n+4*(i+1) ∧ s+d-5 ≤ 9*n ∧ 9*n < 2305 := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩ <;> omega

/-- The histogram includes starts strictly before the new endpoint.
    Prefixes are stored in reverse order. -/
def add (counts : Nat → Nat) (s : Nat) : Nat → Nat :=
  fun x => if x = s then counts x + 1 else counts x

def pairs : List Nat → Nat
  | [] => 0
  | x :: xs => xs.count x + pairs xs

theorem advance (starts : List Nat) (counts : Nat → Nat)
    (hist : ∀ x, counts x = starts.count x) (s next : Nat) :
    (∀ x, add counts s x = (s :: starts).count x) ∧
    pairs (s :: starts) + add counts s next = pairs (next :: s :: starts) := by
  have h : ∀ x, add counts s x = (s :: starts).count x := by
    intro x
    by_cases eq : x = s
    · simp [add, eq, hist]
    · simp [add, eq, Ne.symm eq, hist]
  exact ⟨h, by rw [h, Nat.add_comm]; rfl⟩

theorem interval (before after : Int) (delta : Int) (h : after = before + delta) :
    after = before ↔ delta = 0 := by omega

end PrefixCoins
