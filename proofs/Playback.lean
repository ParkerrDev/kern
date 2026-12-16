import Std

namespace Playback

/- A forward walk visits each decoded frame exactly once. With no samples
   the caller requests the whole animation. Otherwise the mark bit records
   membership, independent of how many times that frame was requested. -/
def selected (n : Nat) (samples : List Nat) : List Nat :=
  (List.range n).filter fun i => samples.isEmpty || samples.contains i

theorem membership (n i : Nat) (samples : List Nat) :
    i ∈ selected n samples ↔ i < n ∧ (samples = [] ∨ i ∈ samples) := by
  simp [selected]

theorem ordered (n : Nat) (samples : List Nat) :
    (selected n samples).Pairwise (· < ·) := by
  exact List.pairwise_lt_range.filter _

theorem unique (n : Nat) (samples : List Nat) :
    (selected n samples).Nodup := by
  exact (List.nodup_range).filter _

theorem indexSpace (n : Nat) (samples : List Nat) :
    (selected n samples).length ≤ n := by
  unfold selected
  exact Nat.le_trans (List.length_filter_le _ _) (Nat.le_of_eq List.length_range)

/- Byte ranges of complete chains are adjacent, even when IDs are sparse. -/
def offset (slot stride : Nat) := slot * stride

theorem separate (i j stride : Nat) (before : i < j) :
    offset i stride + stride ≤ offset j stride := by
  simpa [offset, Nat.succ_mul] using Nat.mul_le_mul_right stride before

theorem guard (i stride cap : Nat) (fits : offset i stride ≤ cap) :
    stride ≤ cap - offset i stride ↔ offset (i+1) stride ≤ cap := by
  unfold offset at *
  rw [Nat.succ_mul]
  omega

theorem within (i count stride cap k : Nat) (valid : i < count)
    (fits : offset count stride ≤ cap) (byte : k < stride) :
    offset i stride + k < cap := by
  have bound := separate i count stride valid
  omega

/- The longest possible reduction from bounded sides uses eleven halvings.
   Continuing to charge for a 1 by 1 level only increases this bound. -/
def space : Nat → Nat → Nat → Nat
  | 0, w, h => 4 * (w * h)
  | n+1, w, h => 4 * (w * h) + space n (max 1 (w/2)) (max 1 (h/2))

theorem halves (n w : Nat) (bound : w ≤ 2^(n+1)) :
    max 1 (w/2) ≤ 2^n := by
  have pos : 0 < (2:Nat)^n := Nat.pow_pos (by decide)
  rw [Nat.pow_succ] at bound
  omega

theorem scratch (n w h : Nat) (x : w ≤ 2^n) (y : h ≤ 2^n) :
    space n w h ≤ space n (2^n) (2^n) := by
  induction n generalizing w h with
  | zero => exact Nat.mul_le_mul_left 4 (Nat.mul_le_mul x y)
  | succ n ih =>
    rw [space, space]
    apply Nat.add_le_add (Nat.mul_le_mul_left 4 (Nat.mul_le_mul x y))
    have pos : 0 < (2:Nat)^n := Nat.pow_pos (by decide)
    have step : max 1 (2^(n+1)/2) = 2^n := by rw [Nat.pow_succ]; omega
    rw [step]
    exact ih _ _ (halves _ _ x) (halves _ _ y)

theorem capacity (w h : Nat) (x : w ≤ 2048) (y : h ≤ 2048) :
    space 11 w h ≤ 22369620 := by
  exact scratch 11 w h x y

/- A compact Paint page holds 512 texels per side. Two reductions
   suffice for any valid image, including narrow strips. -/
theorem page (w : Nat) (x : w ≤ 2048) :
    max 1 (max 1 (w/2) / 2) ≤ 512 := by
  omega

/- The 49-byte prefix includes the unused glyph texel and page sizes.
   The final 128-byte draw record occupies the rest of the packet. -/
theorem packet (w h : Nat) (x : w ≤ 512) (y : h ≤ 512) :
    49 + 4 * (w * h) + 128 ≤ 1048753 := by
  have := Nat.mul_le_mul x y
  omega

/- The cursor starts at byte zero and advances by a complete pixel.
   The fourth byte holds alpha. The KAC1 tag precedes the output. -/
theorem canvasStep (i w h : Nat) (x : w ≤ 1024) (y : h ≤ 1024)
    (live : 4 * i < 4 * (w * h)) :
    4 * i + 3 < 4 * (w * h) ∧ 4 * i + 4 = 4 * (i + 1) ∧
    4 * (i + 1) ≤ 4 * (w * h) ∧ 4 + 4 * (w * h) ≤ 4194308 := by
  have := Nat.mul_le_mul x y
  omega

end Playback
