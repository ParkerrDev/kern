import Micro

/- Models the checked regions and the two reduction orders. The caller
   supplies the little-endian words in increasing address order. -/
namespace Slices
open Micro

abbrev Byte := BitVec 8

theorem range_guard (capacity start count : Word) :
    (start.toNat ≤ capacity.toNat ∧ count.toNat ≤ (capacity-start).toNat) ↔
    start.toNat + count.toNat ≤ capacity.toNat := by
  rw [BitVec.toNat_sub]
  have a := start.isLt
  have b := capacity.isLt
  omega

theorem word_width (count : Word) :
    (count &&& 7).toNat = 0 ↔ ∃ n, count.toNat = 8*n := by
  rw [BitVec.toNat_and, show (7 : Word).toNat = 2^3 - 1 by decide,
      Nat.and_two_pow_sub_one_eq_mod]
  constructor
  · intro h
    exact ⟨count.toNat/8, by omega⟩
  · rintro ⟨n,h⟩
    omega

theorem within (capacity start n consumed width lane : Nat)
    (ok : start+n ≤ capacity) (enough : consumed+width ≤ n) (index : lane < width) :
    start+consumed+lane < capacity := by omega

/- The SIMD filters examine four groups of 16 lanes. A lane-wise
   equality mask is all ones exactly when the inputs match. -/
def mask (a b : Byte) : Byte := if a = b then 255 else 0

theorem mask_ok (a b : Byte) : mask a b = BitVec.allOnes 8 ↔ a=b := by
  by_cases eq : a=b
  · simp only [mask, eq, ite_true, iff_true]
    decide
  · simp only [mask, eq, ite_false, iff_false]
    decide

theorem x86_lane (a b c d e f g h : Byte) :
    ((mask a e &&& mask b f) &&& (mask c g &&& mask d h)) = BitVec.allOnes 8 ↔
      (a=e ∧ b=f) ∧ (c=g ∧ d=h) := by
  simp only [BitVec.and_eq_allOnes_iff, mask_ok]

theorem arm_lane (a b c d e f g h : Byte) :
    (((a ^^^ e) ||| (b ^^^ f)) ||| ((c ^^^ g) ||| (d ^^^ h))) = 0#8 ↔
      (a=e ∧ b=f) ∧ (c=g ∧ d=h) := by
  simp only [BitVec.or_eq_zero_iff, BitVec.xor_eq_zero_iff]

theorem all_lanes (x y : List Byte) (left : x.length = 64) (right : y.length = 64)
    (same : ∀ i : Nat, i < 16 →
      ((x[i]? = y[i]? ∧ x[i+16]? = y[i+16]?) ∧
       (x[i+32]? = y[i+32]? ∧ x[i+48]? = y[i+48]?))) : x = y := by
  apply List.ext_getElem (by omega)
  intro i hx hy
  have item : x[i]? = y[i]? := by
    if h : i < 16 then exact (same i h).1.1
    else if k : i < 32 then
      simpa only [Nat.sub_add_cancel (by omega : 16 ≤ i)] using (same (i-16) (by omega)).1.2
    else if m : i < 48 then
      simpa only [Nat.sub_add_cancel (by omega : 32 ≤ i)] using (same (i-32) (by omega)).2.1
    else
      simpa only [Nat.sub_add_cancel (by omega : 48 ≤ i)] using (same (i-48) (by omega)).2.2
  simpa only [List.getElem?_eq_getElem hx, List.getElem?_eq_getElem hy, Option.some.injEq] using item

def lex : List Byte → List Byte → Int
  | [], [] => 0
  | [], _::_ => -1
  | _::_, [] => 1
  | x::xs, y::ys => if x=y then lex xs ys else if x.toNat < y.toNat then -1 else 1

theorem skip_equal (p a b : List Byte) : lex (p++a) (p++b) = lex a b := by
  induction p with
  | nil => rfl
  | cons x xs ih => simp [lex, ih]

theorem first_mismatch (p a b : List Byte) (x y : Byte) (diff : x≠y) :
    lex (p++x::a) (p++y::b) = (if x.toNat < y.toNat then -1 else 1) := by
  rw [skip_equal, lex, ite_eq_right diff]

theorem skip_blocks (x y : List Byte) (k : Nat) (same : x.take k = y.take k) :
    lex (x.drop k) (y.drop k) = lex x y := by
  have h := skip_equal (x.take k) (x.drop k) (y.drop k)
  rw [List.take_append_drop, same, List.take_append_drop] at h
  exact h.symm

/- Each signed block checks the individual additions before proceeding. -/
theorem append_checked (acc : Word) (a b : List Word) :
    checked acc (a++b) = (checked acc a).bind (fun s => checked s b) := by
  induction a generalizing acc with
  | nil => rfl
  | cons x xs ih =>
    simp only [List.cons_append, checked]
    split
    · rfl
    · apply ih

def byFour (acc : Word) : List Word → Option Word
  | a::b::c::d::xs => (checked acc [a,b,c,d]).bind (fun s => byFour s xs)
  | tail => checked acc tail

theorem ordered (acc : Word) (xs : List Word) : byFour acc xs = checked acc xs := by
  match xs with
  | a::b::c::d::tail =>
    rw [byFour, show a::b::c::d::tail = [a,b,c,d]++tail by rfl, append_checked]
    exact congrArg (Option.bind (checked acc [a,b,c,d])) (funext fun s => ordered s tail)
  | [] | [_] | [_,_] | [_,_,_] => rfl

theorem signed_correct (acc : Word) (xs : List Word) :
    (byFour acc xs).map BitVec.toInt = exactSum acc.toInt xs := by
  rw [ordered, every_sum]

/- Four independent pairs of residue lanes. Fold corresponding lanes
   across blocks before doing the horizontal sum. -/
structure Bank where
  a : Word
  b : Word
  c : Word
  d : Word
  e : Word
  f : Word
  g : Word
  h : Word

def total (v : Bank) : Word :=
  ((v.a+v.c)+(v.e+v.g)) + ((v.b+v.d)+(v.f+v.h))

def push (v : Bank) (a b c d e f g h : Word) : Bank :=
  ⟨v.a+a,v.b+b,v.c+c,v.d+d,v.e+e,v.f+f,v.g+g,v.h+h⟩

theorem push_total (v : Bank) (a b c d e f g h : Word) :
    total (push v a b c d e f g h) = total v + a+b+c+d+e+f+g+h := by
  unfold total push
  dsimp
  ac_rfl

def byEight (v : Bank) : List Word → Word
  | a::b::c::d::e::f::g::h::xs => byEight (push v a b c d e f g h) xs
  | tail => tail.foldl (· + ·) (total v)

theorem modular_correct (v : Bank) (xs : List Word) :
    byEight v xs = xs.foldl (· + ·) (total v) := by
  match xs with
  | a::b::c::d::e::f::g::h::tail =>
    rw [byEight, modular_correct _ tail, push_total]
    rfl
  | [] | [_] | [_,_] | [_,_,_] | [_,_,_,_] | [_,_,_,_,_] | [_,_,_,_,_,_] | [_,_,_,_,_,_,_] => rfl

theorem fold_residue (acc : Word) (xs : List Word) :
    (xs.foldl (· + ·) acc).toNat =
      (acc.toNat + (xs.map BitVec.toNat).sum) % 2^64 := by
  induction xs generalizing acc with
  | nil =>
    simp only [List.foldl_nil, List.map_nil, List.sum_nil, Nat.add_zero, Nat.mod_eq_of_lt acc.isLt]
  | cons x xs ih =>
    rw [List.foldl_cons, ih, BitVec.toNat_add, Nat.mod_add_mod, List.map_cons, List.sum_cons, Nat.add_assoc]

theorem zero_seed (xs : List Word) :
    (byEight ⟨0,0,0,0,0,0,0,0⟩ xs).toNat = (xs.map BitVec.toNat).sum % 2^64 := by
  rw [modular_correct, fold_residue, show (total ⟨0,0,0,0,0,0,0,0⟩).toNat = 0 by decide,
    Nat.zero_add]

/- Combine the low and high halves after adding the two 256-bit banks. -/
theorem fold_halves (v : Bank) :
    ((v.a+v.e)+(v.c+v.g)) + ((v.b+v.f)+(v.d+v.h)) = total v := by
  unfold total
  ac_rfl

theorem seeded (pre rest : List Word) :
    (byEight ⟨pre.foldl (· + ·) 0,0,0,0,0,0,0,0⟩ rest).toNat =
      ((pre ++ rest).map BitVec.toNat).sum % 2^64 := by
  rw [modular_correct, ← zero_seed (pre ++ rest), modular_correct, List.foldl_append]
  simp [total]

theorem align_prefix (addr count : Nat) (big : 524288 ≤ count) :
    let k := if addr % 8 = 0 then ((32 - addr % 32) % 32) / 8 else 0
    k ≤ 3 ∧ 8*k + 64 ≤ count ∧ (addr % 8 = 0 → (addr + 8*k) % 32 = 0) := by
  dsimp only
  split <;> omega

theorem group_plan (n : Nat) (valid : n % 8 = 0) :
    n = 128*(n/128) + 64*((n/64)%2) +
      16*((n%64)/16) + 8*((n/8)%2) ∧ n % 64 ≤ 56 := by
  omega

theorem full_group (cursor limit : Nat) : cursor < limit - 63 ↔ cursor + 64 ≤ limit := by
  omega


/- Biasing a signed word puts this interval at the bottom of the unsigned
   range. A single nonzero high bit disqualifies the whole block. -/
theorem biased (x : Word) :
    (x + 4294967296).toNat < 2^33 ↔
    -(2^32) ≤ x.toInt ∧ x.toInt < 2^32 := by
  rw [BitVec.toNat_add, BitVec.toInt_eq_toNat_cond]
  have h := x.isLt
  rw [show (4294967296 : Word).toNat = 4294967296 by decide]
  split <;> omega

theorem highBits (x y : Word) :
    (x ||| y) >>> 33 = 0 ↔ x >>> 33 = 0 ∧ y >>> 33 = 0 := by
  rw [BitVec.ushiftRight_or_distrib]
  exact BitVec.or_eq_zero_iff

theorem smallBlock (acc : Word) (words : List Word) (used : Nat)
    (lo : -(used : Int)*2^32 ≤ acc.toInt) (hi : acc.toInt ≤ (used : Int)*2^32)
    (bound : used + words.length ≤ 2^26)
    (small : ∀ x ∈ words, (x + 4294967296).toNat < 2^33) :
    checked acc words = some (words.foldl (· + ·) acc) := by
  induction words generalizing acc used with
  | nil => rfl
  | cons x xs ih =>
    have hx := (biased x).mp (small x (by simp))
    simp only [List.length_cons] at bound
    have safe : ¬ acc.saddOverflow x = true := by
      simp only [BitVec.saddOverflow, Bool.or_eq_true, decide_eq_true_eq]
      omega
    rw [checked, signed_test, ite_eq_right safe, List.foldl_cons]
    apply ih (acc+x) (used+1)
    · rw [BitVec.toInt_add_of_not_saddOverflow safe]; omega
    · rw [BitVec.toInt_add_of_not_saddOverflow safe]; omega
    · omega
    · exact fun y hy => small y (List.mem_cons_of_mem _ hy)

/- The first mask that differs from the neutral value determines the
   vector number and the complete mask used to locate the byte. -/
private def firstMask (a b c d : BitVec 16) : Nat × BitVec 16 :=
  if a ≠ BitVec.allOnes 16 then (0,a)
  else if b ≠ BitVec.allOnes 16 then (1,b)
  else if c ≠ BitVec.allOnes 16 then (2,c)
  else (3,d)

theorem retained_order (a b c d : BitVec 16) :
    firstMask a (b &&& a) c ((d &&& c) &&& (b &&& a)) = firstMask a b c d := by
  by_cases ha : a = BitVec.allOnes 16
  · by_cases hb : b = BitVec.allOnes 16
    · by_cases hc : c = BitVec.allOnes 16 <;> simp only [firstMask,ha,hb,hc,BitVec.and_allOnes,ne_eq,not_true_eq_false,not_false_eq_true,ite_false,ite_true]
    · simp only [firstMask,ha,hb,BitVec.and_allOnes,ne_eq,not_true_eq_false,not_false_eq_true,ite_false,ite_true]
  · simp only [firstMask,ha,ne_eq,not_false_eq_true,ite_true]

/- Dispatch starts 64 bytes into two verified groups. Rounding the
   next cursor down stays in the second group or at the first new byte.
   The 4 KiB, 8 KiB and 128 KiB comparisons retain their original cuts. -/
theorem second_window (n address : Nat) (eligible : 256 ≤ n) :
    let cursor := 128 - (address+128)%16
    64 + (n-64) = n ∧ 113 ≤ cursor ∧ cursor ≤ 128 ∧ cursor + 64 ≤ n ∧
    (∀ cut : Nat, 64 ≤ cut → (n-64 < cut-64 ↔ n < cut)) := by
  dsimp
  refine ⟨by omega, by omega, by omega, by omega, ?_⟩
  intro cut h
  omega

end Slices
