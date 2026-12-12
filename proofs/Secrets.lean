import Init

namespace Secrets

abbrev Bytes := List Nat

/- A precondition for ordinary lookup. Compound nodes describe proposed uses
   of an operand, including uses a front end might add in the future. -/
inductive Use where
  | ordinary
  | secret (value : Bytes)
  | convert (arg : Use)
  | pair (left right : Use)
  | branch (guard yes no : Use)

inductive Default where
  | format | debug | log | serialize | error | argument

def operands : Use → Bool
  | .ordinary => true
  | .secret _ => false
  | .convert x => operands x
  | .pair x y => operands x && operands y
  | .branch g x y => operands g && operands x && operands y

def ordinary (sink : Default) (arg : Use) : Bool :=
  match sink with
  | .format | .debug | .log | .serialize | .error | .argument => operands arg

def depends : Use → Prop
  | .ordinary => False
  | .secret _ => True
  | .convert x => depends x
  | .pair x y => depends x ∨ depends y
  | .branch g x y => depends g ∨ depends x ∨ depends y

theorem lookup (arg : Use) : operands arg = true ↔ ¬depends arg := by
  induction arg <;> simp_all [operands, depends, and_assoc, not_or]

theorem law021 (sink : Default) (arg : Use) (h : depends arg) : ordinary sink arg = false := by
  have refused : operands arg ≠ true := fun yes => (lookup arg).mp yes h
  cases sink <;> simp [ordinary, refused]

theorem opaque_values (a b : Bytes) (sink : Default) :
    ordinary sink (.secret a) = false ∧ ordinary sink (.secret b) = false :=
  ⟨law021 _ _ trivial, law021 _ _ trivial⟩

/- The host tests for '=' separately before folding ASCII case. -/
def alphabet (b : Nat) : Bool :=
  b == 43 || (45 ≤ b && b ≤ 57) || b == 95 || b == 126 ||
  (65 ≤ b && b ≤ 90) || (97 ≤ b && b ≤ 122)

def instruction (width b : Nat) : Bool :=
  b == 43 || (45 ≤ b && b ≤ 57) || b == 95 || b == 126 ||
  (b ≥ 45 && ((b ||| 32) + width - 97) % width ≤ 25)

set_option maxRecDepth 8192 in
set_option maxHeartbeats 3000000 in
theorem all_bytes : ∀ b : Fin 256, instruction 256 b.val = alphabet b.val ∧
    instruction (2^32) b.val = alphabet b.val := by decide +kernel

def scan : Bool → Bytes → Bool
  | _, [] => true
  | padded, b :: bs =>
    if b = 61 then scan true bs else !padded && alphabet b && scan false bs

def grammar : Bytes → Bool
  | [] => false
  | x :: xs => alphabet x && scan false xs

theorem padded_tail (s : Bytes) : scan true s = true ↔ ∀ b ∈ s, b = 61 := by
  induction s with
  | nil => simp [scan]
  | cons x xs ih =>
    by_cases first : x = 61 <;> simp [scan, first, ih]

theorem scan_parts (s : Bytes) (ok : scan false s = true) :
    ∃ a p : Bytes, s = a ++ p ∧ (∀ b ∈ a, alphabet b = true) ∧ (∀ b ∈ p, b = 61) := by
  induction s with
  | nil => exact ⟨[], [], rfl, by simp⟩
  | cons x xs ih =>
    by_cases first : x = 61
    · refine ⟨[], x :: xs, rfl, by simp, ?_⟩
      exact (padded_tail _).mp (by simpa [scan, first] using ok)
    · simp [scan, first] at ok
      obtain ⟨a, p, eq, letters, pads⟩ := ih ok.2
      exact ⟨x :: a, p, by simp [eq], by simpa [ok.1] using letters, pads⟩

theorem token_parts (s : Bytes) (ok : grammar s = true) :
    ∃ a p : Bytes, a ≠ [] ∧ s = a ++ p ∧
      (∀ b ∈ a, alphabet b = true) ∧ (∀ b ∈ p, b = 61) := by
  cases s with
  | nil => simp [grammar] at ok
  | cons x xs =>
    simp [grammar] at ok
    obtain ⟨a, p, eq, letters, pads⟩ := scan_parts _ ok.2
    exact ⟨x :: a, p, by simp, by simp [eq], by simpa [ok.1] using letters, pads⟩

theorem safe_line (s : Bytes) (ok : grammar s = true) (b : Nat) (mem : b ∈ s) :
    33 ≤ b ∧ b ≤ 126 := by
  obtain ⟨a, p, _, eq, letters, pads⟩ := token_parts s ok
  rw [eq, List.mem_append] at mem
  rcases mem with left | right
  · have := letters b left
    clear letters pads ok left eq
    simp only [alphabet, Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at this
    rcases this with ((((rfl | h) | rfl) | rfl) | h) | h <;>
      first | decide | exact ⟨Nat.le_trans (by decide) h.1, Nat.le_trans h.2 (by decide)⟩
  · have := pads b right
    rw [this]
    decide

def stripLF (s : Bytes) : Bytes :=
  match s.reverse with
  | 10 :: xs => xs.reverse
  | _ => s

def readToken : Option Bytes → Option Bytes
  | none => none
  | some raw =>
    let s := stripLF raw
    if raw.length < 1026 && s.length ≤ 1024 && grammar s then some s else none

theorem read_ok (input : Option Bytes) (s : Bytes) (h : readToken input = some s) :
    ∃ raw, input = some raw ∧ raw.length ≤ 1025 ∧ stripLF raw = s ∧
    1 ≤ s.length ∧ s.length ≤ 1024 ∧ grammar s = true := by
  cases input with
  | none => contradiction
  | some raw =>
    simp [readToken] at h
    obtain ⟨⟨⟨size, limit⟩, valid⟩, rfl⟩ := h
    refine ⟨raw, rfl, by omega, rfl, ?_, limit, valid⟩
    cases eq : stripLF raw with
    | nil => simp [eq, grammar] at valid
    | cons => simp


/- The supplying task owns the HTTP grammar. These are the additional host
   checks on the bytes before the credential. -/
def field : Bytes := [13,10,65,117,116,104,111,114,105,122,97,116,105,111,110,58,32,
                      66,101,97,114,101,114,32]

def barrier : Bytes → Bool
  | [] => false
  | x :: xs => (x :: xs).take 4 == [13,10,13,10] || barrier xs

theorem barrier_exact (xs : Bytes) :
    barrier xs = true ↔ ∃ a b : Bytes, xs = a ++ [13,10,13,10] ++ b := by
  induction xs with
  | nil => simp [barrier]
  | cons x xs ih =>
    rw [barrier, Bool.or_eq_true, beq_iff_eq, ih]
    constructor
    · rintro (h | ⟨a, b, eq⟩)
      · exact ⟨[], (x :: xs).drop 4, by rw [← h]; simp⟩
      · exact ⟨x :: a, b, by simp [eq]⟩
    · rintro ⟨a, b, eq⟩
      cases a with
      | nil => left; rw [eq]; rfl
      | cons y a =>
        right
        exact ⟨a, b, (List.cons.inj eq).2⟩

structure Request where
  data : Bytes
  capacity : Nat
  reserved : Nat

def accepted (r : Request) : Bool :=
  r.reserved == 0 && 24 ≤ r.data.length && r.data.length ≤ r.capacity &&
  r.data.length ≤ 73728 && r.data.drop (r.data.length - 24) == field && !barrier r.data

theorem checked_field (r : Request) (ok : accepted r = true) :
    r.reserved = 0 ∧ r.data.length ≤ r.capacity ∧ r.data.length ≤ 73728 ∧
    (∃ before, r.data = before ++ field) ∧
    (∀ a b : Bytes, r.data ≠ a ++ [13,10,13,10] ++ b) := by
  simp [accepted] at ok
  obtain ⟨⟨⟨⟨⟨zero, _⟩, size⟩, bound⟩, last⟩, no⟩ := ok
  refine ⟨zero, size, bound, ⟨r.data.take (r.data.length - 24), ?_⟩, ?_⟩
  · rw [← last, List.take_append_drop]
  · intro a b eq
    have hit := (barrier_exact r.data).mpr ⟨a, b, eq⟩
    simp [no] at hit

/- History is newest first. Peer numbers identify exact connections, not
   only DNS names. The Bool in dial records provider success. -/
inductive Action where
  | localOp
  | dial (peer packed : Nat) (success : Bool)
  | stream
  | attempt
  deriving DecidableEq

inductive State where
  | fresh | ready (peer : Nat) | spent
  deriving DecidableEq

def active : Action → Bool
  | .localOp => false
  | _ => true

def packedTLS (port : Nat) : Bool := 65536 < port && port ≤ 131071

def state : List Action → State
  | [] => .fresh
  | .localOp :: prior => state prior
  | .dial peer port ok :: prior =>
    if state prior = .fresh ∧ packedTLS port = true ∧ ok = true then .ready peer else .spent
  | .stream :: _ | .attempt :: _ => .spent

theorem fresh_iff (h : List Action) : state h = .fresh ↔ h.filter active = [] := by
  induction h with
  | nil => simp [state]
  | cons op h ih =>
    cases op with
    | localOp => simpa only [state, List.filter_cons, active, Bool.false_eq_true, ite_false] using ih
    | attempt | stream => simp only [state, List.filter_cons, active, ite_true, List.cons_ne_nil,
        reduceCtorEq]
    | dial p port ok =>
      rw [state, List.filter_cons]
      split <;> simp only [active, ite_true, List.cons_ne_nil, reduceCtorEq]

def authority (h : List Action) (peer : Nat) : Prop :=
  ∃ port, h.filter active = [.dial peer port true] ∧ 65536 < port ∧ port ≤ 131071

theorem ready_iff (h : List Action) (peer : Nat) : state h = .ready peer ↔ authority h peer := by
  induction h with
  | nil => simp only [state, authority, List.filter_nil, reduceCtorEq, false_and, exists_false]
  | cons op h ih =>
    cases op with
    | localOp => simpa only [state, authority, List.filter_cons, active, Bool.false_eq_true, ite_false] using ih
    | attempt | stream => simp only [state, authority, List.filter_cons, active, ite_true, List.cons.injEq,
        reduceCtorEq, false_and, exists_false]
    | dial p port ok =>
      rw [state]
      simp only [authority, List.filter_cons, active, ite_true,
        List.cons.injEq, Action.dial.injEq]
      constructor
      · split
        · rename_i yes
          intro eq
          exact ⟨port, ⟨⟨State.ready.inj eq, rfl, yes.2.2⟩, (fresh_iff h).mp yes.1⟩,
            by simpa only [packedTLS, Bool.and_eq_true, decide_eq_true_eq] using yes.2.1⟩
        · intro eq; contradiction
      · rintro ⟨n, ⟨⟨rfl, rfl, rfl⟩, empty⟩, h1, h2⟩
        have portOK : packedTLS port = true := by simp [packedTLS, h1, h2]
        simp only [(fresh_iff h).mpr empty, portOK, and_self, ite_true]

theorem irreversible (after prior : List Action) (used : state prior = .spent) :
    state (after ++ prior) = .spent := by
  induction after with
  | nil => exact used
  | cons op h ih => cases op <;> simp [state, ih]

theorem cannot_rearm (after h : List Action) :
    state (after ++ .attempt :: h) = .spent ∧
    state (after ++ .stream :: h) = .spent :=
  ⟨irreversible _ _ rfl, irreversible _ _ rfl⟩


/- A send event records presentation to the provider, even if a partial
   send later fails. The provider reports a status, never raw diagnostics. -/
inductive Sink where
  | authenticate (peer : Nat)
  | log | diagnostic | argv | body
  deriving DecidableEq

structure Result where
  headerSent : Bool
  exposed : Option (Sink × Bytes)
  code : Nat
  deriving DecidableEq

def denied : Result := ⟨false, none, 2⟩

structure Context where
  history : List Action
  request : Request
  headerCode : Nat
  tokenCode : Nat

def dispatch (c : Context) (input : Option Bytes) : Result :=
  match state c.history with
  | .ready peer =>
    if accepted c.request then
      match readToken input with
      | none => denied
      | some value =>
        if c.headerCode = 0 then ⟨true, some (.authenticate peer, value), c.tokenCode⟩
        else ⟨true, none, c.headerCode⟩
    else denied
  | _ => denied

theorem law022 (c : Context) (input : Option Bytes) (sink : Sink) (value : Bytes)
    (out : (dispatch c input).exposed = some (sink, value)) :
    ∃ peer raw, sink = .authenticate peer ∧ authority c.history peer ∧
      accepted c.request = true ∧ c.headerCode = 0 ∧ input = some raw ∧
      stripLF raw = value ∧ 1 ≤ value.length ∧ value.length ≤ 1024 ∧
      grammar value = true ∧ (dispatch c input).code = c.tokenCode := by
  unfold dispatch at out ⊢
  split at out
  · rename_i peer ready
    split at out
    · rename_i checked
      split at out
      · contradiction
      · rename_i token loaded
        split at out
        · rename_i sent
          obtain ⟨raw, source, _, payload, low, high, valid⟩ := read_ok _ _ loaded
          obtain ⟨rfl, rfl⟩ := Prod.mk.inj (Option.some.inj out)
          exact ⟨peer, raw, rfl, (ready_iff _ _).mp ready, checked, sent, source, payload,
            low, high, valid, by simp [checked, sent]⟩
        · contradiction
    · contradiction
  · contradiction

theorem no_default_release (c : Context) (input : Option Bytes) (value : Bytes) :
    (dispatch c input).exposed ≠ some (.log, value) ∧
    (dispatch c input).exposed ≠ some (.diagnostic, value) ∧
    (dispatch c input).exposed ≠ some (.argv, value) ∧
    (dispatch c input).exposed ≠ some (.body, value) := by
  refine ⟨?_, ?_, ?_, ?_⟩ <;> intro h <;>
    obtain ⟨_, _, absurd, _⟩ := law022 _ _ _ _ h <;> contradiction

theorem no_retry (c : Context) (input : Option Bytes) (after prior : List Action)
    (attempted : c.history = after ++ .attempt :: prior ∨
                 c.history = after ++ .stream :: prior) : dispatch c input = denied := by
  rcases attempted with h | h
  · simp [dispatch, h, (cannot_rearm after prior).1]
  · simp [dispatch, h, (cannot_rearm after prior).2]

theorem refusal (c : Context) (input : Option Bytes)
    (bad : readToken input = none ∨ accepted c.request = false) : dispatch c input = denied := by
  rcases bad with h | h <;> cases e : state c.history <;> simp [dispatch, e, h]

theorem first_send_error (c : Context) (input : Option Bytes) (h : c.headerCode ≠ 0) :
    (dispatch c input).exposed = none := by
  cases e : state c.history <;> cases a : accepted c.request <;> cases v : readToken input <;>
    simp [dispatch, e, a, v, h, denied]

/- This projection includes the control decision to attempt a header and
   the only outcome visible through try, including failed sends. -/
def view (r : Result) : Bool × Nat := (r.headerSent, r.code)

theorem public_equation (c : Context) (input : Option Bytes) :
    view (dispatch c input) =
    match state c.history with
    | .ready _ =>
      if accepted c.request && (readToken input).isSome then
        (true, if c.headerCode = 0 then c.tokenCode else c.headerCode)
      else (false, 2)
    | _ => (false, 2) := by
  cases e : state c.history <;> cases a : accepted c.request <;> cases v : readToken input <;>
    by_cases h : c.headerCode = 0 <;> simp [view, dispatch, denied, e, a, v, h]

/- The observation hook records whether each provider invocation occurred,
   omitting the address, content and length of the private buffer. -/
def counts (r : Result) : Bool × Bool × Nat := (r.headerSent, r.exposed.isSome, r.code)

def projected (c : Context) (valid : Bool) : Bool × Bool × Nat :=
  match state c.history with
  | .ready _ =>
    if accepted c.request && valid then
      if c.headerCode = 0 then (true, true, c.tokenCode) else (true, false, c.headerCode)
    else (false, false, 2)
  | _ => (false, false, 2)

theorem projection (c : Context) (input : Option Bytes) :
    counts (dispatch c input) = projected c (readToken input).isSome := by
  cases e : state c.history <;> cases a : accepted c.request <;> cases v : readToken input <;>
    by_cases h : c.headerCode = 0 <;> simp [counts, projected, dispatch, denied, e, a, v, h]

theorem control_flow (c : Context) (u v : Option Bytes)
    (same : (readToken u).isSome = (readToken v).isSome)
    {α : Type} (continuation : Bool × Nat → α) :
    continuation (view (dispatch c u)) = continuation (view (dispatch c v)) := by
  rw [public_equation, public_equation, same]

/- The scratch buffer is a byte-addressed function. Each ordinary return
   after an input attempt clears 129 consecutive eight-byte words. -/
def clear (mem : Nat → Nat) : Nat → Nat → Nat
  | 0, i => mem i
  | n+1, i => if 8*n ≤ i ∧ i < 8*n+8 then 0 else clear mem n i

theorem clear_range (mem : Nat → Nat) (n i : Nat) :
    clear mem n i = if i < 8*n then 0 else mem i := by
  induction n with
  | zero => simp [clear]
  | succ n ih =>
    rw [clear, ih]
    by_cases earlier : i < 8*n
    · simp [earlier, Nat.not_le.mpr earlier, show i < 8*(n+1) by omega]
    · have later := Nat.le_of_not_gt earlier
      simp only [earlier, later, true_and, ite_false, Nat.mul_succ]

theorem wipe (mem : Nat → Nat) (i : Nat) :
    clear mem 129 i = if i < 1032 then 0 else mem i := clear_range mem 129 i

#print axioms lookup
#print axioms law021
#print axioms opaque_values
#print axioms all_bytes
#print axioms padded_tail
#print axioms scan_parts
#print axioms token_parts
#print axioms safe_line
#print axioms read_ok
#print axioms barrier_exact
#print axioms checked_field
#print axioms fresh_iff
#print axioms ready_iff
#print axioms irreversible
#print axioms cannot_rearm
#print axioms law022
#print axioms no_default_release
#print axioms no_retry
#print axioms refusal
#print axioms first_send_error
#print axioms public_equation
#print axioms projection
#print axioms control_flow
#print axioms clear_range
#print axioms wipe
end Secrets
