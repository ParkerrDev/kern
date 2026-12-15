import Init

namespace Traversal

abbrev Byte := BitVec 8
abbrev Bytes := List Byte
abbrev Route := List Nat

structure Key where
  major : Nat
  minor : Nat
  inode : Nat
  deriving DecidableEq

inductive Kind where
  | file (key : Key)
  | directory (key : Key)
  | link
  | failure
  deriving DecidableEq

/-- The adapter supplies the final component's no-follow classification.
    For a link, resolved is the -L result after the dangling-link fallback. -/
structure Edge where
  name : Bytes
  direct : Kind
  resolved : Kind
  deriving DecidableEq

structure Policy where
  follow : Bool
  minimum : Nat
  maximum : Nat

structure Cursor where
  path : Bytes
  edge : Edge
  chain : List Key
  deriving DecidableEq

abbrev Graph := List (Key × List Edge)
abbrev Hit := Route × Cursor
abbrev Query := Cursor → Kind → Bool

def root (e : Edge) : Cursor := ⟨e.name, e, []⟩

def inspect (p : Policy) (e : Edge) :=
  if p.follow && e.direct == .link then e.resolved else e.direct

def classify (p : Policy) (s : Cursor) :=
  if s.path.length > 4095 then Kind.failure
  else
    let kind := inspect p s.edge
    match kind with
    | .file _ => if s.path.length > 1 ∧ s.path.getLast? = some 47 then .failure else kind
    | _ => kind

def fault (p : Policy) (s : Cursor) :=
  match classify p s with
  | .failure => true
  | .directory k => decide (k ∈ s.chain)
  | _ => false

def allow (p : Policy) (q : Query) (s : Cursor) :=
  !fault p s && decide (p.minimum ≤ s.chain.length) && q s (classify p s)

def names : Graph → Key → List Edge
  | [], _ => []
  | (k, edges) :: rest, id => if k = id then edges else names rest id

def child (s : Cursor) (k : Key) (e : Edge) : Cursor :=
  let base := if s.path.getLast? = some 47 then s.path else s.path ++ [47]
  ⟨base ++ e.name, e, k :: s.chain⟩

/-- The table omits dot entries. The utility pops the last pending name first.
    The output predicate and minimum depth play no role in this decision. -/
def next (g : Graph) (p : Policy) (s : Cursor) : List Cursor :=
  match classify p s with
  | .directory k =>
    if k ∈ s.chain ∨ s.chain.length ≥ p.maximum then []
    else (names g k).reverse.map (child s k)
  | _ => []

def unused (g : Graph) (chain : List Key) :=
  (g.map Prod.fst).filter (fun k => decide (k ∉ chain))

def rank (g : Graph) (s : Cursor) := (unused g s.chain).length

theorem rank_le (g : Graph) (s : Cursor) : rank g s ≤ g.length := by
  unfold rank unused
  exact Nat.le_trans (List.length_filter_le _ _) (Nat.le_of_eq (List.length_map _))

theorem names_key (g : Graph) (k : Key) (e : Edge) (m : e ∈ names g k) :
    k ∈ g.map Prod.fst := by
  induction g with
  | nil => cases m
  | cons head tail ih =>
    rcases head with ⟨a, rows⟩
    by_cases eq : a = k
    · subst a
      exact .head _
    · rw [names, ite_eq_right eq] at m
      exact .tail _ (ih m)

theorem fewer (g : Graph) (chain : List Key) (k : Key)
    (known : k ∈ g.map Prod.fst) (fresh : k ∉ chain) :
    (unused g (k :: chain)).length < (unused g chain).length := by
  have same : unused g (k :: chain) =
      (unused g chain).filter (fun x => decide (x ≠ k)) := by
    unfold unused
    rw [List.filter_filter]
    congr 1
    funext x
    simp [List.mem_cons]
  rw [same]
  apply List.length_filter_lt_length_iff_exists.mpr
  exact ⟨k, List.mem_filter.mpr ⟨known, decide_eq_true fresh⟩, by simp⟩

theorem law013_decrease (g : Graph) (p : Policy) (s t : Cursor) (edge : t ∈ next g p s) :
    rank g t < rank g s := by
  unfold next at edge
  cases h : classify p s with
  | directory k =>
    rw [h] at edge
    by_cases blocked : k ∈ s.chain ∨ s.chain.length ≥ p.maximum
    · simp [blocked] at edge
    · simp only [ite_eq_right blocked, List.mem_map, List.mem_reverse] at edge
      obtain ⟨e, he, rfl⟩ := edge
      exact fewer g s.chain k (names_key g k e he) (fun bad => blocked (.inl bad))
  | _ => simp [h] at edge

/-- A route identifies an occurrence by root number and child numbers.
    Paths and inodes may repeat. Each index is local to its parent. -/
def prepend (i : Nat) (h : Hit) : Hit := (i :: h.1, h.2)

def branch (visit : Cursor → List Hit) : Nat → List Cursor → List Hit
  | _, [] => []
  | i, s :: rest => (visit s).map (prepend i) ++ branch visit (i+1) rest

def walk (g : Graph) (p : Policy) : Nat → Cursor → List Hit
  | 0, s => [([], s)]
  | n+1, s => ([], s) :: branch (walk g p n) 0 (next g p s)

def trace (g : Graph) (p : Policy) (roots : List Edge) :=
  branch (walk g p g.length) 0 (roots.map root)

def hits (g : Graph) (p : Policy) (q : Query) (roots : List Edge) :=
  (trace g p roots).filter (fun h => allow p q h.2)

def status (g : Graph) (p : Policy) (roots : List Edge) : Nat :=
  if (trace g p roots).any (fun h => fault p h.2) then 1 else 0

def output (g : Graph) (p : Policy) (q : Query) (roots : List Edge) :=
  (hits g p q roots).map (fun h => h.2.path)

/-- Reachability uses a finite derivation of edge choices with no fuel parameter. -/
inductive Reach (g : Graph) (p : Policy) : Cursor → Route → Cursor → Prop where
  | here (s : Cursor) : Reach g p s [] s
  | desc {s t u : Cursor} {i : Nat} {rest : Route}
      (edge : (next g p s)[i]? = some t) (after : Reach g p t rest u) :
      Reach g p s (i :: rest) u

def Occurs (g : Graph) (p : Policy) (roots : List Edge) (r : Route) (u : Cursor) :=
  ∃ i s rest, r = i :: rest ∧ (roots.map root)[i]? = some s ∧ Reach g p s rest u

theorem branch_spec (visit : Cursor → List Hit) (base : Nat) (xs : List Cursor)
    (r : Route) (u : Cursor) :
    (r,u) ∈ branch visit base xs ↔
      ∃ i s tail, r = (base + i) :: tail ∧ xs[i]? = some s ∧ (tail,u) ∈ visit s := by
  induction xs generalizing base with
  | nil => simp [branch]
  | cons s xs ih =>
    rw [branch, List.mem_append]
    constructor
    · rintro (here | later)
      · obtain ⟨⟨suffix,v⟩, h, eq⟩ := List.mem_map.mp here
        obtain ⟨rfl, rfl⟩ := Prod.mk.inj eq
        exact ⟨0, s, suffix, rfl, rfl, h⟩
      · obtain ⟨i, t, suffix, hr, atIndex, h⟩ := (ih (base+1)).mp later
        exact ⟨i+1,t,suffix, by rw [hr, show base+1+i = base+(i+1) by omega], atIndex,h⟩
    · rintro ⟨i,t,suffix,rfl,atIndex,h⟩
      cases i with
      | zero =>
        have eq : s = t := Option.some.inj atIndex
        subst t
        exact .inl (List.mem_map.mpr ⟨_, h, rfl⟩)
      | succ i =>
        exact .inr ((ih (base+1)).mpr ⟨i,t,suffix,
          by rw [show base+(i+1) = base+1+i by omega], atIndex,h⟩)

theorem walk_exact (g : Graph) (p : Policy) (n : Nat) (s u : Cursor) (r : Route)
    (enough : rank g s ≤ n) : (r,u) ∈ walk g p n s ↔ Reach g p s r u := by
  induction n generalizing s r with
  | zero =>
    constructor
    · intro mem
      rw [walk, List.mem_singleton] at mem
      obtain ⟨rfl, rfl⟩ := Prod.mk.inj mem
      exact .here _
    · intro reach
      cases reach with
      | here => exact .head _
      | desc edge _ =>
        have smaller := law013_decrease _ _ _ _ (List.mem_of_getElem? edge)
        omega
  | succ n ih =>
    rw [walk, List.mem_cons, branch_spec]
    constructor
    · rintro (eq | ⟨i,t,tail,rfl,edge,mem⟩)
      · obtain ⟨rfl, rfl⟩ := Prod.mk.inj eq
        exact .here _
      · have smaller := law013_decrease _ _ _ _ (List.mem_of_getElem? edge)
        rw [Nat.zero_add]
        exact .desc edge ((ih _ _ (by omega)).mp mem)
    · intro reach
      cases reach with
      | here => exact .inl rfl
      | @desc _ t _ i rest edge after =>
        have smaller := law013_decrease _ _ _ _ (List.mem_of_getElem? edge)
        exact .inr ⟨i,t,rest,by rw [Nat.zero_add],edge,(ih _ _ (by omega)).mpr after⟩

theorem trace_exact (g : Graph) (p : Policy) (roots : List Edge) (r : Route) (u : Cursor) :
    (r,u) ∈ trace g p roots ↔ Occurs g p roots r u := by
  rw [trace, branch_spec]
  simp only [Occurs, Nat.zero_add, walk_exact g p g.length _ _ _ (rank_le _ _)]

theorem law013_coverage (g : Graph) (p : Policy) (roots : List Edge) (q : Query)
    (r : Route) (u : Cursor) :
    (r,u) ∈ hits g p q roots ↔ Occurs g p roots r u ∧ allow p q u = true := by
  rw [hits, List.mem_filter, trace_exact]


theorem route_head (visit : Cursor → List Hit) (n : Nat) (xs : List Cursor) (r : Route)
    (mem : r ∈ (branch visit n xs).map Prod.fst) :
    ∃ j rest, r = (n+j) :: rest := by
  obtain ⟨⟨path,s⟩, hit, rfl⟩ := List.mem_map.mp mem
  obtain ⟨j, _, tail, eq, _, _⟩ := (branch_spec _ _ _ _ _).mp hit
  exact ⟨j,tail,eq⟩

theorem branch_unique (visit : Cursor → List Hit) (n : Nat) (xs : List Cursor)
    (unique : ∀ s, ((visit s).map Prod.fst).Nodup) :
    ((branch visit n xs).map Prod.fst).Nodup := by
  induction xs generalizing n with
  | nil => exact .nil
  | cons s rest ih =>
    rw [branch, List.map_append]
    apply List.nodup_append.mpr
    refine ⟨?_, ih _, ?_⟩
    · rw [List.map_map]
      apply List.pairwise_map.mpr
      exact List.Pairwise.imp (fun h eq => h (List.cons.inj eq).2) (List.pairwise_map.mp (unique s))
    · intro a ha b hb same
      obtain ⟨j,tail,eq⟩ := route_head _ _ _ _ hb
      rw [List.map_map] at ha
      obtain ⟨h,_,rfl⟩ := List.mem_map.mp ha
      have bad : n = n + 1 + j := (List.cons.inj (same.trans eq)).1
      omega

theorem walk_unique (g : Graph) (p : Policy) (fuel : Nat) (s : Cursor) :
    ((walk g p fuel s).map Prod.fst).Nodup := by
  induction fuel generalizing s with
  | zero => exact List.pairwise_singleton _ _
  | succ n ih =>
    rw [walk, List.map_cons]
    apply List.nodup_cons.mpr
    refine ⟨?_, branch_unique _ _ _ ih⟩
    intro bad
    obtain ⟨_,_,no⟩ := route_head _ _ _ _ bad
    cases no

theorem law013_unique (g : Graph) (p : Policy) (roots : List Edge) (q : Query) :
    ((hits g p q roots).map Prod.fst).Nodup :=
  (List.filter_sublist.map _).nodup (branch_unique _ _ _ (walk_unique _ _ _))

theorem law013_once (g : Graph) (p : Policy) (roots : List Edge) (q : Query)
    (r : Route) (u : Cursor) (present : Occurs g p roots r u) (selected : allow p q u) :
    ((hits g p q roots).map Prod.fst).count r = 1 := by
  have mem : r ∈ (hits g p q roots).map Prod.fst :=
    List.mem_map.mpr ⟨(r,u), (law013_coverage _ _ _ _ _ _).mpr ⟨present,selected⟩, rfl⟩
  rw [(law013_unique g p roots q).count, ite_eq_left mem]

theorem law013_paths (g : Graph) (p : Policy) (roots : List Edge) (q : Query) (path : Bytes) :
    path ∈ output g p q roots ↔
      ∃ r u, Occurs g p roots r u ∧ allow p q u = true ∧ path = u.path := by
  constructor
  · intro mem
    obtain ⟨⟨r,u⟩,hit,rfl⟩ := List.mem_map.mp mem
    obtain ⟨present,yes⟩ := (law013_coverage _ _ _ _ _ _).mp hit
    exact ⟨r,u,present,yes,rfl⟩
  · rintro ⟨r,u,present,yes,rfl⟩
    exact List.mem_map.mpr ⟨(r,u), (law013_coverage _ _ _ _ _ _).mpr ⟨present,yes⟩, rfl⟩

theorem follow_edge (g : Graph) (p : Policy) (s t u : Cursor) (r : Route) (i : Nat)
    (path : Reach g p s r t) (edge : (next g p t)[i]? = some u) :
    Reach g p s (r ++ [i]) u := by
  induction path with
  | here => exact .desc edge (.here _)
  | desc before _ ih => exact .desc before (ih edge)

theorem law013_unfiltered_descent (g : Graph) (p : Policy) (roots : List Edge) (q : Query)
    (r : Route) (s t : Cursor) (i : Nat) (present : Occurs g p roots r s)
    (edge : (next g p s)[i]? = some t) (yes : allow p q t) :
    (r ++ [i],t) ∈ hits g p q roots := by
  obtain ⟨j,u,rest,rfl,first,path⟩ := present
  exact (law013_coverage _ _ _ _ _ _).mpr ⟨⟨j,u,_,rfl,first,follow_edge _ _ _ _ _ _ _ path edge⟩,yes⟩

theorem law013_root (g : Graph) (p : Policy) (roots : List Edge) (q : Query)
    (i : Nat) (e : Edge) (present : roots[i]? = some e) :
    ([i],root e) ∈ hits g p q roots ↔ allow p q (root e) = true := by
  rw [law013_coverage]
  have first : (roots.map root)[i]? = some (root e) := by rw [List.getElem?_map, present]; rfl
  exact ⟨And.right, fun yes => ⟨⟨i,root e,[],rfl,first,.here _⟩,yes⟩⟩

theorem law013_report (g : Graph) (p : Policy) (roots : List Edge) :
    status g p roots = 1 ↔ ∃ r s, Occurs g p roots r s ∧ fault p s = true := by
  have yes : status g p roots = 1 ↔ (trace g p roots).any (fun h => fault p h.2) = true := by
    unfold status
    cases (trace g p roots).any (fun h => fault p h.2) <;> decide
  rw [yes, List.any_eq_true]
  constructor
  · rintro ⟨⟨r,s⟩, mem, h⟩
    exact ⟨r,s,(trace_exact _ _ _ _ _).mp mem,h⟩
  · rintro ⟨r,s,m,h⟩
    exact ⟨(r,s),(trace_exact _ _ _ _ _).mpr m,h⟩

theorem law013_cycle (g : Graph) (p : Policy) (roots : List Edge) (q : Query) (r : Route)
    (s : Cursor) (k : Key) (mem : Occurs g p roots r s)
    (kind : classify p s = .directory k) (ancestor : k ∈ s.chain) :
    status g p roots = 1 ∧ (r,s) ∉ hits g p q roots ∧ next g p s = [] := by
  have fail : fault p s = true := by simp [fault, kind, ancestor]
  exact ⟨(law013_report _ _ _).mpr ⟨r,s,mem,fail⟩, by simp [law013_coverage,allow,fail],
    by simp [next, kind, ancestor]⟩

theorem law013_fresh (g : Graph) (p : Policy) (s : Cursor) (k : Key)
    (kind : classify p s = .directory k) (fresh : k ∉ s.chain) (under : s.chain.length < p.maximum) :
    next g p s = (names g k).reverse.map (child s k) := by
  simp [next, kind, fresh, Nat.not_le_of_lt under]

theorem law013_maxdepth (g : Graph) (p : Policy) (s : Cursor)
    (bound : s.chain.length ≥ p.maximum) : next g p s = [] := by
  unfold next
  cases classify p s <;> simp [bound]

theorem law013_mindepth (p : Policy) (q : Query) (s : Cursor)
    (early : s.chain.length < p.minimum) : allow p q s = false := by
  simp [allow, Nat.not_le_of_lt early]

theorem law014_link (g : Graph) (p : Policy) (s : Cursor)
    (physical : p.follow = false) (link : s.edge.direct = .link) (fits : s.path.length ≤ 4095) :
    classify p s = .link ∧ next g p s = [] ∧ fault p s = false := by
  have h : classify p s = .link := by
    simp [classify, Nat.not_lt_of_ge fits, inspect, physical, link]
  exact ⟨h, by simp [next, h], by simp [fault, h]⟩

theorem no_extension (g : Graph) (p : Policy) (s t u : Cursor) (r rest : Route) (i : Nat)
    (reach : Reach g p s r t) (leaf : next g p t = []) :
    ¬ Reach g p s (r ++ i :: rest) u := by
  induction reach with
  | here =>
    intro h
    cases h with
    | desc edge _ => simp [leaf] at edge
  | desc first _ ih =>
    intro h
    cases h with
    | desc second tail =>
      obtain rfl := Option.some.inj (first.symm.trans second)
      exact ih leaf tail

theorem law014_exclusion (g : Graph) (p : Policy) (roots : List Edge)
    (r : Route) (s : Cursor) (i : Nat) (rest : Route) (u : Cursor)
    (physical : p.follow = false) (present : Occurs g p roots r s) (link : s.edge.direct = .link) :
    ¬ Occurs g p roots (r ++ i :: rest) u := by
  have leaf : next g p s = [] := by
    by_cases fits : s.path.length ≤ 4095
    · exact (law014_link g p s physical link fits).2.1
    · simp [next, classify, Nat.lt_of_not_ge fits]
  obtain ⟨j,root,tail,rfl,first,reach⟩ := present
  rintro ⟨k,start,path,eq,second,extended⟩
  obtain ⟨rfl,rfl⟩ := List.cons.inj eq
  obtain rfl := Option.some.inj (first.symm.trans second)
  exact no_extension _ _ _ _ _ _ _ _ reach leaf extended


/- Removing the proof fuel exposes a recurrence on the actual child frames. -/
theorem branch_agree (f h : Cursor → List Hit) (base : Nat) (xs : List Cursor)
    (eq : ∀ s, s ∈ xs → f s = h s) : branch f base xs = branch h base xs := by
  induction xs generalizing base with
  | nil => rfl
  | cons x xs ih =>
    rw [branch, branch, eq x (.head _), ih _ (fun s hs => eq _ (.tail _ hs))]

theorem rank_zero (g : Graph) (p : Policy) (s : Cursor) (empty : rank g s ≤ 0) :
    next g p s = [] := by
  cases eq : next g p s with
  | nil => rfl
  | cons t tail =>
    have smaller := law013_decrease g p s t (by rw [eq]; exact .head _)
    omega

theorem saturated (g : Graph) (p : Policy) (n : Nat) (s : Cursor) (budget : rank g s ≤ n) :
    walk g p n s = walk g p (n+1) s := by
  induction n generalizing s with
  | zero =>
    rw [walk, walk, rank_zero g p s budget]
    rfl
  | succ n ih =>
    change ([],s) :: branch (walk g p n) 0 (next g p s) =
      ([],s) :: branch (walk g p (n+1)) 0 (next g p s)
    apply congrArg (List.cons _)
    apply branch_agree
    intro t edge
    have smaller := law013_decrease g p s t edge
    exact ih _ (by omega)

def subtree (g : Graph) (p : Policy) (s : Cursor) :=
  (walk g p g.length s).map Prod.snd

theorem branch_cursors (v : Cursor → List Hit) (base : Nat) (xs : List Cursor) :
    (branch v base xs).map Prod.snd = xs.flatMap (fun s => (v s).map Prod.snd) := by
  induction xs generalizing base with
  | nil => rfl
  | cons s rest ih =>
    rw [branch, List.map_append, ih, List.flatMap_cons, List.map_map]
    rfl

theorem subtree_split (g : Graph) (p : Policy) (s : Cursor) :
    subtree g p s = s :: (next g p s).flatMap (subtree g p) := by
  unfold subtree
  rw [saturated _ _ _ s (rank_le g s), walk, List.map_cons, branch_cursors]

abbrev Stack := List (List Cursor)

def volume (g : Graph) (p : Policy) (xs : List Cursor) :=
  (xs.flatMap (subtree g p)).length

theorem volume_split (g : Graph) (p : Policy) (s : Cursor) (siblings : List Cursor) :
    volume g p (s :: siblings) = volume g p (next g p s) + 1 + volume g p siblings := by
  unfold volume
  rw [List.flatMap_cons, subtree_split _ _ s, List.length_append, List.length_cons]

/-- Two units per unvisited node and one per active pop marker. -/
def potential (g : Graph) (p : Policy) : Stack → Nat
  | [] => 0
  | row :: tail => 2 * volume g p row + 1 + potential g p tail

def advance (g : Graph) (p : Policy) (s : Cursor) (siblings : List Cursor) (tail : Stack) :=
  let pending := next g p s
  if pending.isEmpty then siblings :: tail else pending :: siblings :: tail

theorem law013_push_or_skip (g : Graph) (p : Policy) (s : Cursor) (siblings : List Cursor) (tail : Stack) :
    potential g p (advance g p s siblings tail) < potential g p ((s :: siblings) :: tail) := by
  unfold advance
  dsimp only
  split <;> simp only [potential, volume_split] <;> omega

theorem law013_pop (g : Graph) (p : Policy) (tail : Stack) :
    potential g p tail < potential g p ([] :: tail) := by
  rw [potential]
  omega

/-- The active frame's head is the next name popped by the LIFO byte stack.
    A childless visit does not push a frame. -/
def steps (g : Graph) (p : Policy) : Nat → Stack → List Cursor
  | 0, _ => []
  | _+1, [] => []
  | n+1, [] :: tail => steps g p n tail
  | n+1, (s :: siblings) :: tail => s :: steps g p n (advance g p s siblings tail)

def contents (g : Graph) (p : Policy) (stack : Stack) :=
  stack.flatMap (fun row => row.flatMap (subtree g p))

theorem contents_split (g : Graph) (p : Policy) (s : Cursor) (siblings : List Cursor) (tail : Stack) :
    contents g p ((s :: siblings) :: tail) =
    s :: contents g p (advance g p s siblings tail) := by
  unfold contents advance
  rw [List.flatMap_cons, List.flatMap_cons, subtree_split]
  cases next g p s <;> simp [List.append_assoc]

theorem law013_termination (g : Graph) (p : Policy) (n : Nat) (stack : Stack)
    (budget : potential g p stack ≤ n) : steps g p n stack = contents g p stack := by
  induction n generalizing stack with
  | zero =>
    cases stack with
    | nil => rfl
    | cons row tail =>
      rw [potential] at budget
      omega
  | succ n ih =>
    match stack with
    | [] => rfl
    | [] :: tail =>
      have drop := law013_pop g p tail
      exact ih _ (by omega)
    | (s :: siblings) :: tail =>
      have drop := law013_push_or_skip g p s siblings tail
      rw [steps, ih _ (by omega), contents_split]

def dfs (g : Graph) (p : Policy) (roots : List Edge) :=
  let start := [roots.map root]
  steps g p (potential g p start) start

theorem law013_dfs (g : Graph) (p : Policy) (roots : List Edge) :
    dfs g p roots = (trace g p roots).map Prod.snd := by
  unfold dfs trace
  dsimp only
  rw [law013_termination _ _ _ _ (Nat.le_refl _), branch_cursors]
  simp [contents]
  rfl

theorem law013_dfs_output (g : Graph) (p : Policy) (roots : List Edge) (q : Query) :
    ((dfs g p roots).filter (allow p q)).map Cursor.path = output g p q roots := by
  rw [law013_dfs, List.filter_map, List.map_map]
  rfl


theorem law013_multiplicity (g : Graph) (p : Policy) (roots : List Edge) (q : Query) (path : Bytes) :
    (output g p q roots).count path =
      (((trace g p roots).filter (fun h => h.2.path == path && allow p q h.2)).map Prod.fst).length := by
  rw [output, List.count_eq_countP, List.countP_map, hits, List.countP_filter,
    List.countP_eq_length_filter, List.length_map]
  rfl

theorem law014_root (g : Graph) (p : Policy) (q : Query) (e : Edge)
    (physical : p.follow = false) (link : e.direct = .link) (fits : e.name.length ≤ 4095)
    (minimum : p.minimum = 0) (yes : q (root e) .link = true) :
    output g p q [e] = [e.name] ∧ status g p [e] = 0 := by
  obtain ⟨kind,leaf,ok⟩ := law014_link g p (root e) physical link fits
  have one : walk g p g.length (root e) = [([], root e)] := by
    rw [saturated g p _ _ (rank_le _ _), walk, leaf]
    rfl
  have visits : trace g p [e] = [([0],root e)] := by
    rw [trace, List.map_cons, branch, one]
    rfl
  have keep : allow p q (root e) = true := by simp [allow, kind, ok, minimum, yes]
  simp [output, hits, visits, status, keep, ok, show (root e).path = e.name from rfl]

/-- The linear scan tests every component of the device/inode triple.
    Reversing the active chain does not change membership. -/
def ancestor (k : Key) : List Key → Bool
  | [] => false
  | x :: xs =>
    if x.inode = k.inode ∧ x.major = k.major ∧ x.minor = k.minor then true else ancestor k xs

theorem ancestor_spec (k : Key) (xs : List Key) : ancestor k xs = true ↔ k ∈ xs := by
  induction xs with
  | nil => simp [ancestor]
  | cons x xs ih =>
    have eq : (x.inode = k.inode ∧ x.major = k.major ∧ x.minor = k.minor) ↔ k = x := by
      constructor
      · rintro ⟨ino,major,minor⟩
        cases k
        cases x
        dsimp only at *
        subst_vars
        rfl
      · rintro rfl
        exact ⟨rfl, rfl, rfl⟩
    by_cases same : k = x
    · rw [ancestor, ite_eq_left (eq.mpr same)]
      exact ⟨fun _ => List.mem_cons.mpr (.inl same), fun _ => rfl⟩
    · rw [ancestor, ite_eq_right (fun h => same (eq.mp h)), ih]
      simp [same]

/-- A type restriction that excludes every directory allows the
    remaining pure tests to omit directory metadata, in either order.
    The traversal and its fault reporting use the same trace. -/
theorem skip_directory_measure (g : Graph) (p : Policy) (roots : List Edge)
    (select test : Query) (exclude : ∀ s k, select s (.directory k) = false) :
    output g p (fun s kind => test s kind && select s kind) roots =
      output g p (fun s kind => match kind with
        | .directory _ => false
        | _ => select s kind && test s kind) roots := by
  apply congrArg (fun q => output g p q roots)
  funext s kind
  cases kind <;> simp [exclude, Bool.and_comm]

theorem ancestor_reverse (k : Key) (xs : List Key) :
    ancestor k xs.reverse = true ↔ k ∈ xs := by rw [ancestor_spec, List.mem_reverse]

/-- The inode is available from the opened directory. For each equal
    inode the resolver must either supply the device comparison or fail.
    Failure is distinct from a negative comparison. -/
def deferred (device : Key → Option Bool) (ino : Nat) : List Key → Option Bool
  | [] => some false
  | x :: xs =>
    if x.inode = ino then
      match device x with
      | none => none
      | some true => some true
      | some false => deferred device ino xs
    else deferred device ino xs

theorem deferred_ok (k : Key) (device : Key → Option Bool)
    (accurate : ∀ x b, x.inode = k.inode → device x = some b →
      (b = true ↔ x.major = k.major ∧ x.minor = k.minor))
    (xs : List Key) (b : Bool) (done : deferred device k.inode xs = some b) :
    ancestor k xs = b := by
  induction xs with
  | nil => simpa [deferred, ancestor] using done
  | cons x xs ih =>
    by_cases same : x.inode = k.inode
    · cases result : device x with
      | none => simp [deferred, same, result] at done
      | some yes =>
        have eq := accurate x yes same result
        cases yes with
        | false =>
          have different : ¬ (x.major = k.major ∧ x.minor = k.minor) :=
            fun h => Bool.false_ne_true (eq.mpr h)
          rw [ancestor, ite_eq_right (fun h => different h.2)]
          apply ih
          simpa [deferred, same, result] using done
        | true =>
          rw [ancestor, ite_eq_left ⟨same, eq.mp rfl⟩]
          simpa [deferred, same, result] using done
    · rw [ancestor, ite_eq_right (fun h => same h.1)]
      apply ih
      simpa [deferred, same] using done

theorem deferred_distinct (ino : Nat) (device : Key → Option Bool) (xs : List Key)
    (fresh : ∀ x ∈ xs, x.inode ≠ ino) : deferred device ino xs = some false := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    rw [deferred, ite_eq_right (fresh x List.mem_cons_self)]
    exact ih fun y h => fresh y (List.mem_cons_of_mem x h)

/-- Each pending name occupies a zero byte followed by its component.
    Read from the high end, stopping before any earlier frame. -/
def pushAll (xs : List Bytes) : Bytes := xs.flatMap (fun name => 0 :: name)

def pop : Bytes → Bytes → Option (Bytes × Bytes)
  | [], _ => none
  | b :: rest, acc => if b = 0 then some (acc, rest) else pop rest (b :: acc)

def drain : Nat → Bytes → Option (List Bytes × Bytes)
  | 0, rest => some ([], rest)
  | n+1, data => do
    let (name, rest) ← pop data []
    let (names, tail) ← drain n rest
    return (name :: names, tail)

theorem pop_name (xs rest acc : Bytes) (valid : 0 ∉ xs) :
    pop (xs ++ 0 :: rest) acc = some (xs.reverse ++ acc, rest) := by
  induction xs generalizing acc with
  | nil => simp [pop]
  | cons x xs ih =>
    have nonzero : x ≠ 0 := fun e => valid (List.mem_cons.mpr (.inl e.symm))
    rw [List.cons_append, pop, ite_eq_right nonzero, ih _ (fun m => valid (.tail _ m)),
      List.reverse_cons, List.append_assoc]
    rfl

theorem drain_reversed (popped : List Bytes) (rest : Bytes)
    (valid : ∀ name, name ∈ popped → 0 ∉ name) :
    drain popped.length ((pushAll popped.reverse).reverse ++ rest) = some (popped, rest) := by
  induction popped with
  | nil => rfl
  | cons name names ih =>
    have clean : 0 ∉ name.reverse := fun h => valid _ (.head _) (List.mem_reverse.mp h)
    have same := ih (fun _ m => valid _ (.tail _ m))
    simp only [pushAll, List.reverse_cons, List.flatMap_append, List.flatMap_cons,
      List.flatMap_nil, List.append_nil, List.reverse_append, List.append_assoc,
      List.singleton_append, List.length_cons] at *
    rw [drain, List.cons_append, pop_name _ _ _ clean, List.reverse_reverse, List.append_nil]
    simp only [bind, Option.bind, same]
    rfl

theorem law013_stack (xs : List Bytes) (base : Bytes)
    (valid : ∀ name, name ∈ xs → 0 ∉ name) :
    drain xs.length (base ++ pushAll xs).reverse = some (xs.reverse,base.reverse) := by
  have eq := drain_reversed xs.reverse base.reverse (fun n h => valid n (List.mem_reverse.mp h))
  rw [List.reverse_reverse, List.length_reverse] at eq
  rw [List.reverse_append, eq]

/-- The semantic path relation uses ordinary edges of a directory table.
    It has no sibling order, stack, enumeration indexes or proof fuel. -/
inductive Path (g : Graph) (p : Policy) : Cursor → Cursor → Prop where
  | here (s : Cursor) : Path g p s s
  | via {s t : Cursor} {k : Key} {e : Edge}
      (kind : classify p s = .directory k) (fresh : k ∉ s.chain)
      (depth : s.chain.length < p.maximum) (listed : e ∈ names g k)
      (rest : Path g p (child s k e) t) : Path g p s t

theorem route_path (g : Graph) (p : Policy) (s t : Cursor) (r : Route)
    (h : Reach g p s r t) : Path g p s t := by
  induction h with
  | here => exact .here _
  | @desc s u t i rest edge _ ih =>
    have member := List.mem_of_getElem? edge
    unfold next at member
    cases kind : classify p s with
    | directory k =>
      rw [kind] at member
      by_cases blocked : k ∈ s.chain ∨ s.chain.length ≥ p.maximum
      · simp [blocked] at member
      · simp only [ite_eq_right blocked, List.mem_map, List.mem_reverse] at member
        obtain ⟨e,he,rfl⟩ := member
        exact .via kind (fun bad => blocked (.inl bad))
          (Nat.lt_of_not_ge (fun bad => blocked (.inr bad))) he ih
    | _ => simp [kind] at member

theorem path_route (g : Graph) (p : Policy) (s t : Cursor) (path : Path g p s t) :
    ∃ r, Reach g p s r t := by
  induction path with
  | here => exact ⟨[],.here _⟩
  | @via s t k e kind fresh depth listed _ ih =>
    obtain ⟨r,reach⟩ := ih
    have member : child s k e ∈ next g p s := by
      rw [law013_fresh _ _ _ _ kind fresh depth]
      exact List.mem_map.mpr ⟨e,List.mem_reverse.mpr listed,rfl⟩
    obtain ⟨i,atIndex⟩ := List.mem_iff_getElem?.mp member
    exact ⟨i::r,.desc atIndex reach⟩

theorem law013_result (g : Graph) (p : Policy) (q : Query) (roots : List Edge) (path : Bytes) :
    path ∈ output g p q roots ↔ ∃ e s, e ∈ roots ∧ Path g p (root e) s ∧
      fault p s = false ∧ p.minimum ≤ s.chain.length ∧ q s (classify p s) = true ∧ s.path = path := by
  rw [law013_paths]
  constructor
  · rintro ⟨_,s,⟨_,_,r,rfl,start,reach⟩,yes,rfl⟩
    obtain ⟨e,he,rfl⟩ := List.mem_map.mp (List.mem_of_getElem? start)
    simp only [allow, Bool.and_eq_true, Bool.not_eq_true', decide_eq_true_eq] at yes
    exact ⟨e,s,he,route_path _ _ _ _ _ reach,yes.1.1,yes.1.2,yes.2,rfl⟩
  · rintro ⟨e,s,he,path,ok,depth,yes,rfl⟩
    obtain ⟨r,reach⟩ := path_route _ _ _ _ path
    obtain ⟨i,first⟩ := List.mem_iff_getElem?.mp (List.mem_map.mpr ⟨e,he,rfl⟩ :
      root e ∈ roots.map root)
    exact ⟨i::r,s,⟨i,root e,r,rfl,first,reach⟩,by simp [allow,ok,depth,yes],rfl⟩

def anyEntry : Query := fun _ _ => true
def files : Query := fun _ k => match k with | .file _ => true | _ => false
def links : Query := fun _ k => match k with | .link => true | _ => false
def directories : Query := fun _ k => match k with | .directory _ => true | _ => false

def render (paths : List Bytes) : Bytes := paths.flatMap (fun name => name ++ [0])

def response (g : Graph) (p : Policy) (q : Query) (roots : List Edge) :=
  (status g p roots, render (output g p q roots))


namespace Examples

def d : Key := ⟨8,5,7⟩
def sub : Key := ⟨8,6,7⟩
def a : Edge := ⟨[97], .directory d, .directory d⟩
def b : Edge := ⟨[98], .directory sub, .directory sub⟩
def alias : Edge := ⟨[99], .link, .directory sub⟩
def up : Edge := ⟨[117], .link, .directory d⟩
def f : Edge := ⟨[102], .file ⟨8,6,3⟩, .file ⟨8,6,3⟩⟩
def graph : Graph := [(d,[b,alias]),(sub,[up,f])]
def physical : Policy := ⟨false,0,10⟩
def logical : Policy := ⟨true,0,10⟩

example : ancestor d [sub] = false := by decide
example : status graph physical [a] = 0 := by decide
example : status graph logical [a] = 1 := by decide
example : output graph physical anyEntry [alias] = [[99]] := by decide
example : output graph physical files [a] = [[97,47,98,47,102]] := by decide
example : output graph logical files [a] =
    [[97,47,99,47,102],[97,47,98,47,102]] := by decide
example : output graph logical files [a,a] =
    [[97,47,99,47,102],[97,47,98,47,102],[97,47,99,47,102],[97,47,98,47,102]] := by decide
example : output graph ⟨true,1,1⟩ directories [a] = [[97,47,99],[97,47,98]] := by decide
example : response graph ⟨true,2,1⟩ anyEntry [a] = (0,[]) := by decide
example : drain 2 (pushAll [[65],[128,255]]).reverse = some ([[128,255],[65]],[]) := by decide

end Examples

#print axioms rank_le
#print axioms names_key
#print axioms fewer
#print axioms law013_decrease
#print axioms branch_spec
#print axioms walk_exact
#print axioms trace_exact
#print axioms law013_coverage
#print axioms route_head
#print axioms branch_unique
#print axioms walk_unique
#print axioms law013_unique
#print axioms law013_once
#print axioms law013_paths
#print axioms follow_edge
#print axioms law013_unfiltered_descent
#print axioms law013_root
#print axioms law013_report
#print axioms law013_cycle
#print axioms law013_fresh
#print axioms law013_maxdepth
#print axioms law013_mindepth
#print axioms law014_link
#print axioms no_extension
#print axioms law014_exclusion
#print axioms branch_agree
#print axioms rank_zero
#print axioms saturated
#print axioms branch_cursors
#print axioms subtree_split
#print axioms volume_split
#print axioms law013_push_or_skip
#print axioms law013_pop
#print axioms contents_split
#print axioms law013_termination
#print axioms law013_dfs
#print axioms law013_dfs_output
#print axioms law013_multiplicity
#print axioms law014_root
#print axioms ancestor_spec
#print axioms skip_directory_measure
#print axioms ancestor_reverse
#print axioms deferred_ok
#print axioms deferred_distinct
#print axioms pop_name
#print axioms drain_reversed
#print axioms law013_stack
#print axioms route_path
#print axioms path_route
#print axioms law013_result

/-- A cache slot belongs to the ordinal of a pending name. Overflow
    entries do not wrap around. A zero tag requires ordinary lookup. -/
def cachedTags (cap base : Nat) (searchable : Bool) (tags : Bytes) : Bytes :=
  (tags.take (cap - base)).map (fun t => if searchable then t else 0)

def readTag (cache : Bytes) (offset : Nat) : Byte :=
  cache[offset]?.getD 0

theorem tag_lookup (cap base i : Nat) (ok : Bool) (tags : Bytes) :
    readTag (cachedTags cap base ok tags) i =
    if base + i < cap ∧ ok then readTag tags i else 0 := by
  by_cases fits : i < cap - base
  · have h : base + i < cap := by omega
    cases ok <;> simp [readTag, cachedTags, fits, h] <;>
      cases tags[i]? <;> rfl
  · have h : ¬ base + i < cap := by omega
    simp [readTag, cachedTags, List.getElem?_take, fits, h]

theorem tag_preserve (before afterTags : Bytes) (i : Nat) (h : i < before.length) :
    readTag (before ++ afterTags) i = readTag before i := by
  simp [readTag, List.getElem?_append_left h]

theorem tag_push (before tags : Bytes) (cap i : Nat) (ok : Bool) :
    readTag (before ++ cachedTags cap before.length ok tags) (before.length + i) =
      if before.length + i < cap ∧ ok then readTag tags i else 0 := by
  have h : before.length ≤ before.length + i := by omega
  rw [← tag_lookup]
  simp [readTag, List.getElem?_append_right h]

/-- When popped in reverse order, each name retains its original index,
    including duplicate components and entries past the cache bound. -/
theorem tag_pop (tags : Bytes) (cap base i : Nat) (ok : Bool) (h : i < tags.length) :
    readTag (cachedTags cap base ok tags) (tags.length - 1 - i) =
    if base + (tags.length - 1 - i) < cap ∧ ok then tags.reverse[i]'(by simpa) else 0 := by
  rw [tag_lookup]
  have fits : tags.length - 1 - i < tags.length := by omega
  simp [readTag, List.getElem_reverse, List.getElem?_eq_getElem fits]

def typeCode : Kind → Nat
  | .file _ => 32768
  | .directory _ => 16384
  | .link => 40960
  | .failure => 0

abbrev TypeQuery := Cursor → Nat → Bool

def visitResult (g : Graph) (p : Policy) (q : TypeQuery) (s : Cursor) :=
  (fault p s, allow p (fun c k => q c (typeCode k)) s, next g p s)

/-- A shortcut can only observe the name, depth and type. Size and
    followed-link queries use the full classification. -/
def shortcut (g : Graph) (p : Policy) (q : TypeQuery) (s : Cursor)
    (size : Bool) (tag : Byte) : Bool × Bool × List Cursor :=
  if s.path.length > 4095 then (true, false, [])
  else if !p.follow && !size && (tag == 8 || tag == 10) then
    (false, decide (p.minimum ≤ s.chain.length) && q s (tag.toNat * 4096), [])
  else visitResult g p q s

def Coherent (s : Cursor) (tag : Byte) : Prop :=
  (tag = 8 → (∃ k, s.edge.direct = .file k) ∧ s.path.getLast? ≠ some 47) ∧
  (tag = 10 → s.edge.direct = .link)

theorem shortcut_agrees (g : Graph) (p : Policy) (q : TypeQuery) (s : Cursor)
    (size : Bool) (tag : Byte) (valid : Coherent s tag) :
    shortcut g p q s size tag = visitResult g p q s := by
  by_cases long : s.path.length > 4095
  · simp [shortcut, long, visitResult, fault, allow, next, classify]
  unfold shortcut
  rw [ite_eq_right long]
  split
  · rename_i guard
    simp only [Bool.and_eq_true, Bool.not_eq_true', Bool.or_eq_true, beq_iff_eq] at guard
    obtain ⟨⟨physical,_⟩,file | link⟩ := guard
    · obtain ⟨⟨k,kind⟩,last⟩ := valid.1 file
      have classified : classify p s = .file k := by
        simp [classify, long, inspect, physical, kind]
        exact fun _ => last
      rw [file]
      simp [visitResult, allow, next, fault, classified, typeCode]
    · have classified : classify p s = .link := by
        simp [classify, long, inspect, physical, valid.2 link]
      rw [link]
      simp [visitResult, allow, next, fault, classified, typeCode]
  · rfl

theorem no_hint (s : Cursor) : Coherent s 0 := by simp [Coherent]

theorem cached_visit (g : Graph) (p : Policy) (q : TypeQuery) (s : Cursor)
    (size ok : Bool) (tags : Bytes) (cap base i : Nat)
    (valid : base + i < cap → ok → Coherent s (readTag tags i)) :
    shortcut g p q s size (readTag (cachedTags cap base ok tags) i) = visitResult g p q s := by
  apply shortcut_agrees
  rw [tag_lookup]
  split
  · rename_i guard
    exact valid guard.1 guard.2
  · exact no_hint _

/-- A run of leading stars and a literal tail matches exactly when some
    prefix, possibly empty, leaves the tail as the whole remainder. -/
def matchTail (pattern subject : Bytes) : Bool :=
  decide (pattern.length ≤ subject.length) && subject.drop (subject.length - pattern.length) == pattern

theorem match_tail_iff (pattern subject : Bytes) :
    matchTail pattern subject = true ↔ ∃ front, subject = front ++ pattern := by
  simp only [matchTail, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq]
  constructor
  · rintro ⟨_,h⟩
    exact ⟨subject.take (subject.length - pattern.length), by
      exact (List.take_append_drop (subject.length - pattern.length) subject).symm.trans
        (congrArg (subject.take (subject.length - pattern.length) ++ ·) h)⟩
  · rintro ⟨front,rfl⟩
    simp

/-- One predicate per consumed byte, including a class or an escaped literal. -/
def matchFixed : List (Byte → Bool) → Bytes → Bool
  | [], [] => true
  | test :: tests, b :: bs => test b && matchFixed tests bs
  | _, _ => false

theorem fixed_length (tests : List (Byte → Bool)) (subject : Bytes)
    (hit : matchFixed tests subject = true) : subject.length = tests.length := by
  induction tests generalizing subject with
  | nil => cases subject <;> simp_all [matchFixed]
  | cons test tests ih =>
    cases subject with
    | nil => simp [matchFixed] at hit
    | cons b bs =>
      simp only [matchFixed, Bool.and_eq_true] at hit
      exact congrArg Nat.succ (ih bs hit.2)

def anchored (tests : List (Byte → Bool)) (subject : Bytes) : Bool :=
  decide (tests.length ≤ subject.length) &&
    matchFixed tests (subject.drop (subject.length - tests.length))

/-- Leading stars can consume any prefix. Only one remaining slice can fit. -/
theorem anchored_iff (tests : List (Byte → Bool)) (subject : Bytes) :
    anchored tests subject = true ↔
      ∃ front rest, subject = front ++ rest ∧ matchFixed tests rest = true := by
  simp only [anchored, Bool.and_eq_true, decide_eq_true_eq]
  constructor
  · rintro ⟨_, hit⟩
    let n := subject.length - tests.length
    exact ⟨subject.take n, subject.drop n, (List.take_append_drop n subject).symm, hit⟩
  · rintro ⟨front, rest, rfl, hit⟩
    rw [← fixed_length tests rest hit]
    simp [hit]

/-- A bounded suffix inside a directory record excludes both the header
    and the bytes after the name, even for an empty suffix. -/
theorem record_suffix (before name after : Bytes) (width : Nat) (fits : width ≤ name.length) :
    ((before ++ name ++ after).drop (before.length + name.length - width)).take width =
      name.drop (name.length - width) := by
  rw [List.append_assoc, Nat.add_sub_assoc fits, ← List.drop_drop, List.drop_left,
      List.drop_append_of_le_length (Nat.sub_le _ _)]
  have length : (name.drop (name.length - width)).length = width := by
    rw [List.length_drop, Nat.sub_sub_self fits]
  rw [List.take_append_of_le_length (by omega), List.take_of_length_le (by omega)]

theorem record_anchored_iff (tests : List (Byte → Bool)) (before name after : Bytes) :
    (decide (tests.length ≤ name.length) &&
      matchFixed tests (((before ++ name ++ after).drop
        (before.length + name.length - tests.length)).take tests.length)) = true ↔
      ∃ front rest, name = front ++ rest ∧ matchFixed tests rest = true := by
  rw [← anchored_iff]
  simp only [anchored, Bool.and_eq_true, decide_eq_true_eq]
  apply and_congr_right
  intro fits
  rw [record_suffix before name after tests.length fits]

/-- A cache hit may depend on the other active frames. Each observation
    records the path, error flag and selection before descending. -/
abbrev Hints := Cursor → List Cursor → Stack → Byte

def observedVisit (p : Policy) (q : TypeQuery) (s : Cursor) :=
  (s.path, fault p s, allow p (fun c k => q c (typeCode k)) s)

def quickSteps (g : Graph) (p : Policy) (q : TypeQuery) (size : Bool) (hint : Hints) :
    Nat → Stack → List (Bytes × Bool × Bool)
  | 0, _ => []
  | _+1, [] => []
  | n+1, [] :: rest => quickSteps g p q size hint n rest
  | n+1, (s :: siblings) :: rest =>
    let (err, selected, pending) := shortcut g p q s size (hint s siblings rest)
    let stack := if pending.isEmpty then siblings :: rest else pending :: siblings :: rest
    (s.path,err,selected) :: quickSteps g p q size hint n stack

theorem quick_steps (g : Graph) (p : Policy) (q : TypeQuery) (size : Bool) (hint : Hints)
    (coherent : ∀ s siblings rest, Coherent s (hint s siblings rest))
    (n : Nat) (stack : Stack) :
    quickSteps g p q size hint n stack = (steps g p n stack).map (observedVisit p q) := by
  induction n generalizing stack with
  | zero => rfl
  | succ n ih =>
    match stack with
    | [] => rfl
    | [] :: rest => exact ih rest
    | (s :: siblings) :: rest =>
      rw [quickSteps, shortcut_agrees _ _ _ _ _ _ (coherent s siblings rest)]
      simp only [visitResult, steps, List.map_cons, observedVisit, advance, ih]
      rfl

theorem quick_trace (g : Graph) (p : Policy) (q : TypeQuery) (size : Bool) (hint : Hints)
    (coherent : ∀ s siblings rest, Coherent s (hint s siblings rest))
    (roots : List Edge) :
    quickSteps g p q size hint (potential g p [roots.map root]) [roots.map root] =
      (trace g p roots).map (fun h => observedVisit p q h.2) := by
  rw [quick_steps _ _ _ _ _ coherent]
  change (dfs g p roots).map (observedVisit p q) = _
  rw [law013_dfs, List.map_map]
  rfl

#print axioms tag_lookup
#print axioms tag_preserve
#print axioms tag_push
#print axioms tag_pop
#print axioms shortcut_agrees
#print axioms no_hint
#print axioms cached_visit
#print axioms match_tail_iff
#print axioms fixed_length
#print axioms anchored_iff
#print axioms record_suffix
#print axioms record_anchored_iff
#print axioms quick_steps
#print axioms quick_trace

/- The root entries are in getdents order. Each process takes a contiguous
interval and pops that interval in reverse, retaining the inherited chain.
Use the number of processes that actually started, even on a short launch. -/
def cut (size width i : Nat) := size*i/width

def chunk {α : Type} (xs : List α) (width i : Nat) :=
  (xs.take (cut xs.length width (i+1))).drop (cut xs.length width i)

theorem cut_le (n w i j : Nat) (le : i ≤ j) : cut n w i ≤ cut n w j :=
  Nat.div_le_div_right (Nat.mul_le_mul_left _ le)

theorem last_cut (n w : Nat) (pos : 0 < w) : cut n w w = n := Nat.mul_div_cancel n pos

theorem join_cut {α : Type} (xs : List α) (w i : Nat) :
    xs.take (cut xs.length w i) ++ chunk xs w i = xs.take (cut xs.length w (i+1)) := by
  have le := cut_le xs.length w i (i+1) (Nat.le_succ i)
  have eq := List.take_append_drop (cut xs.length w i) (xs.take (cut xs.length w (i+1)))
  rw [List.take_take, Nat.min_eq_left le] at eq
  exact eq

theorem chunk_bytes (names : List Bytes) (w i : Nat)
    (clean : ∀ name, name ∈ names → 0 ∉ name) :
    drain (chunk names w i).length (pushAll (names.take (cut names.length w (i+1)))).reverse =
      some ((chunk names w i).reverse, (pushAll (names.take (cut names.length w i))).reverse) := by
  have valid : ∀ name, name ∈ chunk names w i → 0 ∉ name :=
    fun n h => clean n (List.mem_of_mem_take (List.mem_of_mem_drop h))
  have eq := law013_stack _ (pushAll (names.take (cut names.length w i))) valid
  rw [← join_cut names w i]
  unfold pushAll at *
  rw [List.flatMap_append]
  exact eq

def workerTrace (g : Graph) (p : Policy) (row : List Cursor) :=
  steps g p (potential g p [row]) [row]

theorem worker_finishes (g : Graph) (p : Policy) (row : List Cursor) :
    workerTrace g p row = row.flatMap (subtree g p) := by
  rw [workerTrace, law013_termination _ _ _ _ (Nat.le_refl _)]
  simp [contents]

def joined (g : Graph) (p : Policy) (xs : List Cursor) (w : Nat) : Nat → List Cursor
  | 0 => []
  | i+1 => workerTrace g p (chunk xs w i).reverse ++ joined g p xs w i

theorem joined_prefix (g : Graph) (p : Policy) (xs : List Cursor) (w i : Nat) :
    joined g p xs w i = workerTrace g p (xs.take (cut xs.length w i)).reverse := by
  induction i with
  | zero => simp [joined, cut, worker_finishes]
  | succ i ih =>
    rw [joined, ih, ← join_cut xs w i, List.reverse_append]
    simp only [worker_finishes, List.flatMap_append]

theorem law013_group (g : Graph) (p : Policy) (xs : List Cursor) (w : Nat) (pos : 0 < w) :
    joined g p xs w w = workerTrace g p xs.reverse := by
  rw [joined_prefix, last_cut _ _ pos, List.take_length]

def projectPaths (p : Policy) (q : Query) (visits : List Cursor) :=
  (visits.filter (allow p q)).map Cursor.path

theorem group_multiplicity (g : Graph) (p : Policy) (xs : List Cursor) (w : Nat) (pos : 0 < w)
    (q : Query) (observed : List Bytes) (path : Bytes)
    (delivery : observed.Perm (projectPaths p q (joined g p xs w w))) :
    observed.count path = (projectPaths p q (workerTrace g p xs.reverse)).count path := by
  rw [law013_group _ _ _ _ pos] at delivery
  exact delivery.count_eq path

#print axioms cut_le
#print axioms last_cut
#print axioms join_cut
#print axioms chunk_bytes
#print axioms worker_finishes
#print axioms joined_prefix
#print axioms law013_group
#print axioms group_multiplicity


/- Splitting a narrow root emits a prefix of visits and saves whole
   subtrees for later. A failed size probe commits no descendant.
   The queue retains the entire cursor, including its ancestor chain. -/
inductive Stage (g : Graph) (p : Policy) : List Cursor → List Cursor → List Cursor → Prop where
  | done : Stage g p [] [] []
  | visit (s : Cursor) (rest seen jobs : List Cursor)
      (tail : Stage g p (next g p s ++ rest) seen jobs) :
      Stage g p (s :: rest) (s :: seen) jobs
  | defer (s : Cursor) (rest seen jobs : List Cursor)
      (tail : Stage g p rest seen jobs) :
      Stage g p (s :: rest) seen (s :: jobs)

theorem stage_visit_decreases (g : Graph) (p : Policy) (s : Cursor) (rest : List Cursor) :
    volume g p (next g p s ++ rest) < volume g p (s :: rest) := by
  rw [volume_split]
  simp only [volume, List.flatMap_append, List.length_append]
  omega

theorem stage_defer_decreases (g : Graph) (p : Policy) (s : Cursor) (rest : List Cursor) :
    volume g p rest < volume g p (s :: rest) := by
  rw [volume_split]
  omega

theorem stage_exact (g : Graph) (p : Policy) (xs seen jobs : List Cursor)
    (h : Stage g p xs seen jobs) :
    (seen ++ jobs.flatMap (subtree g p)).Perm (xs.flatMap (subtree g p)) := by
  induction h with
  | done => exact .nil
  | visit s rest seen jobs _ ih =>
    rw [List.flatMap_append] at ih
    rw [List.cons_append, List.flatMap_cons, subtree_split, List.cons_append]
    exact ih.cons _
  | defer s rest seen jobs _ ih =>
    rw [List.flatMap_cons, List.flatMap_cons, ← List.append_assoc]
    apply List.Perm.trans ((List.perm_append_comm).append_right _)
    rw [List.append_assoc]
    exact ih.append_left _

/- A saved interval is consumed in ascending order. Joining the
   intervals by index is one reference ordering for the output. -/
def resumed (g : Graph) (p : Policy) (xs : List Cursor) (w : Nat) : Nat → List Cursor
  | 0 => []
  | i+1 => resumed g p xs w i ++ workerTrace g p (chunk xs w i)

theorem resumed_prefix (g : Graph) (p : Policy) (xs : List Cursor) (w i : Nat) :
    resumed g p xs w i = (xs.take (cut xs.length w i)).flatMap (subtree g p) := by
  induction i with
  | zero => simp [resumed, cut]
  | succ i ih =>
    rw [resumed, ih, worker_finishes, ← List.flatMap_append, join_cut]

theorem resumed_all (g : Graph) (p : Policy) (xs : List Cursor) (w : Nat) (pos : 0 < w) :
    resumed g p xs w w = xs.flatMap (subtree g p) := by
  rw [resumed_prefix, last_cut _ _ pos, List.take_length]

theorem staged_multiplicity (g : Graph) (p : Policy) (xs seen jobs : List Cursor)
    (h : Stage g p xs seen jobs) (w : Nat) (pos : 0 < w) (q : Query)
    (observed : List Bytes) (path : Bytes)
    (delivery : observed.Perm (projectPaths p q (seen ++ resumed g p jobs w w))) :
    observed.count path = (projectPaths p q (workerTrace g p xs)).count path := by
  rw [resumed_all _ _ _ _ pos] at delivery
  rw [worker_finishes]
  have eq := stage_exact g p xs seen jobs h
  exact (delivery.trans ((eq.filter (allow p q)).map Cursor.path)).count_eq path

/- A pending name reserves one possible job. An accepted packet
   contains at most one name per 20 bytes of validated records. -/
theorem reserve_packet (live saved size records : Nat)
    (fits : size / 20 + live + saved ≤ 512) (valid : records * 20 ≤ size) :
    live + records + saved ≤ 512 := by omega

theorem save_path (live saved pos n : Nat)
    (pending : live + 1 + saved ≤ 512) (packed : pos ≤ saved * 4095) (valid : n ≤ 4095) :
    saved < 512 ∧ pos + n ≤ (saved + 1) * 4095 ∧ pos + n ≤ 2097152 ∧
    live + (saved + 1) ≤ 512 := by
  refine ⟨?_, ?_, ?_, ?_⟩ <;> omega

#print axioms stage_visit_decreases
#print axioms stage_defer_decreases
#print axioms stage_exact
#print axioms resumed_prefix
#print axioms resumed_all
#print axioms staged_multiplicity
#print axioms reserve_packet
#print axioms save_path

/-- A slash-free literal cannot cross from the parent into a child. -/
theorem prefix_boundary (word parent name : Bytes) (clean : 47 ∉ word) :
    word.isPrefixOf (parent ++ 47 :: name) = word.isPrefixOf parent := by
  induction word generalizing parent with
  | nil => simp
  | cons c rest ih =>
    simp only [List.mem_cons, not_or] at clean
    cases parent with
    | nil =>
      have diff : c ≠ 47#8 := Ne.symm clean.1
      simp [List.isPrefixOf_cons_cons, diff]
    | cons x xs =>
      simp only [List.cons_append, List.isPrefixOf_cons_cons, ih xs clean.2]

def componentHit (word : Bytes) : Bytes → Bool
  | [] => false
  | c :: tail => (c == 47 && word.isPrefixOf tail) || componentHit word tail

theorem no_separator (word name : Bytes) (clean : 47 ∉ name) :
    componentHit word name = false := by
  induction name with
  | nil => rfl
  | cons c rest ih =>
    simp only [List.mem_cons, not_or] at clean
    have diff : c ≠ 47#8 := Ne.symm clean.1
    simp [componentHit, diff, ih clean.2]

theorem prefix_child (word parent name : Bytes) (literal : 47 ∉ word) (ordinary : 47 ∉ name) :
    componentHit word (parent ++ 47 :: name) =
      (componentHit word parent || word.isPrefixOf name) := by
  induction parent with
  | nil =>
    change (true && word.isPrefixOf name || componentHit word name) = (false || word.isPrefixOf name)
    rw [no_separator word name ordinary]
    cases word.isPrefixOf name <;> rfl
  | cons c rest ih =>
    rw [List.cons_append, componentHit, componentHit,
        prefix_boundary word rest name literal, ih, Bool.or_assoc]

/-- Directly emitted leaves need no stack frame, even for repeated names. -/
theorem leaf_flatten (g : Graph) (p : Policy) (xs : List Cursor)
    (terminal : ∀ s ∈ xs, next g p s = []) : xs.flatMap (subtree g p) = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    have last := terminal x (by simp)
    have tail := ih (fun s h => terminal s (by simp [h]))
    rw [List.flatMap_cons, subtree_split g p x, last, tail]
    rfl

theorem stream_leaves (g : Graph) (p : Policy) (xs : List Cursor) (direct : Cursor → Bool)
    (valid : ∀ s ∈ xs, direct s → next g p s = []) :
    (xs.filter direct ++ (xs.filter (fun s => !direct s)).flatMap (subtree g p)).Perm
      (xs.flatMap (subtree g p)) := by
  have perm := (List.filter_append_perm direct xs).flatMap_right (subtree g p)
  have leaf : ∀ s ∈ xs.filter direct, next g p s = [] := by
    intro s h
    obtain ⟨mem, yes⟩ := List.mem_filter.mp h
    exact valid s mem yes
  rw [List.flatMap_append, leaf_flatten g p _ leaf] at perm
  exact perm

theorem leaf_batch (base size queued capacity : Nat) (room : 4096 ≤ capacity)
    (fits : base + size < 4095) (used : queued ≤ capacity) :
    let total := base + size + 2
    let start := if total > capacity - queued then 0 else queued
    start + total ≤ capacity ∧ start + base + 1 + size = start + total - 1 := by
  dsimp only
  rcases Decidable.em (base + size + 2 > capacity - queued) with high | high
  · rw [ite_eq_left high]
    constructor <;> omega
  · rw [ite_eq_right high]
    constructor <;> omega

#print axioms prefix_boundary
#print axioms no_separator
#print axioms prefix_child
#print axioms leaf_flatten
#print axioms stream_leaves
#print axioms leaf_batch

/-- Scan just the name field, including any padding inside its record.
    A slash before the terminator invalidates the component. -/
def recordLength : Bytes → Option Nat
  | [] => none
  | b :: bs => if b = 0 then some 0 else if b = 47 then none
               else (recordLength bs).map Nat.succ

theorem record_padding (name pad : Bytes) (nul : 0 ∉ name) (slash : 47 ∉ name) :
    recordLength (name ++ 0 :: pad) = some name.length := by
  induction name with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.mem_cons, not_or] at nul slash
    rw [List.cons_append, recordLength, ite_eq_right (Ne.symm nul.1), ite_eq_right (Ne.symm slash.1),
        ih nul.2 slash.2]
    rfl

theorem record_separator (name rest : Bytes) (nul : 0 ∉ name) :
    recordLength (name ++ 47 :: rest) = none := by
  induction name with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.mem_cons, not_or] at nul
    rw [List.cons_append, recordLength, ite_eq_right (Ne.symm nul.1), ih nul.2]
    split <;> rfl

theorem record_unterminated (name : Bytes) (nul : 0 ∉ name) :
    recordLength name = none := by
  induction name with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.mem_cons, not_or] at nul
    rw [recordLength, ite_eq_right (Ne.symm nul.1), ih nul.2]
    split <;> rfl

/-- A validated component fits before its terminator. The caller
    extracts the two fields without sign extension, including a zero
    size for a dot entry. A successful step always advances. -/
theorem record_fields (pos limit capacity width size : Nat)
    (window : limit ≤ capacity) (inside : pos + width ≤ limit)
    (small : width < 65536) (room : 19 + size < width) :
    let packed := width + 65536 * size
    20 ≤ packed ∧ packed < 4294967296 ∧
      (packed &&& (2^16 - 1)) = width ∧ packed >>> 16 = size ∧
      pos + 18 < capacity ∧ pos + 19 + size < pos + width ∧
      pos < pos + width ∧ pos + width ≤ limit := by
  dsimp only
  have mask (n i : Nat) : (2^n - 1 : Nat).testBit i = decide (i < n) := by
    induction n generalizing i with
    | zero => rw [Nat.pow_zero, Nat.sub_self, Nat.zero_testBit, decide_eq_false (Nat.not_lt_zero _)]
    | succ n ih =>
      have pos : 0 < 2^n := Nat.two_pow_pos n
      cases i with
      | zero =>
        rw [Nat.testBit_zero, Nat.pow_succ]
        simp only [show (2^n * 2 - 1) % 2 = 1 by omega]
        simp only [Nat.zero_lt_succ, decide_true]
      | succ i =>
        rw [Nat.testBit_succ, Nat.pow_succ, show (2^n * 2 - 1) / 2 = 2^n - 1 by omega, ih]
        simp only [Nat.succ_lt_succ_iff]
  have low (x : Nat) : x &&& (2^16 - 1) = x % 2^16 := by
    apply Nat.eq_of_testBit_eq
    intro i
    rw [Nat.testBit_and, Nat.testBit_mod_two_pow, mask, Bool.and_comm]
  rw [low, Nat.shiftRight_eq_div_pow]
  simp only [show (2:Nat)^16 = 65536 by decide]
  rw [Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt small,
      Nat.add_mul_div_left _ _ (by decide), Nat.div_eq_of_lt small]
  exact ⟨by omega, by omega, rfl, Nat.zero_add _, by omega, by omega, by omega, inside⟩

#print axioms record_padding
#print axioms record_separator
#print axioms record_unterminated
#print axioms record_fields

end Traversal
