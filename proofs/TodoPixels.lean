import Std

namespace Kern.Todo.Pixels

/- Arithmetic for the canvas reader. The last byte is a sentinel for
   oversized input, even if the stream has more data after it. -/
theorem countBound (bytes count header : Nat) (form : header = 0 ∨ header = 8)
    (lo : 64 ≤ bytes) (hi : bytes ≤ 5592) (cap : count ≤ 93)
    (exactSize : bytes = header + 4 + 60 * count) :
    1 ≤ count ∧ bytes ≤ header + 5584 ∧ bytes < 5593 := by omega

theorem recordBound (count i header : Nat) (form : header = 0 ∨ header = 8)
    (cap : count ≤ 93) (valid : i < count) :
    let p := header + 4 + 60 * i
    p + 28 + 32 ≤ header + 4 + 60 * count ∧ p + 59 < 5592 := by
  dsimp
  omega

/- The loop inspects one more byte after ten digits. A rejected eleventh
   digit is never accumulated. The fixed prefix occupies five bytes. -/
theorem digitBound (offset n d : Nat) (len : offset ≤ 10)
    (partialNumber : n < 1000000000) (digit : d < 10) :
    5 + offset < 32 ∧ n * 10 + d < 10000000000 ∧ n * 10 + d < 2^63 := by omega

theorem quarter (pen : Nat) :
    ((pen + 4) / 8 + 32) / 64 = (pen + 260) / 512 := by omega

theorem advance (pen delta width : Int) (base : 70824 ≤ pen)
    (pair : -1547 ≤ delta ∧ delta ≤ 520) (step : 10829 ≤ width ∧ width ≤ 17199) :
    0 ≤ pen + delta ∧ pen < pen + delta + width ∧
    pen + delta + width ≤ pen + 17719 := by omega

theorem digitQuad (last digit pen start : Nat) (prev : last < 10) (valid : digit < 10)
    (mode : start = 60 ∨ start = 190) :
    10 * last + digit < 100 ∧ start + 4 * digit + ((pen + 260) / 512) % 4 < 230 := by omega

theorem captionSlot (profile title : Nat) (mode : profile ≤ 2) (valid : title < 7) :
    7 * profile + title < 21 := by omega

/- An encoded mask stores the starting sample followed by two five-bit
   dimensions minus one. Both the builder and the proofs use inclusive
   dimensions from 1 to 32. -/
theorem unpack (base w h : Nat) (width : 1 ≤ w ∧ w ≤ 32) (height : 1 ≤ h ∧ h ≤ 32) :
    let m := base * 1024 + (w-1)*32 + (h-1)
    m / 1024 = base ∧ m / 32 % 32 + 1 = w ∧ m % 32 + 1 = h := by
  dsimp
  omega

theorem sample (base w h x y : Nat) (bounds : base + w*h ≤ 38758)
    (col : x < w) (row : y < h) :
    let k := base + w*y + x
    k < 38758 ∧ k / 7 < 5537 ∧ 8 * (k % 7) + 7 < 56 := by
  have full := Nat.mul_le_mul_left w row
  rw [Nat.mul_succ] at full
  dsimp
  omega

theorem chunk (i : Nat) (bound : i < 5537) :
    i / 256 < 22 ∧ i % 256 < 256 ∧
    i - 256 * (i / 256) = i % 256 ∧ (5376 ≤ i → i - 5376 < 161) := by omega

/- Exact bounds after converting a premultiplied source to bytes. The
   residual error of the integer division is strictly below half a step. -/
theorem composite (src dst alpha : Nat) (premul : src ≤ alpha)
    (opacity : alpha ≤ 255) (byte : dst ≤ 255) :
    let numerator := dst * (255 - alpha)
    let tail := (numerator + 127) / 255
    src + tail ≤ 255 ∧ 255 * tail ≤ numerator + 127 ∧
      numerator ≤ 255 * tail + 127 ∧ (alpha = 255 → src + tail = src) := by
  have limited := Nat.mul_le_mul_right (255 - alpha) byte
  dsimp
  refine ⟨by omega, by omega, by omega, ?_⟩
  intro full
  simp [full]

theorem barWidth (p : Nat) (inside : p ≤ 312000) :
    let unit := (p + 500) / 1000
    let double := (2 * p + 500) / 1000
    unit ≤ 312 ∧ double ≤ 624 ∧
    (unit = 0 ∧ double = 1 ↔ 250 ≤ p ∧ p < 500) ∧
    double ≤ 2 * unit + 1 ∧ 2 * unit ≤ double + 1 := by dsimp; omega

/- Even fully offscreen signed coordinates are safe before clipping.
   The same intersection is used for boxes and for individual glyphs. -/
theorem clipped (a extent lo hi limit i : Int)
    (clip : 0 ≤ lo ∧ hi ≤ limit)
    (start : max a lo ≤ i) (stop : i < min (a+extent) hi) :
    0 ≤ i ∧ i < limit ∧ 0 ≤ i-a ∧ i-a < extent := by
  rw [Int.max_def] at start
  rw [Int.min_def] at stop
  split at start <;> split at stop <;> omega

theorem frame (x y : Int) (col : 0 ≤ x ∧ x < 360) (row : 0 ≤ y ∧ y < 240) :
    let atByte := 4 * (360*y + x)
    0 ≤ atByte ∧ atByte + 3 < 345600 := by
  dsimp
  omega

theorem opaqueBackground (p : Nat) (inside : p < 345600) :
    ∃ x y lane : Nat, x < 360 ∧ y < 240 ∧ lane < 4 ∧
      p = 4 * (360*y + x) + lane := by
  exact ⟨p / 4 % 360, p / 1440, p % 4, by omega⟩

theorem doubleFrame (x y : Int) (col : 0 ≤ x ∧ x < 720) (row : 0 ≤ y ∧ y < 480) :
    let atByte := 4 * (720*y + x)
    0 ≤ atByte ∧ atByte + 3 < 1382400 := by
  dsimp
  omega

theorem doubleBackground (p : Nat) (inside : p < 1382400) :
    ∃ x y lane : Nat, x < 720 ∧ y < 480 ∧ lane < 4 ∧
      p = 4 * (720*y + x) + lane := by
  exact ⟨p / 4 % 720, p / 2880, p % 4, by omega⟩

/- clear_frame starts with one four-byte pixel. The source of every
   copy is entirely to the left of its destination, including the last
   partial copy. Propagate the byte-level invariant through one step. -/
theorem clearStep (ready total : Nat) (seed : 4 ≤ ready) (more : ready < total)
    (whole : ready % 4 = 0) (size : total % 4 = 0) :
    let n := min ready (total-ready)
    0 < n ∧ n ≤ ready ∧ ready+n ≤ total ∧ (ready+n) % 4 = 0 ∧
      (ready+n = 2*ready ∨ ready+n = total) := by
  dsimp
  rw [Nat.min_def]
  split <;> omega

theorem clearPrefix (memory pixel : Nat → Nat) (ready n : Nat)
    (source : n ≤ ready) (whole : ready % 4 = 0)
    (prior : ∀ i, i < ready → memory i = pixel (i % 4)) :
    ∀ j, j < ready+n →
      (if j < ready then memory j else memory (j-ready)) = pixel (j % 4) := by
  intro j bound
  split
  next h => exact prior j h
  next h =>
    rw [prior (j-ready) (by omega)]
    congr 1
    omega

def covered (total : Nat) : Nat → Nat
  | 0 => 4
  | k+1 =>
    let prior := covered total k
    prior + min prior (total-prior)

theorem clearCount :
    covered 345600 16 < 345600 ∧ covered 345600 17 = 345600 ∧
    covered 1382400 18 < 1382400 ∧ covered 1382400 19 = 1382400 := by decide

/- A 32-bit command can only describe unit progress if its unsigned
   binary32 encoding lies between positive zero and one. This excludes
   every exponent of 255, including all infinities and NaNs. -/
theorem progressWord (bits : Nat) (cap : bits ≤ 1065353216) :
    bits / 2^31 = 0 ∧ bits / 2^23 ≤ 127 := by omega

theorem pressureIndices (down up tick : Nat) (hold : down ≤ 15) (release : up ≤ 9)
    (valid : tick ≤ down + up) :
    tick ≤ 24 ∧ min 6 (min tick down + (tick - down)) < 7 ∧ tick - down < 10 := by
  omega

theorem barIndices (age frame : Nat) (cap : age ≤ 60) (inside : frame < age) :
    frame+1 < 61 ∧ min age 15 < 16 := by omega

/- The signed fixed-point springs use 10^8 units. Keep a bound on the
   combination velocity + frequency * error as well as both individual
   quantities. That extra constraint rules out large errors and large
   velocities pushing away from the target at the same time. -/
private def between (a x : Int) : Prop := -a ≤ x ∧ x ≤ a

private def motionBounds (rate limit coupled x v : Int) : Prop :=
  between 190000000 x ∧ between limit v ∧ between coupled (rate*x+v)

private theorem truncError (n : Int) :
    between 99999999 (100000000 * n.tdiv 100000000 - n) := by
  unfold between
  by_cases h : n < 0
  · have hq := Int.neg_tdiv n 100000000
    rw [Int.tdiv_eq_ediv_of_nonneg (by omega)] at hq
    omega
  · rw [Int.tdiv_eq_ediv_of_nonneg (by omega)]
    omega

/- Retarget from any clamped position, preserving the old velocity. -/
theorem controlStart (x v : Int) (pos : between 100000000 x) (vel : between 2100000000 v) :
    motionBounds 21 2100000000 4200000000 x v := by
  unfold motionBounds between at *
  omega

theorem textStart (x v : Int) (pos : between 100000000 x) (vel : between 3500000000 v) :
    motionBounds 42 3500000000 7700000000 x v := by
  unfold motionBounds between at *
  omega

/- Every numerator fits in signed 64 bits and the invariant survives
   truncating division toward zero. These are the two branches of phase. -/
theorem controlStep (x v : Int) (h : motionBounds 21 2100000000 4200000000 x v) :
    let p := 95155912*x + 1175578*v
    let q := 45913424*v - 515666127*x
    between (2^63-1) p ∧ between (2^63-1) q ∧
      motionBounds 21 2100000000 4200000000 (p.tdiv 100000000) (q.tdiv 100000000) := by
  have px := truncError (95155912*x + 1175578*v)
  have qv := truncError (45913424*v - 515666127*x)
  dsimp
  unfold motionBounds between at *
  omega

theorem textStep (x v : Int) (h : motionBounds 42 3500000000 7700000000 x v) :
    let p := 84484419*x + 829190*v
    let q := 15018369*v - 1454893565*x
    between (2^63-1) p ∧ between (2^63-1) q ∧
      motionBounds 42 3500000000 7700000000 (p.tdiv 100000000) (q.tdiv 100000000) := by
  have px := truncError (84484419*x + 829190*v)
  have qv := truncError (15018369*v - 1454893565*x)
  dsimp
  unfold motionBounds between at *
  omega

theorem laneProduct (value distance : Nat) (bound : value ≤ 3500000000)
    (theme : distance ≤ 915000) : value * distance < 2^63 :=
  Nat.lt_of_le_of_lt (Nat.mul_le_mul bound theme) (by decide)

/- A moving list carries at most one extra disappearing row. Up to
   seven live rows, focus decoration and chrome fit in the old packet. -/
theorem movingRecords (live chrome focus : Nat) (rows : live ≤ 7)
    (outer : chrome ≤ 7) (keys : focus ≤ 3) :
    4 * (live + 1) + chrome + focus ≤ 93 := by omega

theorem rowTables (age phase density : Nat) (live : 1 ≤ age ∧ age ≤ 40)
    (step : phase ≤ age) (scale : density = 1 ∨ density = 2) :
    phase < 41 ∧ age - 1 < 41 ∧ 6 + density < 41 ∧
    min age 11 < 12 ∧ min age 12 < 13 := by omega

theorem pressBits (value : Nat) (cap : value ≤ 159) (down : value % 16 ≠ 0) :
    1 ≤ value % 16 ∧ value % 16 ≤ 15 ∧ value / 16 ≤ 9 := by omega

/- Pen records store the range of quadratic pieces, an unsigned
   baseline, and a biased quarter-pixel x offset in one word. -/
theorem penFields (start size x y : Nat) (edges : start + size ≤ 1869)
    (length : size ≤ 41) (column : x < 1024) (line : y < 32) :
    let p := (64 * start + size) * 32768 + 1024 * y + x
    p / 2097152 = start ∧ p / 32768 % 64 = size ∧
    p / 1024 % 32 = y ∧ p % 1024 = x ∧ p < 2^32 := by
  dsimp
  omega

theorem movingPens (scale glyph add : Nat) (density : scale = 1 ∨ scale = 2)
    (ordinary : glyph < 70) (pressed : 41 ≤ add ∧ add < 49) :
    70 * (scale - 1) + glyph < 140 ∧
    140 + 8 * (scale - 1) + add - 41 < 156 := by omega

theorem curveAccess (edge coordinate : Nat) (piece : edge < 1869) (key : coordinate < 1293) :
    2 * edge + 1 < 3738 ∧ 3738 + coordinate < 5031 := by omega

/- The builder checks that every edge stays within x = 0..25 and
   y = -6..20 from the pen. The fractional pen adds a boundary pixel. -/
theorem windingCell (x y : Nat) (column : x < 26) (row : y < 28) :
    4 * (y * 26 + x) + 3 < 2912 := by omega

theorem savedStrip (scale x y : Nat) (density : scale = 1 ∨ scale = 2)
    (column : x < 312 * scale) (row : y < 36 * scale + 1) :
    4 * (y * (312 * scale) + x) + 3 < 182208 := by
  rcases density with h | h <;> subst scale <;> omega

theorem stripCopy (scale row : Nat) (density : scale = 1 ∨ scale = 2)
    (line : row < 36 * scale + 1) :
    (row + 1) * (4 * 312 * scale) ≤ 182208 ∧ (4 * 312 * scale) % 8 = 0 := by
  rcases density with h | h <;> subst scale <;> omega

/- The pointer is sampled in 64ths of a device pixel. Both controls
   are contained in the half-open band from 10 to 26 logical points.
   Under a displacement of at most one stride in either direction,
   every live hit in the clip lies in the seven rows we inspect. -/
def inBand (step offset row shift sample : Int) : Prop :=
  let dy := sample - (40 + 40*row - offset)*step - shift
  10*step ≤ dy ∧ dy < 26*step

theorem scanComplete (step offset row shift sample count : Int)
    (scale : step = 64 ∨ step = 128) (scrolled : 0 ≤ offset)
    (live : 0 ≤ row ∧ row < count) (motion : -40*step ≤ shift ∧ shift ≤ 40*step)
    (clip : 40*step ≤ sample ∧ sample < 189*step)
    (hit : inBand step offset row shift sample) :
    let first := max 0 (offset / 40 - 1)
    first ≤ row ∧ row < min count (first + 7) := by
  unfold inBand at hit
  dsimp
  rcases scale with h | h <;> subst step <;> omega

/- Scrolling translates all live rows equally. Deleting an interior
   row offsets only the suffix below it, so the shifts stay ordered. -/
theorem distinctRows (step offset first second a b sample : Int)
    (scale : step = 64 ∨ step = 128) (order : first < second) (shifts : a ≤ b)
    (hit : inBand step offset first a sample) :
    ¬ inBand step offset second b sample := by
  unfold inBand at *
  rcases scale with h | h <;> subst step <;> omega

/- The half-point inset on Remove matters while the row moves. At rest,
   both tests agree with the integer intervals of the scalar task. -/
theorem restingBands (step localY : Int) (scale : step = 64 ∨ step = 128) :
    let center := localY*step + step/2
    (10*step ≤ center ∧ center < 26*step ↔ 10 ≤ localY ∧ localY < 26) ∧
    (21*step/2 ≤ center ∧ center < 51*step/2 ↔ 10 ≤ localY ∧ localY < 25) := by
  dsimp
  rcases scale with h | h <;> subst step <;> omega

end Kern.Todo.Pixels
