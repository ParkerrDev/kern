import Init

/- Integer address bounds for the two Rune Paint storage profiles. The input
   is admitted dimensions, record indices, and linear pool allocations.
   A capture span is the ceiling of the positive distance from its aligned
   origin to its high edge. Floating-point conversion is outside this model. -/
namespace PaintCapacity

inductive Profile where
  | compact | full

def Profile.side : Profile → Nat
  | .compact => 1024
  | .full => 4096

def Profile.atlas : Profile → Nat
  | .compact => 512
  | .full => 2048

def Profile.records : Profile → Nat
  | .compact => 4096
  | .full => 65536

def Profile.pool : Profile → Nat
  | .compact => 262144
  | .full => 1048576

structure Buffers where
  frame : Nat
  glyphs : Nat
  images : Nat
  groupData : Nat
  targets : Nat
  matrices : Nat
  linear : Nat
  pyramid : Nat
  deriving DecidableEq

def buffers (p : Profile) : Buffers :=
  let pixels := p.side * p.side
  let texels := p.atlas * p.atlas
  let area := (p.side / 2) * (p.side / 2)
  ⟨pixels * 4, texels, texels * 4, p.records * 128, p.records * 16,
   p.records * 80, p.pool * 16, 18 * area⟩

def inputLimit (p : Profile) :=
  40 + (buffers p).glyphs + 8 + (buffers p).images + p.records * (128 + 80)

theorem compactBytes :
    buffers .compact =
      ⟨4194304, 262144, 1048576, 524288, 65536, 327680, 4194304, 4718592⟩ ∧
    inputLimit .compact = 2162736 := by decide

theorem fullBytes :
    buffers .full =
      ⟨67108864, 4194304, 16777216, 8388608, 1048576, 5242880, 16777216, 75497472⟩ ∧
    inputLimit .full = 34603056 := by decide

theorem packet (p : Profile) (aw ah iw ih count matrices : Nat)
    (a : aw ≤ p.atlas) (b : ah ≤ p.atlas) (c : iw ≤ p.atlas) (d : ih ≤ p.atlas)
    (n : count ≤ p.records) (m : matrices ≤ count) :
    40 + aw * ah + 8 + 4 * (iw * ih) + 128 * count + 80 * matrices ≤ inputLimit p := by
  have glyphs := Nat.mul_le_mul a b
  have images := Nat.mul_le_mul c d
  dsimp only [inputLimit, buffers]
  omega

theorem record (p : Profile) (index count : Nat) (i : index < count)
    (n : count ≤ p.records) (row : Fin 4) (col : Fin 5) :
    let offset := index * 128
    offset + 128 ≤ (buffers p).groupData ∧
    offset / 8 + 16 ≤ (buffers p).targets ∧
    offset / 128 * 80 + row.val * 20 + col.val * 4 + 4 ≤ (buffers p).matrices := by
  dsimp only [buffers]
  omega

theorem pixel (w h x y : Nat) (hx : x < w) (hy : y < h) :
    y * w + x < w * h := by
  have bound := Nat.mul_le_mul_right w hy
  change (y+1) * w ≤ h * w at bound
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm h] at bound
  omega

theorem workProduct (p : Profile) (w h n : Nat) (hw : w ≤ p.side)
    (hh : h ≤ p.side) (hn : n ≤ p.records) :
    w * h * n < 2^63 := by
  apply Nat.lt_of_le_of_lt (Nat.mul_le_mul (Nat.mul_le_mul hw hh) hn)
  cases p <;> decide

theorem frame (p : Profile) (w h x y : Nat) (hx : x < w) (hy : y < h)
    (hw : w ≤ p.side) (hh : h ≤ p.side) (k : Fin 4) :
    4 * (y * w + x) + k.val < (buffers p).frame := by
  have hit := Nat.lt_of_lt_of_le (pixel w h x y hx hy) (Nat.mul_le_mul hw hh)
  dsimp only [buffers]
  omega

theorem atlases (p : Profile) (w h x y : Nat) (hx : x < w) (hy : y < h)
    (hw : w ≤ p.atlas) (hh : h ≤ p.atlas) (k : Fin 4) :
    y * w + x < (buffers p).glyphs ∧
    4 * (y * w + x) + k.val < (buffers p).images := by
  have hit := Nat.lt_of_lt_of_le (pixel w h x y hx hy) (Nat.mul_le_mul hw hh)
  dsimp only [buffers]
  omega

theorem linear (p : Profile) (base w h x y : Nat) (hx : x < w) (hy : y < h)
    (allocated : base + w * h ≤ p.pool) (k : Fin 4) :
    let start := base * 16 + 16 * (y * w + x)
    base * 16 ≤ start ∧ start + 4 * k.val + 4 ≤ start + 16 ∧
    start + 16 ≤ (buffers p).linear := by
  have hit := pixel w h x y hx hy
  dsimp only [buffers]
  omega

theorem scratch (p : Profile) (base w h rw rh : Nat)
    (allocated : base + w * h + rw * rh ≤ p.pool) :
    base + w * h ≤ p.pool ∧
    base * 16 + 16 * (w * h) ≤ (base + w * h) * 16 ∧
    (base + w * h) * 16 + 16 * (rw * rh) ≤ (buffers p).linear := by
  dsimp only [buffers]
  omega

/- A 128-pixel block in the viewport covers 64 half-resolution texels.
   Rounding is tight and every accepted level can be halved six times. -/
def extent (span : Nat) := ((span + 127) / 128) * 64

theorem rounded (p : Profile) (span : Nat) (pos : 0 < span) (hi : span ≤ p.side) :
    64 ≤ extent span ∧ extent span ≤ p.side / 2 ∧ 64 ∣ extent span ∧
    span ≤ 2 * extent span ∧ 2 * extent span < span + 128 := by
  unfold extent
  cases p <;> simp only [Profile.side] at * <;> omega

theorem compositeSlot (p : Profile) (x y : Nat) (hx : x < p.side) (hy : y < p.side) :
    x < 4096 + y ∧ 4096 + y < 20480 := by
  cases p <;> simp only [Profile.side] at * <;> omega

theorem pyramidArea (p : Profile) (x y : Nat) (hx : 0 < x) (hy : 0 < y)
    (wx : x ≤ p.side) (wy : y ≤ p.side) :
    extent x * extent y ≤ (p.side / 2) * (p.side / 2) :=
  Nat.mul_le_mul (rounded p x hx wx).2.1 (rounded p y hy wy).2.1

/- The schedule in Backdrop.lean uses an odd-level scratch span between
   two full spans. The byte address is the start of a binary16 channel. -/
inductive Span where
  | first | scratch | last

def start (area : Nat) : Span → Nat
  | .first => 0
  | .scratch => area
  | .last => area + area / 4

def capacity (area : Nat) : Span → Nat
  | .scratch => area / 4
  | _ => area

theorem pyramidEndpoint (p : Profile) :
    let area := (p.side / 2) * (p.side / 2)
    (start area .last + capacity area .last) * 8 = (buffers p).pyramid := by
  cases p <;> decide

theorem pyramid (p : Profile) (x y : Nat) (hx : 0 < x) (hy : 0 < y)
    (wx : x ≤ p.side) (wy : y ≤ p.side) (s : Span) (i : Nat) (k : Fin 4)
    (hit : i < capacity (extent x * extent y) s) :
    let area := extent x * extent y
    let addr := 8 * (start area s + i) + 2 * k.val
    8 * start area s ≤ addr ∧ addr + 2 ≤ 8 * (start area s + capacity area s) ∧
    addr + 2 ≤ (buffers p).pyramid := by
  have bound := pyramidArea p x y hx hy wx wy
  cases s <;> simp only [start, capacity, buffers] at * <;> omega

end PaintCapacity
