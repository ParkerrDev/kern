import Init

/- Public evidence for LAW-015 and LAW-018. The lexical contract below
   separates reading HTTP control lines from consuming arbitrary body bytes. -/
namespace Framing

abbrev Bytes := List UInt8
abbrev Result := Option (Bytes × Bytes)

def cut (n : Nat) (xs : Bytes) : Result :=
  if n ≤ xs.length then some (xs.take n, xs.drop n) else none

theorem cut_iff {n : Nat} {xs part rest : Bytes} :
    cut n xs = some (part, rest) ↔ part.length = n ∧ xs = part ++ rest := by
  unfold cut
  constructor
  · split
    · rename_i h
      intro eq
      cases eq
      exact ⟨by simp [Nat.min_eq_left h], (List.take_append_drop n xs).symm⟩
    · intro h
      cases h
  · rintro ⟨rfl, rfl⟩
    simp

def crlf : Bytes → Option Bytes
  | a :: b :: tail => if a = 13 ∧ b = 10 then some tail else none
  | _ => none

theorem crlf_iff {xs rest : Bytes} : crlf xs = some rest ↔ xs = 13 :: 10 :: rest := by
  cases xs with
  | nil => simp [crlf]
  | cons a xs =>
    cases xs with
    | nil => simp [crlf]
    | cons b tail =>
      simp only [crlf]
      split
      · rename_i h
        simp [h.1, h.2]
      · rename_i h
        simp
        intro ha hb
        exact False.elim (h ⟨ha, hb⟩)

theorem digit_guard (limit x d base : Nat) (positive : 0 < base) (fits : d ≤ limit) :
    x ≤ (limit - d) / base ↔ x * base + d ≤ limit := by
  rw [Nat.le_div_iff_mul_le positive]
  constructor <;> intro h <;> omega

inductive Method where
  | get | head | post

inductive Coding where
  | fixed (n : Nat)
  | chunked
  | close

structure Head where
  status : Nat
  coding : Coding


/- Each section contains just the framing declarations in wire order.
   Malformed fields and unsupported codings are failures of the lexical
   layer. Repeated, conflicting or misplaced declarations fail here. -/
inductive Declaration where
  | length (n : Nat)
  | chunked

structure Section where
  status : Nat
  modern : Bool
  declarations : List Declaration

def decideFields (s : Section) : Option Coding :=
  match s.declarations with
  | [] => some .close
  | [.length n] =>
    if s.status < 200 ∨ s.status = 204 then none else some (.fixed n)
  | [.chunked] =>
    if s.status < 200 ∨ s.status = 204 ∨ s.modern = false then none else some .chunked
  | _ => none

def sectionValid (s : Section) : Prop :=
  100 ≤ s.status ∧ s.status ≤ 599 ∧ s.status ≠ 101

def collect : List Section → Option Head
  | [] => none
  | s :: tail => do
    if s.status < 100 ∨ s.status > 599 ∨ s.status = 101 then none else
      let coding ← decideFields s
      if s.status < 200 then collect tail else
        if tail.isEmpty then some ⟨s.status, coding⟩ else none

inductive Legal (s : Section) : Coding → Prop where
  | close : s.declarations = [] → Legal s .close
  | fixed {n} : s.declarations = [.length n] → 200 ≤ s.status → s.status ≠ 204 → Legal s (.fixed n)
  | chunked : s.declarations = [.chunked] → 200 ≤ s.status → s.status ≠ 204 →
      s.modern = true → Legal s .chunked

theorem fields_iff {s : Section} {c : Coding} : decideFields s = some c ↔ Legal s c := by
  constructor
  · intro ok
    unfold decideFields at ok
    split at ok
    · cases ok
      exact .close (by assumption)
    · split at ok
      · cases ok
      · cases ok
        exact .fixed (by assumption) (by omega) (by omega)
    · split at ok
      · cases ok
      · rename_i good
        cases ok
        apply Legal.chunked (by assumption) (by omega) (by omega)
        cases flag : s.modern with
        | true => rfl
        | false => exact False.elim (good (.inr (.inr flag)))
    · cases ok
  · intro legal
    cases legal with
    | close empty => simp [decideFields, empty]
    | fixed decl final valid => simp [decideFields, decl, Nat.not_lt.mpr final, valid]
    | chunked decl final valid modern => simp [decideFields, decl, Nat.not_lt.mpr final, valid, modern]

inductive HeaderGrammar : List Section → Head → Prop where
  | interim {s tail h} :
      sectionValid s → s.status < 200 → s.declarations = [] →
      HeaderGrammar tail h → HeaderGrammar (s :: tail) h
  | final {s coding} :
      sectionValid s → 200 ≤ s.status → Legal s coding →
      HeaderGrammar [s] ⟨s.status, coding⟩

theorem unique_declaration (s : Section) (c : Coding) (h : decideFields s = some c) :
    s.declarations.length ≤ 1 := by
  unfold decideFields at h
  split at h <;> simp_all

theorem interim_framing (s : Section) (h : s.status < 200) :
    decideFields s = if s.declarations.isEmpty then some .close else none := by
  unfold decideFields
  split <;> simp_all

theorem header_sound {xs : List Section} {h : Head} (ok : collect xs = some h) :
    HeaderGrammar xs h := by
  induction xs with
  | nil => cases ok
  | cons s tail ih =>
    simp only [collect] at ok
    split at ok
    · cases ok
    rename_i good
    have valid : sectionValid s := by
      unfold sectionValid
      constructor <;> try constructor
      all_goals omega
    by_cases interim : s.status < 200
    · rw [interim_framing s interim] at ok
      cases eq : s.declarations with
      | nil =>
        simp [eq, interim] at ok
        exact .interim valid interim eq (ih ok)
      | cons a l => simp [eq] at ok
    · cases decl : decideFields s with
      | none => simp [decl] at ok
      | some code =>
        cases tail with
        | nil =>
          simp [decl, interim] at ok
          subst h
          exact .final valid (by omega) (fields_iff.mp decl)
        | cons a l => simp [decl, interim] at ok

theorem header_complete {xs : List Section} {h : Head} (ok : HeaderGrammar xs h) :
    collect xs = some h := by
  induction ok with
  | @interim s tail h valid code empty _ ih =>
    unfold sectionValid at valid
    have pass : ¬ (s.status < 100 ∨ s.status > 599 ∨ s.status = 101) := by omega
    simp [collect, pass, decideFields, empty, code, ih]
  | @final s coding valid code decl =>
    unfold sectionValid at valid
    have pass : ¬ (s.status < 100 ∨ s.status > 599 ∨ s.status = 101) := by omega
    simp [collect, pass, fields_iff.mpr decl, Nat.not_lt.mpr code]

/- A successful head read has skipped all interim responses. The size
   reader consumes the whole chunk-size line including any extensions.
   The trailer reader must consume the final empty line as well. -/
structure Lex where
  sections : Bytes → Option (List Section × Bytes)
  size : Bytes → Option (Nat × Bytes)
  trailers : Bytes → Option Bytes
  progress : ∀ {xs n rest}, size xs = some (n, rest) → rest.length ≤ xs.length

def Lex.head (l : Lex) (xs : Bytes) : Option (Head × Bytes) := do
  let (sections, content) ← l.sections xs
  let h ← collect sections
  return (h, content)

theorem head_iff {l : Lex} {xs content : Bytes} {head : Head} :
    l.head xs = some (head, content) ↔
    ∃ sections, l.sections xs = some (sections, content) ∧ HeaderGrammar sections head := by
  cases e : l.sections xs with
  | none => simp [Lex.head, e]
  | some pair =>
    obtain ⟨sections, tail⟩ := pair
    cases h : collect sections with
    | none =>
      simp [Lex.head, e, and_assoc, h]
      intro _ ok
      have x := header_complete ok
      rw [h] at x
      cases x
    | some hd =>
      simp [Lex.head, e, and_assoc, h]
      constructor
      · rintro ⟨rfl, rfl⟩
        exact ⟨rfl, header_sound h⟩
      · rintro ⟨rfl, ok⟩
        exact ⟨Option.some.inj (h.symm.trans (header_complete ok)), rfl⟩

/- The grammar relates input, payload and unconsumed suffix. There is
   no choice of a truncation point when the size is known. -/
inductive Chunks (l : Lex) (emptyOnly : Bool) : Bytes → Bytes → Bytes → Prop where
  | last {xs tail rest} :
      l.size xs = some (0, tail) → l.trailers tail = some rest → Chunks l emptyOnly xs [] rest
  | more {xs n part tail payload rest} :
      emptyOnly = false →
      l.size xs = some (n + 1, part ++ (13 :: 10 :: tail)) →
      part.length = n + 1 →
      Chunks l emptyOnly tail payload rest → Chunks l emptyOnly xs (part ++ payload) rest

def readChunks (l : Lex) (emptyOnly : Bool) : Nat → Bytes → Result
  | 0, _ => none
  | fuel + 1, xs => do
    let (n, tail) ← l.size xs
    match n with
    | 0 =>
      let rest ← l.trailers tail
      return ([], rest)
    | k + 1 =>
      if emptyOnly then none else
        let (part, endBytes) ← cut (k + 1) tail
        let next ← crlf endBytes
        let (payload, rest) ← readChunks l emptyOnly fuel next
        return (part ++ payload, rest)

theorem chunk_sound {l : Lex} {emptyOnly : Bool} {fuel : Nat} {xs payload rest : Bytes}
    (ok : readChunks l emptyOnly fuel xs = some (payload, rest)) :
    Chunks l emptyOnly xs payload rest := by
  induction fuel generalizing xs payload rest with
  | zero => cases ok
  | succ fuel ih =>
    cases sz : l.size xs with
    | none => simp [readChunks, sz] at ok
    | some pair =>
      obtain ⟨n, tail⟩ := pair
      cases n with
      | zero =>
        cases tr : l.trailers tail with
        | none => simp [readChunks, sz, tr] at ok
        | some suffix =>
          simp [readChunks, sz, tr] at ok
          rcases ok with ⟨rfl, rfl⟩
          exact .last sz tr
      | succ n =>
        cases emptyOnly with
        | true => simp [readChunks, sz] at ok
        | false =>
          cases splitAt : cut (n + 1) tail with
          | none => simp [readChunks, sz, splitAt] at ok
          | some split =>
            obtain ⟨part, leftover⟩ := split
            cases sep : crlf leftover with
            | none => simp [readChunks, sz, splitAt, sep] at ok
            | some next =>
              cases recd : readChunks l false fuel next with
              | none => simp [readChunks, sz, splitAt, sep, recd] at ok
              | some result =>
                obtain ⟨body, suffix⟩ := result
                simp [readChunks, sz, splitAt, sep, recd] at ok
                rcases ok with ⟨rfl, rfl⟩
                obtain ⟨length, eq⟩ := cut_iff.mp splitAt
                rw [eq, crlf_iff.mp sep] at sz
                exact .more rfl sz length (ih recd)

theorem chunk_complete {l : Lex} {emptyOnly : Bool} {xs payload rest : Bytes}
    (h : Chunks l emptyOnly xs payload rest) {fuel : Nat} (enough : xs.length < fuel) :
    readChunks l emptyOnly fuel xs = some (payload, rest) := by
  induction h generalizing fuel with
  | last sz tr =>
    cases fuel with
    | zero => omega
    | succ k => simp [readChunks, sz, tr]
  | @more xs n part tail body rest allowed sz len _ ih =>
    cases fuel with
    | zero => omega
    | succ k =>
      have smaller := l.progress sz
      simp only [List.length_append, List.length_cons] at smaller
      have retry := ih (fuel := k) (by omega)
      have get : cut (n + 1) (part ++ (13 :: 10 :: tail)) = some (part, 13 :: 10 :: tail) :=
        cut_iff.mpr ⟨len, rfl⟩
      have sep : crlf (13 :: 10 :: tail) = some tail := crlf_iff.mpr rfl
      subst emptyOnly
      simp [readChunks, sz, get, sep, retry]

theorem chunks_iff {l : Lex} {emptyOnly : Bool} {xs payload rest : Bytes} :
    readChunks l emptyOnly (xs.length + 1) xs = some (payload, rest) ↔
    Chunks l emptyOnly xs payload rest :=
  ⟨chunk_sound, fun h => chunk_complete h (Nat.lt_succ_self _)⟩

/- The source extractor obtains these integer operands from the active
   branches. Keeping repeated constants separate detects a one-site edit. -/
structure Rules where
  headMethod : Nat
  noContent : Nat
  cached : Nat
  resetCode : Nat
  resetChunk : Nat
  fromMethod : Nat
  moved : Nat
  found : Nat
  seeOther : Nat
  toMethod : Nat
  httpPort : Nat
  httpsPort : Nat
  clear : Nat
  proxyError : Nat
  getTag : Nat
  headTag : Nat
  postTag : Nat

def profile : Rules := ⟨2, 204, 304, 205, 205, 3, 301, 302, 303, 1, 80, 443, 0, 2, 1, 2, 3⟩

def Method.number : Method → Nat
  | .get => 1
  | .head => 2
  | .post => 3

def change (r : Rules) (m : Nat) (status : Nat) : Nat :=
  if m = r.fromMethod ∧ (status = r.moved ∨ status = r.found ∨ status = r.seeOther)
  then r.toMethod else m

def request (m : Method) (status : Nat) : Method :=
  match m with
  | .post => if status = 301 ∨ status = 302 ∨ status = 303 then .get else .post
  | _ => m

theorem method_step (m : Method) (status : Nat) :
    change profile m.number status = (request m status).number := by
  cases m <;> simp [change, profile, Method.number, request]
  split <;> rfl

theorem method_path (m : Method) (redirects : List Nat) :
    redirects.foldl (change profile) m.number = (redirects.foldl request m).number := by
  induction redirects generalizing m with
  | nil => rfl
  | cons status tail ih =>
    simp only [List.foldl_cons, method_step]
    exact ih _

def outgoing (r : Rules) (code : Nat) : Option Method :=
  if code = r.getTag then some .get else
  if code = r.headTag then some .head else
  if code = r.postTag then some .post else none

theorem issued_method (r : Rules) (link : r = profile) (m : Method) (redirects : List Nat) :
    outgoing r (redirects.foldl (change r) m.number) = some (redirects.foldl request m) := by
  subst r
  rw [method_path]
  cases redirects.foldl request m <;> rfl

inductive Mode where
  | empty
  | invalid
  | fixed (n : Nat)
  | close
  | emptyClose
  | chunked (emptyOnly : Bool)

def select (r : Rules) (m : Nat) (h : Head) : Mode :=
  if m = r.headMethod ∨ h.status = r.noContent ∨ h.status = r.cached then .empty else
    match h.coding with
    | .chunked => .chunked (h.status == r.resetChunk)
    | .close => if h.status = r.resetCode then .emptyClose else .close
    | .fixed n =>
      if h.status = r.resetCode then
        if n > 0 then .invalid else .empty
      else .fixed n

def policy (method : Method) (h : Head) : Mode :=
  match method with
  | .head => .empty
  | _ =>
    if h.status = 204 ∨ h.status = 304 then .empty else
    if h.status = 205 then
      match h.coding with
      | .close => .emptyClose
      | .fixed 0 => .empty
      | .fixed (_ + 1) => .invalid
      | .chunked => .chunked true
    else
      match h.coding with
      | .close => .close
      | .fixed n => .fixed n
      | .chunked => .chunked false

theorem select_policy (method : Method) (h : Head) :
    select profile method.number h = policy method h := by
  obtain ⟨s, coding⟩ := h
  cases method <;> simp [policy, select, profile, Method.number]
  all_goals
    by_cases e : s = 205
    · subst s
      cases coding with
      | fixed n => cases n <;> rfl
      | _ => rfl
    · have f : (s == 205) = false := by simp [e]
      cases coding <;> simp [e, f]

def readBody (l : Lex) (cleanEOF : Bool) (xs : Bytes) : Mode → Result
  | .empty => some ([], xs)
  | .invalid => none
  | .fixed n => cut n xs
  | .close => if cleanEOF then some (xs, []) else none
  | .emptyClose => if cleanEOF && xs.isEmpty then some ([], []) else none
  | .chunked only => readChunks l only (xs.length + 1) xs

def BodyGrammar (l : Lex) (cleanEOF : Bool) (xs body rest : Bytes) : Mode → Prop
  | .empty => body = [] ∧ rest = xs
  | .invalid => False
  | .fixed n => body.length = n ∧ xs = body ++ rest
  | .close => cleanEOF = true ∧ body = xs ∧ rest = []
  | .emptyClose => cleanEOF = true ∧ xs = [] ∧ body = [] ∧ rest = []
  | .chunked only => Chunks l only xs body rest

theorem body_equivalent (l : Lex) (cleanEOF : Bool) (xs body rest : Bytes) (mode : Mode) :
    readBody l cleanEOF xs mode = some (body, rest) ↔ BodyGrammar l cleanEOF xs body rest mode := by
  cases mode with
  | fixed => exact cut_iff
  | chunked => exact chunks_iff
  | emptyClose => cases cleanEOF <;> cases xs <;> simp [readBody, BodyGrammar, eq_comm]
  | _ => cases cleanEOF <;> simp [readBody, BodyGrammar, eq_comm]

def decoder (r : Rules) (l : Lex) (cleanEOF : Bool) (method : Nat) (xs : Bytes) : Result := do
  let (head, content) ← l.head xs
  readBody l cleanEOF content (select r method head)

def G (l : Lex) (cleanEOF : Bool) (m : Method) (xs body rest : Bytes) : Prop :=
  ∃ head content, (∃ sections, l.sections xs = some (sections, content) ∧ HeaderGrammar sections head) ∧
    BodyGrammar l cleanEOF content body rest (policy m head)

theorem law015 (r : Rules) (link : r = profile) (l : Lex) (cleanEOF : Bool) (m : Method)
    (redirects : List Nat) (xs body rest : Bytes) :
    decoder r l cleanEOF (redirects.foldl (change r) m.number) xs = some (body, rest) ↔
    G l cleanEOF (redirects.foldl request m) xs body rest := by
  subst r
  rw [method_path]
  simp only [G, ← head_iff]
  cases e : l.head xs with
  | none => simp [decoder, e]
  | some pair =>
    obtain ⟨h, content⟩ := pair
    simp [decoder, e, select_policy, body_equivalent, and_assoc]

theorem unique_result {l : Lex} {cleanEOF : Bool} {m : Method} {xs b₁ b₂ t₁ t₂ : Bytes}
    (a : G l cleanEOF m xs b₁ t₁) (b : G l cleanEOF m xs b₂ t₂) : b₁ = b₂ ∧ t₁ = t₂ := by
  have ha := (law015 profile rfl l cleanEOF m [] xs b₁ t₁).mpr a
  have hb := (law015 profile rfl l cleanEOF m [] xs b₂ t₂).mpr b
  exact Prod.mk.inj (Option.some.inj (ha.symm.trans hb))

theorem head_empty {l : Lex} {cleanEOF : Bool} {xs body rest : Bytes}
    (ok : G l cleanEOF .head xs body rest) : body = [] := by
  obtain ⟨h, content, _, valid⟩ := ok
  exact valid.1

/- The byte representation of DNS names is already lowercase. IPv6 hosts
   are compared as eight numerical words. IPv4 and name syntax are checked
   before this layer. Relative references preserve the whole tuple. -/
structure Origin where
  secure : Bool
  ipv6 : Bool
  host : List Nat
  port : Nat

def effective (r : Rules) (secure : Bool) (port : Option Nat) : Nat :=
  port.getD (if secure then r.httpsPort else r.httpPort)

theorem effective_port (r : Rules) (link : r = profile) (p : Nat) :
    effective r false none = 80 ∧ effective r true none = 443 ∧
    effective r true (some p) = p ∧ effective r false (some p) = p := by
  subst r
  exact ⟨rfl, rfl, rfl, rfl⟩

def equalHost : List Nat → List Nat → Bool
  | [], [] => true
  | a :: as, b :: bs => a == b && equalHost as bs
  | _, _ => false

theorem host_iff (xs ys : List Nat) : equalHost xs ys = true ↔ xs = ys := by
  induction xs generalizing ys with
  | nil => cases ys <;> simp [equalHost]
  | cons a xs ih => cases ys <;> simp [equalHost, ih]

def same (a b : Origin) : Bool :=
  a.secure == b.secure && a.port == b.port && a.ipv6 == b.ipv6 && equalHost a.host b.host

theorem same_iff (a b : Origin) : same a b = true ↔ a = b := by
  cases a
  cases b
  simp only [same, Bool.and_eq_true, beq_iff_eq, host_iff, Origin.mk.injEq]
  constructor
  · rintro ⟨⟨⟨tls, port⟩, ip⟩, host⟩
    exact ⟨tls, ip, host, port⟩
  · rintro ⟨tls, ip, host, port⟩
    exact ⟨⟨⟨tls, port⟩, ip⟩, host⟩

structure Route where
  origin : Origin
  active : Nat

def resolve (r : Rules) (old : Route) (next : Origin) : Route :=
  ⟨next, if same old.origin next then old.active else r.clear⟩

structure Field where
  entity : Bool
  bytes : Bytes

def custom (route : Route) (backing : List Field) (drop : Bool) : Bytes :=
  ((backing.take route.active).filter (fun f => !drop || !f.entity)).flatMap Field.bytes

def build (route : Route) (backing : List Field) (drop : Bool) (pre post : Bytes) : Bytes :=
  pre ++ custom route backing drop ++ post

theorem same_fields (r : Rules) (old : Route) :
    resolve r old old.origin = old := by
  simp [resolve, same_iff]

theorem cleared (r : Rules) (link : r = profile) (old : Route) (next : Origin)
    (cross : old.origin ≠ next) : (resolve r old next).active = 0 := by
  have diff : same old.origin next = false := Bool.eq_false_iff.mpr fun eq => cross ((same_iff _ _).mp eq)
  subst r
  simp [resolve, diff, profile]

theorem stays_clear (r : Rules) (link : r = profile) (first : Route)
    (empty : first.active = 0) (later : List Origin) :
    (later.foldl (resolve r) first).active = 0 := by
  induction later generalizing first with
  | nil => exact empty
  | cons next tail ih =>
    apply ih
    subst r
    simp [resolve, empty, profile]

theorem law018 (r : Rules) (link : r = profile) (old : Route) (next : Origin)
    (cross : old.origin ≠ next) (later : List Origin) (backing : List Field)
    (drop : Bool) (pre post : Bytes) :
    build (later.foldl (resolve r) (resolve r old next)) backing drop pre post = pre ++ post := by
  have zero := stays_clear r link _ (cleared r link old next cross) later
  simp [build, custom, zero]

theorem no_credential_flow (r : Rules) (link : r = profile) (old : Route) (next : Origin)
    (cross : old.origin ≠ next) (later : List Origin) (a b : List Field) (drop : Bool)
    (pre post : Bytes) :
    let final := later.foldl (resolve r) (resolve r old next)
    build final a drop pre post = build final b drop pre post := by
  exact (law018 r link old next cross later a drop pre post).trans
    (law018 r link old next cross later b drop pre post).symm

def headerAction (r : Rules) (name : String) : Nat :=
  if name = "proxy-authorization" then r.proxyError else 0

theorem proxy_refused (r : Rules) (link : r = profile) :
    headerAction r "proxy-authorization" = 2 := by
  subst r
  rfl

/- A finite control-line vocabulary for replaying the public byte examples.
   No declared line supplies a payload or a decoded suffix. The parser must
   consume the exact line and compute the rest from the original input. -/
def afterLine (line xs : Bytes) : Option Bytes :=
  if xs.take line.length = line then some (xs.drop line.length) else none

def scanSize (xs : Bytes) : List (Bytes × Nat) → Option (Nat × Bytes)
  | [] => none
  | (line, n) :: tail =>
    if xs.take line.length = line then some (n, xs.drop line.length)
    else scanSize xs tail

theorem scan_progress {xs tail : Bytes} {lines : List (Bytes × Nat)} {n : Nat}
    (ok : scanSize xs lines = some (n, tail)) : tail.length ≤ xs.length := by
  induction lines with
  | nil => cases ok
  | cons pair rest ih =>
    obtain ⟨line, size⟩ := pair
    unfold scanSize at ok
    split at ok
    · cases ok
      simp
    · exact ih ok

def exampleLex (headBytes : Bytes) (sections : List Section)
    (sizeLines : List (Bytes × Nat)) (trailers : Bytes) : Lex where
  sections xs := do
    let body ← afterLine headBytes xs
    return (sections, body)
  size xs := scanSize xs sizeLines
  trailers xs := afterLine trailers xs
  progress h := scan_progress h

end Framing
#print axioms Framing.cut_iff
#print axioms Framing.crlf_iff
#print axioms Framing.digit_guard
#print axioms Framing.fields_iff
#print axioms Framing.unique_declaration
#print axioms Framing.interim_framing
#print axioms Framing.header_sound
#print axioms Framing.header_complete
#print axioms Framing.head_iff
#print axioms Framing.chunk_sound
#print axioms Framing.chunk_complete
#print axioms Framing.chunks_iff
#print axioms Framing.method_step
#print axioms Framing.method_path
#print axioms Framing.issued_method
#print axioms Framing.select_policy
#print axioms Framing.body_equivalent
#print axioms Framing.law015
#print axioms Framing.unique_result
#print axioms Framing.head_empty
#print axioms Framing.effective_port
#print axioms Framing.host_iff
#print axioms Framing.same_iff
#print axioms Framing.same_fields
#print axioms Framing.cleared
#print axioms Framing.stays_clear
#print axioms Framing.law018
#print axioms Framing.no_credential_flow
#print axioms Framing.proxy_refused
#print axioms Framing.scan_progress
