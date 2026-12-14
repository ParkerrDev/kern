import Init

namespace Layouts

abbrev Word := BitVec 64

/- The compiler rounds both field positions and the final stride. -/
def alignUp (n a : Nat) := ((n + a - 1) / a) * a

def valid (a : Nat) := a = 1 ∨ a = 2 ∨ a = 4 ∨ a = 8

theorem padding (n a : Nat) (h : valid a) :
    n ≤ alignUp n a ∧ alignUp n a < n + a ∧ alignUp n a % a = 0 := by
  rcases h with rfl | rfl | rfl | rfl <;> unfold alignUp <;> omega

theorem least (n a k : Nat) (h : valid a) (lower : n ≤ k) (aligned : k % a = 0) :
    alignUp n a ≤ k := by
  rcases h with rfl | rfl | rfl | rfl <;> unfold alignUp <;> omega

def masked (n a : Word) := (n + a - 1) &&& (-a)

theorem mask (n a : Word) (h : a = 1 ∨ a = 2 ∨ a = 4 ∨ a = 8)
    (cap : n.toNat ≤ 536870912) :
    (masked n a).toNat = alignUp n.toNat a.toNat := by
  unfold masked alignUp
  rcases h with rfl | rfl | rfl | rfl
  · rw [show -(1 : Word) = BitVec.allOnes 64 <<< 0 by decide, ← BitVec.shiftLeft_ushiftRight]
    simp
    omega
  · rw [show -(2 : Word) = BitVec.allOnes 64 <<< 1 by decide, ← BitVec.shiftLeft_ushiftRight]
    simp [Nat.shiftLeft_eq, Nat.shiftRight_eq_div_pow]
    omega
  · rw [show -(4 : Word) = BitVec.allOnes 64 <<< 2 by decide, ← BitVec.shiftLeft_ushiftRight]
    simp [Nat.shiftLeft_eq, Nat.shiftRight_eq_div_pow]
    omega
  · rw [show -(8 : Word) = BitVec.allOnes 64 <<< 3 by decide, ← BitVec.shiftLeft_ushiftRight]
    simp [Nat.shiftLeft_eq, Nat.shiftRight_eq_div_pow]
    omega

/- An earlier record occupies its entire padded size when embedded. -/
theorem embed (outer off size inner width : Nat) (contained : off + size ≤ outer)
    (field : inner + width ≤ size) : off + inner + width ≤ outer := by
  omega

theorem separate (tail a width : Nat) (h : valid a) (w : 0 < width) :
    tail < alignUp tail a + width := by
  have := padding tail a h
  omega

theorem aligned (base stride i off a : Nat) (b : a ∣ base) (s : a ∣ stride) (f : a ∣ off) :
    a ∣ base + i * stride + off :=
  Nat.dvd_add (Nat.dvd_add b (Nat.dvd_mul_left_of_dvd s i)) f

theorem bounded (base stride count i off width : Nat)
    (cap : base + count * stride ≤ 536870912) (index : i < count)
    (field : off + width ≤ stride) :
    base + i * stride + off + width ≤ base + count * stride ∧
    base + i * stride + off + width ≤ 536870912 := by
  have bound := Nat.mul_le_mul_right stride index
  rw [Nat.succ_mul] at bound
  omega

theorem product (count stride : Nat) (n : count ≤ 536870912) (s : stride ≤ 536870912) :
    count * stride < 2^63 := by
  have := Nat.mul_le_mul n s
  omega

/- The linked compiler's x86-64 bytes for layout_pad. Decoding the load,
   LEA, negation and AND as masked is a machine assumption. -/
def routine : List UInt8 :=
  [0x48,0x8b,0x43,0x08,0x48,0x8d,0x44,0x08,0xff,0x48,0xf7,0xd9,0x48,0x21,0xc8,0xc3]

end Layouts
