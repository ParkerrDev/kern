import LinuxOutput
import DesktopBridge

/- The input contains the UTF-16 code units before the first NUL.
   This models the console host's decimal subset, not a shell. -/
namespace WindowsArguments
open Decimal (Byte Word)
open LinuxArguments (parse spec words)
abbrev Wide := BitVec 16
abbrev Text := List Wide

def space (u : Wide) := u == 32 || u == 9

def skip : Text → Text
  | [] => []
  | u :: us => if space u then skip us else u :: us

/- Ignore the executable name. For an operand, collect bytes in reverse
   order until the first unquoted separator, then read them in order. -/
def scan (operand quoted : Bool) (rev : List Byte) : Text → Option (List Byte × Text)
  | [] => if quoted then none else some (rev.reverse, [])
  | u :: us =>
    if !quoted && space u then some (rev.reverse, skip us)
    else if u = 34 then
      if operand && quoted && us.head? == some 34 then none
      else scan operand (!quoted) rev us
    else if !operand then scan false quoted rev us
    else if u.toNat > 127 ∨ rev.length = 32768 then none
    else scan true quoted (u.truncate 8 :: rev) us

def fields : Nat → Text → Option (List (List Byte))
  | 0, input => if input.isEmpty then some [] else none
  | n+1, input => (scan true false [] input).bind fun (bs, rest) =>
    (fields n rest).map (bs :: ·)

def read : Nat → Text → Option (List Word)
  | 0, input => if input.isEmpty then some [] else none
  | n+1, input => (scan true false [] input).bind fun (bs, rest) =>
    (parse .desktop bs).bind fun i => (read n rest).map (BitVec.ofInt 64 i :: ·)

def start (n : Nat) (input : Text) :=
  (scan false false [] (skip input)).bind fun (_, rest) => read n rest

/- Narrowing never turns a non-ASCII code unit with a digit in its low
   byte into an accepted digit. This covers the whole operand suffix,
   including separators and any quoted fragments. -/
def ascii (s : Text) : Prop := ∀ u ∈ s, u.toNat ≤ 127

theorem ascii_cons (u : Wide) (us : Text) :
    ascii (u :: us) ↔ u.toNat ≤ 127 ∧ ascii us := by
  simp [ascii]

theorem separator (u : Wide) (h : space u = true) : u.toNat ≤ 127 := by
  simp [space] at h
  rcases h with rfl | rfl <;> decide

theorem skipped (s : Text) (h : ascii (skip s)) : ascii s := by
  induction s with
  | nil => exact h
  | cons u us ih =>
    rw [skip] at h
    split at h
    · exact (ascii_cons _ _).2 ⟨separator u (by assumption), ih h⟩
    · exact h

theorem scanned (s : Text) (q : Bool) (rev bs : List Byte) (rest : Text)
    (run : scan true q rev s = some (bs, rest)) (tail : ascii rest) : ascii s := by
  induction s generalizing q rev with
  | nil => simp [ascii]
  | cons u us ih =>
    rw [ascii_cons]
    rw [scan] at run
    split at run
    · rename_i h
      cases run
      exact ⟨separator u (Bool.and_eq_true_iff.mp h).2, skipped _ tail⟩
    split at run
    · subst u
      split at run
      · contradiction
      · exact ⟨by decide, ih _ _ run⟩
    simp only [Bool.not_true, Bool.false_eq_true, ite_false] at run
    split at run
    · contradiction
    · rename_i h
      exact ⟨by omega, ih _ _ run⟩

theorem ascii_only (n : Nat) (s : Text) (vs : List Word)
    (run : read n s = some vs) : ascii s := by
  induction n generalizing s vs with
  | zero => cases s <;> simp [read, ascii] at *
  | succ n ih =>
    rw [read] at run
    cases e : scan true false [] s with
    | none => simp [e] at run
    | some p =>
      obtain ⟨bs, rest⟩ := p
      apply scanned _ _ _ _ _ e
      cases h : parse .desktop bs <;> cases r : read n rest <;> simp [e, h, r] at run
      exact ih _ _ r

/- Parsing each argument as soon as it is copied has the same result as
   splitting first, then applying the unbounded signed specification. -/
theorem exact_read (n : Nat) (input : Text) :
    read n input = (fields n input).bind words := by
  induction n generalizing input with
  | zero => simp only [read, fields]; split <;> rfl
  | succ n ih =>
    simp only [read, fields, LinuxArguments.parse_exact]
    cases scan true false [] input with
    | none => rfl
    | some p =>
      obtain ⟨bs, rest⟩ := p
      simp only [Option.bind_some, ih]
      cases fields n rest <;> cases hs : spec bs <;> simp [words, hs]

theorem accepted (n : Nat) (s : Text) (vs : List Word) (run : start n s = some vs) :
    ∃ bs rest, scan false false [] (skip s) = some (bs, rest) ∧
      ascii rest ∧ (fields n rest).bind words = some vs := by
  unfold start at run
  cases e : scan false false [] (skip s) with
  | none => simp [e] at run
  | some p =>
    obtain ⟨bs, rest⟩ := p
    simp only [e, Option.bind_some] at run
    exact ⟨bs, rest, rfl, ascii_only n rest vs run, (exact_read n rest).symm.trans run⟩

def widen (b : Byte) : Wide := b.zeroExtend 16

def safe (b : Byte) : Prop := 45 ≤ b.toNat ∧ b.toNat ≤ 57

theorem safe_digits (n : Nat) : ∀ b ∈ LinuxOutput.digits n, safe b := by
  induction n using Nat.strongRecOn with
  | ind n ih =>
    have digit : ∀ d : Fin 10, safe (LinuxOutput.byte d.val) := by
      unfold safe LinuxOutput.byte
      decide
    rw [LinuxOutput.split_digits]
    split
    · rename_i h
      simpa using digit ⟨n,h⟩
    · simp only [List.mem_append, List.mem_singleton]
      intro b h
      rcases h with h | rfl
      · exact ih (n / 10) (by omega) b h
      · exact digit ⟨n % 10,by omega⟩

theorem copy (bs rev : List Byte) (tail : Text)
    (ok : ∀ b ∈ bs, safe b) (room : rev.length + bs.length ≤ 32768) :
    scan true true rev (bs.map widen ++ tail) =
      scan true true (bs.reverse ++ rev) tail := by
  induction bs generalizing rev with
  | nil => simp
  | cons b bs ih =>
    have range : 45 ≤ (widen b).toNat ∧ (widen b).toNat ≤ 57 := by
      have h := ok b (by simp)
      unfold safe at h
      simp [widen, Nat.mod_eq_of_lt (show b.toNat < 65536 by omega)]
      exact h
    have ne : widen b ≠ 34#16 := by
      intro h
      rw [h] at range
      contradiction
    simp only [List.length_cons] at room
    rw [List.map_cons, List.cons_append, scan]
    simp [ne, show ¬ (widen b).toNat > 127 by omega,
      show rev.length ≠ 32768 by omega, show (widen b).truncate 8 = b by simp [widen], ih (b :: rev)
        (fun c hc => ok c (by simp [hc])) (by simp; omega)]

/- Include one tab after each quoted token. The next token always starts
   with a quote, so skipping separators cannot consume its first digit. -/
def encode : List Word → Text
  | [] => []
  | v :: vs => 34 :: ((LinuxOutput.token v).map widen ++ 34 :: 9 :: encode vs)

theorem skip_encode (vs : List Word) : skip (encode vs) = encode vs := by
  cases vs <;> rfl

theorem one (v : Word) (vs : List Word) :
    scan true false [] (encode (v :: vs)) = some (LinuxOutput.token v, encode vs) := by
  have ok : ∀ b ∈ LinuxOutput.token v, safe b := by
    unfold LinuxOutput.token
    dsimp
    split
    · simp only [List.mem_cons]
      intro b h
      rcases h with rfl | h
      · unfold safe; decide
      · exact safe_digits _ b h
    · exact safe_digits _
  have room := (LinuxOutput.size v).2
  simp [LinuxOutput.line] at room
  rw [encode, scan]
  change scan true true [] _ = _
  rw [copy _ _ _ ok (by simp; omega)]
  simp [scan, space, skip_encode]

theorem roundtrip (n : Nat) (vs : List Word) :
    read n (encode vs) = if n = vs.length then some vs else none := by
  induction n generalizing vs with
  | zero => cases vs <;> rfl
  | succ n ih =>
    cases vs with
    | nil => rfl
    | cons v vs =>
      simp [read, one, LinuxArguments.parse_exact, LinuxOutput.read_token,
        BitVec.ofInt_toInt, ih, apply_ite (Option.map _)]

def command (path : Text) (vs : List Word) : Text :=
  34 :: (path ++ 34 :: 32 :: encode vs)

def validPath (path : Text) : Prop := ∀ u ∈ path, u ≠ 0 ∧ u ≠ 34

theorem skip_path (path : Text) (vs : List Word) (ok : validPath path) :
    scan false true [] (path ++ 34 :: 32 :: encode vs) = some ([], encode vs) := by
  induction path with
  | nil =>
    change some ([], skip (encode vs)) = _
    rw [skip_encode]
  | cons u us ih =>
    have ne : u ≠ 34#16 := (ok u (by simp)).2
    rw [List.cons_append, scan]
    simp [ne]
    exact ih (fun x hx => ok x (by simp [hx]))

theorem invocation (n : Nat) (path : Text) (vs : List Word) (ok : validPath path) :
    start n (command path vs) = if n = vs.length then some vs else none := by
  change (scan false true [] (path ++ 34 :: 32 :: encode vs)).bind _ = _
  rw [skip_path path vs ok]
  exact roundtrip n vs

open Kern.WordProof (Env)
open Kern.WordReplay (CPU Bytes)
open Slop.WordStack (Frame Caller Memory prepare)
open Slop.DesktopBridge (Linked handoff transfers args)

/- The host stores argument i in cell base+i of its local array. -/
def array (base : Nat) (before : Memory) (vs : List Word) : Memory :=
  fun i => if base ≤ i then vs[i-base]?.getD (before i) else before i

theorem linked {n distance : Nat} {cpu : CPU} {raw image : Bytes}
    (bridge : Linked cpu true raw image n distance)
    (f : Frame n) (c : Caller) (base : Nat) (room : base+n < 2^61)
    (path : Text) (ok : validPath path) (vs : Env n) :
    (start n (command path (List.ofFn vs))).bind (fun values =>
      handoff cpu (transfers cpu image.length n raw) f c (array base c.mem values) base) =
      some (prepare f cpu c vs) := by
  have layout : args n (array base c.mem (List.ofFn vs)) base = vs := by
    funext i
    simp [args, array, i.isLt]
  rw [invocation _ _ _ ok, List.length_ofFn, ite_eq_left rfl, Option.bind_some,
      bridge.2.1 f c _ base room, layout]

end WindowsArguments
