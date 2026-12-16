import Init

/- Decimal fields. These lemmas model the bytes within the requested
   range, the register lanes after padding and the signed result. -/
namespace Decimal
abbrev Byte := BitVec 8
abbrev Word := BitVec 64
abbrev Digit := Fin 10

theorem length_guard (n : Word) :
    (n-1).toNat ≤ 18 ↔ 1 ≤ n.toNat ∧ n.toNat ≤ 19 := by
  rw [BitVec.toNat_sub]
  have h := n.isLt
  simp only [show (1 : Word).toNat = 1 by decide]
  omega

theorem lane (b : Byte) :
    (b-48).toNat ≤ 9 ↔ 48 ≤ b.toNat ∧ b.toNat ≤ 57 := by
  rw [BitVec.toNat_sub]
  have h := b.isLt
  simp only [show (48 : Byte).toNat = 48 by decide]
  omega

theorem clamp (b : Byte) :
    min (b-48).toNat 9 = (b-48).toNat ↔ 48 ≤ b.toNat ∧ b.toNat ≤ 57 := by
  rw [← lane]
  omega

/- Outside the direct vector widths the scalar loop consumes either
   the entire magnitude or its prefix. Subtract the advanced cursor
   from the saved end to recover the exact remaining width. -/
theorem scalarTail (start n : Nat) (width : 1 ≤ n ∧ n ≤ 19)
    (scalarPath : n < 8 ∨ 16 < n) :
    let count := if n < 8 then n else n-16
    1 ≤ count ∧ count ≤ 7 ∧ start+count ≤ start+n ∧
    (start+n - (start+count) = 0 ↔ n < 8) ∧
    (16 < n → count ≤ 3 ∧ start+n - (start+count) = 16) := by
  dsimp only
  split <;> omega

theorem loads (start n cap : Nat) (fit : start+n ≤ cap) (width : 8 ≤ n ∧ n ≤ 16) :
    start+8 ≤ cap ∧ start ≤ start+n-8 ∧ start+n-8+8 ≤ cap ∧
    (∀ j, j < n → j < 8 ∨ n-8 ≤ j) := by
  refine ⟨by omega,by omega,by omega,?_⟩
  intro j hj
  omega

theorem covered (xs : List Byte) (width : xs.length ≤ 16) (p : Byte → Prop) :
    ((∀ b ∈ xs.take 8, p b) ∧ (∀ b ∈ xs.drop (xs.length-8), p b)) ↔ ∀ b ∈ xs, p b := by
  constructor
  · rintro ⟨front,back⟩ b h
    rw [← List.take_append_drop (xs.length-8) xs, List.mem_append] at h
    rcases h with h | h
    · apply front
      apply List.mem_of_mem_take (i := xs.length-8)
      rw [List.take_take,Nat.min_eq_left (by omega)]
      exact h
    · exact back b h
  · exact fun all => ⟨fun b h => all b (List.mem_of_mem_take h),
                       fun b h => all b (List.mem_of_mem_drop h)⟩

def value : List Digit → Nat
  | [] => 0
  | d::rest => d.val * 10^rest.length + value rest

theorem append (a b : List Digit) :
    value (a++b) = value a * 10^b.length + value b := by
  induction a with
  | nil => simp [value]
  | cons d ds ih =>
    simp only [List.cons_append,value,List.length_append,ih,Nat.pow_add,
               Nat.add_mul,Nat.mul_assoc,Nat.add_assoc]

theorem bound (xs : List Digit) : value xs < 10^xs.length := by
  induction xs with
  | nil => decide
  | cons d ds ih =>
    rw [value,List.length_cons,Nat.pow_succ']
    have h := Nat.mul_le_mul_right (10^ds.length) (show d.val+1 ≤ 10 from d.isLt)
    rw [Nat.add_mul,Nat.one_mul] at h
    omega

theorem magnitude (xs : List Digit) (width : xs.length ≤ 19) : value xs < 2^64 :=
  Nat.lt_of_lt_of_le (bound xs)
    (Nat.le_trans (Nat.pow_le_pow_right (by decide) width) (by decide))

theorem short_field (xs : List Digit) (width : xs.length ≤ 7) : value xs < 2^32 :=
  Nat.lt_of_lt_of_le (bound xs)
    (Nat.le_trans (Nat.pow_le_pow_right (by decide) width) (by decide))

theorem scalar (xs : List Digit) (d : Digit) :
    value (xs++[d]) = (value xs + 4*value xs)*2+d.val := by
  rw [append]
  simp [value]
  omega

def high (xs : List Digit) :=
  List.replicate (16-xs.length) (0 : Digit) ++ (xs.take 8).take (xs.length-8)

def low (xs : List Digit) := xs.drop (xs.length-8)

theorem halves (xs : List Digit) (w : 8 ≤ xs.length ∧ xs.length ≤ 16) :
    (high xs).length = 8 ∧ (low xs).length = 8 ∧
    high xs ++ low xs = List.replicate (16-xs.length) 0 ++ xs := by
  simp only [high,low,List.length_append,List.length_replicate,List.length_take,List.length_drop]
  refine ⟨by omega,by omega,?_⟩
  rw [List.append_assoc,List.take_take,Nat.min_eq_left (by omega),List.take_append_drop]

theorem pad (n : Nat) (xs : List Digit) :
    value (List.replicate n 0 ++ xs) = value xs := by
  induction n with
  | zero => simp
  | succ n ih => simp [List.replicate_succ,value,ih]

def join (x y : Digit) := x.val*10 + y.val
def quad (a b c d : Digit) := join a b * 100 + join c d
def eight (a b c d e f g h : Digit) := quad a b c d * 10000 + quad e f g h

theorem stages (a b c d e f g h : Digit) :
    join a b < 100 ∧ quad a b c d < 10000 ∧ eight a b c d e f g h < 100000000 ∧
    eight a b c d e f g h = value [a,b,c,d,e,f,g,h] := by
  simp [eight,quad,join,value]
  omega

theorem halves_value (xs : List Digit) (w : 8 ≤ xs.length ∧ xs.length ≤ 16) :
    value (high xs)*100000000 + value (low xs) = value xs := by
  have h := congrArg value (halves xs w).2.2
  rw [append,(halves xs w).2.1,pad] at h
  exact h

theorem packed (xs : List Digit) (w : 8 ≤ xs.length ∧ xs.length ≤ 19) :
    let pre := xs.take (xs.length-16)
    let rest := xs.drop (xs.length-16)
    (value pre*100000000 + value (high rest))*100000000 + value (low rest) = value xs := by
  dsimp only
  have len : 8 ≤ (xs.drop (xs.length-16)).length ∧
      (xs.drop (xs.length-16)).length ≤ 16 := by rw [List.length_drop]; omega
  have h := halves_value _ len
  by_cases small : xs.length ≤ 16
  · rw [Nat.sub_eq_zero_of_le small,List.take_zero,List.drop_zero,value,Nat.zero_mul,Nat.zero_add]
    exact halves_value xs ⟨w.1,small⟩
  · have n : (xs.drop (xs.length-16)).length = 16 := by rw [List.length_drop]; omega
    have ok := append (xs.take (xs.length-16)) (xs.drop (xs.length-16))
    rw [List.take_append_drop,n] at ok
    rw [Nat.add_mul,Nat.mul_assoc,Nat.add_assoc,h]
    exact ok.symm

def limit (negative : Bool) := if negative then 2^63 else 2^63-1
def signed (negative : Bool) (n : Nat) : Int := if negative then -↑n else ↑n
def encoded (negative : Bool) (n : Nat) : Word :=
  if negative then -(BitVec.ofNat 64 n) else BitVec.ofNat 64 n

theorem in_range (negative : Bool) (n : Nat) :
    n ≤ limit negative ↔ -(2^63) ≤ signed negative n ∧ signed negative n < 2^63 := by
  cases negative <;> simp [limit,signed] <;> omega

theorem decode (negative : Bool) (n : Nat) (ok : n ≤ limit negative) :
    (encoded negative n).toInt = signed negative n := by
  rw [BitVec.toInt_eq_toNat_cond]
  cases negative <;> simp [encoded,signed,limit,BitVec.toNat_neg,BitVec.toNat_ofNat] at * <;>
    split <;> omega

/- The scalar loop can apply the sign without testing the signed limit. -/
theorem short_decode (negative : Bool) (xs : List Digit) (width : xs.length ≤ 7) :
    (encoded negative (value xs)).toInt = signed negative (value xs) := by
  apply decode
  have := short_field xs width
  cases negative <;> simp [limit] <;> omega

theorem bitcasts (x : Word) :
    BitVec.ofInt 64 x.toInt = x ∧ BitVec.ofNat 64 x.toNat = x :=
  ⟨BitVec.ofInt_toInt,by simp⟩

def ascii (b : Byte) : Option Digit :=
  if h : 48 ≤ b.toNat ∧ b.toNat ≤ 57 then some ⟨b.toNat-48, by omega⟩ else none

def subtract (b : Byte) : Option Digit :=
  if h : (b-48).toNat ≤ 9 then some ⟨(b-48).toNat, by omega⟩ else none

theorem same_digit (b : Byte) : subtract b = ascii b := by
  unfold subtract ascii
  split
  · rename_i h
    rw [dite_eq_left ((lane b).mp h)]
    apply congrArg some
    apply Fin.ext
    have hb := (lane b).mp h
    simp only [BitVec.toNat_sub, show (48 : Byte).toNat = 48 by decide]
    omega
  · rename_i h
    rw [dite_eq_right (mt (lane b).mpr h)]

def convert (xs : List Digit) :=
  if xs.length < 8 then value xs else
    let pre := xs.take (xs.length-16)
    let rest := xs.drop (xs.length-16)
    (value pre*100000000 + value (high rest))*100000000 + value (low rest)

theorem convert_value (xs : List Digit) (w : xs.length ≤ 19) : convert xs = value xs := by
  unfold convert
  split
  · rfl
  · exact packed xs ⟨by omega,w⟩

/- Here the optional sign has already been consumed. Compare the result,
   including the error category, for an arbitrary remaining byte string. -/
def spec (negative : Bool) (bs : List Byte) : Except Nat Int :=
  match bs.mapM ascii with
  | none => .error 22
  | some xs =>
    if xs.length = 0 ∨ 19 < xs.length then .error 22 else
      let z := signed negative (value xs)
      if -(2^63) ≤ z ∧ z < 2^63 then .ok z else .error 75

def parse (negative : Bool) (bs : List Byte) : Except Nat Int :=
  match bs.mapM subtract with
  | none => .error 22
  | some xs =>
    if xs.length = 0 ∨ 19 < xs.length then .error 22 else
      let n := convert xs
      if n ≤ limit negative then .ok (encoded negative n).toInt else .error 75

theorem correct (negative : Bool) (bs : List Byte) :
    parse negative bs = spec negative bs := by
  unfold parse spec
  rw [show subtract = ascii from funext same_digit]
  cases bs.mapM ascii with
  | none => rfl
  | some xs =>
    dsimp only
    split
    · rfl
    · rw [convert_value xs (by omega)]
      split
      · rename_i ok
        rw [ite_eq_left ((in_range negative _).mp ok),decode negative _ ok]
      · rename_i fail
        rw [ite_eq_right (mt (in_range negative _).mpr fail)]

end Decimal
