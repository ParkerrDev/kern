import Init

/- One channel of blend_webp in rune/webp/canvas.kn. Inputs are bytes
   fetched at valid positions. This model concerns arithmetic only. -/
namespace Webp

def pinned (v : Nat) : Nat := (((v + 128) >>> 8) + v + 128) >>> 8
def rounded (v : Nat) : Nat := (v + 127) / 255

theorem round255 {v : Nat} (bound : v ≤ 255 * 255) :
    pinned v = rounded v := by
  unfold pinned rounded
  simp only [Nat.shiftRight_eq_div_pow, show 2 ^ 8 = 256 by decide]
  omega

theorem alpha {a d : Nat} (ha : a ≤ 255) (hd : d ≤ 255) :
    let v := d * (255 - a)
    v ≤ 65025 ∧ v + 127 ≤ 65535 ∧ a + rounded v ≤ 255 := by
  have h := Nat.mul_le_mul_right (255 - a) hd
  unfold rounded
  omega

theorem weighted {s t : Nat} (hs : s ≤ 255) (ht : t ≤ 255) (a b : Nat) :
    s * a + t * b ≤ 255 * (a + b) := by
  rw [Nat.mul_add]
  exact Nat.add_le_add (Nat.mul_le_mul_right a hs) (Nat.mul_le_mul_right b ht)

def unit := 16777216

theorem productBounds {n x : Nat} (pos : 0 < n) (byte : n ≤ 255) (hx : x ≤ 255 * n) :
    let scale := unit / n
    0 < scale ∧ scale ≤ unit ∧ x ≤ 65535 ∧ x * scale < 2 ^ 32 ∧
    (x * scale) >>> 24 ≤ 255 := by
  have low := Nat.div_pos (show n ≤ unit by unfold unit; omega) pos
  have high := Nat.div_le_self unit n
  have mulBound : x * (unit / n) ≤ 255 * unit := calc
    _ ≤ 255 * n * (unit / n) := Nat.mul_le_mul_right _ hx
    _ = 255 * (n * (unit / n)) := Nat.mul_assoc _ _ _
    _ ≤ 255 * unit := Nat.mul_le_mul_left _ (Nat.mul_div_le unit n)
  refine ⟨low, high, by omega, Nat.lt_of_le_of_lt mulBound (by decide), ?_⟩
  rw [Nat.shiftRight_eq_div_pow]
  change x * (unit / n) / 16777216 ≤ 255
  unfold unit at *
  omega

/- The truncated reciprocal loses at most one level compared with integer
   division of the same weighted sum by the same rounded output alpha. -/
theorem quantization {n x : Nat} (pos : 0 < n) (byte : n ≤ 255) (hx : x ≤ 255 * n) :
    let y := (x * (unit / n)) >>> 24
    y ≤ x / n ∧ x / n ≤ y + 1 := by
  rw [Nat.shiftRight_eq_div_pow]
  change x * (unit / n) / unit ≤ x / n ∧ x / n ≤ x * (unit / n) / unit + 1
  constructor
  · apply (Nat.le_div_iff_mul_le pos).mpr
    apply Nat.le_of_mul_le_mul_right _ (show 0 < unit by decide)
    calc
      _ = x * (unit / n) / unit * unit * n := Nat.mul_right_comm _ _ _
      _ ≤ x * (unit / n) * n := Nat.mul_le_mul_right n (Nat.div_mul_le_self _ _)
      _ = x * (unit / n * n) := Nat.mul_assoc _ _ _
      _ ≤ x * unit := Nat.mul_le_mul_left x (Nat.div_mul_le_self _ _)
  · have approx : x / n * unit ≤ x * (unit / n) + x := calc
      _ = x / n * (n * (unit / n) + unit % n) := by rw [Nat.div_add_mod]
      _ ≤ x / n * (n * (unit / n) + n) :=
        Nat.mul_le_mul_left _ (Nat.add_le_add_left (Nat.le_of_lt (Nat.mod_lt _ pos)) _)
      _ = x / n * n * (unit / n) + x / n * n := by rw [Nat.mul_add, Nat.mul_assoc]
      _ ≤ x * (unit / n) + x :=
        Nat.add_le_add (Nat.mul_le_mul_right _ (Nat.div_mul_le_self _ _)) (Nat.div_mul_le_self _ _)
    unfold unit at *
    omega

def blend (factor : Nat → Nat) (a d s t : Nat) : Nat × Nat :=
  if a = 0 then (d, t) else
    let b := factor (d * (255 - a))
    let scale := unit / (a + b)
    (a + b, ((s * a + t * b) * scale) >>> 24)

theorem equivalent {a d : Nat} (ha : a ≤ 255) (hd : d ≤ 255) (s t : Nat) :
    blend pinned a d s t = blend rounded a d s t := by
  unfold blend
  rw [round255 (alpha ha hd).1]

theorem blendSafe {a d s t : Nat} (ha : a ≤ 255) (hd : d ≤ 255)
    (hs : s ≤ 255) (ht : t ≤ 255) :
    let output := blend rounded a d s t
    output.1 ≤ 255 ∧ output.2 ≤ 255 := by
  unfold blend
  split
  · exact ⟨hd, ht⟩
  · rename_i active
    have cap := (alpha ha hd).2.2
    have safe := productBounds (by omega) cap (weighted hs ht a _)
    exact ⟨cap, safe.2.2.2.2⟩

end Webp

#print axioms Webp.round255
#print axioms Webp.alpha
#print axioms Webp.weighted
#print axioms Webp.productBounds
#print axioms Webp.quantization
#print axioms Webp.equivalent
#print axioms Webp.blendSafe
