import MapRows

/- A cleared displacement flag is a certificate that all live keys are
   in their home slots. A set flag always permits ordinary probing. -/
namespace DirectMap
open Probing Map32 MapRows

def Home (cap : Nat) (t : Table) :=
  ∀ i k v, t i = some (k,v) → i = k % cap

def Safe (cap : Nat) (s : State) (flag : Bool) :=
  flag = false → Home cap s.t

def mark (cap : Nat) (s : State) (flag : Bool) (i k : Nat) :=
  flag || (vacant (packed ∘ s.t) s.tag i && decide (i ≠ k % cap))

variable {cap i k v : Nat} {s : State} {flag : Bool} {f : Spec}

theorem cleared (n : Nat) : Safe n ⟨fun _ => none,0,0⟩ false := by
  simp [Safe,Home]

theorem header (valid : Valid cap s f) (bound : 16+8*cap ≤ 2^29) :
    let w := s.size + (if flag then 2^32 else 0)
    w < 2^64 ∧ w % 2^32 = s.size ∧ w / 2^32 = (if flag then 1 else 0) := by
  have h := valid.2.2.2.2.2
  have n := count_bound s.t cap
  cases flag <;> simp <;> omega

theorem preserve (tags : Tagged s.t s.tag) (safe : Safe cap s flag)
    (hit : slot cap s k = some i) (fits : Fits s.t) :
    Safe cap (commit s i k v) (mark cap s flag i k) := by
  intro clean
  simp only [mark,Bool.or_eq_false_iff] at clean
  have home := safe clean.1
  have index : i = k % cap := by
    cases h : s.t i with
    | none =>
      have free := (vacancy tags i).mpr h
      simpa [free] using clean.2
    | some row =>
      obtain ⟨a,b⟩ := row
      unfold slot at hit
      rw [same_route tags fits] at hit
      have stop' := List.find?_some hit
      simp [stop,h] at stop'
      subst a
      exact home i k b h
  intro j q w found
  by_cases eq : j = i
  · subst j
    simp [commit,write] at found
    exact found.1 ▸ index
  exact home j q w (by simpa [commit,write,eq] using found)

/- Only a successful commit can change the flag. Exhaustion keeps
   the same prefix as the full map semantics, including the count. -/
def track (cap : Nat) (s : State) (flag : Bool) : List Entry → Bool
  | [] => flag
  | (k,v)::tail =>
    match slot cap s k with
    | none => flag
    | some i => track cap (commit s i k v) (mark cap s flag i k) tail

theorem sequence (rows : List Entry) (valid : Valid cap s f) (safe : Safe cap s flag)
    (fits : ∀ r ∈ rows, r.1 < 2^32 ∧ r.2 < 2^32) :
    Safe cap (MapRows.run cap s rows).1 (track cap s flag rows) := by
  induction rows generalizing s f flag with
  | nil => exact safe
  | cons r tail ih =>
    obtain ⟨k,v⟩ := r
    cases h : slot cap s k with
    | none => simpa only [MapRows.run,track,h] using safe
    | some i =>
      obtain ⟨key,value⟩ := fits (k,v) (by simp)
      simp only [MapRows.run,track,h]
      exact ih (MapRows.step valid key value h)
        (preserve valid.2.2.1 safe h valid.2.2.2.2.1) (fun r hr => fits r (List.mem_cons_of_mem _ hr))

def direct (w k : Nat) : Option Nat :=
  if w % 2^32 = k then some (w / 2^32) else none

theorem one_slot (valid : Valid cap s f) (home : Home cap s.t) (nz : k ≠ 0) :
    direct (packed (s.t (k % cap))) k = f k := by
  obtain ⟨m,_,_,_,fits,_⟩ := valid
  cases query : f k with
  | some v =>
    obtain ⟨i,_,row⟩ := m.hit k v query
    have loc := home i k v row
    obtain ⟨key,value⟩ := fits i k v row
    rw [← loc,row]
    simp only [direct,(word key value).2.1,(word key value).2.2,ite_true]
  | none =>
    cases row : s.t (k % cap) with
    | none => simp [direct,packed,Ne.symm nz]
    | some r =>
      obtain ⟨a,v⟩ := r
      obtain ⟨key,value⟩ := fits _ a v row
      have ne : a ≠ k := by
        rintro rfl
        exact m.live _ a v row query
      simp only [direct,(word key value).2.1,ne,ite_false]

def read (cap : Nat) (s : State) (flag : Bool) (k : Nat) :=
  if flag = false ∧ k ≠ 0 then direct (packed (s.t (k % cap))) k
  else lookup cap (packed ∘ s.t) s.tag k

theorem correct (valid : Valid cap s f) (safe : Safe cap s flag) (k : Nat) :
    read cap s flag k = f k := by
  unfold read
  split
  next h => exact one_slot valid (safe h.1) h.2
  next =>
    obtain ⟨m,_,t,_,b,_⟩ := valid
    exact packed_lookup m t b k

/- A miss has an all-ones high half and an all-zero low half. -/
def result (x : Option Nat) := (x.map Int.ofNat).getD (-4294967296)

theorem unpack (x : Option Nat) (bound : ∀ n, x = some n → n < 2^32) :
    1 + result x / 4294967296 = (if x.isSome then 1 else 0) ∧
    result x % 4294967296 = (x.getD 0 : Int) := by
  cases x with
  | none => decide
  | some n =>
    have size := bound n rfl
    simp [result]
    omega

theorem mask (b : BitVec 64) :
    (b &&& (4294967295 : BitVec 64)).toNat = (b.setWidth 32).toNat := by
  rw [BitVec.toNat_and,BitVec.toNat_setWidth]
  exact Nat.and_two_pow_sub_one_eq_mod b.toNat 32

theorem fields (x : Option Nat) (bound : ∀ n, x = some n → n < 2^32) :
    let b := BitVec.ofInt 64 (result x)
    1 + (b.sshiftRight 32).toInt = (if x.isSome then 1 else 0) ∧
    (b &&& (4294967295 : BitVec 64)).toNat = x.getD 0 := by
  dsimp only
  rw [BitVec.toInt_sshiftRight,Int.shiftRight_eq_div_pow,mask]
  cases x with
  | none => decide
  | some n =>
    have size := bound n rfl
    simp only [result,Option.map,Option.getD,Int.ofNat_eq_natCast]
    rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega),
        BitVec.toNat_setWidth,BitVec.ofInt_natCast,BitVec.toNat_ofNat]
    simp
    omega

theorem negative (x : Option Nat) (bound : ∀ n, x = some n → n < 2^32) :
    (BitVec.ofInt 64 (result x)).msb = true ↔ x = none := by
  cases x with
  | none => decide
  | some n =>
    have size := bound n rfl
    simp [BitVec.msb_eq_decide,result]
    omega

theorem skip (x y : Option Nat) (a : ∀ n, x = some n → n < 2^32)
    (b : ∀ n, y = some n → n < 2^32) :
    (BitVec.ofInt 64 (result x) &&& BitVec.ofInt 64 (result y)).msb = true ↔
    x = none ∧ y = none := by
  rw [BitVec.msb_and,Bool.and_eq_true,negative x a,negative y b]

/- A guarded comparison first checks the stored low half. Empty slots can
   match key zero, so a match counts only when the tag permits the key. -/
def directHit (cap : Nat) (s : State) (k : Nat) : Prop :=
  packed (s.t (k % cap)) % 2^32 = k ∧ (k ≠ 0 ∨ s.tag ≠ 0)

theorem presence (valid : Valid cap s f) (home : Home cap s.t) (k : Nat) :
    directHit cap s k ↔ f k ≠ none := by
  obtain ⟨m,_,tags,_,fits,_⟩ := valid
  constructor
  · rintro ⟨same,h⟩
    cases row : s.t (k % cap) with
    | none =>
      simp [row, packed] at same
      subst k
      obtain ⟨i,hi⟩ := Nat.exists_eq_succ_of_ne_zero (h.resolve_left (by simp))
      obtain ⟨v,found⟩ := (tags i).mp hi
      exact m.live i 0 v found
    | some r =>
      obtain ⟨a,v⟩ := r
      obtain ⟨key,value⟩ := fits _ a v row
      rw [row,(word key value).2.1] at same
      subst a
      exact m.live _ k v row
  · intro present
    cases q : f k with
    | none => exact False.elim (present q)
    | some v =>
      obtain ⟨i,_,row⟩ := m.hit k v q
      obtain ⟨key,value⟩ := fits _ k v row
      constructor
      · rw [← home i k v row, row]
        exact (word key value).2.1
      by_cases z : k = 0
      · subst k
        have e := (tags i).mpr ⟨v,row⟩
        exact Or.inr (by omega)
      exact Or.inl z

def encoded : Option Nat → Nat
  | none => 0
  | some v => 1+256*v

theorem untouchedPair (valid : Valid cap s f) (home : Home cap s.t)
    (a b : Nat) (missA : ¬ directHit cap s a) (missB : ¬ directHit cap s b)
    (lo : BitVec 64) (hi : BitVec 16) (zero : lo ||| hi.setWidth 64 = 0) :
    lo.toNat + 2^64*hi.toNat = encoded (f a) + 2^40*encoded (f b) := by
  rw [presence valid home] at missA missB
  have absentA : f a = none := by simpa using missA
  have absentB : f b = none := by simpa using missB
  rw [absentA,absentB]
  obtain ⟨low,high⟩ := BitVec.or_eq_zero_iff.mp zero
  have z := congrArg BitVec.toNat high
  simp only [BitVec.toNat_setWidth,BitVec.toNat_zero] at z
  have bound := hi.isLt
  simp only [encoded,low,BitVec.toNat_zero]
  omega

theorem threshold (valid : Valid cap s f) (home : Home cap s.t) (k : Nat) :
    s.tag ≤ 1 ∧ (1 - s.tag ≤ k ↔ k ≠ 0 ∨ s.tag ≠ 0) := by
  have tag := valid.2.2.1
  by_cases z : s.tag = 0
  · omega
  obtain ⟨i,e⟩ := Nat.exists_eq_succ_of_ne_zero z
  obtain ⟨v,row⟩ := (tag i).mp e
  have eq := home i 0 v row
  simp at eq
  omega


/- Any matching nonzero key certifies a replacement, even when the
   guessed slot wraps around or the table is full. -/
theorem replacement (valid : Valid cap s f) (nz : k ≠ 0)
    (matchKey : packed (s.t i) % 2^32 = k) :
    slot cap s k = some i ∧ (commit s i k v).size = s.size ∧
    (commit s i k v).tag = s.tag := by
  obtain ⟨_,loc,tags,_,fits,_⟩ := valid
  cases h : s.t i with
  | none => simp [h,packed] at matchKey; omega
  | some entry =>
    obtain ⟨q,w⟩ := entry
    obtain ⟨key,val⟩ := fits i q w h
    rw [h,(word key val).2.1] at matchKey
    subst q
    have live : ¬ vacant (packed ∘ s.t) s.tag i := by
      rw [vacancy tags]
      simp [h]
    unfold slot
    rw [same_route tags fits]
    exact ⟨loc i k w h, by simp [commit,live], by simp [commit,retag,nz]⟩

/- Each candidate contributes two set bits. With no match the bounded
   scan returns the bit width, so its quotient is the lane count. -/
def pairMask : List Bool → Nat
  | [] => 0
  | b :: rest => (if b then 3 else 0) + 4 * pairMask rest

def scan : Nat → Nat → Nat
  | 0, _ => 0
  | n+1, x => if x%2=0 then 1 + scan n (x/2) else 0

theorem lane (flags : List Bool) :
    scan (flags.length*2) (pairMask flags) = 2 * flags.idxOf true := by
  induction flags with
  | nil => rfl
  | cons b rest ih =>
    cases b
    · have len : (false::rest).length*2 = rest.length*2+1+1 := by simp; omega
      rw [len,pairMask,scan]
      simp only [Bool.false_eq_true, ↓reduceIte, Nat.zero_add]
      rw [ite_eq_left (by omega), scan, ite_eq_left (by omega)]
      have h : 4*pairMask rest / 2 / 2 = pairMask rest := by omega
      rw [h,ih]
      simp [List.idxOf_cons]
      omega
    · have len : (true::rest).length*2 = rest.length*2+1+1 := by simp; omega
      rw [len,pairMask,scan]
      simp
      omega

/- Remove the tagged first lane from a packed comparison. The bounded
   scan returns eight when the remaining seven lanes are all false. -/
theorem clearPair (x : BitVec 32) :
    x &&& 0xfffffffc = (x >>> 2) <<< 2 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i hi
  have bits : ∀ j : Fin 32, BitVec.getLsbD (4294967292 : BitVec 32) j.val = decide (2 ≤ j.val) := by decide
  have bit := bits ⟨i,hi⟩
  change BitVec.getLsbD (4294967292 : BitVec 32) i = decide (2 ≤ i) at bit
  simp [BitVec.getLsbD_and, BitVec.getLsbD_shiftLeft, BitVec.getLsbD_ushiftRight]
  grind

theorem wrappedLane (rest : List Bool) (width : rest.length = 7) :
    scan 16 ((pairMask (true::rest) / 4) * 4) / 2 =
      1 + rest.idxOf true := by
  have mask : pairMask (true::rest) / 4 * 4 = pairMask (false::rest) := by
    simp [pairMask]
    omega
  have count : 16 = (false::rest).length * 2 := by simp [width]
  rw [mask, count, lane]
  simp [List.idxOf_cons]
  omega

/- Outside the tagged slot a zero low half means an empty word.
   A selected lane therefore stops exactly on an empty slot or hit. -/
theorem candidate (valid : Valid cap s f) (untagged : s.tag ≠ i+1) :
    let w := packed (s.t i)
    (w % 2^32 = k ∨ w % 2^32 = 0) ↔ stop s.t k i = true := by
  obtain ⟨_,_,tags,_,fits,_⟩ := valid
  cases row : s.t i with
  | none => simp [row,packed,stop]
  | some entry =>
    obtain ⟨a,b⟩ := entry
    obtain ⟨key,val⟩ := fits i a b row
    have nz : a ≠ 0 := by
      intro z
      subst a
      exact untagged ((tags i).mpr ⟨b,row⟩)
    simp [row,(word key val).2.1,stop,nz]

theorem candidateReply (valid : Valid cap s f) (untagged : s.tag ≠ i+1)
    (reached : slot cap s k = some i) :
    let w := packed (s.t i)
    (if w % 2^32 = 0 then 0 else 1) + 256*(w / 2^32) = encoded (f k) := by
  obtain ⟨m,_,tags,_,fits,_⟩ := valid
  rw [← packed_lookup m tags fits k]
  unfold slot at reached
  rw [lookup,reached]
  cases row : s.t i with
  | none => simp [row,encoded,vacant,packed,untagged]
  | some entry =>
    obtain ⟨a,b⟩ := entry
    obtain ⟨key,val⟩ := fits i a b row
    have nz : a ≠ 0 := by
      intro z
      subst a
      exact untagged ((tags i).mpr ⟨b,row⟩)
    have live : vacant (packed ∘ s.t) s.tag i = false := by
      apply Bool.eq_false_iff.mpr
      intro h
      have none := (vacancy tags i).mp h
      simp [row] at none
    simp [live,row,encoded,(word key val).2.1,(word key val).2.2,nz]

/- The displaced batch reader scans [home,cap) and then [0,home).
   Used counts skipped slots. The end of each span is exclusive. -/
def Span (cap home pos limit used : Nat) : Prop :=
  home < cap ∧ pos ≤ limit ∧
    ((limit = cap ∧ home + used = pos) ∨
     (limit = home ∧ home + used = cap + pos))

theorem spanHome (home : Nat) (valid : home < cap) : Span cap home home cap 0 := by
  unfold Span
  omega

variable {home pos limit used : Nat}

theorem spanAdvance (state : Span cap home pos limit used)
    (width : Nat) (inside : pos + width ≤ limit) :
    Span cap home (pos + width) limit (used + width) ∧ used + width ≤ cap := by
  unfold Span at *
  omega

theorem spanIndex (state : Span cap home pos limit used) (j : Nat)
    (inside : pos + j < limit) :
    used + j < cap ∧ (home + (used + j)) % cap = pos + j := by
  unfold Span at state
  have lt : pos + j < cap := by omega
  constructor
  · omega
  rcases state.2.2 with h | h
  · rw [show home + (used + j) = pos + j by omega, Nat.mod_eq_of_lt lt]
  · rw [show home + (used + j) = cap + (pos + j) by omega, Nat.add_mod_left,
        Nat.mod_eq_of_lt lt]

theorem spanEnd (state : Span cap home limit limit used) :
    (limit = home ∧ used = cap) ∨
    (limit ≠ home ∧ Span cap home 0 home used) := by
  unfold Span at *
  omega

/- The signed register holds limit minus eight even for tiny spans.
   Adding eight recovers the exclusive end, including after wrap. -/
theorem spanLimit (state : Span cap home pos limit used) (fits : 16 + 8*cap ≤ 2^29) :
    let last := BitVec.ofInt 32 ((limit : Int) - 8)
    ((BitVec.ofNat 32 pos).toInt ≤ last.toInt ↔ pos + 8 ≤ limit) ∧
    (last + BitVec.ofInt 32 8).toInt = limit := by
  unfold Span at state
  dsimp only
  have p : BitVec.ofNat 32 pos = BitVec.ofInt 32 pos := by simp
  rw [p, ← BitVec.ofInt_add, Int.sub_add_cancel]
  repeat rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)]
  omega

/- The previous writer checked for four remaining slots per group.
   A failed comparison leaves the remaining slots for scalar probes. -/
theorem reserveFour (state : Span cap home pos limit used) (remaining : Nat)
    (left : remaining = limit - pos) :
    (4 ≤ remaining ↔ pos + 4 ≤ limit) ∧
    (4 ≤ remaining → remaining - 4 = limit - (pos + 4)) := by
  unfold Span at state
  omega

/- A positive tag locates the only zero key even when the probe crosses
   the wrap point. The initial, inactive state has no such slot. -/
theorem taggedIndex (valid : Valid cap s f) (tag : s.tag = i+1) :
    i < cap ∧ some (packed (s.t i) / 2^32) = f 0 := by
  obtain ⟨m,loc,tags,_,fits,_⟩ := valid
  obtain ⟨a,row⟩ := (tags i).mp tag
  have hit := loc i 0 a row
  refine ⟨probe_bound hit,?_⟩
  cases h : f 0 with
  | none => exact False.elim (m.live i 0 a row h)
  | some b =>
    obtain ⟨j,found,live⟩ := m.hit 0 b h
    have eq := Option.some.inj (hit.symm.trans found)
    subst j
    rw [live]
    exact congrArg some (word (fits _ _ _ live).1 (fits _ _ _ live).2).2.2

theorem zeroLookup (valid : Valid cap s f) :
    (if s.tag = 0 then none else some (packed (s.t (s.tag-1)) / 2^32)) = f 0 := by
  cases tag : s.tag with
  | zero =>
    simp only [ite_true]
    cases h : f 0 with
    | none => rfl
    | some v =>
      obtain ⟨j,_,live⟩ := valid.1.hit 0 v h
      have pos := (valid.2.2.1 j).mpr ⟨v,live⟩
      omega
  | succ j => simpa using (taggedIndex valid tag).2

theorem tagSign (valid : Valid cap s f) (bound : 16+8*cap ≤ 2^29) :
    let index := BitVec.ofInt 32 ((s.tag : Int) - 1)
    (index.toInt < 0 ↔ s.tag = 0) ∧ (s.tag ≠ 0 → index.toInt < cap) := by
  have limit : s.tag ≤ cap := by
    cases tag : s.tag with
    | zero => omega
    | succ j => exact (taggedIndex valid tag).1
  dsimp only
  rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)]
  omega

/- A nonzero key may stop on low bits equal to zero only if this
   is not the tag. This includes zero keys with nonzero payloads. -/
theorem scalarStop (valid : Valid cap s f) (nz : k ≠ 0) :
    let key := packed (s.t i) % 2^32
    (key = k ∨ (key = 0 ∧ s.tag ≠ i+1)) ↔ stop s.t k i = true := by
  by_cases tag : s.tag = i+1
  · obtain ⟨v,row⟩ := (valid.2.2.1 i).mp tag
    obtain ⟨key,val⟩ := valid.2.2.2.2.1 i 0 v row
    simp [row,(word key val).2.1,tag,stop,Ne.symm nz]
  · simpa [tag] using (candidate (k:=k) valid tag)

/- The key and narrow store guards compare with the zero extension
   of the low 32 bits. These two producers always pass. -/
theorem narrowMask (b m : BitVec 64) (fits : m.toNat < 2^32) :
    (b &&& m).toNat = ((b &&& m).setWidth 32).toNat := by
  rw [BitVec.toNat_setWidth,BitVec.toNat_and]
  exact (Nat.mod_eq_of_lt (Nat.lt_of_le_of_lt Nat.and_le_right fits)).symm

theorem narrowLoad (b : BitVec 32) :
    (b.setWidth 64).toNat = ((b.setWidth 64).setWidth 32).toNat := by
  rw [BitVec.toNat_setWidth,BitVec.toNat_setWidth,BitVec.toNat_setWidth]
  have lt := b.isLt
  omega

/- On a zero key with a matching tag the reader resumes at the very
   next slot. Otherwise two ordinary misses can share one back edge. -/
def paired (p tag : Nat → Bool) : List Nat → Option Nat
  | [] => none
  | [i] => if p i then some i else none
  | i::j::rest =>
    if p i then some i
    else if tag i then paired p tag (j::rest)
    else if p j then some j else paired p tag rest

theorem pairOrder (p tag : Nat → Bool) (xs : List Nat) :
    paired p tag xs = xs.find? p := by
  match xs with
  | [] => rfl
  | [i] => cases h : p i <;> simp [paired,h]
  | i::j::rest =>
    rw [paired,pairOrder p tag (j::rest),pairOrder p tag rest]
    cases a : p i <;> cases b : p j <;> simp [a,b]

theorem pairProbe (t : Table) (tag : Nat → Bool) :
    let slots := List.range cap
    (paired (stop t k) tag (slots.drop (k % cap))).or
      (paired (stop t k) tag (slots.take (k % cap))) = probe cap t k := by
  simp only [pairOrder,probe,route,List.find?_append]

/- The second index fits a 32-bit register. A failed test consumes
   exactly the final slot. Success permits one more load in this span. -/
theorem pairBound (state : Span cap home pos limit used)
    (fits : 16 + 8*cap ≤ 2^29) (live : pos < limit) :
    let next := BitVec.ofNat 32 pos + 1
    next.toNat = pos+1 ∧ (next.toNat < limit ↔ pos+2 ≤ limit) ∧
    (limit ≤ next.toNat → pos+1 = limit) ∧ (next.toNat < limit → pos+1 < cap) := by
  unfold Span at state
  dsimp only
  rw [BitVec.toNat_add,BitVec.toNat_ofNat,show (1 : BitVec 32).toNat = 1 by decide,
      Nat.mod_eq_of_lt (show pos < 2^32 by omega),
      Nat.mod_eq_of_lt (show pos+1 < 2^32 by omega)]
  omega

/- The high dword of a little-endian frame word starts four bytes later.
   The arithmetic shift copies its sign bit, the logical shift copies zero. -/
theorem highSigned (x : BitVec 64) :
    (x.extractLsb' 32 32).signExtend 64 = x.sshiftRight 32 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i bound
  rw [BitVec.getLsbD_signExtend,BitVec.getLsbD_sshiftRight]
  by_cases lo : i < 32
  · simp [lo,bound,show 32+i < 64 by omega,show ¬64 ≤ i by omega]
  · rw [ite_eq_right lo,ite_eq_right (show ¬32+i < 64 by omega)]
    simp only [BitVec.msb_eq_getLsbD_last,BitVec.getLsbD_extractLsb',decide_eq_true bound,
               decide_eq_false (show ¬64 ≤ i by omega)]
    rfl

theorem highUnsigned (x : BitVec 64) :
    (x.extractLsb' 32 32).setWidth 64 = x >>> 32 := by
  apply BitVec.eq_of_getLsbD_eq
  intro i bound
  rw [BitVec.getLsbD_setWidth,BitVec.getLsbD_extractLsb',BitVec.getLsbD_ushiftRight]
  by_cases lo : i < 32
  · simp [lo,bound]
  · simp [lo,BitVec.getLsbD_of_ge x (32+i) (by omega)]

/- In a little-endian frame, lo starts at the original address and hi
   starts four bytes later. The displacement is signed in both loads. -/
theorem highFrame (base : Int) (disp hi lo : BitVec 32) (ok : ¬ disp.saddOverflow 4) :
    base+(disp+4).toInt = base+disp.toInt+4 ∧
    (hi ++ lo).sshiftRight 32 = hi.signExtend 64 ∧
    (hi ++ lo) >>> 32 = hi.setWidth 64 := by
  rw [BitVec.toInt_add_of_not_saddOverflow ok, show (4 : BitVec 32).toInt = 4 by decide,
      ← highSigned (hi ++ lo), ← highUnsigned (hi ++ lo), BitVec.extractLsb'_append_eq_left]
  exact ⟨(Int.add_assoc _ _ _).symm,rfl,rfl⟩

/- With two keys per padded row the flat loop reads one pair at a time.
   Only addresses used for a load or a store need to fit the envelopes. -/
theorem pairStride {len start rows stride out stop j : Nat}
    (valid : MapRows.Range len start rows stride) (fits : len ≤ 2^29)
    (space : out+10*rows ≤ stop) (active : j < rows) :
    2*rows < 2^64 ∧ (2*rows)/2 = rows ∧
    start+j*(stride-8+8) = start+j*stride ∧ start+j*stride+8 ≤ len ∧
    out+j*10+10 ≤ stop := by
  have positive := valid.2.1
  have last := readable valid (rows-1) (by omega)
  have bound := Nat.mul_le_mul_left (rows-1) positive
  rw [Nat.sub_add_cancel positive]
  have current := readable valid j active
  omega

/- Two narrower loads and the tag threshold give the same optional
   value, including a real hit on a zero key with a zero payload. -/
theorem splitHome (valid : Valid cap s f) (home : Home cap s.t) (k : Nat) :
    let w := packed (s.t (k % cap))
    let q := if k < 1-s.tag then 1-s.tag else w % 2^32
    (if q = k then some (w / 2^32) else none) = f k := by
  dsimp only
  have present := presence valid home k
  unfold directHit at present
  have guard := (threshold valid home k).2
  cases query : f k with
  | none =>
    rw [query] at present
    rw [ite_eq_right]
    split
    · omega
    · intro eq
      exact present.mp ⟨eq,guard.mp (by omega)⟩ rfl
  | some v =>
    obtain ⟨i,_,row⟩ := valid.1.hit k v query
    obtain ⟨key,value⟩ := valid.2.2.2.2.1 i k v row
    have ok := guard.mpr (present.mpr (by rw [query]; simp)).2
    rw [ite_eq_right (Nat.not_lt.mpr ok),← home i k v row,row,
        (word key value).2.1,ite_eq_left rfl,(word key value).2.2]

def queryPair (b : Buffer) (p : Nat) :=
  packed (some (field b p,field b (p+4)))

/- Equal eight-byte source pairs justify reusing the preceding ten
   response bytes even across the gap between two padded rows. -/
theorem sameReply (b : Buffer) (p q : Nat) (same : queryPair b p = queryPair b q) (f : Spec) :
    encoded (f (field b p)) + 2^40*encoded (f (field b (p+4))) =
    encoded (f (field b q)) + 2^40*encoded (f (field b (q+4))) := by
  have a := (word (field_width b p) (field_width b (p+4))).2
  have c := (word (field_width b q) (field_width b (q+4))).2
  unfold queryPair at same
  rw [same] at a
  rw [← a.1,← a.2,c.1,c.2]

/- The direct insertion loop returns the increment of the live count.
   None means retry this row with the circular search. -/
def homeDelta (cap : Nat) (s : State) (k : Nat) : Option Nat :=
  let i := k % cap
  let low := packed (s.t i) % 2^32
  if low = k then some (if k < 1-s.tag then 1 else 0)
  else if low = 0 ∧ s.tag ≠ i+1 then some 1 else none

theorem writerTag (valid : Valid cap s f) (h : Home cap s.t) :
    (-(BitVec.ofNat 32 s.tag - 1)).toNat = 1 - s.tag := by
  have small := (threshold valid h 0).1
  rcases show s.tag = 0 ∨ s.tag = 1 by omega with z | z <;> rw [z] <;> decide

theorem writerDelta (valid : Valid cap s f) (h : Home cap s.t) (k : Nat) :
    homeDelta cap s k =
      match s.t (k % cap) with
      | none => some 1
      | some (a,_) => if a = k then some 0 else none := by
  have tags := valid.2.2.1
  unfold homeDelta
  dsimp only
  cases row : s.t (k % cap) with
  | none =>
    have free : s.tag ≠ k % cap + 1 := by
      rintro eq
      obtain ⟨v,hit⟩ := (tags _).mp eq
      simp [row] at hit
    simp only [packed,Nat.zero_mod,free,ne_eq,not_false_eq_true,and_self,ite_true]
    by_cases z : 0 = k
    · have bound := (threshold valid h k).1
      have p : k % cap = 0 := by rw [← z,Nat.zero_mod]
      rw [ite_eq_left z,ite_eq_left (by omega)]
    rw [ite_eq_right z]
  | some entry =>
    obtain ⟨a,b⟩ := entry
    obtain ⟨key,val⟩ := valid.2.2.2.2.1 _ _ _ row
    rw [(word key val).2.1]
    by_cases eq : a = k
    · subst a
      have present := (presence valid h k).mpr (valid.1.live _ k b row)
      have low := (threshold valid h k).2.mpr present.2
      simp [Nat.not_lt.mpr low]
    have ne : ¬(a = 0 ∧ s.tag ≠ k % cap + 1) := by
      rintro ⟨rfl,bad⟩
      exact bad ((tags _).mpr ⟨b,row⟩)
    simp [eq,ne]

theorem writerCommit (positive : 0 < cap) (valid : Valid cap s f) (h : Home cap s.t)
    {d : Nat} (accept : homeDelta cap s k = some d) :
    slot cap s k = some (k % cap) ∧
    (commit s (k % cap) k v).size = s.size+d ∧
    (commit s (k % cap) k v).tag = (if k = 0 then 1 else s.tag) ∧
    Home cap (commit s (k % cap) k v).t := by
  rw [writerDelta valid h] at accept
  have fact : stop s.t k (k % cap) = true ∧
      (if vacant (packed ∘ s.t) s.tag (k % cap) then 1 else 0) = d := by
    simp only [vacancy valid.2.2.1]
    cases row : s.t (k % cap) with
    | none => simp [row] at accept; simp [stop,row,accept]
    | some r =>
      obtain ⟨a,b⟩ := r
      simp [row] at accept
      simp [stop,row,accept.1,← accept.2]
  have first : slot cap s k = some (k % cap) := by
    unfold slot
    rw [same_route valid.2.2.1 valid.2.2.2.2.1]
    have len := (cycle_all cap k).length_eq
    rw [List.length_range] at len
    have head := route_index (k:=k) (i:=0) positive (by omega)
    simp only [Nat.add_zero] at head
    unfold probe
    cases e : route cap k with
    | nil => simp [e] at len; omega
    | cons a t =>
      simp [e] at head
      simp [head,fact.1]
  refine ⟨first,congrArg (s.size+·) fact.2,?_,?_⟩
  · by_cases z : k = 0 <;> simp [commit,retag,z]
  exact preserve valid.2.2.1 (flag:=false) (fun _ => h) first valid.2.2.2.2.1
    (by simp [mark])

theorem reserveEight (state : Span cap home pos limit used) (remaining : Nat)
    (left : remaining = limit - pos) (fits : 16+8*cap ≤ 2^29) :
    ((BitVec.ofNat 32 remaining).toNat ≥ 8 ↔ pos+8 ≤ limit) ∧
    (pos+8 ≤ limit → (BitVec.ofNat 32 remaining - 8).toNat = limit-(pos+8)) := by
  unfold Span at state
  simp only [BitVec.toNat_sub, BitVec.toNat_ofNat, show (8 : BitVec 32).toNat = 8 by decide]
  rw [Nat.mod_eq_of_lt (show remaining < 2^32 by omega)]
  omega

/- A zero lookup uses its tag. For any other key, equality at a
   predicted slot is sufficient. A miss makes no claim about absence. -/
theorem nearHit (valid : Valid cap s f) (tag : s.tag = i+1) (k : Nat) :
    let home := k % cap
    let j := if k = 0 then i else if home = i then (home+1) % cap else home
    j < cap ∧ (packed (s.t j) % 2^32 = k → some (packed (s.t j) / 2^32) = f k) := by
  obtain ⟨bound,zero⟩ := taggedIndex valid tag
  by_cases z : k = 0
  · subst k
    simpa using And.intro bound (fun (_ : packed (s.t i) % 2^32 = 0) => zero)
  have positive : 0 < cap := by omega
  let j := if k % cap = i then (k % cap+1) % cap else k % cap
  simp only [z, ↓reduceIte]
  change j < cap ∧ (packed (s.t j) % 2^32 = k → some (packed (s.t j) / 2^32) = f k)
  constructor
  · unfold j
    split <;> exact Nat.mod_lt _ positive
  intro eq
  obtain ⟨m,loc,_,_,fits,_⟩ := valid
  cases row : s.t j with
  | none => simp [row,packed] at eq; omega
  | some entry =>
    obtain ⟨q,w⟩ := entry
    obtain ⟨key,val⟩ := fits _ _ _ row
    rw [row,(word key val).2.1] at eq
    subst q
    cases h : f k with
    | none => exact False.elim (m.live j k w row h)
    | some b =>
      obtain ⟨r,found,live⟩ := m.hit k b h
      have same := Option.some.inj ((loc j k w row).symm.trans found)
      subst r
      rw [Option.some.inj (row.symm.trans live)]
      exact congrArg some (word (fits _ _ _ live).1 (fits _ _ _ live).2).2.2

theorem shortSpan (state : Span cap home pos limit used) (fits : 16 + 8*cap ≤ 2^29) :
    let last := BitVec.ofInt 32 ((limit : Int) - 8)
    ((BitVec.ofNat 32 pos).toInt ≤ (last + BitVec.ofInt 32 4).toInt ↔ pos + 4 ≤ limit) := by
  unfold Span at state
  dsimp only
  have p : BitVec.ofNat 32 pos = BitVec.ofInt 32 pos := by simp
  rw [p, ← BitVec.ofInt_add]
  repeat rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)]
  omega

/- MOVMSKPS contributes one bit per lane. If every comparison fails,
   the bounded scan skips exactly the width, without invoking BSF. -/
def signMask : List Bool → Nat
  | [] => 0
  | b :: rest => (if b then 1 else 0) + 2 * signMask rest

theorem signLane (flags : List Bool) :
    scan flags.length (signMask flags) = flags.idxOf true := by
  induction flags with
  | nil => rfl
  | cons b rest ih =>
    cases b
    · rw [List.length_cons,signMask,scan]
      simp only [Bool.false_eq_true, ↓reduceIte, Nat.zero_add]
      rw [ite_eq_left (by omega), show 2 * signMask rest / 2 = signMask rest by omega, ih]
      simp [List.idxOf_cons,Nat.add_comm]
    · rw [List.length_cons,signMask,scan]
      simp

/- A vector can nominate a tagged zero that a nonzero query must skip.
   Retrying at the first candidate keeps every possible stopping slot. -/
theorem retryCandidate (p possible : Nat → Bool) (xs : List Nat)
    (covers : ∀ i, p i = true → possible i = true) :
    (xs.drop (scan xs.length (signMask (xs.map possible)))).find? p = xs.find? p := by
  rw [← List.length_map (f:=possible) (as:=xs),signLane]
  induction xs with
  | nil => rfl
  | cons i rest ih =>
    cases h : possible i
    · have miss : p i = false := by
        cases z : p i
        · rfl
        · have hit := covers i z
          simp [h] at hit
      simpa [List.idxOf_cons,h,miss] using ih
    · simp [h]

theorem scalarGroup (state : Span cap home pos limit used) (fits : 16+8*cap ≤ 2^29) :
    let last := BitVec.ofInt 32 ((limit : Int) - 4)
    ((BitVec.ofNat 32 pos).toInt ≤ last.toInt ↔ pos + 4 ≤ limit) ∧
    (pos + 4 ≤ limit → (BitVec.ofNat 32 pos + 4).toNat = pos + 4) := by
  unfold Span at state
  dsimp only
  constructor
  · have eq : BitVec.ofNat 32 pos = BitVec.ofInt 32 pos := by simp
    rw [eq]
    repeat rw [BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)]
    omega
  · intro safe
    rw [BitVec.toNat_add,BitVec.toNat_ofNat,show (4 : BitVec 32).toNat = 4 by decide,
        Nat.mod_eq_of_lt (show pos < 2^32 by omega),
        Nat.mod_eq_of_lt (show pos+4 < 2^32 by omega)]

/- A signed literal and either extension of a high dword fit these
   intervals. Neither a sum nor a product can overflow a signed word. -/
theorem highArithmetic (a b : Int) (left : -(2^31) ≤ a ∧ a < 2^31)
    (right : -(2^31) ≤ b ∧ b < 2^32) :
    (-(2^63) ≤ a + b ∧ a + b < 2^63) ∧
    (-(2^63) ≤ a * b ∧ a * b < 2^63) := by
  have bound : a.natAbs * b.natAbs ≤ 2^31 * (2^32-1) :=
    Nat.mul_le_mul (by omega) (by omega)
  rw [← Int.natAbs_mul] at bound
  omega

theorem highImmediate (a : Int) (left : -(2^31) ≤ a ∧ a < 2^31) :
    (if -128 ≤ a ∧ a < 128 then (BitVec.ofInt 8 a).toInt
     else (BitVec.ofInt 32 a).toInt) = a := by
  split
  · exact BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)
  · exact BitVec.toInt_ofInt_eq_self (by decide) (by omega) (by omega)

/- The live tag identifies a replacement irrespective of the previous
   payload, even if the map has no vacant slots. -/
theorem taggedReplace (valid : Valid cap s f) (tag : s.tag = i+1) :
    slot cap s 0 = some i ∧ (commit s i 0 v).size = s.size ∧
    (commit s i 0 v).tag = s.tag := by
  obtain ⟨_,loc,tags,_,fits,_⟩ := valid
  obtain ⟨a,row⟩ := (tags i).mp tag
  have used : vacant (packed ∘ s.t) s.tag i = false := by
    apply Bool.eq_false_iff.mpr
    intro h
    have none := (vacancy tags i).mp h
    simp [row] at none
  unfold slot
  rw [same_route tags fits]
  exact ⟨loc i 0 a row, by simp [commit,used], by simp [commit,retag,tag]⟩

/- For a nonzero query the tagged slot and occupied mismatches can
   both be skipped. A zero low word outside the tag ends the search.
   This applies to either neighbor, including a prefix across wrap. -/
theorem neighborReply (valid : Valid cap s f) (nz : k ≠ 0)
    (before after : List Nat) (path : route cap k = before ++ i::after)
    (skip : ∀ j ∈ before, s.tag = j+1 ∨
      (packed (s.t j) % 2^32 ≠ k ∧ packed (s.t j) % 2^32 ≠ 0))
    (untagged : s.tag ≠ i+1)
    (finish : packed (s.t i) % 2^32 = k ∨ packed (s.t i) % 2^32 = 0) :
    let w := packed (s.t i)
    (if w % 2^32 = 0 then 0 else 1) + 256*(w / 2^32) = encoded (f k) := by
  apply candidateReply valid untagged (k:=k)
  unfold slot
  rw [same_route valid.2.2.1 valid.2.2.2.2.1]
  apply List.find?_eq_some_iff_append.mpr
  refine ⟨(candidate valid untagged).mp finish,before,after,path,?_⟩
  intro j hj
  by_cases tag : s.tag = j+1
  · obtain ⟨a,row⟩ := (valid.2.2.1 j).mp tag
    simp [stop,row,Ne.symm nz]
  · have mismatch := (skip j hj).resolve_left tag
    cases h : stop s.t k j with
    | false => rfl
    | true => exact False.elim (((candidate valid tag).mpr h).elim mismatch.1 mismatch.2)

/- The scalar reader can select the payload or any 64-bit fallback
   directly after the same untagged candidate as the batch reader. -/
theorem scalarCandidate (valid : Valid cap s f) (nz : k ≠ 0)
    (untagged : s.tag ≠ i+1) (reached : slot cap s k = some i)
    (finish : packed (s.t i) % 2^32 = k ∨ packed (s.t i) % 2^32 = 0)
    (fallback : BitVec 64) :
    let w := packed (s.t i)
    (if w % 2^32 = k then BitVec.ofNat 64 (w / 2^32) else fallback) =
      ((f k).map (BitVec.ofNat 64)).getD fallback := by
  have result := candidateReply valid untagged reached
  dsimp only at result ⊢
  cases reply : f k <;> rw [reply] at result <;> simp only [encoded] at result
  · have miss : packed (s.t i) % 2^32 ≠ k := by split at result <;> omega
    simp [miss]
  · have hit : packed (s.t i) % 2^32 = k := by split at result <;> omega
    simp [hit]
    congr 1
    split at result <;> omega

/- The zero tag consumes one of offsets two and three. The other
   offset precedes four, and all three stay distinct across wrap. -/
theorem tagPair (home distance : Nat) (large : 8 ≤ cap) (inside : home < cap)
    (near : distance = 2 ∨ distance = 3) :
    let idx := fun j => (home + j) % cap
    let third := 2 + (if distance < 3 then 1 else 0)
    third = 3 - (distance - 2) ∧
    [2,3,4].filter (· != distance) = [third,4] ∧
    idx third ≠ idx distance ∧ idx 4 ≠ idx distance ∧ idx third ≠ idx 4 := by
  have wrap (j : Nat) (h : j ≤ 4) :
      (home + j) % cap = if home + j < cap then home + j else home + j - cap := by
    split
    · exact Nat.mod_eq_of_lt (by omega)
    · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]
  rcases near with rfl | rfl
  · refine ⟨rfl, rfl, ?_⟩
    change (home + 3) % cap ≠ (home + 2) % cap ∧
      (home + 4) % cap ≠ (home + 2) % cap ∧ (home + 3) % cap ≠ (home + 4) % cap
    rw [wrap 2 (by decide), wrap 3 (by decide), wrap 4 (by decide)]
    repeat' first | split | omega
  · refine ⟨rfl, rfl, ?_⟩
    change (home + 2) % cap ≠ (home + 3) % cap ∧
      (home + 4) % cap ≠ (home + 3) % cap ∧ (home + 2) % cap ≠ (home + 4) % cap
    rw [wrap 2 (by decide), wrap 3 (by decide), wrap 4 (by decide)]
    repeat' first | split | omega

/- With two 40-bit replies the high eight bytes include three bytes
   of the old first answer. A fresh five-byte store replaces all three.
   Equality of the second keys suffices for the other five bytes. -/
theorem repeatColumn (f : Spec) (a b c d : Nat) (same : b = d)
    (first : encoded (f a) < 2^40) (second : encoded (f b) < 2^40)
    (fresh : encoded (f c) < 2^40) :
    let prior := encoded (f a) + 2^40 * encoded (f b)
    let tail := prior / 2^16 % 2^64
    prior % 2^16 + 2^16 * tail = prior ∧
    encoded (f c) + 2^40 * (tail / 2^24) = encoded (f c) + 2^40 * encoded (f d) ∧
    encoded (f c) + 2^40 * (tail / 2^24) < 2^80 := by
  subst d
  dsimp only
  omega

/- A partial row already has the second reply. Advancing one slot
   plus the padding and skipping that stored reply reaches the next row.
   Both full-width accesses end within the validated buffers. -/
theorem repeatStep {len start rows stride out stop j : Nat}
    (valid : MapRows.Range len start rows stride) (fits : len ≤ 2^29)
    (space : out+10*rows ≤ stop) (active : j < rows) :
    let pos := start+j*stride
    let dst := out+j*10
    pos+4+(stride-8)+4 = start+(j+1)*stride ∧
    dst+5+5 = out+(j+1)*10 ∧ pos+8 ≤ len ∧ dst+2+8 ≤ stop ∧
    j+1 < 2^63 := by
  have bounds := pairStride valid fits space active
  have strideMin := valid.2.1
  dsimp only
  rw [Nat.add_mul, Nat.one_mul]
  omega


/- In a table without a zero key, the first equal or empty lane
   answers even a query for zero. The unsigned comparison with one
   gives the presence byte. This covers either width of the window. -/
theorem frontReply (valid : Valid cap s f) (absent : s.tag = 0)
    (before after : List Nat) (path : route cap k = before ++ i::after)
    (skip : ∀ j ∈ before, packed (s.t j) % 2^32 ≠ k ∧ packed (s.t j) % 2^32 ≠ 0)
    (finish : packed (s.t i) % 2^32 = k ∨ packed (s.t i) % 2^32 = 0) :
    let w := packed (s.t i)
    (if 1 ≤ w % 2^32 then 1 else 0) + 256*(w / 2^32) = encoded (f k) := by
  have free : ∀ j : Nat, s.tag ≠ j+1 := by intro j; omega
  have reached : slot cap s k = some i := by
    unfold slot
    rw [same_route valid.2.2.1 valid.2.2.2.2.1]
    apply List.find?_eq_some_iff_append.mpr
    refine ⟨(candidate valid (free i)).mp finish,before,after,path,?_⟩
    intro j hj
    obtain ⟨different,live⟩ := skip j hj
    cases h : stop s.t k j with
    | false => rfl
    | true => exact False.elim (((candidate valid (free j)).mpr h).elim different live)
  have result := candidateReply valid (free i) reached
  dsimp only at result ⊢
  rw [← result]
  split <;> split <;> omega

/- A short circular window contains distinct slots. The copy can stop
   early when it has accumulated the entire live count. -/
theorem compactWindow (cap start n : Nat) :
    ((route cap start).take n).Nodup ∧
    ∀ i ∈ (route cap start).take n, i < cap := by
  have perm := cycle_all cap start
  constructor
  · exact (perm.nodup_iff.mpr List.nodup_range).take
  intro i h
  exact List.mem_range.mp (perm.mem_iff.mp (List.mem_of_mem_take h))

private theorem liveLength (t : Table) (n : Nat) :
    ((List.range n).filter fun j => (t j).isSome).length = Map32.used t n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    rw [List.range_succ,List.filter_append,List.length_append,ih,Map32.used]
    cases h : t n <;> simp [h]

/- No live entry can lie outside the copied lanes. Otherwise adding
   its index would exceed the number of live indices in the table. -/
theorem compactReply (valid : Valid cap s f) {slots : List Nat}
    (distinct : slots.Nodup) (inside : ∀ j ∈ slots, j < cap ∧ s.t j ≠ none)
    (complete : slots.length = s.size) (k v : Nat) :
    (∃ j ∈ slots, s.t j = some (k,v)) ↔ f k = some v := by
  obtain ⟨model,loc,_,_,_,count⟩ := valid
  constructor
  · rintro ⟨j,_,row⟩
    cases h : f k with
    | none => exact False.elim (model.live j k v row h)
    | some b =>
      obtain ⟨r,found,live⟩ := model.hit k b h
      have same := Option.some.inj ((loc j k v row).symm.trans found)
      subst r
      rw [row] at live
      cases live
      rfl
  intro hit
  obtain ⟨j,found,live⟩ := model.hit k v hit
  refine ⟨j,?_,live⟩
  by_cases mem : j ∈ slots
  · exact mem
  have extra := List.nodup_cons.mpr ⟨mem,distinct⟩
  have sub : j :: slots ⊆ (List.range cap).filter (fun i => (s.t i).isSome) := by
    intro i h
    rw [List.mem_filter,List.mem_range]
    rcases List.mem_cons.mp h with rfl | h
    · exact ⟨probe_bound found,by simp [live]⟩
    obtain ⟨bound,present⟩ := inside i h
    exact ⟨bound,Option.isSome_iff_ne_none.mpr present⟩
  have bad := extra.length_le_of_subset sub
  rw [List.length_cons,liveLength,complete,count] at bad
  omega

/- PACKSSDW produces two bits per matching key. The first set bit
   names a live payload or the extra zero word for a miss. -/
theorem compactOffset (lanes : Nat) (size : lanes ≤ 8)
    (matchAt : Option Nat) (active : ∀ j, matchAt = some j → j < lanes) :
    let bit := matchAt.elim 16 (fun j => 2*j)
    let offset := 32 + 2*bit
    offset + 4 ≤ 72 ∧ (offset = 64 ↔ matchAt = none) ∧
    ∀ j, matchAt = some j → offset = 32 + 4*j := by
  cases matchAt with
  | none => simp
  | some j =>
    have bound := active j rfl
    simp
    omega
end DirectMap
