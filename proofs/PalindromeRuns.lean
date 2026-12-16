import Init

namespace PalindromeRuns

abbrev Bytes := Nat → Nat

-- Work with inclusive endpoints inside a single argument.
def Flat (s : Bytes) (a b : Nat) := ∀ k, a ≤ k → k ≤ b → s k = s a

def Pal (s : Bytes) (a b : Nat) :=
  ∀ x y, a ≤ x → y ≤ b → x + y = a + b → a ≤ y → x ≤ b → s x = s y

def Run (s : Bytes) (a b : Nat) :=
  a ≤ b ∧ Flat s a b ∧ s (a-1) ≠ s a ∧ s (b+1) ≠ s a

theorem expand (s : Bytes) (a b : Nat) (h : a < b) :
    Pal s a b ↔ s a = s b ∧ Pal s (a+1) (b-1) := by
  constructor
  · intro p
    exact ⟨p a b (by omega) (by omega) rfl (by omega) (by omega),
      fun x y _ _ _ _ _ => p x y (by omega) (by omega) (by omega) (by omega) (by omega)⟩
  · rintro ⟨eq, p⟩ x y hx hy e hya hxb
    by_cases l : x = a
    · rw [l, show y = b by omega, eq]
    by_cases r : x = b
    · rw [r, show y = a by omega, eq]
    exact p x y (by omega) (by omega) (by omega) (by omega) (by omega)

-- Every nonuniform palindrome is a symmetric extension of an entire
-- maximal run. Its two immediate neighbours exist inside the argument.
theorem core (s : Bytes) (a b : Nat) (h : a ≤ b) (p : Pal s a b) :
    Flat s a b ∨ ∃ i j, a < i ∧ j < b ∧ i + j = a + b ∧ Run s i j := by
  by_cases tiny : b ≤ a+1
  · left
    intro k lo hi
    by_cases eq : k = a
    · rw [eq]
    exact p k a lo (by omega) (by omega) (by omega) hi
  obtain ⟨ends, inner⟩ := (expand s a b (by omega)).mp p
  rcases core s (a+1) (b-1) (by omega) inner with flat | ⟨i,j,lo,hi,e,run⟩
  · by_cases same : s a = s (a+1)
    · left
      intro k lo hi
      by_cases l : k = a
      · rw [l]
      by_cases r : k = b
      · rw [r, ends]
      exact (flat k (by omega) (by omega)).trans same.symm
    · right
      refine ⟨a+1,b-1,by omega,by omega,by omega,by omega,flat,?_,?_⟩
      · simpa using same
      · rw [show b-1+1 = b by omega, ← ends]
        exact same
  · exact Or.inr ⟨i,j,by omega,by omega,by omega,run⟩
termination_by b - a
decreasing_by omega

theorem unique (s : Bytes) (i j k l : Nat) (p : Run s i j) (q : Run s k l)
    (e : i+j = k+l) : i = k ∧ j = l := by
  obtain ⟨ij, f, left, _⟩ := p
  obtain ⟨kl, g, other, _⟩ := q
  by_cases a : i < k
  · exact False.elim (other ((f (k-1) (by omega) (by omega)).trans
      (f k (by omega) (by omega)).symm))
  by_cases b : k < i
  · exact False.elim (left ((g (i-1) (by omega) (by omega)).trans
      (g i (by omega) (by omega)).symm))
  omega

def subtotal : Nat → Nat
  | 0 => 0
  | n+1 => subtotal n + (n+1)

theorem triangle (n : Nat) : subtotal n = n * (n+1) / 2 := by
  have twice : 2 * subtotal n = n * (n+1) := by
    induction n with
    | zero => rfl
    | succ n ih =>
      rw [subtotal, Nat.mul_add 2, ih, Nat.add_mul n,
          Nat.mul_add n (n+1) 1, Nat.mul_one, Nat.one_mul]
      omega
  omega

end PalindromeRuns
