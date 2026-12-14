import Resilience

/- Public transition models for the K1 record and keep vote.
   See Recovery.md for the modeled effects and the exact boundaries. -/
namespace Kern.Recovery

abbrev Bytes := List UInt8

structure Record where
  a : Bytes
  b : Bytes
  c : Bytes
  d : Bytes
  deriving Repr, DecidableEq

def Record.copies (r : Record) := [r.a, r.b, r.c, r.d]
def Record.disk (r : Record) := r.a ++ (r.b ++ (r.c ++ r.d))
def encoded (x : Bytes) : Record := ⟨x, x, x, x⟩

/- The size includes the two tag bytes and the two length bytes. -/
def header (size : Nat) (x : Bytes) : Bool :=
  match x with
  | a :: b :: lo :: hi :: rest =>
      a == 75 && b == 49 && 4 + rest.length == size &&
      lo.toNat + 256 * hi.toNat == size - 4
  | _ => false

theorem header_iff (size : Nat) (x : Bytes) :
    header size x = true ↔
    ∃ lo hi payload, x = 75 :: 49 :: lo :: hi :: payload ∧
      payload.length + 4 = size ∧ lo.toNat + 256 * hi.toNat = payload.length := by
  match x with
  | [] | [_] | [_, _] | [_, _, _] => simp [header]
  | a :: b :: lo :: hi :: xs =>
    simp only [header, Bool.and_eq_true, beq_iff_eq]
    constructor
    · rintro ⟨⟨⟨rfl, rfl⟩, length⟩, good⟩
      exact ⟨lo, hi, xs, rfl, by omega, by omega⟩
    · rintro ⟨u, v, ys, same, length, good⟩
      simp only [List.cons.injEq] at same
      rcases same with ⟨rfl, rfl, rfl, rfl, rfl⟩
      exact ⟨⟨⟨rfl, rfl⟩, by omega⟩, by omega⟩

/- A mode occurring fewer than three times cannot be consumed.
   At most one copy can reach three. Thus tie breaking is immaterial. -/
def candidate (r : Record) : Option Bytes :=
  r.copies.find? fun x => decide (3 ≤ r.copies.count x)

theorem disjoint_counts (x y : Bytes) (ne : x ≠ y) (xs : List Bytes) :
    xs.count x + xs.count y ≤ xs.length := by
  induction xs with
  | nil => simp
  | cons a as ih =>
    by_cases hx : a = x
    · subst a
      simp [ne]
      omega
    · by_cases hy : a = y
      · subst a; simp [hx]; omega
      · simp [hx, hy]; omega

theorem unique_quorum (r : Record) (x y : Bytes)
    (hx : 2 ≤ r.copies.count x) (hy : 3 ≤ r.copies.count y) : x = y := by
  by_cases h : x = y
  · exact h
  have n := disjoint_counts x y h r.copies
  have len : r.copies.length = 4 := rfl
  omega

theorem candidate_iff (r : Record) (x : Bytes) :
    candidate r = some x ↔ 3 ≤ r.copies.count x := by
  constructor
  · intro result
    exact of_decide_eq_true (List.find?_some (p := fun z => decide (3 ≤ r.copies.count z)) result)
  · intro count
    cases result : candidate r with
    | none =>
      have member : x ∈ r.copies := List.count_pos_iff.mp (by omega)
      exact False.elim (List.find?_eq_none.mp result x member (decide_eq_true count))
    | some y =>
      have hc : 3 ≤ r.copies.count y := of_decide_eq_true (List.find?_some (p := fun z => decide (3 ≤ r.copies.count z)) result)
      rw [unique_quorum r x y (by omega) hc]

theorem two_survive (r : Record) (x : Bytes) (h : r.copies.count x = 2) :
    candidate r = none := by
  cases result : candidate r with
  | none => rfl
  | some y =>
    have hc := (candidate_iff r y).mp result
    rw [← unique_quorum r x y (by omega) hc] at hc
    omega

theorem four_equal (r : Record) (x : Bytes) (h : r.copies.count x = 4) :
    r = encoded x := by
  have all := List.count_eq_length.mp (show r.copies.count x = r.copies.length from h)
  rcases r with ⟨a,b,c,d⟩
  simp [Record.copies] at all
  obtain ⟨rfl, rfl, rfl, rfl⟩ := all
  rfl

inductive IOReply where
  | full
  | short (bytes : Nat)
  | error (errno : Nat)
  deriving DecidableEq, Repr

inductive Problem where
  | readShort (bytes : Nat)
  | readError (errno : Nat)
  | disagreement
  | malformed
  | repairShort (bytes : Nat)
  | repairError (errno : Nat)
  deriving DecidableEq, Repr

inductive Event where
  | detected
  | repair
  | failed
  | returned
  deriving DecidableEq, Repr

structure Outcome where
  payload : Option Bytes
  after : Bytes
  written : Nat
  error : Option Problem
  events : List Event
  deriving DecidableEq, Repr

def refusal (r : Record) (reason : Problem) : Outcome :=
  ⟨none, r.disk, 0, some reason, [.detected, .failed]⟩

def healthy (r : Record) (x : Bytes) : Outcome :=
  ⟨some (x.drop 4), r.disk, 0, none, [.returned]⟩

def recovered (x : Bytes) : Outcome :=
  ⟨some (x.drop 4), (encoded x).disk, (encoded x).disk.length, none,
   [.detected, .repair, .returned]⟩

def prefixEffect (r : Record) (x : Bytes) (n : Nat) :=
  (encoded x).disk.take n ++ r.disk.drop n

def rewrite (r : Record) (x : Bytes) (result : IOReply) : Outcome :=
  match result with
  | .full => recovered x
  | .short n => ⟨none, prefixEffect r x n, n, some (.repairShort n), [.detected, .repair, .failed]⟩
  | .error errno => ⟨none, r.disk, 0, some (.repairError errno), [.detected, .repair, .failed]⟩

def consume (size : Nat) (r : Record) (read write : IOReply) : Outcome :=
  match read with
  | .short n => refusal r (.readShort n)
  | .error e => refusal r (.readError e)
  | .full =>
    match candidate r with
    | none => refusal r .disagreement
    | some x =>
      if header size x then
        if r.copies.count x = 4 then healthy r x else rewrite r x write
      else refusal r .malformed

theorem healthy_identity (width : Nat) (x : Bytes) (h : header width x) (w : IOReply) :
    consume width (encoded x) .full w = healthy (encoded x) x := by
  have n : (encoded x).copies.count x = 4 := by simp [encoded, Record.copies]
  simp [consume, (candidate_iff (encoded x) x).mpr (by omega), n, h]

theorem three_survive (width : Nat) (r : Record) (x : Bytes) (good : header width x)
    (h : r.copies.count x = 3) (w : IOReply) :
    consume width r .full w = rewrite r x w := by
  simp [consume, (candidate_iff r x).mpr (by omega), h, good]

theorem two_disagree (width : Nat) (r : Record) (x : Bytes) (h : r.copies.count x = 2) (w : IOReply) :
    consume width r .full w = refusal r .disagreement := by
  simp [consume, two_survive r x h]

theorem invalid_quorum (width : Nat) (r : Record) (x : Bytes)
    (bad : header width x = false) (h : 3 ≤ r.copies.count x) (w : IOReply) :
    consume width r .full w = refusal r .malformed := by
  simp [consume, (candidate_iff r x).mpr h, bad]

/- LAW-023. The event list is the chronological control path, not a log.
   In particular an attempted write does not authorize an ordinary return. -/
def handled (o : Outcome) : Prop :=
  (o.events = [.detected, .failed] ∧ o.payload = none ∧ o.error ≠ none ∧ o.written = 0) ∨
  (o.events = [.detected, .repair, .failed] ∧ o.payload = none ∧ o.error ≠ none) ∨
  (o.events = [.detected, .repair, .returned] ∧ o.payload ≠ none ∧ o.error = none)

theorem law023_record (size : Nat) (r : Record) (rd wr : IOReply)
    (fault : rd ≠ .full ∨ ¬ ∃ x, r = encoded x ∧ header size x) :
    handled (consume size r rd wr) := by
  cases rd with
  | short n | error n => exact Or.inl ⟨rfl, rfl, by simp [consume, refusal], rfl⟩
  | full =>
    simp only [consume]
    cases h : candidate r with
    | none => simp [handled, refusal]
    | some x =>
      by_cases ok : header size x = true
      · have bad : r.copies.count x ≠ 4 := by
          intro count
          exact fault.elim (fun ne => ne rfl) (fun ne => ne ⟨x, four_equal r x count, ok⟩)
        cases wr <;> simp [ok, bad, rewrite, recovered, handled]
      · simp [ok, refusal, handled]

theorem repair_short_commits_prefix (size n : Nat) (r : Record) (x : Bytes)
    (good : header size x) (q : r.copies.count x = 3) :
    let o := consume size r .full (.short n)
    o.error = some (.repairShort n) ∧ o.payload = none ∧ o.written = n ∧
    o.after = (encoded x).disk.take n ++ r.disk.drop n := by
  simp [three_survive size r x good q, rewrite, prefixEffect]

theorem repair_error_preserved (size e : Nat) (r : Record) (x : Bytes)
    (good : header size x) (q : r.copies.count x = 3) :
    let o := consume size r .full (.error e)
    o.error = some (.repairError e) ∧ o.payload = none ∧ o.written = 0 ∧ o.after = r.disk := by
  simp [three_survive size r x good q, rewrite]

theorem reported_read_error (size e : Nat) (r : Record) (w : IOReply) :
    consume size r (.error e) w = refusal r (.readError e) ∧
    consume size r (.short e) w = refusal r (.readShort e) := ⟨rfl, rfl⟩

/- LAW-024. Even if only two originals survive, a returned payload is
   correct. An altered record cannot return successfully without a full
   replacement. The disk postcondition concerns the modeled interval only. -/
theorem law024_record (size : Nat) (r : Record) (x payload : Bytes) (rd wr : IOReply)
    (survive : 2 ≤ r.copies.count x)
    (success : (consume size r rd wr).payload = some payload) :
    header size x = true ∧ payload = x.drop 4 ∧ rd = .full ∧
    (consume size r rd wr).after = (encoded x).disk ∧
    ((r = encoded x ∧ consume size r rd wr = healthy r x) ∨
     (r.copies.count x = 3 ∧ wr = .full ∧ consume size r rd wr = recovered x)) := by
  cases rd with
  | short n | error n => simp [consume, refusal] at success
  | full =>
    cases found : candidate r with
    | none => simp [consume, found, refusal] at success
    | some y =>
      have q := (candidate_iff r y).mp found
      have same := unique_quorum r x y survive q
      subst y
      by_cases good : header size x = true
      · by_cases full : r.copies.count x = 4
        · have same := four_equal r x full
          subst r
          rw [healthy_identity size x good] at success
          exact ⟨good, (Option.some.inj success).symm, rfl, by rw [healthy_identity size x good]; rfl,
                 Or.inl ⟨rfl, healthy_identity size x good wr⟩⟩
        · have max := List.count_le_length (a := x) (l := r.copies)
          have len : r.copies.length = 4 := rfl
          have three : r.copies.count x = 3 := by omega
          rw [three_survive size r x good three] at success
          cases wr with
          | short n | error n => simp [rewrite] at success
          | full =>
            have post : consume size r .full .full = recovered x := three_survive size r x good three .full
            exact ⟨good, (Option.some.inj success).symm, rfl, by rw [post]; rfl,
                   Or.inr ⟨three, rfl, post⟩⟩
      · simp [consume, found, good, refusal] at success

/- Byte-addressed refinement. A bit index is relative to the entire disk
   interval. Derive the affected replica from byte offsets, not an assumption
   about which replica the injected fault touched. -/
def mask (bit : Nat) := UInt8.ofNat (2 ^ (bit % 8))
def flip (bit : Nat) (x : UInt8) := x ^^^ mask bit
def invert (b : Bytes) (bit : Nat) := b.modify (bit / 8) (flip bit)

theorem flip_changes (bit : Nat) (x : UInt8) : flip bit x ≠ x := by
  have table : ∀ i : Fin 8, UInt8.ofNat (2 ^ i.val) ≠ 0 := by decide
  intro h
  have eq : x ^^^ mask bit = x ^^^ 0 := by simpa [flip] using h
  exact table ⟨bit % 8, Nat.mod_lt _ (by decide)⟩ ((UInt8.xor_right_inj x).mp eq)

theorem changed (x : Bytes) (index bit : Nat) (inside : index < x.length) :
    x.modify index (flip bit) ≠ x := by
  intro he
  have obs := congrArg (fun b : Bytes => b[index]?) he
  simp [List.getElem?_eq_getElem inside] at obs
  exact flip_changes bit _ obs

theorem modify_left (x y : Bytes) (f : UInt8 → UInt8) (i : Nat) (h : i < x.length) :
    (x ++ y).modify i f = x.modify i f ++ y := by
  induction x generalizing i with
  | nil => simp at h
  | cons a xs ih =>
    cases i with
    | zero => rfl
    | succ i =>
      simp only [List.length_cons, Nat.succ_lt_succ_iff] at h
      exact congrArg (a :: ·) (ih i h)

theorem modify_right (x y : Bytes) (f : UInt8 → UInt8) (i : Nat) (h : x.length ≤ i) :
    (x ++ y).modify i f = x ++ y.modify (i - x.length) f := by
  induction x generalizing i with
  | nil => simp
  | cons a xs ih =>
    cases i with
    | zero => simp at h
    | succ i =>
      simp only [List.length_cons, Nat.succ_le_succ_iff] at h
      simpa [List.modify_cons] using congrArg (a :: ·) (ih i h)

def corrupt (x : Bytes) (index bit : Nat) : Record :=
  let n := x.length
  if index < n then ⟨x.modify index (flip bit), x, x, x⟩
  else if index - n < n then ⟨x, x.modify (index - n) (flip bit), x, x⟩
  else if index - n - n < n then ⟨x, x, x.modify (index - n - n) (flip bit), x⟩
  else ⟨x, x, x, x.modify (index - n - n - n) (flip bit)⟩

theorem bit_placement (x : Bytes) (index bit : Nat) (bound : index < 4 * x.length) :
    (corrupt x index bit).disk = (encoded x).disk.modify index (flip bit) ∧
    (corrupt x index bit).copies.count x = 3 := by
  change _ = (x ++ (x ++ (x ++ x))).modify _ _ ∧ _
  by_cases a : index < x.length
  · rw [modify_left x _ _ index a]
    simp [corrupt, a, Record.disk, Record.copies, changed x index bit a]
  rw [modify_right x _ _ index (by omega)]
  by_cases b : index - x.length < x.length
  · rw [modify_left x _ _ _ b]
    simp [corrupt, a, b, Record.disk, Record.copies, changed x _ bit b]
  rw [modify_right x _ _ _ (by omega)]
  by_cases c : index - x.length - x.length < x.length
  · rw [modify_left x _ _ _ c]
    simp [corrupt, a, b, c, Record.disk, Record.copies, changed x _ bit c]
  rw [modify_right x _ _ _ (by omega)]
  have d : index - x.length - x.length - x.length < x.length := by omega
  simp [corrupt, a, b, c, Record.disk, Record.copies, changed x _ bit d]

theorem one_bit_exact (size bit : Nat) (x : Bytes) (good : header size x)
    (bound : bit < 8 * (encoded x).disk.length) :
    let r := corrupt x (bit / 8) bit
    r.disk = invert (encoded x).disk bit ∧ consume size r .full .full = recovered x := by
  simp only [Record.disk, encoded, List.length_append] at bound
  have h := bit_placement x (bit / 8) bit (by omega)
  exact ⟨h.1, three_survive size _ x good h.2 .full⟩

theorem triple_forgery (size : Nat) (original wrong : Bytes)
    (bad : original ≠ wrong) (good : header size wrong) :
    consume size ⟨wrong, wrong, wrong, original⟩ .full .full = recovered wrong ∧
    (encoded wrong).disk ≠ (encoded original).disk := by
  constructor
  · apply three_survive size _ wrong good
    simp [Record.copies, bad]
  · intro eq
    have len := congrArg List.length eq
    simp [Record.disk, encoded] at len
    have same := congrArg (List.take wrong.length) eq
    have hl : wrong.length = original.length := by omega
    simp [Record.disk, encoded, hl] at same
    exact bad same.symm

/- The backend fragments load three full 64-bit words at offsets 0, 8
   and 16. The traces list architectural destinations, not bus transactions.
   AArch64 can rewrite a corrupt third word without comparing it. -/
inductive CPU where
  | x86
  | arm
  deriving Repr, DecidableEq

structure Triple where
  a : UInt64
  b : UInt64
  c : UInt64
  deriving Repr, DecidableEq

structure Vote where
  value : Option UInt64
  after : Triple
  mismatch : Bool
  writtenOffsets : List Nat
  exit : Option Nat
  deriving Repr, DecidableEq

def copies (x : UInt64) : Triple := ⟨x,x,x⟩

def noPair (m : Triple) : Vote := ⟨none, m, true, [], some 66⟩

/- Direct branch order and store offsets from recover_word. -/
def xVote (m : Triple) : Vote :=
  if m.a == m.b then
    if m.a == m.c then ⟨some m.a, m, false, [], none⟩
    else ⟨some m.a, {m with c := m.a}, true, [16], none⟩
  else if m.a == m.c then ⟨some m.a, {m with b := m.a}, true, [8], none⟩
  else if m.b == m.c then ⟨some m.b, {m with a := m.b}, true, [0], none⟩
  else noPair m

def storeThree (x : UInt64) (mismatch : Bool) : Vote :=
  ⟨some x, copies x, mismatch, [0,8,16], none⟩

/- Direct branch order and unconditional STP, STR of op_VOTE. -/
def armVote (m : Triple) : Vote :=
  if m.a == m.b then storeThree m.a false
  else if m.a == m.c then storeThree m.a true
  else if m.b == m.c then storeThree m.b true
  else noPair m

def vote (cpu : CPU) (m : Triple) :=
  match cpu with
  | .x86 => xVote m
  | .arm => armVote m

theorem refines_recover (cpu : CPU) (m : Triple) :
    (vote cpu m).value = Kern.recover m.a m.b m.c := by
  cases cpu <;> by_cases ab : m.a = m.b <;> by_cases ac : m.a = m.c <;> by_cases bc : m.b = m.c <;>
    simp_all [vote, xVote, armVote, Kern.recover, noPair, storeThree]

def permittedStores (cpu : CPU) (offsets : List Nat) :=
  match cpu with
  | .arm => offsets = [0,8,16]
  | .x86 => offsets = [] ∨ offsets = [0] ∨ offsets = [8] ∨ offsets = [16]

theorem store_post (cpu : CPU) (m : Triple) (x : UInt64)
    (result : (vote cpu m).value = some x) :
    (vote cpu m).after = copies x ∧ (vote cpu m).exit = none ∧
    permittedStores cpu (vote cpu m).writtenOffsets := by
  rcases m with ⟨a,b,c⟩
  cases cpu <;> by_cases ab : a = b <;> by_cases ac : a = c <;> by_cases bc : b = c <;>
    simp_all [vote, xVote, armVote, noPair, storeThree, permittedStores, copies]

theorem law023_no_pair (cpu : CPU) (a b c : UInt64) (ab : a ≠ b) (ac : a ≠ c) (bc : b ≠ c) :
    vote cpu ⟨a,b,c⟩ = noPair ⟨a,b,c⟩ ∧
    (vote cpu ⟨a,b,c⟩).value = none := by
  constructor
  · cases cpu <;> simp [vote, xVote, armVote, ab, ac, bc]
  · rw [refines_recover]
    exact Kern.noAgreement a b c ab ac bc

def restored (cpu : CPU) (m : Triple) (x : UInt64) :=
  (vote cpu m).value = some x ∧ (vote cpu m).after = copies x ∧
  (vote cpu m).exit = none ∧ permittedStores cpu (vote cpu m).writtenOffsets

theorem restore_of_recover (cpu : CPU) (m : Triple) (x : UInt64)
    (good : Kern.recover m.a m.b m.c = some x) : restored cpu m x := by
  have eq := (refines_recover cpu m).trans good
  exact ⟨eq, store_post cpu m x eq⟩

theorem law024_vote (cpu : CPU) (x damaged : UInt64) :
    restored cpu ⟨damaged,x,x⟩ x ∧ restored cpu ⟨x,damaged,x⟩ x ∧ restored cpu ⟨x,x,damaged⟩ x := by
  have h := Kern.oneWordFault x damaged
  exact ⟨restore_of_recover _ _ _ h.1, restore_of_recover _ _ _ h.2.1, restore_of_recover _ _ _ h.2.2⟩

theorem arm_masking (x damaged : UInt64) (different : x ≠ damaged) :
    (vote .x86 ⟨x,x,damaged⟩).mismatch = true ∧
    (vote .arm ⟨x,x,damaged⟩).mismatch = false ∧ restored .arm ⟨x,x,damaged⟩ x := by
  exact ⟨by simp [vote, xVote, different], by simp [vote, armVote, storeThree],
         (law024_vote .arm x damaged).2.2⟩

theorem correlated_vote (cpu : CPU) (x wrong : UInt64) (ne : wrong ≠ x) :
    (vote cpu ⟨wrong,wrong,x⟩).value ≠ some x ∧
    (vote cpu ⟨wrong,wrong,x⟩).after = copies wrong := by
  constructor
  · rw [refines_recover]
    exact Kern.commonFault x wrong ne
  · exact (law024_vote cpu wrong x).2.2.2.1

/- Only these finite byte strings are admitted. The instruction subset
   and Linux exit semantics below remain reviewed assumptions. -/
def x86Bytes : Bytes := [
  0x48,0x8b,0x02,0x48,0x8b,0x4a,0x08,0x4c,0x8b,0x42,0x10,
  0x48,0x39,0xc8,0x75,0x0b,0x4c,0x39,0xc0,0x74,0x2c,0x48,0x89,0x42,0x10,0xeb,0x26,
  0x4c,0x39,0xc0,0x75,0x06,0x48,0x89,0x42,0x08,0xeb,0x1b,
  0x4c,0x39,0xc1,0x75,0x08,0x48,0x89,0xc8,0x48,0x89,0x02,0xeb,0x0e,
  0xbf,0x42,0x00,0x00,0x00,0xb8,0x3c,0x00,0x00,0x00,0x0f,0x05,0x0f,0x0b]

def armBytes : Bytes := [
  0x40,0x04,0x40,0xa9,0x43,0x08,0x40,0xf9,0x1f,0x00,0x01,0xeb,0xc0,0x00,0x00,0x54,
  0x1f,0x00,0x03,0xeb,0x80,0x00,0x00,0x54,0x3f,0x00,0x03,0xeb,0xa1,0x00,0x00,0x54,
  0xe0,0x03,0x01,0xaa,0x40,0x00,0x00,0xa9,0x40,0x08,0x00,0xf9,0x05,0x00,0x00,0x14,
  0x40,0x08,0x80,0xd2,0xa8,0x0b,0x80,0xd2,0x01,0x00,0x00,0xd4,0x00,0x00,0x20,0xd4]

def encoding (cpu : CPU) := match cpu with | .x86 => x86Bytes | .arm => armBytes

/- A finite decoder for the vote and watch fragments. Registers a,b,c are
   rax,rcx,r8 on x86 and x0,x1,x3 on AArch64. The fragment base register
   always points at three distinct successive 64-bit memory slots. -/
inductive Op where
  | loadA | loadB | loadAB | loadC
  | cmpAB | cmpAC | cmpBC | selectB | cmpOne | materialize
  | storeA | storeB | storeC | storeAB
  | status (n : Nat) | number (n : Nat)
  deriving DecidableEq

inductive Block where
  | done
  | step (op : Op) (rest : Block)
  | branch (equal different : Block)
  | exitCall
  | invalid
  deriving DecidableEq

/- Jumps in the admitted subset are forward only. For x86-64 the
   displacement starts just past the instruction. AArch64 offsets are
   in 4-byte instructions, relative to the current instruction. -/
def decodeX : Nat → List Nat → Block
  | 0, _ => .invalid
  | _+1, [] => .done
  | n+1, 0x48::0x8b::0x02::r => .step .loadA (decodeX n r)
  | n+1, 0x48::0x8b::0x4a::8::r => .step .loadB (decodeX n r)
  | n+1, 0x4c::0x8b::0x42::16::r => .step .loadC (decodeX n r)
  | n+1, 0x48::0x83::0xf8::1::r => .step .cmpOne (decodeX n r)
  | n+1, 0x0f::0x94::0xc0::0x0f::0xb6::0xc0::r => .step .materialize (decodeX n r)
  | n+1, 0x48::0x39::0xc8::r => .step .cmpAB (decodeX n r)
  | n+1, 0x4c::0x39::0xc0::r => .step .cmpAC (decodeX n r)
  | n+1, 0x4c::0x39::0xc1::r => .step .cmpBC (decodeX n r)
  | n+1, 0x74::d::r =>
    if d < 128 ∧ d ≤ r.length then .branch (decodeX n (r.drop d)) (decodeX n r) else .invalid
  | n+1, 0x75::d::r =>
    if d < 128 ∧ d ≤ r.length then .branch (decodeX n r) (decodeX n (r.drop d)) else .invalid
  | n+1, 0xeb::d::r =>
    if d < 128 ∧ d ≤ r.length then decodeX n (r.drop d) else .invalid
  | n+1, 0x48::0x89::0xc8::r => .step .selectB (decodeX n r)
  | n+1, 0x48::0x89::0x02::r => .step .storeA (decodeX n r)
  | n+1, 0x48::0x89::0x42::8::r => .step .storeB (decodeX n r)
  | n+1, 0x48::0x89::0x42::16::r => .step .storeC (decodeX n r)
  | n+1, 0xbf::i::0::0::0::r => .step (.status i) (decodeX n r)
  | n+1, 0xb8::i::0::0::0::r => .step (.number i) (decodeX n r)
  | _+1, [0x0f, 5, 0x0f, 0x0b] => .exitCall
  | _, _ => .invalid

def decodeArm : Nat → List Nat → Block
  | 0, _ => .invalid
  | _+1, [] => .done
  | n+1, 0x40::4::0x40::0xa9::r => .step .loadAB (decodeArm n r)
  | n+1, 0x43::8::0x40::0xf9::r => .step .loadC (decodeArm n r)
  | n+1, 0x1f::4::0::0xf1::r => .step .cmpOne (decodeArm n r)
  | n+1, 0xe0::0x17::0x9f::0x9a::r => .step .materialize (decodeArm n r)
  | n+1, 0x60::8::0x80::0xd2::r => .step (.status 67) (decodeArm n r)
  | n+1, 0x1f::0::1::0xeb::r => .step .cmpAB (decodeArm n r)
  | n+1, 0x1f::0::3::0xeb::r => .step .cmpAC (decodeArm n r)
  | n+1, 0x3f::0::3::0xeb::r => .step .cmpBC (decodeArm n r)
  | n+1, i::0::0::0x54::r =>
    let d := i / 32 * 4
    if 4 ≤ d ∧ d ≤ r.length + 4 then
      let taken := decodeArm n (r.drop (d-4))
      let next := decodeArm n r
      if i % 32 = 0 then .branch taken next
      else if i % 32 = 1 then .branch next taken
      else .invalid
    else .invalid
  | n+1, 0xe0::3::1::0xaa::r => .step .selectB (decodeArm n r)
  | n+1, 0x40::0::0::0xa9::r => .step .storeAB (decodeArm n r)
  | n+1, 0x40::8::0::0xf9::r => .step .storeC (decodeArm n r)
  | n+1, i::0::0::0x14::r =>
    if 0 < i ∧ i * 4 ≤ r.length + 4 then decodeArm n (r.drop (i * 4 - 4)) else .invalid
  | n+1, 0x40::8::0x80::0xd2::r => .step (.status 66) (decodeArm n r)
  | n+1, 0xa8::0x0b::0x80::0xd2::r => .step (.number 93) (decodeArm n r)
  | _+1, [1, 0, 0, 0xd4, 0, 0, 0x20, 0xd4] => .exitCall
  | _, _ => .invalid

def decode (cpu : CPU) (code : Bytes) : Block :=
  match cpu with
  | .x86 => decodeX 16 (code.map UInt8.toNat)
  | .arm => decodeArm 16 (code.map UInt8.toNat)

def layout (cpu : CPU) : Block :=
  let die := Block.step (.status 66) (.step (.number (if cpu == .x86 then 60 else 93)) .exitCall)
  match cpu with
  | .x86 =>
    .step .loadA (.step .loadB (.step .loadC (.step .cmpAB
      (.branch (.step .cmpAC (.branch .done (.step .storeC .done)))
        (.step .cmpAC (.branch (.step .storeB .done)
          (.step .cmpBC (.branch (.step .selectB (.step .storeA .done)) die))))))))
  | .arm =>
    let rewrite := Block.step .storeAB (.step .storeC .done)
    .step .loadAB (.step .loadC (.step .cmpAB
      (.branch rewrite (.step .cmpAC (.branch rewrite
        (.step .cmpBC (.branch (.step .selectB rewrite) die)))))))

set_option maxRecDepth 4096 in
theorem decoded_layout (cpu : CPU) : decode cpu (encoding cpu) = layout cpu := by
  cases cpu <;> decide

structure Machine where
  regs : Triple
  slots : Triple
  equal : Bool := false
  mismatch : Bool := false
  stores : List Nat := []
  status : Option Nat := none
  number : Option Nat := none

def compareWords (s : Machine) (x y : UInt64) :=
  {s with equal := x == y, mismatch := s.mismatch || x != y}

def advance (s : Machine) (op : Op) : Machine :=
  match op with
  | .loadA => {s with regs := {s.regs with a := s.slots.a}}
  | .loadB => {s with regs := {s.regs with b := s.slots.b}}
  | .loadAB => {s with regs := {s.regs with a := s.slots.a, b := s.slots.b}}
  | .loadC => {s with regs := {s.regs with c := s.slots.c}}
  | .cmpOne => compareWords s s.regs.a 1
  | .materialize => {s with regs := {s.regs with a := if s.equal then 1 else 0}}
  | .cmpAB => compareWords s s.regs.a s.regs.b
  | .cmpAC => compareWords s s.regs.a s.regs.c
  | .cmpBC => compareWords s s.regs.b s.regs.c
  | .selectB => {s with regs := {s.regs with a := s.regs.b}}
  | .storeA => {s with slots := {s.slots with a := s.regs.a}, stores := s.stores ++ [0]}
  | .storeB => {s with slots := {s.slots with b := s.regs.a}, stores := s.stores ++ [8]}
  | .storeC => {s with slots := {s.slots with c := s.regs.a}, stores := s.stores ++ [16]}
  | .storeAB => {s with slots := {s.slots with a := s.regs.a, b := s.regs.a},
                        stores := s.stores ++ [0,8]}
  | .status i => {s with status := some i}
  | .number i => {s with number := some i}

def execute (cpu : CPU) (s : Machine) : Block → Option Vote
  | .invalid => none
  | .done => some ⟨some s.regs.a, s.slots, s.mismatch, s.stores, none⟩
  | .step op rest => execute cpu (advance s op) rest
  | .branch yes no => if s.equal then execute cpu s yes else execute cpu s no
  | .exitCall =>
    if s.number = some (if cpu == .x86 then 60 else 93) ∧ s.status ≠ none then
      some ⟨none, s.slots, s.mismatch, s.stores, s.status⟩
    else none

def runBytes (cpu : CPU) (code : Bytes) (regs m : Triple) : Option Vote :=
  execute cpu {regs, slots := m} (decode cpu code)

theorem byte_refinement (cpu : CPU) (regs m : Triple) :
    runBytes cpu (encoding cpu) regs m = some (vote cpu m) := by
  unfold runBytes
  rw [decoded_layout]
  cases cpu <;> by_cases ab : m.a = m.b <;> by_cases ac : m.a = m.c <;> by_cases bc : m.b = m.c <;>
    simp_all [layout, execute, advance, compareWords, vote, xVote, armVote, noPair, storeThree, copies]

def recognized (cpu : CPU) (code : Bytes) (regs m : Triple) : Option Vote :=
  if code == encoding cpu then runBytes cpu code regs m else none

theorem binding (cpu : CPU) (code : Bytes) (regs m : Triple) (out : Vote) :
    recognized cpu code regs m = some out ↔ code = encoding cpu ∧ vote cpu m = out := by
  by_cases h : code = encoding cpu
  · simp [h, recognized, byte_refinement]
  · simp [h, recognized]


/- In the sample, v == x compares the vote result with the original
   argument. Register setup and the stability of that argument are premises.
   The x86 SETE and MOVZX pair writes one full canonical Boolean. -/
def watchBytes : CPU → Bytes
  | .x86 => [0x48,0x83,0xf8,1,0x74,0x0e,0xbf,67,0,0,0,0xb8,60,0,0,0,0x0f,5,0x0f,0x0b]
  | .arm => [0x1f,4,0,0xf1,0xa0,0,0,0x54,0x60,8,0x80,0xd2,0xa8,0x0b,0x80,0xd2,
             1,0,0,0xd4,0,0,0x20,0xd4]

def equalityBytes : CPU → Bytes
  | .x86 => [0x48,0x39,0xc8,0x0f,0x94,0xc0,0x0f,0xb6,0xc0]
  | .arm => [0x1f,0,1,0xeb,0xe0,0x17,0x9f,0x9a]

def watchLayout (cpu : CPU) : Block :=
  .step .cmpOne (.branch .done
    (.step (.status 67) (.step (.number (if cpu == .x86 then 60 else 93)) .exitCall)))

def guardBytes (cpu : CPU) := equalityBytes cpu ++ watchBytes cpu

theorem watch_layout (cpu : CPU) :
    decode cpu (watchBytes cpu) = watchLayout cpu ∧
    decode cpu (guardBytes cpu) = .step .cmpAB (.step .materialize (watchLayout cpu)) := by
  cases cpu <;> decide

/- No exit means that control reaches the instruction after watch. -/
def checkExit (cpu : CPU) (code : Bytes) (regs slots : Triple) : Option (Option Nat) :=
  (runBytes cpu code regs slots).map Vote.exit

theorem watch_exact (cpu : CPU) (regs slots : Triple) :
    checkExit cpu (watchBytes cpu) regs slots = some (if regs.a = 1 then none else some 67) := by
  unfold checkExit runBytes
  rw [(watch_layout cpu).1]
  by_cases h : regs.a = 1 <;> simp [watchLayout, execute, advance, compareWords, h]

theorem guard_exact (cpu : CPU) (regs slots : Triple) :
    checkExit cpu (guardBytes cpu) regs slots =
      some (if regs.a = regs.b then none else some 67) := by
  unfold checkExit runBytes
  rw [(watch_layout cpu).2]
  by_cases h : regs.a = regs.b <;> simp [watchLayout, execute, advance, compareWords, h]

/- Return the first failed vote or guard. A successful guard proceeds
   to the actual second read of the repaired slots. -/
def checkedRead (cpu : CPU) (guard : Bytes) (regs m : Triple) (original : UInt64) :
    Option (Except Nat UInt64) := do
  let first ← runBytes cpu (encoding cpu) regs m
  if let some status := first.exit then return .error status
  let v ← first.value
  let stop ← checkExit cpu guard ⟨v,original,regs.c⟩ first.after
  if let some status := stop then return .error status
  let last ← runBytes cpu (encoding cpu) regs first.after
  return .ok (← last.value)

theorem checked_vote (cpu : CPU) (regs m : Triple) (original v : UInt64)
    (h : (vote cpu m).value = some v) :
    checkedRead cpu (guardBytes cpu) regs m original =
      some (if v = original then .ok original else .error 67) := by
  obtain ⟨after, status, _⟩ := store_post cpu m v h
  have again (x : UInt64) : (vote cpu (copies x)).value = some x := (law024_vote cpu x x).1.1
  by_cases eq : v = original <;>
    simp [checkedRead, byte_refinement, status, h, after, guard_exact, again, eq]

theorem checked_refusal (cpu : CPU) (regs : Triple) (a b c original : UInt64)
    (ab : a ≠ b) (ac : a ≠ c) (bc : b ≠ c) :
    checkedRead cpu (guardBytes cpu) regs ⟨a,b,c⟩ original = some (.error 66) := by
  simp [checkedRead, byte_refinement, (law023_no_pair cpu a b c ab ac bc).1, noPair]

/- The original is an independent, stable reference. No restriction is
   placed on which slots change or how many bits in them change. -/
def majority (m : Triple) (x : UInt64) : Prop :=
  (m.a = x ∧ m.b = x) ∨ (m.a = x ∧ m.c = x) ∨ (m.b = x ∧ m.c = x)

theorem majority_iff (m : Triple) (x : UInt64) :
    Kern.recover m.a m.b m.c = some x ↔ majority m x := by
  unfold Kern.recover majority
  simp only [beq_iff_eq]
  grind

theorem guarded_success (cpu : CPU) (regs m : Triple) (original result : UInt64) :
    checkedRead cpu (guardBytes cpu) regs m original = some (.ok result) ↔
      result = original ∧ majority m original := by
  rw [← majority_iff, ← refines_recover cpu]
  cases h : (vote cpu m).value with
  | some v =>
    rw [checked_vote cpu regs m original v h]
    by_cases eq : v = original <;> simp [eq] <;> grind
  | none =>
    have distinct : m.a ≠ m.b ∧ m.a ≠ m.c ∧ m.b ≠ m.c := by
      rw [refines_recover] at h
      simp [Kern.recover] at h
      grind
    obtain ⟨ab, ac, bc⟩ := distinct
    rw [checked_refusal cpu regs m.a m.b m.c original ab ac bc]
    simp

end Kern.Recovery

#print axioms Kern.Recovery.header_iff
#print axioms Kern.Recovery.candidate_iff
#print axioms Kern.Recovery.two_disagree
#print axioms Kern.Recovery.healthy_identity
#print axioms Kern.Recovery.invalid_quorum
#print axioms Kern.Recovery.law023_record
#print axioms Kern.Recovery.reported_read_error
#print axioms Kern.Recovery.repair_short_commits_prefix
#print axioms Kern.Recovery.repair_error_preserved
#print axioms Kern.Recovery.law024_record
#print axioms Kern.Recovery.one_bit_exact
#print axioms Kern.Recovery.triple_forgery
#print axioms Kern.Recovery.refines_recover
#print axioms Kern.Recovery.law023_no_pair
#print axioms Kern.Recovery.law024_vote
#print axioms Kern.Recovery.arm_masking
#print axioms Kern.Recovery.correlated_vote
#print axioms Kern.Recovery.decoded_layout
#print axioms Kern.Recovery.byte_refinement
#print axioms Kern.Recovery.binding
#print axioms Kern.Recovery.watch_layout
#print axioms Kern.Recovery.watch_exact
#print axioms Kern.Recovery.guard_exact
#print axioms Kern.Recovery.checked_vote
#print axioms Kern.Recovery.checked_refusal
#print axioms Kern.Recovery.majority_iff
#print axioms Kern.Recovery.guarded_success
