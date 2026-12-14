import Init

/- Arithmetic model of the Rune stream renderer. Inputs here are decoded
   header values and integer sample coordinates. We assume the byte order,
   read contract, input validation and the link from Kern to machine code.
   Clip and border identities use exact products at a common scale. -/
namespace Scene

def header (tagged : Bool) : Nat := if tagged then 40 else 12

def atlasBytes (tagged : Bool) (w h : Nat) : Nat :=
  if tagged then w * h else 0

def records (tagged : Bool) (w h : Nat) : Nat :=
  header tagged + atlasBytes tagged w h

def endPos (tagged : Bool) (w h count : Nat) : Nat :=
  records tagged w h + 128 * count

theorem headerWord (tagged : Bool) (i : Nat) (word : i < (if tagged then 10 else 3)) :
    4*i + 4 ≤ header tagged ∧ header tagged ≤ 128 := by
  cases tagged <;> simp [header] at * <;> omega

/- KRS1 and KRI1 cannot be untagged viewport widths. The
   second receive reuses the packet buffer starting at byte zero. -/
theorem tagDistinct (w : Nat) (width : w ≤ 4096) :
    75 + 256*82 + 65536*83 + 16777216*49 = 827544139 ∧
    75 + 256*82 + 65536*73 + 16777216*49 = 826888779 ∧
    w ≠ 827544139 ∧ w ≠ 826888779 := by omega

theorem headerChunk (i : Nat) (valid : i < 10) :
    (i < 3 ∧ 4*i + 4 ≤ 12) ∨
    (3 ≤ i ∧ 4*(i-3) + 4 ≤ 28 ∧ 12 + 4*(i-3) = 4*i) := by omega

theorem clearWord (r g b a : Nat) (red : r < 256) (green : g < 256)
    (blue : b < 256) (alpha : a < 256) :
    let v := r + 256*g + 65536*b + 16777216*a
    v < 2^32 ∧ v % 256 = r ∧ (v/256) % 256 = g ∧
    (v/65536) % 256 = b ∧ v/16777216 = a := by
  dsimp
  omega

theorem recordWord (i : Nat) (word : i < 32) : 4*i + 4 ≤ 128 := by omega

/- The four binary16 widths, offset bytes and final radius word occupy
   disjoint regions following the 28 geometry and color fields. -/
theorem clipFields (i : Nat) (edge : i < 4) :
    28*4 ≤ 112 + 2*i ∧ 113 + 2*i < 120 ∧ 120 + i < 124 ∧ 124 + 4 = 128 := by
  omega

theorem atlasCapacity (w h : Nat) (width : w ≤ 2048) (height : h ≤ 2048) :
    w*h ≤ 4194304 := Nat.mul_le_mul width height

theorem streamSize (tagged : Bool) (w h count : Nat)
    (width : w ≤ 2048) (height : h ≤ 2048) (limit : count ≤ 65536) :
    header tagged ≤ records tagged w h ∧ records tagged w h ≤ endPos tagged w h count ∧
    endPos tagged w h count ≤ 12582952 ∧ endPos tagged w h count < 2^63 := by
  have size := atlasCapacity w h width height
  cases tagged <;> simp [endPos, records, atlasBytes, header] <;> omega

theorem packetAddress (tagged : Bool) (w h count i byte : Nat)
    (valid : i < count) (slot : byte < 128) :
    let pos := endPos tagged w h i + byte
    records tagged w h ≤ pos ∧ pos < endPos tagged w h count ∧
    (pos - records tagged w h) / 128 = i ∧ (pos - records tagged w h) % 128 = byte := by
  dsimp [endPos]
  omega

theorem exactCount (tagged : Bool) (w h count n : Nat) (prefixRead : records tagged w h ≤ n) :
    n = endPos tagged w h count ↔
    (n - records tagged w h) / 128 = count ∧ (n - records tagged w h) % 128 = 0 := by
  unfold endPos
  omega

theorem readProgress (capacity n i got : Nat)
    (fits : n ≤ capacity) (next : i < n) (progress : 0 < got) (shortRead : got ≤ n - i) :
    i + got ≤ n ∧ i + got ≤ capacity ∧ n - (i + got) < n - i := by omega

/- Check signed coordinates before converting them to an unsigned offset.
   An out-of-range tap returns zero even when its flattened index would
   fall in a neighboring row. Each bilinear tap has its own check. -/
def inside (w h : Nat) (x y : Int) : Prop :=
  0 ≤ x ∧ x < w ∧ 0 ≤ y ∧ y < h

instance (w h : Nat) (x y : Int) : Decidable (inside w h x y) := by
  unfold inside
  infer_instance

def address (w : Nat) (x y : Int) : Nat := y.toNat * w + x.toNat

theorem atlasAddress (w h : Nat) (x y : Int) (ok : inside w h x y) :
    address w x y < w*h := by
  unfold inside at ok
  have row : y.toNat < h := by omega
  have next := Nat.mul_le_mul_right w row
  change (y.toNat + 1) * w ≤ h * w at next
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm h w] at next
  unfold address
  omega

theorem atlasFilePosition (w h : Nat) (x y : Int) (ok : inside w h x y)
    (width : w ≤ 2048) (height : h ≤ 2048) :
    let a := address w x y
    a < 4194304 ∧ header true ≤ header true + a ∧ header true + a < records true w h := by
  have index := atlasAddress w h x y ok
  have size := atlasCapacity w h width height
  simp [records, atlasBytes]
  omega

def tap (w h : Nat) (data : Fin (w*h) → UInt8) (x y : Int) : UInt8 :=
  if ok : inside w h x y then data ⟨address w x y, atlasAddress w h x y ok⟩ else 0

theorem transparent (w h : Nat) (data : Fin (w*h) → UInt8) (x y : Int)
    (outside : x < 0 ∨ y < 0 ∨ w ≤ x ∨ h ≤ y) : tap w h data x y = 0 := by
  have miss : ¬inside w h x y := by unfold inside; omega
  simp [tap, miss]

theorem rightHalo (w h : Nat) (data : Fin (w*h) → UInt8) (y : Int) :
    tap w h data w y = 0 ∧ tap w h data w (y+1) = 0 := by
  constructor <;> apply transparent <;> omega

theorem adjacentTexels (w h : Nat) (x y : Int) (ok : inside w h x y) :
    address w (x+1) y = address w x y + 1 ∧ address w x (y+1) = address w x y + w := by
  unfold inside at ok
  have step : (y+1).toNat = y.toNat + 1 := by omega
  unfold address
  rw [step, Nat.add_mul, Nat.one_mul]
  omega

/- Use the smallest binary32 subnormal as one tick. t represents the
   already computed and saturated distance ratio, including the offset
   when applicable. Divide ramp outputs by scale³ to recover coverage. -/
def scale : Int := 2^149
def normalized (v : Int) := 0 ≤ v ∧ v ≤ scale
def clamp (v : Int) : Int := max 0 (min scale v)
def hard (d : Int) : Int := clamp (d + scale/2) * scale * scale
def smooth (t : Int) : Int := t*t*(3*scale - 2*t)

def ramp (d width t : Int) : Int :=
  if width = 0 then hard d
  else if width < 0 then t*scale*scale
  else smooth t

theorem smoothComplement (t : Int) : smooth t + smooth (scale-t) = scale^3 := by
  unfold smooth
  grind

private theorem smoothNonneg (t : Int) (ok : normalized t) : 0 ≤ smooth t := by
  unfold normalized at ok
  exact Int.mul_nonneg (Int.mul_nonneg ok.1 ok.1) (by omega)

theorem smoothBounds (t : Int) (ok : normalized t) : 0 ≤ smooth t ∧ smooth t ≤ scale^3 := by
  have pair := smoothComplement t
  have original := smoothNonneg t ok
  have reverse := smoothNonneg (scale-t) (by unfold normalized at *; omega)
  omega

theorem smoothMonotone (x y : Int) (a : normalized x) (b : normalized y)
    (ordered : x ≤ y) : smooth x ≤ smooth y := by
  have gap := Int.sub_nonneg.mpr ordered
  have xx := Int.mul_nonneg a.1 (Int.sub_nonneg.mpr a.2)
  have yy := Int.mul_nonneg b.1 (Int.sub_nonneg.mpr b.2)
  have xy := Int.mul_nonneg a.1 (Int.sub_nonneg.mpr b.2)
  have yx := Int.mul_nonneg b.1 (Int.sub_nonneg.mpr a.2)
  have nonneg := Int.mul_nonneg gap
    (Int.add_nonneg (Int.add_nonneg xx xx)
      (Int.add_nonneg (Int.add_nonneg yy yy) (Int.add_nonneg xy yx)))
  unfold smooth
  grind

private theorem linearBounds (t : Int) (ok : normalized t) :
    0 ≤ t*scale*scale ∧ t*scale*scale ≤ scale^3 := by
  have pos : 0 ≤ scale := by decide
  have mul := Int.mul_le_mul_of_nonneg_right ok.2 pos
  have upper := Int.mul_le_mul_of_nonneg_right mul pos
  exact ⟨Int.mul_nonneg (Int.mul_nonneg ok.1 pos) pos, Int.le_trans upper (by grind)⟩

theorem hardBounds (d : Int) : 0 ≤ hard d ∧ hard d ≤ scale^3 := by
  apply linearBounds
  unfold normalized clamp scale
  omega

theorem rampBounds (d width t : Int) (ok : normalized t) :
    0 ≤ ramp d width t ∧ ramp d width t ≤ scale^3 := by
  unfold ramp
  split
  · exact hardBounds d
  split
  · exact linearBounds t ok
  · exact smoothBounds t ok

def shifted (d width offset t : Int) : Int :=
  if offset = 0 then ramp d width t
  else if offset ≥ scale then hard d else min (hard d) (ramp d width t)

theorem shiftedBounds (d width offset t : Int) (ok : normalized t) :
    0 ≤ shifted d width offset t ∧ shifted d width offset t ≤ scale^3 ∧
    (offset > 0 → shifted d width offset t ≤ hard d) := by
  have rampOk := rampBounds d width t ok
  have hardOk := hardBounds d
  unfold shifted
  split
  · omega
  split <;> omega

/- The alpha of a premultiplied edge is at most the saturated hide
   fraction when the opacity denominator is in (0,1]. The clip, edge
   and fill terms below are given in units of scale. Ring is the outer
   coverage less the inner one, clamped at zero. -/
def border (edge fill ring under hide : Int) : Int :=
  edge * ring * (scale * scale) + fill * (under * (scale * scale - hide * ring))

theorem ringBounds (outer inner : Int) (a : normalized outer) (b : normalized inner) :
    normalized (max 0 (outer - inner)) := by
  unfold normalized at *
  omega

theorem hideCovers (edge denominator : Int)
    (e : normalized edge) (pos : 0 < denominator) (cap : denominator ≤ scale) :
    edge ≤ clamp (edge * scale / denominator) := by
  have ratio := Int.le_ediv_of_mul_le pos (Int.mul_le_mul_of_nonneg_left cap e.1)
  unfold clamp
  have high := e.2
  omega

theorem premultiplied (edge fill ea fa ring under hide : Int)
    (edgeAlpha : edge ≤ ea) (fillAlpha : fill ≤ fa)
    (r : normalized ring) (u : normalized under) (h : normalized hide) :
    border edge fill ring under hide ≤ border ea fa ring under hide := by
  have p : 0 ≤ scale := by decide
  have top := Int.mul_le_mul h.2 r.2 r.1 p
  exact Int.add_le_add
    (Int.mul_le_mul_of_nonneg_right (Int.mul_le_mul_of_nonneg_right edgeAlpha r.1)
      (Int.mul_nonneg p p))
    (Int.mul_le_mul_of_nonneg_right fillAlpha (Int.mul_nonneg u.1 (Int.sub_nonneg.mpr top)))

theorem borderBounds (edge fill ring under hide : Int)
    (e : normalized edge) (f : normalized fill) (r : normalized ring)
    (u : normalized under) (h : normalized hide) (covered : edge ≤ hide) :
    0 ≤ border edge fill ring under hide ∧
    border edge fill ring under hide ≤ scale^4 := by
  have p : 0 ≤ scale := by decide
  have sq := Int.mul_nonneg p p
  have top := Int.mul_le_mul h.2 r.2 r.1 p
  have rem := Int.sub_nonneg.mpr top
  have edgeTerm := Int.mul_nonneg (Int.mul_nonneg e.1 r.1) sq
  have fillTerm := Int.mul_nonneg f.1 (Int.mul_nonneg u.1 rem)
  have edgeBound := Int.mul_le_mul_of_nonneg_right
    (Int.mul_le_mul_of_nonneg_right covered r.1) sq
  have fillBound := Int.mul_le_mul_of_nonneg_right
    (Int.mul_le_mul f.2 u.2 u.1 p) rem
  unfold border
  refine ⟨Int.add_nonneg edgeTerm fillTerm, ?_⟩
  rw [← Int.mul_assoc fill under]
  have total := Int.add_le_add edgeBound fillBound
  exact Int.le_trans total (by grind)

/- The renderer replays the same group in strips of whole rows. Its
   largest possible pixel offset fits a single plane at every width.
   The final strip may end early. Bounds are exclusive on the right. -/
theorem stripRows (width : Nat) (pos : 0 < width) (cap : width ≤ 4096) :
    0 < 65536 / width ∧ 65536 / width * width ≤ 65536 :=
  ⟨Nat.div_pos (by omega) pos, Nat.div_mul_le_self _ _⟩

theorem stripPixel (w top x y : Nat) (column : x < w) (first : top ≤ y)
    (last : y < top + 65536 / w) :
    top*w ≤ y*w+x ∧ (y*w+x)-top*w < 65536 := by
  have a := Nat.mul_le_mul_right w first
  have b := Nat.mul_le_mul_right w last
  change (y+1)*w ≤ (top+65536/w)*w at b
  rw [Nat.add_mul, Nat.add_mul, Nat.one_mul] at b
  have c := Nat.div_mul_le_self 65536 w
  omega

def planeAddress (plane pixel : Nat) := (plane-1)*1048576 + pixel*16

theorem planeAccess (p i : Nat) (live : 1 ≤ p ∧ p ≤ 16) (valid : i < 65536) :
    (p-1)*1048576 ≤ planeAddress p i ∧ planeAddress p i + 16 ≤ p*1048576 ∧
    p*1048576 ≤ 16777216 := by
  unfold planeAddress
  omega

theorem separatePlanes (p q i j : Nat) (pLive : 1 ≤ p) (nested : p < q)
    (valid : i < 65536) : planeAddress p i + 16 ≤ planeAddress q j := by
  unfold planeAddress
  omega

theorem groupOffset (i count : Nat) (cap : count ≤ 65536) (live : i < count) :
    128*i + 128 ≤ 128*count ∧ 128*count ≤ 8388608 := by omega

end Scene
