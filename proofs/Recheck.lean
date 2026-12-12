import Init

/- Cache-free verification of a single build invocation. All identifications
   below are mathematical byte equality. Receipts use SHA-256 externally. -/
namespace Recheck

abbrev Bytes := List UInt8

structure Format where
  sat : Bytes
  unsat : Bytes
  satWidth : Nat
  unsatWidth : Nat
  expectationOffset : Nat
  stride : Nat
  maxQueries : Nat
  maxBytes : Nat

def profile : Format :=
  ⟨[115, 97, 116, 10], [117, 110, 115, 97, 116, 10], 4, 6, 24, 40, 32768, 1048576⟩

/- An ordinary refutation expects unsat. Consistent preconditions and the
   independent strict-mode challenge instead require sat. -/
inductive Obligation where
  | refute | consistency | challenge

def expected : Obligation → Bool
  | .refute => false
  | .consistency | .challenge => true

def word (sat : Bool) : Bytes := if sat then profile.sat else profile.unsat

def token (f : Format) (raw : Bytes) : Option (Bool × Bytes) :=
  if raw.take f.satWidth = f.sat then some (true, raw.drop f.satWidth) else
  if raw.take f.unsatWidth = f.unsat then some (false, raw.drop f.unsatWidth)
  else none

theorem token_iff {raw rest : Bytes} {sat : Bool} :
    token profile raw = some (sat, rest) ↔ raw = word sat ++ rest := by
  constructor
  · intro ok
    unfold token at ok
    split at ok
    · rename_i equal
      cases ok
      have h := List.take_append_drop profile.satWidth raw
      rw [equal] at h
      exact h.symm
    · split at ok
      · rename_i equal
        cases ok
        have h := List.take_append_drop profile.unsatWidth raw
        rw [equal] at h
        exact h.symm
      · cases ok
  · intro h
    subst raw
    cases sat <;> rfl

def parse (f : Format) : List Obligation → Bytes → Bool
  | [], raw => raw.isEmpty
  | q :: qs, raw =>
    match token f raw with
    | none => false
    | some (value, rest) => value == expected q && parse f qs rest

def transcript (qs : List Obligation) : Bytes := qs.flatMap (word ∘ expected)

theorem exact_reply (f : Format) (linked : f = profile) (qs : List Obligation) (raw : Bytes) :
    parse f qs raw = true ↔ raw = transcript qs := by
  subst f
  induction qs generalizing raw with
  | nil => simp [parse, transcript]
  | cons q qs ih =>
    change parse profile (q :: qs) raw = true ↔ raw = word (expected q) ++ transcript qs
    constructor
    · intro ok
      cases t : token profile raw with
      | none => simp [parse, t] at ok
      | some pair =>
        obtain ⟨sat, rest⟩ := pair
        simp only [parse, t, Bool.and_eq_true, beq_iff_eq] at ok
        rw [token_iff.mp t, ok.1, (ih rest).mp ok.2]
    · intro eq
      have t : token profile raw = some (expected q, transcript qs) := token_iff.mpr eq
      simp [parse, t, ih]

theorem polarity_unique (a b : List Obligation) (eq : transcript a = transcript b) :
    a.map expected = b.map expected := by
  induction a generalizing b with
  | nil =>
    cases b with
    | nil => rfl
    | cons x tail => cases x <;> cases eq
  | cons x tail ih =>
    cases b with
    | nil => cases x <;> cases eq
    | cons y rest =>
      have lhs : token profile (transcript (x :: tail)) = some (expected x, transcript tail) :=
        token_iff.mpr rfl
      have rhs : token profile (transcript (y :: rest)) = some (expected y, transcript rest) :=
        token_iff.mpr rfl
      rw [eq, rhs] at lhs
      obtain ⟨head, suffix⟩ := Prod.mk.inj (Option.some.inj lhs)
      simp only [List.map_cons, head, ih _ suffix.symm]

theorem no_trailing (qs : List Obligation) (byte : UInt8) (extra : Bytes) :
    parse profile qs (transcript qs ++ byte :: extra) = false := by
  apply Bool.eq_false_iff.mpr
  intro ok
  have h := congrArg List.length ((exact_reply profile rfl _ _).mp ok)
  simp only [List.length_append, List.length_cons] at h
  omega

theorem no_truncation (qs : List Obligation) (raw : Bytes)
    (short : raw.length < (transcript qs).length) : parse profile qs raw = false := by
  apply Bool.eq_false_iff.mpr
  intro ok
  rw [(exact_reply profile rfl _ _).mp ok] at short
  exact Nat.lt_irrefl _ short

/- Static relocations in the shipped x86-64 verifier, including the two
   conditional exits and the call to solve. Both compiler binaries are
   x86-64 even when the compiled program targets AArch64. -/
structure Addresses where
  verify : Nat
  solve : Nat
  error : Nat
  count : Nat
  queries : Nat
  answer : Nat
  limit : Nat

def le32 (n : Nat) : Bytes :=
  [n.toUInt8, (n / 256).toUInt8, (n / 65536).toUInt8, (n / 16777216).toUInt8]

def rel (next target : Nat) : Bytes := le32 (target + 4294967296 - next)

def verifier (f : Format) (a : Addresses) : Bytes :=
  [0x48,0x83,0x3c,0x25] ++ le32 a.count ++ [0,0x0f,0x84,0x83,0,0,0,0xe8] ++
  rel (a.verify+20) a.solve ++ [0x49,0xc7,0xc4] ++ le32 a.answer ++
  [0x49,0xc7,0xc5] ++ le32 a.queries ++ [0x4c,0x8b,0x34,0x25] ++ le32 a.count ++
  [0x48,0x8b,0x14,0x25] ++ le32 a.limit ++ [0x4c,0x29,0xe2,0x48,0x83,0xfa,f.satWidth.toUInt8,
    0x0f,0x82,0xa5,0,0,0,0x31,0xc0,0x41,0x81,0x3c,0x24] ++ f.sat ++
  [0x75,8,0x49,0x83,0xc4,f.satWidth.toUInt8,0xff,0xc0,0xeb,0x22,0x48,0x83,0xfa,
    f.unsatWidth.toUInt8,0x0f,0x82,0x87,0,0,0,0x41,0x81,0x3c,0x24] ++ f.unsat.take 4 ++
  [0x75,0x7d,0x66,0x41,0x81,0x7c,0x24,4] ++ f.unsat.drop 4 ++
  [0x75,0x73,0x49,0x83,0xc4,f.unsatWidth.toUInt8,0x49,0x3b,0x45,f.expectationOffset.toUInt8,
    0x75,0x18,0x49,0x83,0xc5,f.stride.toUInt8,0x49,0xff,0xce,0x75,0xa6,0x4c,0x3b,0x24,0x25] ++
  le32 a.limit ++ [0x0f,0x85] ++ rel (a.verify+146) a.error ++ [0xc3]

/- Context fields describe the bytes used in one invocation, including the
   trusted build environment. The source checker itself reads no receipt. -/
structure Context where
  subject : Bytes
  statement : Bytes
  contracts : List Bytes
  assumptions : List Bytes
  semantics : Bytes
  dependencies : List (Bytes × Bytes)
  compiler : Bytes
  provider : Bytes
  policy : Bytes
  target : Bytes
  codegen : Bytes

structure Plan where
  script : Bytes
  obligations : List Obligation
  image : Bytes

structure Answer where
  cleanExit : Bool
  complete : Bool
  raw : Bytes

structure Engine where
  prepare : Context → Option Plan
  invoke : Context → Bytes → Answer

structure Receipt where
  context : Context
  plan : Plan
  reply : Bytes

structure Prior where
  installed : Option Bytes
  status : Option Receipt
  untrusted : Bytes

structure State where
  installed : Option Bytes
  current : Option Receipt

def check (f : Format) (engine : Engine) (c : Context) (p : Plan) : Option Bytes :=
  if p.obligations.length > f.maxQueries then none else
  if p.obligations.isEmpty then some [] else
    let response := engine.invoke c p.script
    if response.cleanExit && response.complete && !response.raw.isEmpty &&
       response.raw.length < f.maxBytes && !(response.raw.contains 0) &&
       parse f p.obligations response.raw then some response.raw else none

def fresh (f : Format) (engine : Engine) (c : Context) : Option Receipt := do
  let p ← engine.prepare c
  let reply ← check f engine c p
  return ⟨c, p, reply⟩

def build (f : Format) (engine : Engine) (c : Context) (prior : Prior) : State :=
  match fresh f engine c with
  | none => ⟨prior.installed, none⟩
  | some r => ⟨some r.plan.image, some r⟩

theorem checked_reply {f : Format} (linked : f = profile) {engine : Engine} {c : Context}
    {p : Plan} {raw : Bytes} (ok : check f engine c p = some raw) :
    p.obligations.length ≤ f.maxQueries ∧ raw = transcript p.obligations ∧
    (p.obligations ≠ [] →
      let response := engine.invoke c p.script
      response.cleanExit = true ∧ response.complete = true ∧ raw = response.raw ∧
      raw.length < f.maxBytes ∧ raw.contains 0 = false) := by
  unfold check at ok
  split at ok
  · cases ok
  rename_i count
  refine ⟨Nat.le_of_not_gt count, ?_⟩
  split at ok
  · rename_i empty
    cases ok
    simp [List.isEmpty_iff.mp empty, transcript]
  · simp only at ok
    split at ok
    · rename_i h
      cases ok
      simp only [Bool.and_eq_true, decide_eq_true_eq] at h
      exact ⟨(exact_reply f linked _ _).mp h.2,
        fun _ => ⟨h.1.1.1.1.1, h.1.1.1.1.2, rfl, h.1.1.2, by simpa using h.1.2⟩⟩
    · cases ok

theorem law019 (f : Format) (linked : f = profile) (engine : Engine) (c : Context)
    (prior : Prior) (r : Receipt) (ok : (build f engine c prior).current = some r) :
    r.context = c ∧ engine.prepare c = some r.plan ∧
    check f engine c r.plan = some r.reply ∧ r.reply = transcript r.plan.obligations ∧
    (build f engine c prior).installed = some r.plan.image := by
  cases p : engine.prepare c with
  | none => simp [build, fresh, p] at ok
  | some plan =>
    cases checked : check f engine c plan with
    | none => simp [build, fresh, p, checked] at ok
    | some reply =>
      simp [build, fresh, p, checked] at ok
      subst r
      exact ⟨rfl, rfl, checked, (checked_reply linked checked).2.1, by simp [build, fresh, p, checked]⟩

theorem prior_irrelevant (f : Format) (engine : Engine) (c : Context) (a b : Prior) :
    (build f engine c a).current = (build f engine c b).current := by
  unfold build
  cases fresh f engine c <;> rfl

theorem failed_recheck {f : Format} {engine : Engine} {c : Context}
    (prior : Prior) (failed : fresh f engine c = none) :
    (build f engine c prior).installed = prior.installed ∧
    (build f engine c prior).current = none := by
  simp [build, failed]

theorem law020 (f : Format) (linked : f = profile) (engine : Engine) (c : Context)
    (prior : Prior) (old : Receipt) {α : Type} (project : Context → α)
    (changed : project old.context ≠ project c) :
    (build f engine c prior).current ≠ some old := by
  intro ok
  exact changed (congrArg project (law019 f linked engine c prior old ok).1)

theorem changed_artifact {f : Format} (linked : f = profile) (engine : Engine) (c : Context)
    (prior : Prior) (r : Receipt) (ok : (build f engine c prior).current = some r)
    (candidate : Bytes) (different : candidate ≠ r.plan.image) :
    (build f engine c prior).installed ≠ some candidate := by
  rw [(law019 f linked engine c prior r ok).2.2.2.2]
  intro eq
  exact different (Option.some.inj eq.symm)

theorem current_solver {f : Format} (linked : f = profile) {engine : Engine} {c : Context}
    {prior : Prior} {r : Receipt} (ok : (build f engine c prior).current = some r)
    (required : r.plan.obligations ≠ []) :
    let response := engine.invoke c r.plan.script
    response.cleanExit = true ∧ response.complete = true ∧ r.reply = response.raw ∧
    response.raw = transcript r.plan.obligations := by
  have h := law019 f linked engine c prior r ok
  have done := (checked_reply linked h.2.2.1).2.2 required
  exact ⟨done.1, done.2.1, done.2.2.1, done.2.2.1.symm.trans h.2.2.2.1⟩

theorem cannot_relabel {f : Format} (linked : f = profile) {engine : Engine} {c : Context}
    {prior : Prior} {r : Receipt} (ok : (build f engine c prior).current = some r)
    (statement : Bytes) (stronger : statement ≠ c.statement) : r.context.statement ≠ statement := by
  rw [(law019 f linked engine c prior r ok).1]
  exact Ne.symm stronger

/- A token sequence is a result from the trusted live provider. It cannot
   itself authenticate which theorem or query produced it. -/
theorem same_answers : transcript [.consistency] = transcript [.challenge] := rfl

/- Independent arithmetic for the public exercise with a separate laws file. -/
def part (x : Int) := x
def entry (x : Int) : Int := if x ≥ 0 then part x else 0

theorem subject (x : Int) : entry x ≥ 0 ∧ (x ≥ 0 → entry x = x) := by
  unfold entry part
  split <;> constructor <;> omega

end Recheck
#print axioms Recheck.token_iff
#print axioms Recheck.exact_reply
#print axioms Recheck.polarity_unique
#print axioms Recheck.no_trailing
#print axioms Recheck.no_truncation
#print axioms Recheck.checked_reply
#print axioms Recheck.law019
#print axioms Recheck.prior_irrelevant
#print axioms Recheck.failed_recheck
#print axioms Recheck.law020
#print axioms Recheck.changed_artifact
#print axioms Recheck.current_solver
#print axioms Recheck.cannot_relabel
#print axioms Recheck.same_answers
#print axioms Recheck.subject
