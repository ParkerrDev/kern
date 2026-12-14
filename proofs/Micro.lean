import Init

/- Arithmetic used by the KERNMIC1 operations. All byte offsets here
   count from the first byte of the input word, in little-endian order. -/
namespace Micro

abbrev Word := BitVec 64

def reject (a b : Word) : Bool :=
  let r := a+b
  decide (2^63 ≤ ((a ^^^ r) &&& (b ^^^ r)).toNat)

theorem signed_test (a b : Word) : reject a b = a.saddOverflow b := by
  change decide (2^(64-1) ≤ ((a ^^^ (a+b)) &&& (b ^^^ (a+b))).toNat) = _
  rw [← BitVec.msb_eq_decide, BitVec.msb_and, BitVec.msb_xor, BitVec.msb_xor,
    BitVec.saddOverflow_eq]
  cases a.msb <;> cases b.msb <;> cases (a+b).msb <;> rfl

def checked (sum : Word) : List Word → Option Word
  | [] => some sum
  | x :: xs => if reject sum x then none else checked (sum+x) xs

def exactSum (sum : Int) : List Word → Option Int
  | [] => some sum
  | x :: xs =>
    let next := sum+x.toInt
    if next ≥ 2^63 ∨ next < -(2^63) then none else exactSum next xs

theorem every_sum (sum : Word) (data : List Word) :
    (checked sum data).map BitVec.toInt = exactSum sum.toInt data := by
  induction data generalizing sum with
  | nil => rfl
  | cons x xs ih =>
    rw [checked, signed_test, exactSum]
    by_cases h : sum.saddOverflow x = true
    · rw [ite_eq_left h]
      simp only [BitVec.saddOverflow, Bool.or_eq_true, decide_eq_true_eq] at h
      rw [ite_eq_left h]
      rfl
    · rw [ite_eq_right h, ih, BitVec.toInt_add_of_not_saddOverflow h]
      simp only [BitVec.saddOverflow, Bool.or_eq_true, decide_eq_true_eq] at h
      rw [ite_eq_right h]

theorem combine (s a b c d : Word) :
    s+((a+b)+(c+d)) = s+a+b+c+d := by simp only [BitVec.add_assoc]

/- Detect non-decimal bytes. A lane that fails can affect later lanes,
   so the induction continues only after validating the lowest byte. -/
def clear (x mask : Nat) : Prop := x &&& mask = 0

theorem one_bit (x : Nat) : clear x 128 ↔ x%256 < 128 := by
  unfold clear
  have bound : x &&& 128 ≤ 128 := Nat.and_le_right
  have lo : (x &&& 128) % 2^7 = 0 := by
    rw [Nat.and_mod_two_pow]
    exact Nat.and_zero _
  have hi : (x &&& 128) / 2^7 = (x / 128) % 2 := by
    rw [Nat.and_div_two_pow]
    exact Nat.and_one_is_mod _
  omega

theorem split_mask (x mask : Nat) :
    clear x (128 + 256*mask) ↔ x%256 < 128 ∧ clear (x/256) mask := by
  rw [← one_bit]
  unfold clear
  have low : (x &&& (128+256*mask)) % 2^8 = x &&& 128 := by
    rw [Nat.and_mod_two_pow, Nat.add_mul_mod_self_left 128 256]
    have h : x &&& 128 < 2^8 := Nat.and_lt_two_pow x (by decide)
    simpa only [Nat.mod_eq_of_lt h, show 128 % 2^8 = 128 by decide] using
      (Nat.and_mod_two_pow (a:=x) (b:=128) (n:=8)).symm
  have high : (x &&& (128+256*mask)) / 2^8 = x/256 &&& mask := by
    rw [Nat.and_div_two_pow, Nat.add_mul_div_left 128 mask (y:=256) (by decide)]
    simp
  omega

def accepts (value sub add mask : Nat) : Prop :=
  clear (value + sub) mask ∧ clear (value + add) mask

def good (value : Nat) : Prop := 48 ≤ value % 256 ∧ value % 256 ≤ 57

theorem peel (v a b m : Nat) :
    accepts v (208 + 256*a) (70 + 256*b) (128 + 256*m) ↔
    good v ∧ accepts (v/256) (a+1) b m := by
  unfold accepts good
  rw [split_mask, split_mask]
  constructor
  · rintro ⟨⟨lo, rest⟩, ⟨hi, more⟩⟩
    have lo' : (v+(208+256*a))/256 = v/256+(a+1) := by omega
    have hi' : (v+(70+256*b))/256 = v/256+b := by omega
    exact ⟨by omega, lo' ▸ rest, hi' ▸ more⟩
  · rintro ⟨ok, rest, more⟩
    have lo' : (v+(208+256*a))/256 = v/256+(a+1) := by omega
    have hi' : (v+(70+256*b))/256 = v/256+b := by omega
    rw [lo', hi']
    exact ⟨⟨by omega, rest⟩, ⟨by omega, more⟩⟩


def valid : Nat → Nat → Prop
  | 0, _ => True
  | n+1, v => good v ∧ valid n (v/256)

theorem repeat_peel (n v sub add mask : Nat)
    (hs : sub%256 = 208) (ha : add%256 = 70) (hm : mask%256 = 128)
    (tail : accepts (v/256) (sub/256+1) (add/256) (mask/256) ↔ valid n (v/256)) :
    accepts v sub add mask ↔ valid (n+1) v := by
  have h := peel v (sub/256) (add/256) (mask/256)
  rw [show 208+256*(sub/256) = sub by omega, show 70+256*(add/256) = add by omega,
      show 128+256*(mask/256) = mask by omega, tail] at h
  exact h

theorem truncate_mask (x m : Nat) (bound : m < 2^64) :
    (x % 2^64 &&& m) = (x &&& m) := by
  simpa only [Nat.mod_eq_of_lt bound, Nat.mod_eq_of_lt (Nat.and_lt_two_pow x bound)] using
    (Nat.and_mod_two_pow (a:=x) (b:=m) (n:=64)).symm

def flags (v : Word) := ((v - 0x3030303030303030) ||| (v + 0x4646464646464646)) &&& 0x8080808080808080

theorem byte_mask (v m : Word) :
    ((((v - 0x3030303030303030) ||| (v + 0x4646464646464646)) &&& m).toNat = 0) ↔
      accepts v.toNat (2^64 - 0x3030303030303030) 0x4646464646464646 m.toNat := by
  rw [BitVec.toNat_and, BitVec.toNat_or, BitVec.toNat_sub, BitVec.toNat_add,
    Nat.and_or_distrib_right, truncate_mask _ _ m.isLt, truncate_mask _ _ m.isLt,
    Nat.or_eq_zero_iff, Nat.add_comm (2^64 - _)]
  rfl

theorem eight_digits (v : Word) : (flags v).toNat = 0 ↔ valid 8 v.toNat := by
  unfold flags
  rw [byte_mask]
  iterate 8 (apply repeat_peel <;> try decide)
  simp [accepts, clear, valid]

theorem four_digits (v : Word) :
    (flags v &&& 0x80808080).toNat = 0 ↔ valid 4 v.toNat := by
  unfold flags
  rw [BitVec.and_assoc, show (0x8080808080808080 : Word) &&& 0x80808080 = 0x80808080 by decide,
      byte_mask]
  iterate 4 (apply repeat_peel <;> try decide)
  simp [accepts, clear, valid]

theorem stride (x k mask : Nat) (hk : k>0) :
    (x &&& (2^k-1 + 2^(2*k)*mask)) =
      x % 2^k + 2^(2*k) * (x / 2^(2*k) &&& mask) := by
  have le : 2^k-1 < 2^(2*k) := by
    have : 2^k ≤ (2:Nat)^(2*k) := Nat.pow_le_pow_right (by decide) (by omega)
    have : 0 < (2:Nat)^k := Nat.pow_pos (by decide)
    omega
  rw [← Nat.mod_add_div (x &&& _) (2^(2*k)), Nat.and_mod_two_pow,
    Nat.and_div_two_pow, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt le,
    Nat.add_mul_div_left _ _ (by exact Nat.pow_pos (by decide)),
    Nat.div_eq_of_lt le, Nat.zero_add, Nat.and_two_pow_sub_one_eq_mod,
    Nat.mod_mod_of_dvd _ (Nat.pow_dvd_pow _ (show k ≤ 2*k by omega))]

def pairs (x : Word) := ((x*2561) >>> 8) &&& 0x00ff00ff00ff00ff
def groups (x : Word) := ((pairs x * 6553601) >>> 16) &&& 0x0000ffff0000ffff
def packed (x : Word) := (groups x * 42949672960001) >>> 32
def pack4 (r a b c d : Nat) := a + r*(b+r*(c+r*d))
def pack8 (r a b c d e f g h : Nat) := pack4 r a b c d + r^4*pack4 r e f g h
def val4 (a b c d : Nat) := 1000*a+100*b+10*c+d


/- Each multiplication adds a shifted, scaled copy. The odd lanes
   carry the new decimal groups. The even lanes are discarded. -/
theorem keep (x y z m k : Nat) (hx : x<2^k) (hy : y<2^k) (hk : k>0) :
    ((x+2^k*(y+2^k*z)) &&& (2^k-1+2^(2*k)*m)) = x+2^(2*k)*(z &&& m) := by
  have p : 0 < 2^k := Nat.pow_pos (by decide)
  rw [stride _ k m hk, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt hx]
  have h : (x+2^k*(y+2^k*z))/2^(2*k) = z := by
    rw [Nat.two_mul, Nat.pow_add, ← Nat.div_div_eq_div_mul,
      Nat.add_mul_div_left _ _ p, Nat.div_eq_of_lt hx, Nat.zero_add,
      Nat.add_mul_div_left _ _ p, Nat.div_eq_of_lt hy, Nat.zero_add]
  rw [h]

theorem skip (x y k : Nat) (hx : x < 2^k) : (x+2^k*y)/2^k = y := by
  rw [Nat.add_mul_div_left _ _ (Nat.pow_pos (by decide)), Nat.div_eq_of_lt hx, Nat.zero_add]

theorem pair_stage (w : Word) (a b c d e f g h : Fin 10)
    (given : (w).toNat = pack8 256 a b c d e f g h) :
    (pairs w).toNat = pack4 65536 (10*a.val+b) (10*c.val+d) (10*e.val+f) (10*g.val+h) := by
  unfold pairs
  rw [BitVec.toNat_and, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow, BitVec.toNat_mul,
    given, show (2561:Word).toNat = 2561 by decide]
  let product := (a.val + 256*((10*a.val+b.val) + 256*((10*b.val+c.val) + 256*((10*c.val+d.val) + 256*((10*d.val+e.val) + 256*((10*e.val+f.val) + 256*((10*f.val+g.val) + 256*(10*g.val+h.val))))))))
  have mult : (pack8 256 a b c d e f g h) * 2561 = product + 2^64*(10*h.val) := by
    unfold product pack8 pack4
    omega
  have fits : product < 2^64 := by
    unfold product
    omega
  rw [mult, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt fits]
  clear mult given fits
  unfold product
  rw [show (0xff00ff00ff00ff:Word).toNat = 0xff00ff00ff00ff by decide,
      skip _ _ 8 (by omega),
      keep _ _ _ 0xff00ff00ff 8 (by omega) (by omega) (by decide),
      keep _ _ _ 0xff00ff 8 (by omega) (by omega) (by decide),
      keep _ _ _ 0xff 8 (by omega) (by omega) (by decide),
      Nat.and_two_pow_sub_one_eq_mod _ 8, Nat.mod_eq_of_lt (by omega)]
  rfl

theorem group_stage (w : Word) (a b c d e f g h : Fin 10)
    (given : (pairs w).toNat = pack4 65536 (10*a.val+b) (10*c.val+d) (10*e.val+f) (10*g.val+h)) :
    (groups w).toNat = val4 a b c d + 2^32 * val4 e f g h := by
  unfold groups
  rw [BitVec.toNat_and, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow, BitVec.toNat_mul,
    given, show (6553601:Word).toNat = 6553601 by decide]
  let product := ((10*a.val+b.val) + 65536*((100*(10*a.val+b.val)+(10*c.val+d.val)) + 65536*((100*(10*c.val+d.val)+(10*e.val+f.val)) + 65536*(100*(10*e.val+f.val)+(10*g.val+h.val)))))
  have mult : (pack4 65536 (10*a.val+b) (10*c.val+d) (10*e.val+f) (10*g.val+h)) * 6553601 = product + 2^64*(100*(10*g.val+h.val)) := by
    unfold product pack4
    omega
  have fits : product < 2^64 := by
    unfold product
    omega
  rw [mult, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt fits]
  clear mult given fits
  unfold product
  rw [show (0xffff0000ffff:Word).toNat = 0xffff0000ffff by decide,
      skip _ _ 16 (by omega),
      keep _ _ _ 0xffff 16 (by omega) (by omega) (by decide),
      Nat.and_two_pow_sub_one_eq_mod _ 16, Nat.mod_eq_of_lt (by omega)]
  unfold val4
  omega

theorem eight_stage (w : Word) (a b c d e f g h : Fin 10)
    (given : (groups w).toNat = val4 a b c d + 2^32 * val4 e f g h) :
    (packed w).toNat = val4 a b c d * 10000 + val4 e f g h := by
  unfold packed
  rw [BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow, BitVec.toNat_mul,
    given, show (42949672960001:Word).toNat = 42949672960001 by decide]
  let product := ((val4 a b c d) + 4294967296*(10000*(val4 a b c d)+(val4 e f g h)))
  have mult : (val4 a b c d + 2^32 * val4 e f g h) * 42949672960001 = product + 2^64*(10000*(val4 e f g h)) := by
    unfold product val4
    omega
  have fits : product < 2^64 := by
    unfold product val4
    omega
  rw [mult, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt fits]
  clear mult given fits
  unfold product val4
  rw [skip _ _ 32 (by omega)]
  omega

theorem eight_result (w : Word) (a b c d e f g h : Fin 10)
    (given : w.toNat = pack8 256 a b c d e f g h) :
    (packed w).toNat = val4 a b c d * 10000 + val4 e f g h :=
  eight_stage w a b c d e f g h (group_stage w a b c d e f g h
    (pair_stage w a b c d e f g h given))

/- The first four digits may be followed by arbitrary bytes. Only the
   low 32 product bits can affect the first two pairs and the first group. -/
theorem low_mul (x y v : Word) (same : x.toNat % 2^32 = y.toNat % 2^32) :
    (x*v).toNat % 2^32 = (y*v).toNat % 2^32 := by
  have dvd : (2:Nat)^32 ∣ 2^64 := by decide
  rw [BitVec.toNat_mul, BitVec.toNat_mul, Nat.mod_mod_of_dvd _ dvd,
    Nat.mod_mod_of_dvd _ dvd, Nat.mul_mod _ _ (2^32), Nat.mul_mod y.toNat v.toNat _, same]

theorem low_pairs (x y : Word) (same : x.toNat % 2^32 = y.toNat % 2^32) :
    (pairs x).toNat % 2^32 = (pairs y).toNat % 2^32 := by
  have part (w : Word) :
      (pairs w).toNat % 2^32 = ((w*2561).toNat % 2^32 / 2^8 &&& 0xff00ff) := by
    unfold pairs
    rw [BitVec.toNat_and, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow,
        Nat.and_mod_two_pow, show (0xff00ff00ff00ff:Word).toNat % 2^32 = 0xff00ff by decide,
        show (2:Nat)^32 = 2^8 * 2^24 by decide, Nat.mod_mul_right_div_self _ (2^8) (2^24)]
    have fit : 0xff00ff < (2:Nat)^24 := by decide
    have mask (u : Nat) : (u % 2^24 &&& 0xff00ff) = (u &&& 0xff00ff) := by
      simpa only [Nat.mod_eq_of_lt fit, Nat.mod_eq_of_lt (Nat.and_lt_two_pow u fit)] using
        (Nat.and_mod_two_pow (a:=u) (b:=0xff00ff) (n:=24)).symm
    rw [show (2:Nat)^8*2^24 = 2^32 by decide, ← mask (_ % 2^32), Nat.mod_mod_of_dvd _ (by decide : (2:Nat)^24 ∣ 2^32)]
  rw [part, part, low_mul x y _ same]

theorem low_groups (x y : Word) (same : x.toNat % 2^32 = y.toNat % 2^32) :
    (groups x &&& 65535).toNat = (groups y).toNat % 2^16 := by
  have part (w : Word) :
      (groups w).toNat % 2^16 = (pairs w*6553601).toNat % 2^32 / 2^16 := by
    unfold groups
    rw [BitVec.toNat_and, BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow,
      Nat.and_mod_two_pow, show (0xffff0000ffff:Word).toNat % 2^16 = 2^16-1 by decide,
      Nat.and_two_pow_sub_one_eq_mod, Nat.mod_mod, show (2:Nat)^32 = 2^16 * 2^16 by decide, Nat.mod_mul_right_div_self _ (2^16) (2^16)]
  rw [BitVec.toNat_and, show (65535:Word).toNat = 2^16-1 by decide,
    Nat.and_two_pow_sub_one_eq_mod, part, part, low_mul _ _ _ (low_pairs x y same)]

theorem four_result (w : Word) (a b c d : Fin 10)
    (given : w.toNat % 2^32 = pack4 256 a b c d) :
    (groups w &&& 65535).toNat = val4 a b c d := by
  let y := BitVec.ofNat 64 (w.toNat % 2^32)
  have exactY : y.toNat = w.toNat % 2^32 := by
    rw [BitVec.toNat_ofNat, Nat.mod_eq_of_lt (by omega)]
  have pad : y.toNat = pack8 256 a b c d 0 0 0 0 := by rw [exactY,given]; rfl
  have part := pair_stage y a b c d 0 0 0 0 pad
  rw [low_groups w y (by rw [exactY, Nat.mod_mod]), group_stage y a b c d 0 0 0 0 part,
    show val4 (0:Fin 10) (0:Fin 10) (0:Fin 10) (0:Fin 10) = 0 by decide, Nat.mul_zero, Nat.add_zero]
  unfold val4
  exact Nat.mod_eq_of_lt (by omega)

theorem magnitude (acc block : Nat) (p : acc < 10^11) (b : block < 10^8) :
    acc * 100000000 + block < 2^64 := by omega

theorem extent (rows i : Nat) (validRows : rows*16 ≤ 1048576) (inside : i < rows) :
    i*10 + 5 + 8 ≤ 4194304 ∧ i*10 + 5 + 5 ≤ rows*10 := by omega

theorem parse_eight (v : Word) (a b c d e f g h : Fin 10)
    (ascii : v.toNat = 0x3030303030303030 + pack8 256 a b c d e f g h) :
    (packed (v - 0x3030303030303030)).toNat = val4 a b c d * 10000 + val4 e f g h := by
  apply eight_result
  rw [BitVec.toNat_sub, show (0x3030303030303030:Word).toNat = 0x3030303030303030 by decide]
  have bound := v.isLt
  omega

theorem parse_four (v : Word) (a b c d : Fin 10)
    (ascii : v.toNat % 2^32 = 0x30303030 + pack4 256 a b c d) :
    (groups (v - 0x3030303030303030) &&& 65535).toNat = val4 a b c d := by
  apply four_result
  rw [BitVec.toNat_sub, show (0x3030303030303030:Word).toNat = 0x3030303030303030 by decide]
  omega

def result (entry flag : Word) := (((entry >>> 24) &&& 1099511627520) ||| flag).toNat

theorem entry_bytes (entry flag : Word) (small : flag.toNat ≤ 1) :
    result entry flag = flag.toNat + 256 * (entry.toNat / 2^32) := by
  have lo : result entry flag % 2^8 = flag.toNat := by
    unfold result
    rw [BitVec.toNat_or, Nat.or_mod_two_pow, BitVec.toNat_and, Nat.and_mod_two_pow,
      show (1099511627520:Word).toNat % 2^8 = 0 by decide, Nat.and_zero, Nat.zero_or,
      Nat.mod_eq_of_lt (by omega)]
  have hi : result entry flag / 2^8 = entry.toNat / 2^32 := by
    unfold result
    have bound := entry.isLt
    rw [BitVec.toNat_or, Nat.or_div_two_pow, Nat.div_eq_of_lt (show flag.toNat < 2^8 by omega),
        Nat.or_zero, BitVec.toNat_and, Nat.and_div_two_pow,
        show (1099511627520:Word).toNat / 2^8 = 2^32-1 by decide, Nat.and_two_pow_sub_one_eq_mod,
        BitVec.toNat_ushiftRight, Nat.shiftRight_eq_div_pow]
    omega
  omega

end Micro
