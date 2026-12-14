import Map32

/- Bounds, field encoding and ordered updates for strided records. -/
namespace MapRows
open Probing Map32

theorem field_bound (i len : Nat) : i < len - 3 ↔ i + 4 ≤ len := by omega

theorem zero_extended (x : Int) : x % 4294967296 = x ↔ 0 ≤ x ∧ x < 4294967296 := by
  omega

def little (a b c d : Nat) := a + 256*(b + 256*(c + 256*d))

theorem decode {a b c d : Nat} (ha : a < 256) (hb : b < 256) (hc : c < 256) (hd : d < 256) :
    let w := little a b c d
    w < 2^32 ∧ w % 256 = a ∧ w / 256 % 256 = b ∧ w / 65536 % 256 = c ∧
    w / 16777216 = d := by
  simp only [little]
  omega

theorem encode {w : Nat} (h : w < 2^32) :
    little (w%256) (w/256%256) (w/65536%256) (w/16777216%256) = w := by
  unfold little
  omega

/- After rejecting negative arguments, the native guard checks space for
   one whole record before subtracting eight. An empty batch can start at
   the end and never evaluates the last-offset product. -/
def Range (len start count stride : Nat) :=
  start ≤ len ∧ 8 ≤ stride ∧ (count = 0 ∨ start + (count-1)*stride + 8 ≤ len)

instance (len start count stride : Nat) : Decidable (Range len start count stride) := by
  unfold Range
  infer_instance

variable {len start count stride : Nat}

theorem host_guard (cap : len < 2^63) :
    Range len start count stride ↔
      start ≤ len ∧ 8 ≤ stride ∧ (count = 0 ∨
        8 ≤ len-start ∧ (count-1)*stride < 2^63 ∧ (count-1)*stride ≤ len-start-8) := by
  unfold Range
  omega

theorem arm_guard (cap : len < 2^63) :
    Range len start count stride ↔
      start ≤ len ∧ 8 ≤ stride ∧ (count = 0 ∨
        8 ≤ len-start ∧ (count-1)*stride / 2^64 = 0 ∧
        (count-1)*stride % 2^64 ≤ len-start-8) := by
  unfold Range
  omega

theorem readable (valid : Range len start count stride) (j : Nat) (h : j < count) :
    start + j*stride + 8 ≤ len := by
  have le := Nat.mul_le_mul_right stride (show j ≤ count-1 by omega)
  unfold Range at valid
  omega

theorem advance (valid : Range len start count stride) {j : Nat} (h : j+1 < count) :
    start + j*stride < start + (count-1)*stride ∧
    start + j*stride + stride = start + (j+1)*stride := by
  have pos := valid.2.1
  have lt := Nat.mul_le_mul_right stride (show j+1 ≤ count-1 by omega)
  rw [Nat.succ_mul] at lt ⊢
  omega

structure State where
  t : Table
  tag : Nat
  size : Nat

def Valid (cap : Nat) (s : State) (f : Spec) :=
  Models cap s.t f ∧ Located cap s.t ∧ Tagged s.t s.tag ∧
  Inactive s.t cap ∧ Fits s.t ∧ s.size = used s.t cap

def slot (cap : Nat) (s : State) (k : Nat) := seek cap (packed ∘ s.t) s.tag k

def commit (s : State) (i k v : Nat) : State :=
  ⟨write s.t i k v, retag s.tag i k,
   s.size + if vacant (packed ∘ s.t) s.tag i then 1 else 0⟩

/- The suffix records the first rejected pair and everything after it. -/
def run (cap : Nat) (s : State) : List Entry → State × List Entry
  | [] => (s,[])
  | (k,v)::xs =>
    match slot cap s k with
    | none => (s,(k,v)::xs)
    | some i => run cap (commit s i k v) xs

def applyRows (f : Spec) (xs : List Entry) :=
  xs.foldl (fun g row => put g row.1 row.2) f

def Stopped (cap : Nat) (s : State) (f : Spec) : List Entry → Prop
  | [] => True
  | (k,_)::_ => s.size = cap ∧ f k = none

variable {cap i k v : Nat} {s : State} {f : Spec}

theorem step (valid : Valid cap s f) (key : k < 2^32) (value : v < 2^32)
    (hit : slot cap s k = some i) :
    Valid cap (commit s i k v) (put f k v) := by
  obtain ⟨m,l,t,a,b,c⟩ := valid
  have size := (store m l t a b key value hit).2
  unfold slot at hit
  rw [same_route t b] at hit
  obtain ⟨m',l',t',a',_⟩ := Map32.insert (v:=v) m l t a hit
  exact ⟨m',l',t',a',stays_fit b key value,by simp only [commit,c,size]⟩

theorem batch (xs : List Entry) (valid : Valid cap s f)
    (fits : ∀ r ∈ xs, r.1 < 2^32 ∧ r.2 < 2^32) :
    let (out,rest) := run cap s xs
    ∃ done, xs = done ++ rest ∧ Valid cap out (applyRows f done) ∧
      Stopped cap out (applyRows f done) rest := by
  induction xs generalizing s f with
  | nil => exact ⟨[],rfl,valid,True.intro⟩
  | cons r xs ih =>
    obtain ⟨k,v⟩ := r
    cases h : slot cap s k with
    | none =>
      simp only [run,h]
      refine ⟨[],rfl,valid,?_⟩
      obtain ⟨m,_,tags,_,b,c⟩ := valid
      obtain ⟨full,miss⟩ := (no_slot m tags b k).mp h
      exact ⟨c.trans full,miss⟩
    | some i =>
      obtain ⟨key,value⟩ := fits (k,v) (by simp)
      have next := step valid key value h
      obtain ⟨done,eq,ok,stop⟩ := ih next (fun r hr => fits r (List.mem_cons_of_mem _ hr))
      simp only [run,h]
      exact ⟨(k,v)::done,congrArg (List.cons (k,v)) eq,ok,stop⟩

theorem fallback (valid : Valid cap s f) (q : Nat) (d : Int) :
    ((lookup cap (packed ∘ s.t) s.tag q).map Int.ofNat).getD d =
      ((f q).map Int.ofNat).getD d := by
  obtain ⟨m,_,tags,_,b,_⟩ := valid
  rw [packed_lookup m tags b]

/- The buffer is observed through byte offsets. A length bound identifies
   the valid part of this function. No alignment assumption is needed. -/
abbrev Buffer := Nat → Fin 256

def field (b : Buffer) (p : Nat) :=
  little (b p).val (b (p+1)).val (b (p+2)).val (b (p+3)).val

theorem field_width (b : Buffer) (p : Nat) : field b p < 2^32 :=
  (decode (b p).isLt (b (p+1)).isLt (b (p+2)).isLt (b (p+3)).isLt).1

def records (b : Buffer) (start count stride : Nat) : List Entry :=
  (List.range count).map fun j =>
    let p := start + j*stride
    (field b p,field b (p+4))

theorem rows_fit (b : Buffer) (r : Entry) (mem : r ∈ records b start count stride) :
    r.1 < 2^32 ∧ r.2 < 2^32 := by
  obtain ⟨j,_,rfl⟩ := List.mem_map.mp mem
  exact ⟨field_width b _,field_width b _⟩

def attempt (cap : Nat) (s : State) (b : Buffer) (len start count stride : Nat) : State × Nat :=
  if Range len start count stride then
    let result := run cap s (records b start count stride)
    (result.1, if result.2.isEmpty then 0 else 28)
  else (s,22)

/- A rejected extent preserves the complete state. After a valid extent,
   the only early exit is at the first key which cannot be inserted. -/
theorem checked (b : Buffer) (valid : Valid cap s f) :
    let xs := records b start count stride
    let result := attempt cap s b len start count stride
    if Range len start count stride then
      (∀ j, j < count → start + j*stride + 8 ≤ len) ∧
      ((result.2 = 0 ∧ Valid cap result.1 (applyRows f xs)) ∨
       (result.2 = 28 ∧ ∃ done key value rest, xs = done ++ (key,value)::rest ∧
          Valid cap result.1 (applyRows f done) ∧ result.1.size = cap ∧ applyRows f done key = none))
    else result = (s,22) := by
  dsimp only [attempt]
  split
  next h =>
    refine ⟨readable h,?_⟩
    have result := batch (records b start count stride) valid (rows_fit b)
    cases eq : run cap s (records b start count stride) with
    | mk out rest =>
      rw [eq] at result
      obtain ⟨done,entries,ok,stop⟩ := result
      cases rest with
      | nil =>
        have same : records b start count stride = done := by simpa using entries
        exact .inl ⟨rfl,by rw [same]; exact ok⟩
      | cons r tail =>
        obtain ⟨key,value⟩ := r
        exact .inr ⟨rfl,done,key,value,tail,entries,ok,stop⟩
  next => rfl

end MapRows
