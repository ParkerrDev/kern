import Decimal

/- Model the checks on each lane, numerical conversion after splitting
   at separators, and publication into a byte buffer. -/
namespace FieldStream

open Decimal

/- Carry the two preceding-lane bits across a block boundary. The
   initial virtual separator and an actual separator obey the same rule. -/
def laneOK (lastSep lastNonDigit sep sign digit : Bool) : Bool :=
  ((sep || sign) == !digit) && !(sign && !lastSep) && !(sep && lastNonDigit)

theorem grammar (lastSep lastNonDigit sep sign digit : Bool)
    (distinct : (sep && sign) = false) :
    laneOK lastSep lastNonDigit sep sign digit =
    (if digit then !(sep || sign) else (sign && lastSep) || (sep && !lastNonDigit)) := by
  cases lastSep <;> cases lastNonDigit <;> cases sep <;> cases sign <;> cases digit <;>
    first | rfl | contradiction

theorem internal_width (left right : Nat) (order : left < right) (endLane : right < 16) :
    right-left-1 ≤ 14 := by omega

theorem has_separator (cursor start stop : Nat) (pending : start ≤ cursor)
    (ends : cursor < stop) (field : stop ≤ start+21) :
    cursor ≤ stop-1 ∧ stop-1 < cursor+32 := by omega

theorem reads (base start cursor lane stop : Nat) (head : base+19 ≤ start)
    (pending : start ≤ cursor+lane) (index : lane < 32) (fits : cursor+32 ≤ stop) :
    base ≤ cursor+lane-19 ∧ cursor+lane-16+16 ≤ stop ∧ cursor+lane < stop := by omega

theorem mask_window (width i : Nat) (w : width ≤ 16) (lane : i < 16) :
    width+i < 32 ∧ (16 ≤ width+i ↔ 16-width ≤ i) := by omega

def padded (xs : List Digit) := List.replicate (16-xs.length) (0 : Digit) ++ xs

theorem aligned (xs : List Digit) (w : xs.length ≤ 16) :
    (padded xs).length = 16 ∧ value (padded xs) = value xs := by
  refine ⟨?_,pad _ _⟩
  simp only [padded,List.length_append,List.length_replicate]
  omega

theorem joined (xs : List Digit) (w : xs.length ≤ 19) :
    let pre := xs.take (xs.length-16)
    let tail := padded (xs.drop (xs.length-16))
    (value pre*100000000 + value (high tail))*100000000 + value (low tail) = value xs := by
  dsimp only
  have rest := aligned (xs.drop (xs.length-16)) (by rw [List.length_drop]; omega)
  have split := halves_value _ (show 8 ≤ (padded (xs.drop (xs.length-16))).length ∧
      (padded (xs.drop (xs.length-16))).length ≤ 16 from ⟨by omega,by omega⟩)
  rw [Nat.add_mul,Nat.mul_assoc,Nat.add_assoc,split,rest.2]
  by_cases small : xs.length ≤ 16
  · rw [Nat.sub_eq_zero_of_le small,List.take_zero,List.drop_zero,value,Nat.zero_mul,Nat.zero_add]
  · have h := append (xs.take (xs.length-16)) (xs.drop (xs.length-16))
    rw [List.take_append_drop, show (xs.drop (xs.length-16)).length = 16 by
      rw [List.length_drop]; omega] at h
    exact h.symm

theorem short_limit (negative : Bool) (xs : List Digit) (w : xs.length ≤ 18) :
    value xs ≤ limit negative := by
  have h := Nat.lt_of_lt_of_le (bound xs) (Nat.pow_le_pow_right (by decide) w)
  cases negative <;> simp [limit] <;> omega

/- The register comparison uses the ASCII bytes in big-endian order.
   For equal widths the first unequal digit decides in both radices. -/
def asciiWord : List Digit → Nat
  | [] => 0
  | d::xs => (d.val+48)*256^xs.length + asciiWord xs

theorem ascii_bound (xs : List Digit) : asciiWord xs < 256^xs.length := by
  induction xs with
  | nil => decide
  | cons d xs ih =>
    rw [asciiWord,List.length_cons,Nat.pow_succ']
    have h := Nat.mul_le_mul_right (256^xs.length) (show d.val+48+1 ≤ 256 by omega)
    rw [Nat.add_mul _ 1,Nat.one_mul] at h
    omega

theorem digit_order (a b m u v : Nat) (hu : u < m) (hv : v < m) :
    a*m+u < b*m+v ↔ a < b ∨ a = b ∧ u < v := by
  rcases Nat.lt_trichotomy a b with h | h | h
  · have lt := Nat.mul_le_mul_right m h
    rw [Nat.succ_mul] at lt
    omega
  · subst b
    omega
  · have gt := Nat.mul_le_mul_right m h
    rw [Nat.succ_mul] at gt
    omega

theorem ascii_order (a b : List Digit) (width : a.length = b.length) :
    asciiWord a < asciiWord b ↔ value a < value b := by
  induction a generalizing b with
  | nil => cases b <;> simp_all [asciiWord,value]
  | cons x xs ih =>
    cases b with
    | nil => simp at width
    | cons y ys =>
      simp only [List.length_cons,Nat.succ.injEq] at width
      have ha := ascii_bound xs
      have hv := bound xs
      rw [width] at ha hv
      rw [asciiWord,asciiWord,value,value,width,digit_order _ _ _ _ _ ha (ascii_bound ys),
          digit_order _ _ _ _ _ hv (bound ys),ih ys width]
      omega

theorem thresholds :
    asciiWord [9,2,2,3,3,7,2,0] = 0x3932323333373230 ∧
    asciiWord [3,6,8,5,4,7,7,5] = 0x3336383534373735 ∧
    asciiWord [8,0,7] = 0x383037 ∧ asciiWord [8,0,8] = 0x383038 := by decide

/- Three comparisons of fixed-width decimal groups suffice for the
   nineteen-digit case. Only the last group depends on the sign. -/
theorem groups (negative : Bool) (a b c : List Digit)
    (wb : b.length = 8) (wc : c.length = 3) :
    value (a++b++c) ≤ limit negative ↔
      value a < 92233720 ∨ value a = 92233720 ∧
      (value b < 36854775 ∨ value b = 36854775 ∧ value c ≤ if negative then 808 else 807) := by
  have hb := bound b
  have hc := bound c
  rw [wb] at hb
  rw [wc] at hc
  rw [append,append,wb,wc]
  cases negative <;> simp [limit] <;> omega

abbrev Field := Bool × List Byte
abbrev Reader := Bool → List Byte → Except Nat Int

def collect (read : Reader) : List Field → Except Nat (List Int)
  | [] => .ok []
  | (negative,bs)::rest =>
    match read negative bs with
    | .error n => .error n
    | .ok z =>
      match collect read rest with
      | .error n => .error n
      | .ok zs => .ok (z::zs)

theorem refines (fs : List Field) : collect parse fs = collect spec fs := by
  rw [show parse = spec from funext fun negative => funext (correct negative)]

theorem first_error (head tail : List Field) (vs : List Int) (n : Nat)
    (h : collect parse head = .ok vs) (bad : collect spec tail = .error n) :
    collect parse (head++tail) = .error n := by
  induction head generalizing vs with
  | nil => rw [List.nil_append,refines,bad]
  | cons f fs ih =>
    obtain ⟨sign,bs⟩ := f
    rw [List.cons_append,collect]
    rw [collect] at h
    cases hp : parse sign bs with
    | error => simp [hp] at h
    | ok z =>
      cases hr : collect parse fs with
      | ok zs => rw [ih zs hr]
      | error => simp [hp,hr] at h

theorem count (fields : List Field) (xs : List Int)
    (ok : collect parse fields = .ok xs) : xs.length = fields.length := by
  induction fields generalizing xs with
  | nil => simp [collect] at ok; simp [← ok]
  | cons f fs ih =>
    obtain ⟨sign,bs⟩ := f
    simp only [collect] at ok
    split at ok
    · contradiction
    · split at ok
      · contradiction
      · rename_i ys hy
        cases ok
        exact congrArg Nat.succ (ih ys hy)

def bytes (z : Int) : List Byte :=
  List.ofFn fun i : Fin 8 => BitVec.ofNat 8 ((BitVec.ofInt 64 z).toNat >>> (8*i.val))

theorem payload (xs : List Int) : (xs.flatMap bytes).length = 8*xs.length := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    rw [List.flatMap_cons,List.length_append,ih,List.length_cons,Nat.mul_succ]
    simp [bytes,Nat.add_comm]

def publish (before : List Byte) (pos : Nat) (fs : List Field) : Except Nat Nat × List Byte :=
  match collect parse fs with
  | .error e => (.error e,before)
  | .ok xs =>
    let stop := pos+8*fs.length
    if stop ≤ before.length then
      (.ok stop,before.take pos ++ xs.flatMap bytes ++ before.drop stop)
    else (.error 28,before)

theorem atomic (before : List Byte) (pos e : Nat) (fs : List Field)
    (failure : (publish before pos fs).1 = .error e) : (publish before pos fs).2 = before := by
  cases h : collect parse fs with
  | error => simp [publish,h]
  | ok xs =>
    by_cases fits : pos + 8 * fs.length ≤ before.length
    · simp [publish,h,fits] at failure
    · simp [publish,h,fits]

theorem success (before : List Byte) (pos : Nat) (fs : List Field) (xs : List Int)
    (parsed : collect spec fs = .ok xs) (room : pos+8*fs.length ≤ before.length) :
    publish before pos fs = (.ok (pos+8*fs.length),
        before.take pos ++ xs.flatMap bytes ++ before.drop (pos+8*fs.length)) ∧
    (publish before pos fs).2.length = before.length := by
  have ok := (refines fs).trans parsed
  have size := count fs xs ok
  simp only [publish,ok,ite_eq_left room,List.length_append,List.length_take,
    List.length_drop,payload,size,true_and]
  omega

end FieldStream
