import Init

/- Rune backdrop blur. The planner supplies two accepted level-zero axes
   and a depth in 1..6. Storage uses integer arithmetic. The filter laws
   describe exact weights before floating-point and half storage rounding. -/
namespace Backdrop

structure Axis where
  size : Nat
  lo : 64 ≤ size
  hi : size ≤ 2048
  aligned : 64 ∣ size

def Axis.atLevel (s : Axis) (m : Nat) := s.size / 2^m

theorem exactAxis (s : Axis) (m : Nat) (hm : m ≤ 6) :
    1 ≤ s.atLevel m ∧ s.atLevel m ≤ 2048 ∧ s.atLevel m * 2^m = s.size := by
  have divides : 2^m ∣ s.size := Nat.dvd_trans (Nat.pow_dvd_pow 2 hm) s.aligned
  have pos : 0 < s.size := Nat.lt_of_lt_of_le (by decide) s.lo
  exact ⟨Nat.div_pos (Nat.le_of_dvd pos divides) (Nat.pow_pos (by decide)),
    Nat.le_trans (Nat.div_le_self _ _) s.hi, Nat.div_mul_cancel divides⟩

theorem halve (s : Axis) (m : Nat) (hm : m < 6) :
    s.atLevel (m+1) * 2 = s.atLevel m := by
  apply Nat.eq_of_mul_eq_mul_right (Nat.pow_pos (by decide : 0 < 2) : 0 < 2^m)
  rw [Nat.mul_assoc, Nat.mul_comm 2, ← Nat.pow_succ,
      (exactAxis s (m+1) hm).2.2, (exactAxis s m (by omega)).2.2]

def area (w h : Axis) (m : Nat) := w.atLevel m * h.atLevel m

theorem quarter (w h : Axis) (m : Nat) (hm : m < 6) :
    area w h (m+1) * 4 = area w h m := by
  unfold area
  rw [← halve w m hm, ← halve h m hm, Nat.mul_mul_mul_comm]

theorem fullBound (w h : Axis) (m : Nat) : area w h m ≤ w.size * h.size :=
  Nat.mul_le_mul (Nat.div_le_self _ _) (Nat.div_le_self _ _)

inductive Span where
  | a | b | c

def base (p : Nat) : Span → Nat
  | .a => 0
  | .b => p
  | .c => p + p/4

def capacity (p : Nat) : Span → Nat
  | .b => p/4
  | _ => p

def down (m : Nat) : Span := if m % 2 = 0 then .a else .b

/- The first up pass reads both final down levels. All later passes use
   only the preceding up result, so they can reuse A. -/
def up (pass : Nat) : Span := if pass % 2 = 0 then .c else .a

theorem downFits (w h : Axis) (m : Nat) (hm : m ≤ 6) :
    area w h m ≤ capacity (w.size * h.size) (down m) := by
  unfold down
  split
  · exact fullBound w h m
  · cases m with
    | zero => contradiction
    | succ k =>
      apply (Nat.le_div_iff_mul_le (by decide : 0 < 4)).mpr
      rw [quarter w h k hm]
      exact fullBound w h k

theorem upFits (w h : Axis) (m pass : Nat) :
    area w h m ≤ capacity (w.size * h.size) (up pass) := by
  unfold up
  split <;> exact fullBound w h m

def separate (p : Nat) (s t : Span) :=
  base p s + capacity p s ≤ base p t ∨ base p t + capacity p t ≤ base p s

theorem separateSpans (p : Nat) (s t : Span) (ne : s ≠ t) : separate p s t := by
  cases s <;> cases t <;> simp [separate, base, capacity] at * <;> omega

theorem downStep (p m : Nat) : separate p (down m) (down (m+1)) := by
  apply separateSpans
  unfold down
  split <;> split <;> simp <;> omega

theorem turn (p n : Nat) (hn : 1 ≤ n) :
    separate p (down (n-1)) (down n) ∧
    separate p (down (n-1)) (up 0) ∧ separate p (down n) (up 0) := by
  have prior := downStep p (n-1)
  rw [Nat.sub_add_cancel hn] at prior
  refine ⟨prior, ?_, ?_⟩ <;> apply separateSpans <;> unfold down <;> split <;> simp [up]

theorem upStep (p pass : Nat) : separate p (up pass) (up (pass+1)) := by
  apply separateSpans
  unfold up
  split <;> split <;> simp <;> omega

theorem storage (w h : Axis) (s : Span) :
    let p := w.size * h.size
    base p s + capacity p s ≤ 9437184 ∧ 8 * (base p s + capacity p s) ≤ 75497472 := by
  have hi := Nat.mul_le_mul w.hi h.hi
  cases s <;> simp only [base, capacity] <;> omega

theorem pixel (width height x y : Nat) (hx : x < width) (hy : y < height) :
    y * width + x < width * height := by
  have row := Nat.mul_le_mul_right width hy
  change (y+1) * width ≤ height * width at row
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm height] at row
  omega

def channel (p : Nat) (s : Span) (i : Nat) (k : Fin 4) :=
  8 * (base p s + i) + 2 * k.val

theorem channelBounds (w h : Axis) (s : Span) (m x y : Nat) (k : Fin 4)
    (fits : area w h m ≤ capacity (w.size * h.size) s)
    (hx : x < w.atLevel m) (hy : y < h.atLevel m) :
    let p := w.size * h.size
    let a := channel p s (y * w.atLevel m + x) k
    8 * base p s ≤ a ∧ a + 2 ≤ 8 * (base p s + capacity p s) ∧
    a + 2 ≤ 75497472 ∧ a % 2 = 0 := by
  have hit := Nat.lt_of_lt_of_le (pixel _ _ x y hx hy) fits
  have bound := (storage w h s).2
  dsimp only [channel]
  omega

theorem noAlias (p : Nat) (s t : Span) (i j : Nat) (k l : Fin 4)
    (sep : separate p s t) (src : i < capacity p s) (dst : j < capacity p t) :
    channel p s i k + 2 ≤ channel p t j l ∨ channel p t j l + 2 ≤ channel p s i k := by
  unfold separate at sep
  unfold channel
  omega

theorem axisSlot (axis : Fin 2) (i : Nat) (tap : Fin 5) (hi : i < 2048) :
    (axis.val * 2048 + i) * 5 + tap.val < 20480 := by omega

def neighbor (size : Nat) (i : Int) := min (size-1) i.toNat

theorem neighbors (size : Nat) (i : Int) (pos : 0 < size) :
    neighbor size i < size ∧ neighbor size (i+1) < size := by
  unfold neighbor
  omega

/- In texel coordinates, x/d lies between the floored region start and
   the rounded-up end. The two-texel apron contains both bilinear reads,
   including when the region touches the texture boundary. -/
theorem apron (size lo hi : Nat) (x d : Int) (den : 0 < d) (inside : lo < size)
    (left : lo * d ≤ x) (right : x ≤ hi * d) :
    let i := (2*x - d) / (2*d)
    lo - 2 ≤ neighbor size i ∧ neighbor size i < min size (hi+2) ∧
    lo - 2 ≤ neighbor size (i+1) ∧ neighbor size (i+1) < min size (hi+2) := by
  have den2 : 0 < 2*d := by omega
  have low : (lo : Int) - 1 ≤ (2*x - d) / (2*d) := by
    apply (Int.le_ediv_iff_mul_le den2).mpr
    rw [Int.sub_mul, Int.one_mul, Int.mul_comm 2 d, ← Int.mul_assoc]
    omega
  have high : (2*x - d) / (2*d) < (hi : Int) + 1 := by
    apply (Int.ediv_lt_iff_lt_mul den2).mpr
    rw [Int.add_mul, Int.one_mul, Int.mul_comm 2 d, ← Int.mul_assoc]
    omega
  dsimp only [neighbor]
  omega

/- Numerators use common denominators 32 and 16 from fs_down and fs_up. -/
def down32 (a b c d e f g h i j k l m : Nat) :=
  4 * (d + e + i + j) + (a + b + g + f) + (b + c + h + g) +
    (f + g + l + k) + (g + h + m + l)

def tent16 (a b c d e f g h i : Nat) :=
  4 * e + 2 * (b + d + f + h) + (a + c + g + i)

theorem constantPreserved (v : Nat) :
    down32 v v v v v v v v v v v v v = 32 * v ∧
    tent16 v v v v v v v v v = 16 * v := by
  unfold down32 tent16
  omega

def mix (fine coarse share total : Nat) := (total - share) * fine + share * coarse

theorem mixRange (fine coarse share total : Nat) (valid : share ≤ total) :
    total * min fine coarse ≤ mix fine coarse share total ∧
    mix fine coarse share total ≤ total * max fine coarse := by
  have weights : total - share + share = total := Nat.sub_add_cancel valid
  unfold mix
  constructor
  · have low := Nat.add_le_add (Nat.mul_le_mul_left (total-share) (Nat.min_le_left fine coarse))
      (Nat.mul_le_mul_left share (Nat.min_le_right fine coarse))
    rwa [← Nat.add_mul, weights] at low
  · have high := Nat.add_le_add (Nat.mul_le_mul_left (total-share) (Nat.le_max_left fine coarse))
      (Nat.mul_le_mul_left share (Nat.le_max_right fine coarse))
    rwa [← Nat.add_mul, weights] at high

theorem fullShare (fine coarse total : Nat) : mix fine coarse total total = total * coarse := by
  simp [mix]

end Backdrop
