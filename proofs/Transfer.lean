import Init

/- Public transition model of lfetch. The input to each body is a list of
   decoded slice lengths, with framing, buffers and deadlines left external. -/
namespace Transfer

inductive Term where
  | a | b | zero | one

inductive Cmp where
  | lt | gt | ge

inductive Op where
  | sub | add

structure Rule where
  signed : Term
  lhs : Term
  cmp : Cmp
  rhs : Term
  x : Term
  op : Op
  y : Term

def Term.text (a b : String) : Term → String
  | .a => a
  | .b => b
  | .zero => "0"
  | .one => "1"

def Term.eval (a b : Int) : Term → Int
  | .a => a
  | .b => b
  | .zero => 0
  | .one => 1

def Cmp.text : Cmp → String
  | .lt => "<"
  | .gt => ">"
  | .ge => ">="

def Cmp.test (x y : Int) : Cmp → Bool
  | .lt => decide (x < y)
  | .gt => decide (x > y)
  | .ge => decide (x ≥ y)

def Op.text : Op → String
  | .sub => "-"
  | .add => "+"

def Op.apply (x y : Int) : Op → Int
  | .sub => x - y
  | .add => x + y

/- Source binding checks both argument positions, every token of the body
   and the separate postcondition and negative law in the reviewed source. -/
def Rule.tokens (r : Rule) (a b : String) : List String :=
  ["if", r.signed.text a b, "<", "0", "||", r.lhs.text a b, r.cmp.text,
   r.rhs.text a b, "{", "-", "1", "}", "else", "{", r.x.text a b, r.op.text,
   r.y.text a b, "}"]

def Rule.eval (r : Rule) (a b : Int) : Int :=
  if decide (r.signed.eval a b < 0) || r.cmp.test (r.lhs.eval a b) (r.rhs.eval a b)
  then -1 else r.op.apply (r.x.eval a b) (r.y.eval a b)

def chargeRule : Rule := ⟨.b, .b, .gt, .a, .a, .sub, .b⟩
def hopRule : Rule := ⟨.a, .a, .ge, .b, .a, .add, .one⟩
def charge := chargeRule.eval
def nextHop := hopRule.eval

local macro "linear" : tactic =>
  `(tactic| ((repeat' first | apply And.intro | apply Iff.intro | intro) <;> omega))

theorem charge_spec (left n : Int) :
    (0 ≤ charge left n ↔ 0 ≤ n ∧ n ≤ left) ∧
    (0 ≤ charge left n → charge left n + n = left) ∧
    (charge left n < 0 → charge left n = -1) := by
  simp only [charge, chargeRule, Rule.eval, Term.eval, Cmp.test, Op.apply,
    Bool.or_eq_true]
  split
  · rename_i h
    rcases h with h | h <;> have := of_decide_eq_true h <;> linear
  · rename_i h
    have a : ¬ n < 0 := fun x => h (.inl (decide_eq_true x))
    have b : ¬ n > left := fun x => h (.inr (decide_eq_true x))
    linear

theorem hop_spec (used cap : Int) :
    (0 ≤ nextHop used cap ↔ 0 ≤ used ∧ used < cap) ∧
    (0 ≤ nextHop used cap → nextHop used cap = used + 1 ∧ nextHop used cap ≤ cap) ∧
    (nextHop used cap < 0 → nextHop used cap = -1) := by
  simp only [nextHop, hopRule, Rule.eval, Term.eval, Cmp.test, Op.apply,
    Bool.or_eq_true]
  split
  · rename_i h
    rcases h with h | h <;> have := of_decide_eq_true h <;> linear
  · rename_i h
    have a : ¬ used < 0 := fun x => h (.inl (decide_eq_true x))
    have b : ¬ used ≥ cap := fun x => h (.inr (decide_eq_true x))
    linear

def maxI64 : Nat := 9223372036854775807

theorem checked_arithmetic (a b : Int) (aFits : a ≤ (maxI64 : Int))
    (bFits : b ≤ (maxI64 : Int)) :
    (-1 ≤ charge a b ∧ charge a b ≤ (maxI64 : Int)) ∧
    (-1 ≤ nextHop a b ∧ nextHop a b ≤ (maxI64 : Int)) ∧
    (0 ≤ charge a b → 0 ≤ charge a b + b ∧ charge a b + b ≤ (maxI64 : Int)) ∧
    (0 ≤ nextHop a b → 0 ≤ a + 1 ∧ a + 1 ≤ (maxI64 : Int)) := by
  have hc : -1 ≤ charge a b ∧ charge a b ≤ (maxI64 : Int) ∧
      (0 ≤ charge a b → 0 ≤ charge a b + b ∧ charge a b + b ≤ (maxI64 : Int)) := by
    rcases Int.lt_or_le (charge a b) 0 with bad | ok
    · have h := (charge_spec a b).2.2 bad
      linear
    · have h := (charge_spec a b).2.1 ok
      have k := (charge_spec a b).1.mp ok
      linear
  refine ⟨⟨hc.1, hc.2.1⟩, ?_, hc.2.2, ?_⟩
  · rcases Int.lt_or_le (nextHop a b) 0 with bad | ok
    · have h := (hop_spec a b).2.2 bad
      linear
    · have h := (hop_spec a b).2.1 ok
      linear
  · intro ok
    have h := (hop_spec a b).2.1 ok
    linear


/- A negative helper result exits immediately with a positive process code.
   These token projections cover the body write and the redirect grant.
   tests/transfer.py additionally pins and checks the surrounding control flow. -/
def bodyLimit : Nat := 63
def redirectLimit : Nat := 66

def guardSite (name fn a b : String) (error : Nat) : List String :=
  ["let", name, "into", a, "=", fn, "(", a, ",", b, ")", ";", "if", name, "<", "0", "{",
   "return", toString error, "without", name, ";", "}"]

def outputSite : List String :=
  guardSite "residual" "charge" "remaining" "n" bodyLimit ++
  ["if", "save", "!=", "0", "{", "try", "net", "(", "7", ",", "wire", ",", "n", ",",
   "cursor", ")", "else", "{", "return", "errno", "(", ")", "without", "residual", ";", "}", "}",
   "remaining", "=", "residual", ";"]

def followSite : List String :=
  guardSite "following" "next_hop" "hops" "max_hops" redirectLimit ++
  ["let", "framing", "=", "response_body", "(", "0", ")", ";",
   "if", "framing", "!=", "0", "{", "return", "framing", "without", "following", ";", "}"]

def grantSite : List String :=
  ["let", "result", "=", "resolve", "(", ")", ";", "if", "result", "!=", "0", "{",
   "return", "result", "without", "following", ";", "}", "hops", "=", "following", ";", "return", "0", ";"]

def requestSite : List String :=
  ["var", "pending", "=", "1", ";", "while", "pending", "!=", "0", "{",
   "let", "result", "=", "send_request", "(", ")", ";", "if", "result", "!=", "0", "{",
   "return", "result", ";", "}", "let", "moved", "=", "status", "==", "301", "||", "status",
   "==", "302", "||", "status", "==", "303", "||", "status", "==", "307", "||", "status", "==",
   "308", ";", "if", "follow", "!=", "0", "&&", "moved", "&&", "location", "!=", "0", "{",
   "let", "next", "=", "redirect", "(", ")", ";", "if", "next", "!=", "0", "{", "return", "next",
   ";", "}", "}", "else", "{", "pending", "=", "0", ";", "}", "}", "return", "deliver", "(", ")", ";"]

def guardCode (rule : Rule) (error : Nat) (a b : Int) : Nat :=
  if rule.eval a b < 0 then error else 0

theorem codes (a b : Int) :
    guardCode chargeRule bodyLimit a b = (if 0 ≤ b ∧ b ≤ a then 0 else 63) ∧
    guardCode hopRule redirectLimit a b = (if 0 ≤ a ∧ a < b then 0 else 66) := by
  change (if charge a b < 0 then 63 else 0) = _ ∧ (if nextHop a b < 0 then 66 else 0) = _
  simp only [← (charge_spec a b).1, ← (hop_spec a b).1]
  constructor
  · rcases Int.lt_or_le (charge a b) 0 with h | h
    · rw [ite_eq_left h, ite_eq_right (Int.not_le.mpr h)]
    · rw [ite_eq_right (Int.not_lt.mpr h), ite_eq_left h]
  · rcases Int.lt_or_le (nextHop a b) 0 with h | h
    · rw [ite_eq_left h, ite_eq_right (Int.not_le.mpr h)]
    · rw [ite_eq_right (Int.not_lt.mpr h), ite_eq_left h]

/- The sink can fail before, during or after a partial write. The actual
   residual is installed only at commit. Progress may be zero on a retry. -/
inductive Body where
  | ready (left : Int) (sent : Nat) (rest : List Nat)
  | writing (left : Int) (sent n offset : Nat) (rest : List Nat)
  | complete (sent : Nat)
  | failed (sent status : Nat)

def Body.count : Body → Nat
  | .ready _ sent _ | .complete sent | .failed sent _ => sent
  | .writing _ sent _ offset _ => sent + offset

inductive Write : Body → Body → Prop where
  | start {left sent} {n : Nat} {rest} (ok : 0 ≤ charge left n) :
      Write (.ready left sent (n :: rest)) (.writing left sent n 0 rest)
  | denied {left sent} {n : Nat} {rest} (bad : charge left n < 0) :
      Write (.ready left sent (n :: rest)) (.failed sent bodyLimit)
  | part {left sent n offset rest delta} (fits : offset + delta ≤ n) :
      Write (.writing left sent n offset rest) (.writing left sent n (offset + delta) rest)
  | commit {left sent n rest} :
      Write (.writing left sent n n rest) (.ready (charge left n) (sent + n) rest)
  | sinkError {left sent n offset rest status} (bad : 0 < status) :
      Write (.writing left sent n offset rest) (.failed (sent + offset) status)
  | abort {left sent rest status} (bad : 0 < status) :
      Write (.ready left sent rest) (.failed sent status)
  | finish {left sent} : Write (.ready left sent []) (.complete sent)

def Body.valid (budget total : Nat) : Body → Prop
  | .ready left sent rest =>
      0 ≤ left ∧ left + sent = budget ∧ sent + rest.sum = total
  | .writing left sent n offset rest =>
      0 ≤ charge left n ∧ left + sent = budget ∧ offset ≤ n ∧ sent + n + rest.sum = total
  | .complete sent => sent ≤ budget ∧ sent = total
  | .failed sent status => sent ≤ budget ∧ 0 < status

theorem step_valid {budget total : Nat} {s t : Body}
    (valid : s.valid budget total) (step : Write s t) : t.valid budget total := by
  cases step with
  | start ok =>
    simp only [Body.valid, List.sum_cons] at *
    linear
  | commit =>
    simp only [Body.valid] at *
    have h := (charge_spec _ _).2.1 valid.1
    linear
  | sinkError bad =>
    simp only [Body.valid] at *
    have h := (charge_spec _ _).1.mp valid.1
    linear
  | _ => simp only [Body.valid, List.sum_nil, bodyLimit] at * <;> linear

inductive Stream (budget : Nat) (slices : List Nat) : Body → Prop where
  | init : Stream budget slices (.ready budget 0 slices)
  | step {s t} : Stream budget slices s → Write s t → Stream budget slices t

theorem body_prefix {budget : Nat} {slices : List Nat} {s : Body}
    (run : Stream budget slices s) : s.valid budget slices.sum := by
  induction run with
  | init => simp [Body.valid]
  | step _ w ih => exact step_valid ih w

theorem count_bound {budget total : Nat} {s : Body}
    (valid : s.valid budget total) : s.count ≤ budget := by
  cases s with
  | writing =>
    simp only [Body.count, Body.valid] at *
    have h := (charge_spec _ _).1.mp valid.1
    linear
  | _ => simp only [Body.count, Body.valid] at * <;> linear

theorem failure_terminal (sent status : Nat) (later : Body) :
    ¬ Write (.failed sent status) later := by
  intro h
  cases h

theorem overrun {left : Int} {sent n : Nat} {rest : List Nat}
    (tooMany : left < n) :
    Write (.ready left sent (n :: rest)) (.failed sent bodyLimit) ∧
    ¬ Write (.ready left sent (n :: rest)) (.writing left sent n 0 rest) := by
  have h : charge left n < 0 := by
    apply Int.lt_of_not_ge
    intro ok
    have k := (charge_spec left n).1.mp ok
    linear
  constructor
  · exact .denied h
  · intro step
    cases step
    linear

/- Only a terminal response can deliver bytes. Every followed redirect
   must first consume a body with save=0 and close that connection. A grant
   is spent when issuing a request, even if the subsequent response fails. -/
inductive Stage where
  | granted
  | issued
  | discard (s : Body)
  | deliver (total : Nat) (s : Body)
  | limit

def Stage.output : Stage → Nat
  | .deliver _ s => s.count
  | _ => 0

inductive Trace (budget cap : Nat) : Nat → Nat → Stage → Prop where
  | begin : Trace budget cap 0 0 .granted
  | issue {used issued} :
      Trace budget cap used issued .granted →
      Trace budget cap used (issued + 1) .issued
  | drain {used issued slices s} :
      Trace budget cap used issued .issued →
      0 ≤ nextHop used cap →
      Stream budget slices s →
      Trace budget cap used issued (.discard s)
  | advance {used issued sent} :
      Trace budget cap used issued (.discard (.complete sent)) →
      Trace budget cap (nextHop used cap).toNat issued .granted
  | exhausted {used issued} :
      Trace budget cap used issued .issued →
      nextHop used cap < 0 →
      Trace budget cap used issued .limit
  | final {used issued slices s} :
      Trace budget cap used issued .issued →
      Stream budget slices s →
      Trace budget cap used issued (.deliver slices.sum s)

def Stage.valid (budget cap used issued : Nat) (stage : Stage) : Prop :=
  used ≤ cap ∧
  match stage with
  | .granted => issued = used
  | .issued => issued = used + 1
  | .discard _ => issued = used + 1 ∧ 0 ≤ nextHop used cap
  | .limit => issued = used + 1 ∧ used = cap
  | .deliver total s => issued = used + 1 ∧ s.valid budget total

theorem trace_invariant {budget cap used issued : Nat} {stage : Stage}
    (run : Trace budget cap used issued stage) : stage.valid budget cap used issued := by
  induction run with
  | begin => exact ⟨Nat.zero_le _, rfl⟩
  | issue _ ih => exact ⟨ih.1, congrArg Nat.succ ih.2⟩
  | drain _ ok _ ih => exact ⟨ih.1, ih.2, ok⟩
  | advance _ ih =>
    simp only [Stage.valid] at *
    have h := (hop_spec _ _).2.1 ih.2.2
    linear
  | @exhausted u i _ bad ih =>
    simp only [Stage.valid] at *
    refine ⟨ih.1, ih.2, Nat.le_antisymm ih.1 (Nat.le_of_not_gt ?_)⟩
    intro more
    have ok := (hop_spec u cap).1.mpr (by linear)
    linear
  | final _ stream ih => exact ⟨ih.1, ih.2, body_prefix stream⟩

theorem law016_prefix {budget cap used issued : Nat} {stage : Stage}
    (run : Trace budget cap used issued stage) : stage.output ≤ budget := by
  have h := trace_invariant run
  cases stage with
  | deliver => exact count_bound h.2.2
  | _ => exact Nat.zero_le _

theorem law016_success {budget cap used issued total sent : Nat}
    (run : Trace budget cap used issued (.deliver total (.complete sent))) :
    sent = total ∧ total ≤ budget := by
  have h := trace_invariant run
  simp only [Stage.valid, Body.valid] at h
  linear

theorem law016_impossible {budget cap used issued total sent : Nat} (large : budget < total) :
    ¬ Trace budget cap used issued (.deliver total (.complete sent)) := by
  intro h
  exact Nat.not_le_of_gt large (law016_success h).2

theorem law016_counter {budget : Nat} {slices : List Nat} {left : Int}
    {sent n offset : Nat} {rest : List Nat} (fits : budget ≤ maxI64)
    (run : Stream budget slices (.writing left sent n offset rest)) :
    0 ≤ left ∧ left ≤ (maxI64 : Int) ∧ 0 ≤ left - n ∧ left - n ≤ (maxI64 : Int) ∧
    sent + offset ≤ sent + n ∧ sent + n ≤ maxI64 ∧ charge left n = left - n := by
  have h := body_prefix run
  simp only [Body.valid] at h
  have a := (charge_spec _ _).1.mp h.1
  have b := (charge_spec _ _).2.1 h.1
  linear

theorem law016_partial {budget n prefixBytes : Nat} (ok : n ≤ budget) (partialWrite : prefixBytes ≤ n) :
    Trace budget 0 0 1 (.deliver n (.failed prefixBytes 23)) := by
  have can := (charge_spec budget n).1.mpr (by linear)
  have start : Stream budget [n] (.writing budget 0 n 0 []) :=
    .step .init (.start can)
  have part : Stream budget [n] (.writing budget 0 n (0 + prefixBytes) []) :=
    .step start (.part (by linear))
  have stop := Stream.step part (.sinkError (status := 23) (by decide))
  have ex := Trace.final (Trace.issue (Trace.begin (cap := 0))) stop
  simpa only [List.sum_cons, List.sum_nil, Nat.zero_add, Nat.add_zero] using ex

theorem law017_issued {budget cap used issued : Nat} {stage : Stage}
    (run : Trace budget cap used issued stage) :
    used ≤ cap ∧ issued ≤ cap + 1 ∧ issued - 1 ≤ cap := by
  have h := trace_invariant run
  cases stage <;> simp only [Stage.valid] at h <;> linear

theorem law017_exact {budget cap used issued : Nat}
    (run : Trace budget cap used issued .issued) :
    issued = used + 1 ∧ issued - 1 = used := by
  have h := trace_invariant run
  simp only [Stage.valid] at h
  linear

theorem law017_exhausted {budget cap issued : Nat}
    (run : Trace budget cap cap issued .issued) :
    nextHop cap cap = -1 ∧ Trace budget cap cap issued .limit ∧
    (∀ s, ¬ Trace budget cap cap issued (.discard s)) ∧
    ¬ Trace budget cap cap (issued + 1) .issued := by
  have denied : nextHop cap cap < 0 := by
    apply Int.lt_of_not_ge
    intro ok
    have h := (hop_spec cap cap).1.mp ok
    linear
  refine ⟨(hop_spec cap cap).2.2 denied, .exhausted run denied, ?_, ?_⟩
  · intro s bad
    have x := trace_invariant bad
    simp only [Stage.valid] at x
    linear
  · intro bad
    have x := law017_exact run
    have y := law017_issued bad
    linear

theorem law017_limit_status {budget cap used issued : Nat}
    (run : Trace budget cap used issued .limit) :
    used = cap ∧ issued = cap + 1 ∧ guardCode hopRule redirectLimit used cap = 66 := by
  have h := trace_invariant run
  simp only [Stage.valid] at h
  rw [(codes used cap).2, ite_eq_right (by linear)]
  linear

theorem law017_zero (budget : Nat) :
    Trace budget 0 0 1 .limit ∧ ¬ Trace budget 0 1 2 .issued := by
  refine ⟨(law017_exhausted (.issue .begin)).2.1, ?_⟩
  intro bad
  have h := law017_issued bad
  linear

/- Repeated redirects to the same location with empty bodies can use all
   available permissions. The bound does not require progress in the URL. -/
theorem cycle (budget cap n : Nat) (fits : n ≤ cap) : Trace budget cap n n .granted := by
  induction n with
  | zero => exact .begin
  | succ n ih =>
    have prev := Trace.issue (ih (by linear))
    have ok := (hop_spec n cap).1.mpr (by linear)
    have stream : Stream budget [] (.complete 0) := .step .init .finish
    have moved := Trace.advance (Trace.drain prev ok stream)
    have eq := (hop_spec n cap).2.1 ok
    have cast : (nextHop n cap).toNat = n + 1 := by linear
    rw [cast] at moved
    exact moved

theorem law017_cycle (budget cap : Nat) :
    Trace budget cap cap (cap + 1) .limit ∧
    (∀ used, ¬ Trace budget cap used (cap + 2) .issued) := by
  refine ⟨(law017_exhausted (.issue (cycle budget cap cap (Nat.le_refl _)))).2.1, ?_⟩
  intro used bad
  have h := law017_issued bad
  linear

end Transfer
#print axioms Transfer.charge_spec
#print axioms Transfer.hop_spec
#print axioms Transfer.checked_arithmetic
#print axioms Transfer.codes
#print axioms Transfer.step_valid
#print axioms Transfer.body_prefix
#print axioms Transfer.count_bound
#print axioms Transfer.failure_terminal
#print axioms Transfer.overrun
#print axioms Transfer.trace_invariant
#print axioms Transfer.law016_prefix
#print axioms Transfer.law016_success
#print axioms Transfer.law016_impossible
#print axioms Transfer.law016_counter
#print axioms Transfer.law016_partial
#print axioms Transfer.law017_issued
#print axioms Transfer.law017_exact
#print axioms Transfer.law017_exhausted
#print axioms Transfer.law017_limit_status
#print axioms Transfer.law017_zero
#print axioms Transfer.cycle
#print axioms Transfer.law017_cycle
