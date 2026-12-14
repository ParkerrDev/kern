import Init

namespace TaskScalars

/- A nonzero bound records an earlier successful unsigned index test. -/
abbrev Slots := Nat → Nat
def Sound (values bounds : Slots) : Prop :=
  ∀ k, bounds k = 0 ∨ values k < bounds k

def update (s : Slots) (k v : Nat) : Slots :=
  fun j => if j = k then v else s j

theorem clear (s : Slots) : Sound s (fun _ => 0) :=
  fun _ => Or.inl rfl

theorem record (s b : Slots) (k capacity : Nat) (valid : Sound s b)
    (ok : s k < capacity) : Sound s (update b k capacity) := by
  intro j
  unfold update
  split
  next eq => exact Or.inr (eq.symm ▸ ok)
  next => exact valid j

theorem kill (s b : Slots) (k value : Nat) (valid : Sound s b) :
    Sound (update s k value) (update b k 0) := by
  intro j
  unfold update
  split
  next => exact Or.inl rfl
  next => exact valid j

theorem reuse (s b : Slots) (k capacity : Nat) (valid : Sound s b)
    (known : b k ≠ 0) (fits : b k ≤ capacity) : s k < capacity :=
  Nat.lt_of_lt_of_le ((valid k).resolve_left known) fits

theorem address (base width idx capacity : Nat)
    (ok : idx < capacity) :
    base + width*idx + width ≤ base + width*capacity := by
  rw [Nat.add_assoc, ← Nat.mul_succ]
  exact Nat.add_le_add_left (Nat.mul_le_mul_left _ ok) _

/- Shifting the encoding left by one discards only the sign. The two
comparisons are strict so both infinities are outside either class. -/
theorem classify32 (x : Nat) :
    ((2*x) % 2^32 < 0xff000000 ↔ x % 2^31 < 0x7f800000) ∧
    ((2*x) % 2^32 > 0xff000000 ↔ x % 2^31 > 0x7f800000) := by
  change ((2*x) % (2*2^31) < _ ↔ _) ∧ ((2*x) % (2*2^31) > _ ↔ _)
  rw [Nat.mul_mod_mul_left]
  omega

theorem classify64 (x : Nat) :
    ((2*x) % 2^64 < 0xffe0000000000000 ↔ x % 2^63 < 0x7ff0000000000000) ∧
    ((2*x) % 2^64 > 0xffe0000000000000 ↔ x % 2^63 > 0x7ff0000000000000) := by
  change ((2*x) % (2*2^63) < _ ↔ _) ∧ ((2*x) % (2*2^63) > _ ↔ _)
  rw [Nat.mul_mod_mul_left]
  omega

def canon (x sign inf nan : Nat) :=
  if x % sign > inf then nan else x

theorem canonical (x sign inf nan : Nat) :
    canon (canon x sign inf nan) sign inf nan = canon x sign inf nan := by
  unfold canon
  split <;> simp_all

/- Halve with the discarded bit folded into the new low bit. -/
def jam (x : Nat) := x/2 + (if x%4 = 1 then 1 else 0)

theorem sticky (x : Nat) :
    jam x = 2*(x/4) + (if x%4 = 0 then 0 else 1) := by
  unfold jam
  split <;> split <;> omega

theorem fitsSigned (x : Nat) (ok : x < 2^64) : jam x < 2^63 := by
  rw [sticky]
  split <;> omega

theorem midpoint (x k : Nat) :
    (jam x < 2*k ↔ x < 4*k) ∧ (jam x = 2*k ↔ x = 4*k) := by
  rw [sticky]
  split <;> omega

/- In [2^63,2^64), binary32 spacing is 2^40 and binary64 spacing
is 2^11. All bin endpoints and midpoints are multiples of four. -/
def roundUp (x mid : Nat) (odd : Bool) : Prop :=
  x > mid ∨ (x = mid ∧ odd = true)

theorem roundChoice (x k : Nat) (odd : Bool) :
    roundUp (jam x) (2*k) odd ↔ roundUp x (4*k) odd := by
  obtain ⟨lt, eq⟩ := midpoint x k
  have gt : jam x > 2*k ↔ x > 4*k := by omega
  unfold roundUp
  rw [gt, eq]

/- Round a natural number to the closest multiple of a spacing,
choosing an even quotient in case of a tie. -/
def nearest (x spacing : Nat) :=
  let q := x / spacing
  let twice := 2 * (x % spacing)
  if twice > spacing ∨ (twice = spacing ∧ q % 2 = 1) then
    (q + 1) * spacing
  else q * spacing

/- In this exponent range halving the input halves both spacings.
The rounded value may be 2^64, which is exactly representable. -/
theorem high32 (x : Nat) (lo : 2^63 ≤ x) (hi : x < 2^64) :
    (2^62 ≤ jam x ∧ jam x < 2^63) ∧
    2 * nearest (jam x) (2^39) = nearest x (2^40) := by
  rw [sticky]
  unfold nearest
  split <;> dsimp <;> split <;> split <;> omega

theorem high64 (x : Nat) (lo : 2^63 ≤ x) (hi : x < 2^64) :
    (2^62 ≤ jam x ∧ jam x < 2^63) ∧
    2 * nearest (jam x) (2^10) = nearest x (2^11) := by
  rw [sticky]
  unfold nearest
  split <;> dsimp <;> split <;> split <;> omega

theorem doubleRounding :
    let x := 2^63 + 2^39 + 1
    nearest (nearest x (2^11)) (2^40) ≠ nearest x (2^40) := by
  decide

end TaskScalars
