import Std

/- The bounded reciprocal rule used by w_reciprocal in src/wasm.s.
   Inputs are nonnegative and the divisor is a positive literal.
   The guards below correspond to the two full-width products checked
   before code generation. The conclusion models i64.mul and i64.shr_u
   with a 64-bit word and a shift count reduced modulo 64. -/
namespace WasmDivision

def multiplier (d s : Nat) := 2 ^ s / d + 1
def excess (d s : Nat) := d - 2 ^ s % d

theorem scale {d s : Nat} (positive : 0 < d) :
    multiplier d s * d = 2 ^ s + excess d s := by
  unfold multiplier excess
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm (2 ^ s / d)]
  have := Nat.div_add_mod (2 ^ s) d
  have := Nat.mod_lt (2 ^ s) positive
  omega

theorem quotient {d s hi x : Nat}
    (positive : 0 < d) (shift : s < 64) (bounded : x ≤ hi)
    (rounding : hi * excess d s < 2 ^ s)
    (fits : hi * multiplier d s < 2 ^ 64) :
    (x * multiplier d s % 2 ^ 64) >>> (s % 64) = x / d := by
  have small := Nat.lt_of_le_of_lt (Nat.mul_le_mul_right _ bounded) rounding
  have word := Nat.lt_of_le_of_lt (Nat.mul_le_mul_right _ bounded) fits
  rw [Nat.mod_eq_of_lt word, Nat.mod_eq_of_lt shift, Nat.shiftRight_eq_div_pow]
  apply Nat.div_eq_of_lt_le
  · apply Nat.le_of_mul_le_mul_right _ positive
    calc
      x / d * 2 ^ s * d = x / d * d * 2 ^ s := by ac_rfl
      _ ≤ x * 2 ^ s := Nat.mul_le_mul_right _ (Nat.div_mul_le_self x d)
      _ ≤ x * (2 ^ s + excess d s) := Nat.mul_le_mul_left _ (Nat.le_add_right _ _)
      _ = x * multiplier d s * d := by rw [Nat.mul_assoc, scale positive]
  · apply Nat.lt_of_mul_lt_mul_right (a := d)
    calc
      x * multiplier d s * d = x * 2 ^ s + x * excess d s := by
        rw [Nat.mul_assoc, scale positive, Nat.mul_add]
      _ < x * 2 ^ s + 2 ^ s := Nat.add_lt_add_left small _
      _ = (x + 1) * 2 ^ s := by rw [Nat.add_mul, Nat.one_mul]
      _ ≤ d * (x / d + 1) * 2 ^ s := Nat.mul_le_mul_right _ (Nat.lt_mul_div_succ x positive)
      _ = (x / d + 1) * 2 ^ s * d := by ac_rfl

-- The demo's second squared distance is at most 763² + 848².
example (x : Nat) (h : x ≤ 763^2 + 848^2) :
    (x * 699051 % 2^64) >>> 29 = x / 768 := by
  have proof := quotient (d := 768) (s := 29) (by decide) (by decide) h (by decide) (by decide)
  rw [show multiplier 768 29 = 699051 from by decide, show 29 % 64 = 29 from by decide] at proof
  exact proof

/- Factor out a power of two before the bounded reciprocal. The
   compiler checks the two products using the reduced upper bound. -/
theorem splitQuotient {d s hi x k : Nat}
    (positive : 0 < d) (shift : s < 64) (prefixShift : k < 64) (bounded : x ≤ hi)
    (rounding : (hi >>> k) * excess d s < 2 ^ s)
    (fits : (hi >>> k) * multiplier d s < 2 ^ 64) :
    ((x >>> (k % 64)) * multiplier d s % 2 ^ 64) >>> (s % 64) = x / (2^k * d) := by
  have reduced : x >>> k ≤ hi >>> k := by
    simp only [Nat.shiftRight_eq_div_pow]
    exact Nat.div_le_div_right bounded
  rw [Nat.mod_eq_of_lt prefixShift, quotient positive shift reduced rounding fits,
      Nat.shiftRight_eq_div_pow, Nat.div_div_eq_div_mul]

example (x : Nat) (h : x ≤ 763^2 + 848^2) :
    ((x >>> 8) * 2731 % 2^64) >>> 13 = x / 768 := by
  exact splitQuotient (d := 3) (k := 8) (s := 13)
    (by decide) (by decide) (by decide) h (by decide) (by decide)

/- The cached renderer decodes a candidate d from a multiplier. Check
   the scale identity and both strict bounds again before using it. -/
theorem recover {d s m e : Nat} (scaleEq : m*d = 2^s + e)
    (positive : 0 < e) (small : e < d) :
    multiplier d s = m ∧ excess d s = e := by
  have power := Nat.two_pow_pos s
  have product : (m-1)*d = m*d - d := by rw [Nat.sub_mul, Nat.one_mul]
  have nonzero : m ≠ 0 := by
    intro h
    rw [h, Nat.zero_mul] at scaleEq
    omega
  have div : 2^s / d = m-1 := by
    apply Nat.div_eq_of_lt_le
    · omega
    · rw [Nat.sub_add_cancel (by omega : 1 ≤ m)]
      omega
  have mult : multiplier d s = m := by
    unfold multiplier
    omega
  have exactScale := scale (s := s) (by omega : 0 < d)
  rw [mult] at exactScale
  exact ⟨mult, by omega⟩

def pack (t d b : Nat) := t + (t / d) * (b - d)

theorem carry (x y d b : Nat) (pos : 0 < d) (wide : d ≤ b) :
    (x%d + y%d + (b-d)) / b = (x%d + y%d) / d := by
  have := Nat.mod_lt x pos
  have := Nat.mod_lt y pos
  by_cases h : x%d + y%d < d
  · rw [Nat.div_eq_of_lt h, Nat.div_eq_of_lt (by omega : x%d + y%d + (b-d) < b)]
  · have one : (x%d + y%d) / d = 1 := Nat.div_eq_of_lt_le (by omega) (by omega)
    rw [one]
    exact Nat.div_eq_of_lt_le (by omega) (by omega)

theorem packedSum (x y d b : Nat) (pos : 0 < d) (wide : d ≤ b) :
    (pack x d b + pack y d b + (b-d)) / b = (x+y) / d := by
  have encode (t : Nat) : pack t d b = t%d + (t/d)*b := by
    unfold pack
    rw [Nat.mul_sub]
    have := Nat.div_add_mod t d
    rw [Nat.mul_comm d] at this
    have := Nat.mul_le_mul_left (t/d) wide
    omega
  have raw : x+y = x%d + y%d + (x/d + y/d)*d := by
    rw [Nat.add_mul]
    have hx := Nat.div_add_mod x d
    have hy := Nat.div_add_mod y d
    rw [Nat.mul_comm d] at hx hy
    omega
  rw [encode, encode, show x%d + x/d*b + (y%d + y/d*b) + (b-d) =
      x%d + y%d + (b-d) + (x/d + y/d)*b by
        rw [Nat.add_mul]
        omega,
      raw, Nat.add_mul_div_right _ _ (by omega : 0 < b),
      Nat.add_mul_div_right _ _ pos, carry x y d b pos wide]

/- wr_shift established that each original reciprocal fits a word.
   Before moving a phase, the quotient fits the remaining 32-k bits.
   The separate maskedOffset lemma covers the optional modular offset. -/
theorem cachedQuotient (x y d k : Nat) (pos : 0 < d) (wide : d ≤ 2^k)
    (shift : k < 32) (fits : (x+y)/d < 2^(32-k)) :
    (((pack x d (2^k) % 2^32 + (pack y d (2^k) + (2^k-d)) % 2^32) % 2^32) >>> k)
      = (x+y)/d := by
  have factor : 2^32 = 2^k * 2^(32-k) := by
    rw [← Nat.pow_add, Nat.add_sub_of_le (by omega : k ≤ 32)]
  rw [← Nat.add_mod, ← Nat.add_assoc, Nat.shiftRight_eq_div_pow, factor,
      Nat.mod_mul_right_div_self, packedSum x y d _ pos wide, Nat.mod_eq_of_lt fits]

example (x y : Nat) (h : x+y ≤ 763^2 + 848^2) :
    (((pack x 768 1024 % 2^32 + (pack y 768 1024 + 256) % 2^32) % 2^32) >>> 10)
      = (x+y)/768 := by
  exact cachedQuotient x y 768 10 (by decide) (by decide) (by decide) (by omega)

/- The original paired renderer at 8ada99d stores two indices per
   word. A common right shift brings each one to the low end of its
   own halfword. Coordinates include the optional rotation bias. -/
def fields (x p a n place : Nat) := x % 2^(a+n) + p * 2^place

theorem fieldBits (x p a n place : Nat) (space : a+n ≤ place) (shift : place < 32) :
    ((x &&& (2^(a+n)-1)) ||| ((p <<< place) % 2^32)) = fields x p a n place % 2^32 := by
  have small : x % 2^(a+n) < 2^place :=
    Nat.lt_of_lt_of_le (Nat.mod_lt _ (Nat.two_pow_pos _))
      (Nat.pow_le_pow_right (by decide) space)
  have fits : x % 2^(a+n) < 2^32 :=
    Nat.lt_of_lt_of_le small (Nat.pow_le_pow_right (by decide) (by omega))
  rw [Nat.and_two_pow_sub_one_eq_mod, Nat.or_comm, fields, Nat.add_comm (x % 2^(a+n)) (p * 2^place),
      ← Nat.shiftLeft_eq, Nat.shiftLeft_add_eq_or_of_lt small,
      Nat.or_mod_two_pow, Nat.mod_eq_of_lt fits]

private theorem slice (v s n : Nat) (fits : s+n ≤ 32) :
    ((v % 2^32) / 2^s) % 2^n = v / 2^s % 2^n := by
  rw [← Nat.mod_mul_right_div_self, ← Nat.pow_add, Nat.mod_mod_of_dvd _
    (Nat.pow_dvd_pow 2 fits), Nat.pow_add, Nat.mod_mul_right_div_self]

theorem paired (x y p q a b n place : Nat) (low : a+n ≤ 15)
    (high : b+n ≤ 15) (position : place+b = a+16) :
    let word := ((fields x p a n place % 2^32 + fields y q a n place % 2^32) % 2^32) >>> a
    (word &&& (2^n-1)) = ((x+y) >>> a) % 2^n ∧
    ((word >>> 16) &&& (2^n-1)) = ((p+q) >>> b) % 2^n := by
  have space : 2^(a+n+1) ≤ 2^place :=
    Nat.pow_le_pow_right (by decide) (by omega)
  rw [Nat.pow_succ] at space
  have hx := Nat.mod_lt x (Nat.two_pow_pos (a+n))
  have hy := Nat.mod_lt y (Nat.two_pow_pos (a+n))
  have noCarry : x % 2^(a+n) + y % 2^(a+n) < 2^place := by omega
  dsimp only
  simp only [Nat.and_two_pow_sub_one_eq_mod, Nat.shiftRight_eq_div_pow,
             ← Nat.add_mod, fields]
  rw [show x % 2^(a+n) + p * 2^place + (y % 2^(a+n) + q * 2^place) =
         x % 2^(a+n) + y % 2^(a+n) + (p+q) * 2^place by
         rw [Nat.add_mul]
         omega]
  constructor
  · rw [slice _ _ _ (by omega), ← Nat.mod_mul_right_div_self, ← Nat.pow_add,
        Nat.add_mod, Nat.mod_eq_zero_of_dvd (Nat.dvd_trans
          (Nat.pow_dvd_pow 2 (by omega : a+n ≤ place)) (Nat.dvd_mul_left _ (p+q))),
        Nat.add_zero, Nat.mod_mod, ← Nat.add_mod, Nat.pow_add, Nat.mod_mul_right_div_self]
  · rw [Nat.div_div_eq_div_mul, ← Nat.pow_add, slice _ _ _ (by omega),
        ← position, Nat.pow_add 2 place b, ← Nat.div_div_eq_div_mul,
        Nat.add_mul_div_right _ _ (Nat.two_pow_pos _), Nat.div_eq_of_lt noCarry, Nat.zero_add]

/- Place a k+n bit coordinate at the top of a halfword. The two
   inputs to i16x8.add wrap separately, including when k+n = 16.
   The upper n bits then give the same lookup index as the mask. -/
def alignField (x k n : Nat) := (x <<< (16 - (k+n))) % 2^16

theorem halfwordIndex (x y k n : Nat) (fits : k+n ≤ 16) :
    ((alignField x k n + alignField y k n) % 2^16) >>> (16-n) =
      ((x+y) >>> k) % 2^n := by
  have width : 2^16 = 2^(16-n) * 2^n := by
    rw [← Nat.pow_add, Nat.sub_add_cancel (by omega : n ≤ 16)]
  have shift : 2^(16-n) = 2^k * 2^(16-(k+n)) := by
    rw [← Nat.pow_add, show k + (16-(k+n)) = 16-n by omega]
  unfold alignField
  rw [← Nat.add_mod, Nat.shiftLeft_eq, Nat.shiftLeft_eq, ← Nat.add_mul,
      Nat.shiftRight_eq_div_pow, width, Nat.mod_mul_right_div_self,
      shift, Nat.mul_div_mul_right _ _ (Nat.two_pow_pos _), Nat.shiftRight_eq_div_pow]

/- Model the two i32 shifts, low mask and bitwise OR that assemble
   one word. Neither coordinate needs a spare bit for a carry. -/
def packFields (x p a b n : Nat) :=
  (((x <<< (16-(a+n))) % 2^32) &&& (2^16-1)) ||| ((p <<< (16+(16-(b+n)))) % 2^32)

theorem unpackFields (x p a b n : Nat) (positive : 0 < n) :
    packFields x p a b n % 2^16 = alignField x a n ∧
    packFields x p a b n / 2^16 = alignField p b n := by
  unfold packFields alignField
  rw [fieldBits _ _ 0 16 _ (by omega) (by omega), fields, Nat.zero_add,
      Nat.pow_add 2 16 (16-(b+n)), Nat.mul_comm (2^16), ← Nat.mul_assoc, Nat.shiftLeft_eq p]
  omega

theorem pairedHalfwords (x y p q a b n : Nat) (positive : 0 < n)
    (low : a+n ≤ 16) (high : b+n ≤ 16) :
    let col := packFields x p a b n
    let row := packFields y q a b n
    ((col % 2^16 + row % 2^16) % 2^16) >>> (16-n) = ((x+y) >>> a) % 2^n ∧
    ((col / 2^16 + row / 2^16) % 2^16) >>> (16-n) = ((p+q) >>> b) % 2^n := by
  obtain ⟨cx, cp⟩ := unpackFields x p a b n positive
  obtain ⟨ry, rq⟩ := unpackFields y q a b n positive
  dsimp only
  rw [cx, cp, ry, rq]
  exact ⟨halfwordIndex x y a n low, halfwordIndex p q b n high⟩

theorem rotate (x y a n r : Nat) (fits : a+n ≤ 32) :
    (((x + r*2^a) % 2^32 + y) / 2^a) % 2^n = ((x+y)/2^a % 2^n + r) % 2^n := by
  rw [← slice _ a n fits, Nat.mod_add_mod,
      show x + r*2^a + y = x + y + r*2^a by omega, slice _ _ _ fits,
      Nat.add_mul_div_right _ _ (Nat.two_pow_pos _), Nat.mod_add_mod]

/- The arithmetic shift of a 16-bit lane is floor division of its
   signed representative. For a power-of-two period 2*h, the scale s
   is 2^(16-n), so h*s = 32768. The sign change at the halfway
   point gives exactly the distance to the nearer end of the period. -/
theorem signedDistance (x h s r : Nat) (lane : x < 65536)
    (positive : 0 < s) (half : h*s = 32768) (width : h ≤ 16384) :
    let signed : Int := if x < 32768 then x else (x : Int) - 65536
    let d := (signed / (s : Int)).natAbs
    let v := x / s
    d ≤ 16384 ∧ d = min v (2*h-v) ∧ r-d = r-min v (2*h-v) := by
  have full : 2*h*s = 65536 := by rw [Nat.mul_assoc, half]
  have small : x / s < 2*h := (Nat.div_lt_iff_lt_mul positive).mpr (by omega)
  have first : x / s < h ↔ x < 32768 := by rw [Nat.div_lt_iff_lt_mul positive, half]
  dsimp only
  split
  · rw [← Int.natCast_ediv, Int.natAbs_natCast]
    omega
  · have product : ((2*h : Nat) : Int) * (s : Int) = 65536 := by
      rw [← Int.natCast_mul, full]
      rfl
    rw [← product, Int.sub_mul_ediv_right _ _ (by omega), ← Int.natCast_ediv]
    omega

theorem distanceIndex (x y k n r : Nat) (positive : 0 < n) (bits : n ≤ 15)
    (fits : k+n ≤ 16) :
    let lane : Nat := (alignField x k n + alignField y k n) % 2^16
    let signed : Int := if lane < 32768 then (lane : Int) else (lane : Int) - 65536
    let v := ((x+y) >>> k) % 2^n
    r - (signed / ((2^(16-n) : Nat) : Int)).natAbs = r - min v (2^n-v) := by
  have half : 2^(n-1) * 2^(16-n) = (32768 : Nat) := by
    rw [← Nat.pow_add, show n-1+(16-n) = 15 by omega]
  have short : 2^(n-1) ≤ (16384 : Nat) :=
    Nat.pow_le_pow_right (by decide) (show n-1 ≤ 14 by omega)
  have period : 2 * 2^(n-1) = (2^n : Nat) := by
    rw [Nat.mul_comm, ← Nat.pow_succ, show (n-1).succ = n by omega]
  have index := halfwordIndex x y k n fits
  rw [Nat.shiftRight_eq_div_pow] at index
  have eq := (signedDistance ((alignField x k n + alignField y k n) % 2^16)
    _ _ r (by omega) (Nat.two_pow_pos _) half short).2.2
  rw [period, index] at eq
  exact eq

/- The two radii need not agree. Both heights are in the signed i16
   range, and two maximal products still fit in a signed i32. -/
theorem weightedDistances (a b r s u v : Nat)
    (low : r ≤ 32767) (high : s ≤ 32767) (left : u ≤ 32767) (right : v ≤ 32767) :
    (r-a)*u + (s-b)*v ≤ r*u + s*v ∧ r*u + s*v ≤ 2147483647 := by
  refine ⟨Nat.add_le_add (Nat.mul_le_mul_right _ (Nat.sub_le _ _))
    (Nat.mul_le_mul_right _ (Nat.sub_le _ _)), ?_⟩
  have lo := Nat.mul_le_mul low left
  have hi := Nat.mul_le_mul high right
  omega

def swizzle (r i : Nat) := if i < 16 then min i (2*r-i) else 0

/- Both permitted relaxed swizzles agree at 0..15 and 128..255.
   The other indices may wrap or give zero depending on the host. -/
def relaxedSwizzle (r index : Nat) (wrap : Bool) : Nat :=
  if index < 16 then swizzle r index
  else if index < 128 ∧ wrap then swizzle r (index % 16)
  else 0

theorem smallSwizzle (r index : Nat) (wrap : Bool) (small : index < 16) :
    relaxedSwizzle r (index % 256) wrap = swizzle r index ∧
    relaxedSwizzle r (index / 256) wrap = 0 := by
  rw [Nat.mod_eq_of_lt (by omega : index < 256), Nat.div_eq_of_lt (by omega : index < 256)]
  simp [relaxedSwizzle, small, swizzle]

/- For five index bits, use an arithmetic right shift. Negative values
   produce low bytes 240..255 and high byte 255. The table returns zero
   for both of these, matching the portable lookup at indices 16..31. -/
theorem signedSwizzle (r x : Nat) (wrap : Bool) (lane : x < 65536) :
    let signed : Int := if x < 32768 then x else (x : Int) - 65536
    let shifted := ((signed / 2048) % 65536).toNat
    relaxedSwizzle r (shifted % 256) wrap = swizzle r (x / 2048) ∧
    relaxedSwizzle r (shifted / 256) wrap = 0 := by
  dsimp only
  split
  · have eq : (((x : Int) / 2048) % 65536).toNat = x / 2048 := by omega
    rw [eq]
    exact smallSwizzle r _ wrap (by omega)
  · have zero (b : Nat) (bound : 128 ≤ b) : relaxedSwizzle r b wrap = 0 := by
      rw [relaxedSwizzle, ite_eq_right (by omega), ite_eq_right (by omega)]
    rw [swizzle, ite_eq_right (by omega)]
    constructor <;> apply zero <;> omega

theorem triangle (r v period : Nat) (radius : r ≤ 8) (space : 2*r ≤ period)
    (valid : v < period) :
    swizzle r ((v+r) % period) = r - min v (period-v) := by
  unfold swizzle
  by_cases h : v+r < period
  · rw [Nat.mod_eq_of_lt h]
    split <;> omega
  · rw [Nat.mod_eq_sub_mod (by omega : v+r ≥ period),
        Nat.mod_eq_of_lt (by omega : v+r-period < period)]
    split <;> omega

/- High bytes select zero. The nonnegative weights and both heights
   are signed halfwords and their dot product fits a signed word. -/
theorem weighted (r i j u v : Nat) (radius : r ≤ 8)
    (left : u ≤ 32767) (right : v ≤ 32767) :
    swizzle r 0 = 0 ∧ swizzle r i * u + swizzle r j * v ≤ 2147483647 := by
  have bound (x : Nat) : swizzle r x ≤ 8 := by
    unfold swizzle
    split <;> omega
  have := Nat.mul_le_mul (bound i) left
  have := Nat.mul_le_mul (bound j) right
  exact ⟨by simp [swizzle], by omega⟩

private theorem heightBound (r i : Nat) : swizzle r i ≤ r := by
  unfold swizzle
  split <;> omega

/- The first dot scales both weights. Its result is a word with a
   nonnegative signed low halfword and a zero high halfword. -/
theorem radiusPalette (r s i j u v cap f : Nat) (positive : 0 < r)
    (other : 0 < s) (low : i ≤ r) (high : j ≤ s)
    (fits : max (r*u + s*v) cap * f ≤ 32767) :
    let sum := i * u + j * v
    let dot := i * (u*f) + j * (v*f)
    u*f ≤ 32767 ∧ v*f ≤ 32767 ∧ cap*f ≤ 32767 ∧ dot ≤ 32767 ∧
    dot % 65536 = sum*f ∧ dot / 65536 = 0 := by
  have bound := Nat.le_trans (Nat.mul_le_mul_right f (Nat.le_max_left _ _)) fits
  have capBound := Nat.le_trans (Nat.mul_le_mul_right f (Nat.le_max_right _ _)) fits
  have small := Nat.le_trans (Nat.mul_le_mul_right f
    (Nat.add_le_add (Nat.le_mul_of_pos_left u positive) (Nat.le_mul_of_pos_left v other))) bound
  have inputs := Nat.add_le_add (Nat.mul_le_mul_right u low) (Nat.mul_le_mul_right v high)
  have total := Nat.le_trans (Nat.mul_le_mul_right f inputs) bound
  rw [Nat.add_mul] at small total
  dsimp only
  rw [← Nat.mul_assoc, ← Nat.mul_assoc, Nat.add_mul]
  omega

theorem paletteFields (r i j u v cap f : Nat) (positive : 0 < r)
    (fits : max (r * (u + v)) cap * f ≤ 32767) :
    let sum := swizzle r i * u + swizzle r j * v
    let dot := swizzle r i * (u*f) + swizzle r j * (v*f)
    u*f ≤ 32767 ∧ v*f ≤ 32767 ∧ cap*f ≤ 32767 ∧ dot ≤ 32767 ∧
    dot % 65536 = sum*f ∧ dot / 65536 = 0 := by
  rw [Nat.mul_add] at fits
  exact radiusPalette r r _ _ u v cap f positive positive (heightBound r i) (heightBound r j) fits

/- A signed minimum in the two halfwords clamps the scaled sum
   and inserts -g. Taking the low word models wrapping Wasm arithmetic.
   The two factor identities are over the signed low words of the literals. -/
theorem paletteColor (sum cap f g a b scale base : Int)
    (nonneg : 0 ≤ f) (bias : 0 < g) (slope : scale = f*a) (offset : base = -g*b) :
    (min (sum*f) (cap*f) * a + min 0 (-g) * b) % 4294967296 =
      (base + min sum cap * scale) % 4294967296 := by
  have clamp : min (sum*f) (cap*f) = min sum cap * f := by
    by_cases h : sum ≤ cap
    · have := Int.mul_le_mul_of_nonneg_right h nonneg
      rw [show min sum cap = sum by omega]
      omega
    · have le : cap ≤ sum := by omega
      have := Int.mul_le_mul_of_nonneg_right le nonneg
      rw [show min sum cap = cap by omega]
      omega
  rw [clamp, show min 0 (-g) = -g by omega, slope, offset, Int.mul_assoc, Int.add_comm]

end WasmDivision
