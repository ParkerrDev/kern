import Init

/- The startup string is immutable. A byte is zero exactly at the first
   terminator up to that position. Bytes after it are unconstrained. -/
namespace ArgScan

abbrev Bytes := Nat → Nat

def First (s : Bytes) (n : Nat) : Prop :=
  s n = 0 ∧ ∀ i, i < n → s i ≠ 0

def probe (s : Bytes) : Nat → Nat → Option Nat
  | 0, _ => none
  | width + 1, atByte =>
    if s atByte = 0 then some atByte else probe s width (atByte+1)

theorem hit {s : Bytes} {n : Nat} (h : First s n) (w i : Nat)
    (before : i ≤ n) (inside : n < i+w) : probe s w i = some n := by
  induction w generalizing i with
  | zero => omega
  | succ w ih =>
    rw [probe]
    by_cases same : i = n
    · subst i
      rw [ite_eq_left h.1]
    · rw [ite_eq_right (h.2 i (by omega))]
      exact ih (i+1) (by omega) (by omega)

theorem miss {s : Bytes} {n : Nat} (h : First s n) (w i : Nat)
    (outside : i+w ≤ n) : probe s w i = none := by
  induction w generalizing i with
  | zero => rfl
  | succ w ih =>
    rw [probe, ite_eq_right (h.2 i (by omega))]
    exact ih (i+1) (by omega)

section
variable (unaligned : Bool)

-- ARM probes aligned blocks. x86 can start anywhere within the
-- readable page that still leaves room for the entire load.
def width (addr cap i : Nat) :=
  if (unaligned = true ∨ (addr+i)%16 = 0) ∧ (addr+i)%4096 ≤ 4080 ∧ i+16 ≤ cap
  then 16 else 1

theorem bounds (addr cap i : Nat) (live : i ≤ cap) :
    0 < width unaligned addr cap i ∧ i + width unaligned addr cap i ≤ cap+1 := by
  unfold width
  split <;> omega

/- Each vector load is wholly in one 4 KiB region, including the
   last load, where some lanes can lie beyond the first zero. -/
theorem page (addr cap i j : Nat) (lane : j < width unaligned addr cap i) :
    (addr+i+j)/4096 = (addr+i)/4096 := by
  unfold width at lane
  split at lane <;> omega

def scan (s : Bytes) (addr cap : Nat) : Nat → Nat → Option Nat
  | 0, _ => none
  | fuel + 1, i =>
    if i ≤ cap then
      let w := width unaligned addr cap i
      match probe s w i with
      | some n => some n
      | none => scan s addr cap fuel (i+w)
    else none

theorem suffix {s : Bytes} {n : Nat} (h : First s n) (addr cap fuel i : Nat)
    (before : i ≤ n) (enough : cap < i+fuel) :
    scan unaligned s addr cap fuel i = if n ≤ cap then some n else none := by
  induction fuel generalizing i with
  | zero =>
    rw [scan, ite_eq_right (by omega : ¬n ≤ cap)]
  | succ fuel ih =>
    rw [scan]
    by_cases live : i ≤ cap
    · rw [ite_eq_left live]
      dsimp only
      have lim := bounds unaligned addr cap i live
      by_cases found : n < i + width unaligned addr cap i
      · rw [hit h _ _ before found, ite_eq_left (by omega : n ≤ cap)]
      · rw [miss h (width unaligned addr cap i) i (by omega)]
        exact ih _ (by omega) (by omega)
    · rw [ite_eq_right live, ite_eq_right (by omega : ¬n ≤ cap)]

theorem correct {s : Bytes} {n : Nat} (h : First s n) (addr cap : Nat) :
    scan unaligned s addr cap (cap+1) 0 = if n ≤ cap then some n else none :=
  suffix unaligned h addr cap (cap+1) 0 (Nat.zero_le n) (by omega)

def copy (s dst : Bytes) (n : Nat) : Bytes :=
  fun i => if i < n then s i else dst i

def publish (s dst : Bytes) (addr cap : Nat) : Bytes :=
  match scan unaligned s addr cap (cap+1) 0 with
  | some n => copy s dst n
  | none => dst

theorem success {s : Bytes} {n : Nat} (h : First s n) (dst : Bytes)
    (addr cap : Nat) (fits : n ≤ cap) : publish unaligned s dst addr cap = copy s dst n := by
  unfold publish
  rw [correct unaligned h, ite_eq_left fits]

theorem failure {s : Bytes} {n : Nat} (h : First s n) (dst : Bytes)
    (addr cap : Nat) (big : cap < n) : publish unaligned s dst addr cap = dst := by
  unfold publish
  rw [correct unaligned h, ite_eq_right (by omega : ¬n ≤ cap)]

theorem untouched {s : Bytes} {n : Nat} (h : First s n) (dst : Bytes)
    (addr cap i : Nat) (beyond : n ≤ i) : publish unaligned s dst addr cap i = dst i := by
  by_cases fits : n ≤ cap
  · rw [success unaligned h dst addr cap fits, copy, ite_eq_right (by omega : ¬i < n)]
  · rw [failure unaligned h dst addr cap (by omega)]


/- The input to parse64 in arg.i64. An oversized argument never reaches
   the parser. A successful copy exposes exactly the bytes before the
   terminator, even if the destination previously held a longer number.
   This models the input slice, not decimal conversion or machine code. -/
def field (s dst : Bytes) (addr cap : Nat) : Option (List Nat) :=
  match scan unaligned s addr cap (cap+1) 0 with
  | none => none
  | some n => some (List.ofFn fun i : Fin n => publish unaligned s dst addr cap i.val)

theorem field_exact {s : Bytes} {n : Nat} (h : First s n) (dst : Bytes)
    (addr cap : Nat) :
    field unaligned s dst addr cap =
      if n ≤ cap then some (List.ofFn fun i : Fin n => s i.val) else none := by
  unfold field
  rw [correct unaligned h]
  by_cases fits : n ≤ cap
  · rw [ite_eq_left fits, ite_eq_left fits, success unaligned h dst addr cap fits]
    change some (List.ofFn fun i : Fin n => copy s dst n i.val) = _
    apply congrArg some
    apply congrArg List.ofFn
    funext i
    exact ite_eq_left i.isLt
  · rw [ite_eq_right fits, ite_eq_right fits]

end

/- The x86 instruction selects the same doubled address with an
   omitted displacement, except for the reserved base encoding. -/
def address (base value : Nat) (disp : Bool) : Option Nat :=
  if !disp && base % 8 == 5 then none else some ((value + value) % 2^64)

theorem compact (base value : Nat) :
    address base value (decide (base%8 = 5)) = address base value true := by
  unfold address
  by_cases h : base%8 = 5 <;> simp [h]

end ArgScan
