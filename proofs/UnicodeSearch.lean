import SearchBridge

namespace UnicodeSearch

open SearchBridge

/-- One output key per decoded scalar. Any key in the pattern can be
    the anchor. Its spelling must be in the inverse class, and the
    surrounding keys must match on both sides at that very position. -/
theorem anchor_iff (fold : Nat → Nat) (pre post data : Codes) (key : Nat)
    (spellings : Codes) (exactClass : ∀ x, x ∈ spellings ↔ fold x = key) :
    (pre ++ key :: post) <:+: data.map fold ↔
      ∃ left c right, data = left ++ c :: right ∧ c ∈ spellings ∧
        pre <:+ left.map fold ∧ post <+: right.map fold := by
  constructor
  · rintro ⟨a, b, h⟩
    have split : data.map fold = (a ++ pre) ++ key :: (post ++ b) := by
      rw [← h]
      simp [List.append_assoc]
    obtain ⟨left, rest, eq, hl, hr⟩ := List.map_eq_append_iff.mp split
    obtain ⟨c, right, tail, hc, he⟩ := List.map_eq_cons_iff.mp hr
    exact ⟨left, c, right, by rw [eq, tail], (exactClass c).mpr hc,
      ⟨a, hl.symm⟩, ⟨b, he.symm⟩⟩
  · rintro ⟨left, c, right, rfl, hc, ⟨a, hl⟩, ⟨b, hr⟩⟩
    exact ⟨a, b, by simp [← hl, ← hr, (exactClass c).mp hc, List.append_assoc]⟩

/-- If a suffix matches, its next scalar starts with an accepted byte.
    The table may overestimate this set. Full comparison is still required. -/
theorem next_lead (fold lead : Nat → Nat) (accepted : Nat → Prop)
    (key : Nat) (tail rest : Codes)
    (complete : ∀ x, fold x = key → accepted (lead x))
    (found : (key :: tail) <+: rest.map fold) :
    ∃ c cs, rest = c :: cs ∧ accepted (lead c) := by
  obtain ⟨suffix, eq⟩ := found
  have h : rest.map fold = key :: (tail ++ suffix) := eq.symm
  obtain ⟨c, cs, r, hc, _⟩ := List.map_eq_cons_iff.mp h
  exact ⟨c, cs, r, complete c hc⟩

/-- Every spelling of an intervening single-byte class has width one.
    The next lead can be checked at the resulting byte offset. -/
theorem guard_offset (encode : Nat → Codes) (pre tail : Codes) (x : Nat)
    (fixed : ∀ y ∈ pre, (encode y).length = 1) :
    ((pre ++ x :: tail).flatMap encode).drop pre.length = (x :: tail).flatMap encode := by
  have len : (pre.flatMap encode).length = pre.length := by
    induction pre with
    | nil => rfl
    | cons a as ih =>
      have h := fixed a (by simp)
      have t := ih (fun y mem => fixed y (List.mem_cons_of_mem _ mem))
      simp [h, t, Nat.add_comm]
  rw [List.flatMap_append, ← len, List.drop_left]

/-- Preparing the entire failure table before scanning folded input
    agrees with substring membership on the resulting scalar keys. -/
theorem folded_iff (fold : Nat → Nat) (pattern data : Codes) (s : Cache)
    (warm : Warm (pattern.map fold) s) :
    (contains (pattern.map fold) (data.map fold)
      (prepare (pattern.map fold) s (pattern.map fold).length)).2 = true ↔
      pattern.map fold <:+: data.map fold := by
  have ok := (prepare_ok _ _ _ warm (Nat.le_refl _)).1
  rw [(contains_ok _ _ _ ok).2, ← infix_scan]

/-- When no spelling occurs, the first-key filter can advance over
    the full block at state zero. This also preserves failure links. -/
theorem skip_class (fold : Nat → Nat) (key : Nat) (tail block rest : Codes) (s : Cache)
    (miss : ∀ x ∈ block, fold x ≠ key) :
    walk (key :: tail) ((block ++ rest).map fold) s 0 =
      walk (key :: tail) (rest.map fold) s 0 := by
  rw [List.map_append]
  apply skip_run
  intro h
  obtain ⟨x, mem, eq⟩ := List.mem_map.mp h
  exact miss x mem eq

/-- Proper prefixes of patterns up to 16 MiB fit the low 24 bits. -/
theorem unpack (key link width : Nat) (proper : link < width)
    (fits : width ≤ 16777216) :
    (key * 16777216 + link) / 16777216 = key ∧
    (key * 16777216 + link) % 16777216 = link := by
  have small := Nat.lt_of_lt_of_le proper fits
  rw [Nat.mul_comm key, Nat.mul_add_div (by decide), Nat.mul_add_mod,
      Nat.div_eq_of_lt small, Nat.mod_eq_of_lt small, Nat.add_zero]
  exact ⟨rfl, rfl⟩

/-- Collapsing an entire inverse class to one shared UTF-8 lead
    must retain a candidate at the actual spelling of the anchor. -/
theorem shared_lead (fold lead : Nat → Nat) (pre post data : Codes) (key byte : Nat)
    (spellings : Codes) (exactClass : ∀ x, x ∈ spellings ↔ fold x = key)
    (common : ∀ x ∈ spellings, lead x = byte)
    (hit : (pre ++ key :: post) <:+: data.map fold) :
    ∃ left c right, data = left ++ c :: right ∧ lead c = byte ∧
      pre <:+ left.map fold ∧ post <+: right.map fold := by
  obtain ⟨l, c, r, eq, mem, rest⟩ := (anchor_iff fold pre post data key spellings exactClass).mp hit
  exact ⟨l, c, r, eq, common c mem, rest⟩

/-- A second ASCII spelling differs only by the case bit. The
    converse fails on punctuation, so exact verification is required. -/
theorem case_mask (x key : Nat) (eq : x = key ∨ x = key ^^^ 32) :
    x &&& 223 = key &&& 223 := by
  rcases eq with rfl | rfl
  · rfl
  · rw [Nat.and_xor_distrib_right, show 32 &&& 223 = 0 by decide, Nat.xor_zero]

theorem pair_hit (left right a b : Nat)
    (l : left = a ∨ left = a ^^^ 32) (r : right = b ∨ right = b ^^^ 32) :
    left &&& 223 = a &&& 223 ∧ right &&& 223 = b &&& 223 :=
  ⟨case_mask left a l, case_mask right b r⟩

/-- A true match contains every required triple, with all three raw
    bytes represented by their corresponding inverse classes. -/
theorem triple_hit (fold : Nat → Nat) (pre post data : Codes) (a b c : Nat)
    (hit : (pre ++ a :: b :: c :: post) <:+: data.map fold) :
    ∃ x y z, [x,y,z] <:+: data ∧ fold x = a ∧ fold y = b ∧ fold z = c := by
  obtain ⟨l,r,h⟩ := hit
  have eq : data.map fold = (l ++ pre) ++ a :: b :: c :: (post ++ r) := by
    rw [← h]
    simp [List.append_assoc]
  obtain ⟨left, rest, split, _, hr⟩ := List.map_eq_append_iff.mp eq
  obtain ⟨x, xs, hx, ha, hxs⟩ := List.map_eq_cons_iff.mp hr
  obtain ⟨y, ys, hy, hb, hys⟩ := List.map_eq_cons_iff.mp hxs
  obtain ⟨z, zs, hz, hc, _⟩ := List.map_eq_cons_iff.mp hys
  exact ⟨x, y, z, ⟨left, zs, by simp [split, hx, hy, hz]⟩, ha, hb, hc⟩

/-- A masked pair may be a false positive. Even then the last byte
    of the adjacent triple must be inside the block. -/
theorem triple_bound (hit gap limit : Nat) (wide : 2 ≤ gap)
    (inside : hit + gap < limit) : hit + 2 < limit :=
  Nat.lt_of_le_of_lt (Nat.add_le_add_left wide hit) inside

/-- At the selected offset, a true match passes all three exact
    folded comparisons, even if the second mask is farther away. -/
theorem triple_at (fold : Nat → Nat) (data tail : Codes) (hit a b c : Nat)
    (found : a :: b :: c :: tail <+: (data.drop hit).map fold) :
    data[hit]?.map fold = some a ∧ data[hit + 1]?.map fold = some b ∧
    data[hit + 2]?.map fold = some c := by
  obtain ⟨suffix, eq⟩ := found
  have h : (data.drop hit).map fold = a :: b :: c :: (tail ++ suffix) := eq.symm
  have lookup (i : Nat) := congrArg (fun xs => xs[i]?) h
  simpa [List.getElem?_drop] using And.intro (lookup 0) (And.intro (lookup 1) (lookup 2))

/-- Paying for the next verification preserves the block budget.
    The counter is shared across rows, including unsuccessful attempts. -/
theorem debit (attempts width left limit : Nat)
    (total : attempts * width + left = limit) (fits : width ≤ left) :
    (attempts + 1) * width + (left - width) = limit := by
  rw [Nat.add_mul, Nat.one_mul, Nat.add_assoc, Nat.add_sub_of_le fits, total]

/-- A cursor may point anywhere in the first matching row. For each
    complete row boundary, the position tells exactly whether a matching
    row has started since the origin. The limit represents a miss. -/
def RowCursor (boundary selected : Nat → Prop) (origin limit pos : Nat) : Prop :=
  origin ≤ pos ∧ pos ≤ limit ∧ ∀ stop, boundary stop → origin ≤ stop → stop ≤ limit →
    (pos < stop ↔ ∃ row, origin ≤ row ∧ row < stop ∧ selected row)

/-- A cached hit beyond the consumed rows, or a cached miss, is still
    exact after moving the origin to a new row boundary. -/
theorem cursor_reuse (boundary selected : Nat → Prop) (origin limit pos next : Nat)
    (valid : RowCursor boundary selected origin limit pos)
    (cut : boundary next) (lo : origin ≤ next) (hi : next ≤ pos) :
    RowCursor boundary selected next limit pos := by
  obtain ⟨_, last, exactAt⟩ := valid
  refine ⟨hi, last, ?_⟩
  intro stop complete left right
  rw [exactAt stop complete (Nat.le_trans lo left) right]
  constructor
  · rintro ⟨row, a, b, hit⟩
    refine ⟨row, ?_, b, hit⟩
    apply Nat.le_of_not_gt
    intro early
    exact Nat.not_lt_of_ge hi ((exactAt next cut lo (Nat.le_trans hi last)).mpr
      ⟨row, a, early, hit⟩)
  · rintro ⟨row, a, b, hit⟩
    exact ⟨row, Nat.le_trans lo a, b, hit⟩

/-- Taking the minimum combines two sets of rows by union, including
    when two different byte positions belong to the same matching row. -/
theorem cursor_min (boundary a b : Nat → Prop) (origin limit x y : Nat)
    (hx : RowCursor boundary a origin limit x)
    (hy : RowCursor boundary b origin limit y) :
    RowCursor boundary (fun row => a row ∨ b row) origin limit (min x y) := by
  refine ⟨Nat.le_min.mpr ⟨hx.1, hy.1⟩, Nat.le_trans (Nat.min_le_left _ _) hx.2.1, ?_⟩
  intro stop done lo hi
  have split : min x y < stop ↔ x < stop ∨ y < stop := by
    constructor
    · intro h
      rcases Nat.lt_or_ge x stop with earlier | later
      · exact .inl earlier
      · exact .inr (Nat.lt_of_not_ge fun both =>
          Nat.not_lt_of_ge (Nat.le_min.mpr ⟨later, both⟩) h)
    · rintro (hx | hy)
      · exact Nat.lt_of_le_of_lt (Nat.min_le_left _ _) hx
      · exact Nat.lt_of_le_of_lt (Nat.min_le_right _ _) hy
  rw [split, hx.2.2 stop done lo hi, hy.2.2 stop done lo hi]
  constructor
  · rintro (⟨r,l,h,m⟩ | ⟨r,l,h,m⟩)
    · exact ⟨r,l,h,.inl m⟩
    · exact ⟨r,l,h,.inr m⟩
  · rintro ⟨r,l,h,m | m⟩
    · exact .inl ⟨r,l,h,m⟩
    · exact .inr ⟨r,l,h,m⟩

theorem cursor_fold (boundary : Nat → Prop) (origin limit : Nat)
    (window : origin ≤ limit) (entries : List ((Nat → Prop) × Nat))
    (valid : ∀ e ∈ entries, RowCursor boundary e.1 origin limit e.2) :
    RowCursor boundary (fun row => ∃ e ∈ entries, e.1 row) origin limit
      (entries.foldr (fun e best => min e.2 best) limit) := by
  induction entries with
  | nil =>
    refine ⟨window, Nat.le_refl _, ?_⟩
    intro stop _ _ hi
    constructor
    · intro h
      exact False.elim (Nat.not_lt_of_ge hi h)
    · rintro ⟨_, _, _, _, h, _⟩
      cases h
  | cons e es ih =>
    have joined := cursor_min _ _ _ _ _ _ _ (valid e (.head _))
      (ih (fun x mem => valid x (List.mem_cons_of_mem _ mem)))
    refine ⟨joined.1, joined.2.1, ?_⟩
    intro stop done lo hi
    have h := joined.2.2 stop done lo hi
    constructor
    · intro hit
      obtain ⟨r,l,u,m | m⟩ := h.mp hit
      · exact ⟨r,l,u,e,.head _,m⟩
      · obtain ⟨k,mem,yes⟩ := m
        exact ⟨r,l,u,k,.tail _ mem,yes⟩
    · rintro ⟨r,l,u,k,mem,yes⟩
      apply h.mpr
      refine ⟨r,l,u,?_⟩
      rcases List.mem_cons.mp mem with rfl | tail
      · exact .inl yes
      · exact .inr ⟨k,tail,yes⟩

/-- Four UTF-8 bytes per spelling, at most sixteen spellings per
    pattern, and one 256-entry guard table per pattern. -/
theorem seed_bounds (id first count byte : Nat) (slot : id < 4096)
    (start : first ≤ 16 * id) (cap : count ≤ 16) (octet : byte < 256) :
    first + count ≤ 16 * (id + 1) ∧ 4 * (first + count) ≤ 262144 ∧
      id * 256 + byte < 1048576 := by
  have endSlot : first + count ≤ 16 * (id + 1) := by
    rw [Nat.mul_succ]
    exact Nat.add_le_add start cap
  have slots := Nat.le_trans endSlot (Nat.mul_le_mul_left 16 slot)
  have last := Nat.add_lt_add_left octet (id * 256)
  rw [← Nat.succ_mul] at last
  exact ⟨endSlot, Nat.mul_le_mul_left 4 slots,
    Nat.lt_of_lt_of_le last (Nat.mul_le_mul_right 256 slot)⟩

/-- Check a variable-width prefix from the anchor toward the start.
    If the three keys at the anchor are already known, only the suffix
    still needs a forward comparison. All lists here contain scalars. -/
theorem checked_parts (fold : Nat → Nat) (left right pre post : Codes) (x y z a b c : Nat)
    (prefixOk : left.reverse.map fold = pre.reverse)
    (first : fold x = a) (second : fold y = b) (third : fold z = c) :
    (left ++ x :: y :: z :: right).map fold = pre ++ a :: b :: c :: post ↔
      right.map fold = post := by
  have front := congrArg List.reverse prefixOk
  rw [List.map_reverse, List.reverse_reverse, List.reverse_reverse] at front
  simp [front, first, second, third]

/-- A pair at distance one guarantees both adjacent bytes are in range.
    Confirming both folded keys permits skipping these two positions. -/
theorem checked_pair (fold : Nat → Nat) (left right pre post : Codes) (x y a b : Nat)
    (prefixOk : left.reverse.map fold = pre.reverse)
    (first : fold x = a) (second : fold y = b) :
    (left ++ x :: y :: right).map fold = pre ++ a :: b :: post ↔
      right.map fold = post := by
  have front := congrArg List.reverse prefixOk
  rw [List.map_reverse, List.reverse_reverse, List.reverse_reverse] at front
  simp [front, first, second]

/-- Positions are bounded by the largest complete block. Twelve low
    bits keep all 4096 pattern indices distinct, even at a tie. -/
theorem packed_slot (pos id origin : Nat) (fits : pos ≤ 16777216) (small : id < 4096) :
    (pos * 4096 + id) / 4096 = pos ∧ (pos * 4096 + id) % 4096 = id ∧
    pos * 4096 + id < 9223372036854775808 ∧
    (pos * 4096 + id < origin * 4096 ↔ pos < origin) := by
  have unpack : (pos * 4096 + id) / 4096 = pos := by
    rw [Nat.mul_comm pos, Nat.mul_add_div (by decide), Nat.div_eq_of_lt small, Nat.add_zero]
  refine ⟨unpack, ?_, ?_, ?_⟩
  · rw [Nat.mul_add_mod_self_right, Nat.mod_eq_of_lt small]
  · exact Nat.lt_trans (Nat.add_lt_add_of_le_of_lt (Nat.mul_le_mul_right 4096 fits) small)
      (by decide)
  · rw [← Nat.div_lt_iff_lt_mul (by decide), unpack]

/-- An array with the local parent condition has a minimum at its root.
    Child i+1 has parent i/2. Only live slots enter this argument. -/
theorem heap_root (slot : Nat → Nat) (live : Nat)
    (ordered : ∀ i, i+1 < live → slot (i/2) ≤ slot (i+1))
    (j : Nat) (inHeap : j < live) : slot 0 ≤ slot j := by
  induction j using Nat.strongRecOn with
  | ind j ih =>
    cases j with
    | zero => exact Nat.le_refl _
    | succ i =>
      have smaller := Nat.lt_succ_of_le (Nat.div_le_self i 2)
      exact Nat.le_trans (ih (i / 2) smaller (Nat.lt_trans smaller inHeap)) (ordered i inHeap)

/-- Assume the active heap contains the verified cursors below the
    limit, with no stale entries left. Its root selects the first
    matching row of the union. The empty heap represents a miss. -/
theorem queue_cursor (boundary : Nat → Prop) (selected : Nat → Nat → Prop)
    (pos slot : Nat → Nat) (origin limit total live : Nat)
    (range : origin ≤ limit) (count : total ≤ 4096)
    (valid : ∀ id, id < total → RowCursor boundary (selected id) origin limit (pos id))
    (ordered : ∀ i, i+1 < live → slot (i/2) ≤ slot (i+1))
    (active : ∀ i, i < live → ∃ id, id < total ∧ slot i = pos id * 4096 + id)
    (complete : ∀ id, id < total → pos id < limit →
      ∃ i, i < live ∧ slot i = pos id * 4096 + id) :
    RowCursor boundary (fun row => ∃ id, id < total ∧ selected id row) origin limit
      (if live = 0 then limit else slot 0 / 4096) := by
  let pick := if live = 0 then limit else slot 0 / 4096
  have project (id : Nat) (ok : id < total) : (pos id * 4096 + id) / 4096 = pos id := by
    rw [Nat.mul_comm (pos id), Nat.mul_add_div (by decide),
        Nat.div_eq_of_lt (Nat.lt_of_lt_of_le ok count), Nat.add_zero]
  have source : pick = limit ∨ ∃ id, id < total ∧ pick = pos id := by
    unfold pick
    split
    · exact .inl rfl
    · rename_i liveNe
      obtain ⟨id, ok, root⟩ := active 0 (Nat.pos_of_ne_zero liveNe)
      exact .inr ⟨id, ok, by rw [root, project id ok]⟩
  have bounds : origin ≤ pick ∧ pick ≤ limit := by
    rcases source with h | ⟨id, ok, h⟩
    · exact h.symm ▸ And.intro range (Nat.le_refl _)
    · rw [h]
      exact ⟨(valid id ok).1, (valid id ok).2.1⟩
  refine ⟨bounds.1, bounds.2, ?_⟩
  intro stop cut lo hi
  change pick < stop ↔ _
  constructor
  · intro before
    rcases source with h | ⟨id, ok, h⟩
    · exact False.elim (Nat.not_lt_of_ge hi (h ▸ before))
    · obtain ⟨row, a, b, hit⟩ := ((valid id ok).2.2 stop cut lo hi).mp (h ▸ before)
      exact ⟨row, a, b, id, ok, hit⟩
  · rintro ⟨row, a, b, id, ok, hit⟩
    have found := ((valid id ok).2.2 stop cut lo hi).mpr ⟨row, a, b, hit⟩
    obtain ⟨i, inside, entry⟩ := complete id ok (Nat.lt_of_lt_of_le found hi)
    have root := heap_root slot live ordered i inside
    have liveNe := Nat.ne_of_gt (Nat.lt_of_le_of_lt (Nat.zero_le i) inside)
    have le := Nat.div_le_div_right (c := 4096) root
    rw [entry, project id ok] at le
    unfold pick
    simp only [liveNe, ↓reduceIte]
    exact Nat.lt_of_le_of_lt le found

/-- Split off one byte from a masked little-endian word. -/
theorem byte_split (lo hi mask : Nat) (octet : lo < 256) :
    (lo + 256 * hi) &&& mask = (lo &&& (mask % 256)) + 256 * (hi &&& (mask / 256)) := by
  have upper := Nat.shiftRight_and_distrib (a := lo + 256 * hi) (b := mask) (i := 8)
  simp only [Nat.shiftRight_eq_div_pow, show 2^8 = 256 by decide, Nat.add_mul_div_left _ _ (by decide : 0 < 256),
    Nat.div_eq_of_lt octet, Nat.zero_add] at upper
  have lower := Nat.and_mod_two_pow (a := lo + 256 * hi) (b := mask) (n := 8)
  simp only [show 2^8 = 256 by decide, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt octet] at lower
  exact (Nat.mod_add_div _ 256).symm.trans (by rw [upper, lower])

def tripleKey (word : Nat) := (((word &&& 14671839) * 506952113) >>> 19) &&& 65535

/-- The fourth byte of either load is arbitrary. Every case variant
    of a three-byte key selects the same bucket as the pattern. -/
theorem triple_key (x y z a b c after pad : Nat)
    (x8 : x < 256) (y8 : y < 256) (z8 : z < 256)
    (a8 : a < 256) (b8 : b < 256) (c8 : c < 256)
    (hx : x = a ∨ x = a ^^^ 32) (hy : y = b ∨ y = b ^^^ 32) (hz : z = c ∨ z = c ^^^ 32) :
    tripleKey (x + 256*(y + 256*(z + 256*after))) =
      tripleKey (a + 256*(b + 256*(c + 256*pad))) := by
  have fields (i j k tail : Nat) (left : i < 256) (mid : j < 256) (right : k < 256) :
      (i + 256*(j + 256*(k + 256*tail))) &&& 14671839 =
      (i &&& 223) + 256*((j &&& 223) + 256*(k &&& 223)) := by
    rw [byte_split _ _ _ left, byte_split _ _ _ mid, byte_split _ _ _ right]
    rw [show 14671839 / 256 / 256 / 256 = 0 by decide, Nat.and_zero, Nat.mul_zero, Nat.add_zero]
  unfold tripleKey
  rw [fields _ _ _ _ x8 y8 z8, fields _ _ _ _ a8 b8 c8,
      case_mask x a hx, case_mask y b hy, case_mask z c hz]

theorem index_range (word : Nat) :
    (word &&& 14671839) * 506952113 < 2^53 ∧ tripleKey word < 65536 := by
  exact ⟨Nat.lt_of_le_of_lt (Nat.mul_le_mul_right _ Nat.and_le_right) (by decide),
         Nat.lt_of_le_of_lt Nat.and_le_right (by decide)⟩

/-- The last possible start leaves one byte after the triple. The
    final line feed cannot occur in a fixed pattern. -/
theorem last_load (pos limit cap : Nat) (fits : limit ≤ cap) :
    (pos < limit - 3 ↔ pos + 3 < limit) ∧
    (pos + 3 < limit → pos + 4 ≤ cap) :=
  ⟨Nat.lt_sub_iff_add_lt, fun h => Nat.le_trans h fits⟩

/-- Model a bucket as the most recently inserted id followed by the
    earlier ids. Collisions never remove a matching id. -/
def bucket (key : Nat → Nat) (target : Nat) : List Nat → List Nat
  | [] => []
  | id :: ids =>
    if key id = target then id :: bucket key target ids else bucket key target ids

theorem bucket_members (key : Nat → Nat) (target id : Nat) (ids : List Nat) :
    id ∈ bucket key target ids ↔ id ∈ ids ∧ key id = target := by
  induction ids with
  | nil => simp [bucket]
  | cons a rest ih =>
    rw [bucket]
    by_cases ha : key a = target
    · simp only [ha, ↓reduceIte, List.mem_cons, ih]
      constructor
      · rintro (rfl | ⟨mem,h⟩)
        · exact ⟨.inl rfl, ha⟩
        · exact ⟨.inr mem, h⟩
      · rintro ⟨eq | mem,h⟩
        · exact .inl eq
        · exact .inr ⟨mem,h⟩
    · simp only [ha, ↓reduceIte, ih, List.mem_cons]
      constructor
      · rintro ⟨mem,h⟩
        exact ⟨.inr mem,h⟩
      · rintro ⟨rfl | mem,h⟩
        · exact False.elim (ha h)
        · exact ⟨mem,h⟩

/-- Charge one per link and the pattern width for each verification.
    Use a zero width for a rejected collision. -/
theorem index_debit (spent fuel limit width : Nat) (budget : spent + fuel = limit)
    (paid : 1 + width ≤ fuel) :
    spent + (1 + width) + (fuel - (1 + width)) = limit := by
  rw [Nat.add_assoc, Nat.add_sub_of_le paid, budget]

/-- The two spellings can be chosen independently. Every spelling
    pair occurs, even if more than one pair hashes to the same slot. -/
def pairs (x y : Codes) : List (Nat × Nat) :=
  x.flatMap fun a => y.map fun b => (a,b)

theorem pair_members (x y : Codes) (a b : Nat) :
    (a,b) ∈ pairs x y ↔ a ∈ x ∧ b ∈ y := by
  simp [pairs]

theorem pair_slots (x y : Codes) (left : x.length ≤ 2) (right : y.length ≤ 2) :
    (pairs x y).length ≤ 4 := by
  have count : (pairs x y).length = x.length * y.length := by
    clear left
    induction x with
    | nil => simp [pairs]
    | cons a xs ih =>
      change (y.map (fun b => (a,b)) ++ pairs xs y).length = _
      rw [List.length_append, List.length_map, ih, List.length_cons, Nat.add_mul, Nat.one_mul, Nat.add_comm]
  rw [count]
  exact Nat.mul_le_mul left right

/-- One probed triple at i+1 is the trailing key of a four-byte
    match at i or the leading key of a match at i+1. An empty slot
    excludes both. The marker on a leading key preserves this fact. -/
theorem skip_two (occurs : Nat → Prop) (marked : Nat → Prop)
    (lead : ∀ i, occurs i → marked i)
    (trail : ∀ i, occurs i → marked (i+1))
    (i : Nat) (empty : ¬ marked (i+1)) :
    ¬ occurs i ∧ ¬ occurs (i+1) :=
  ⟨fun h => empty (trail i h), fun h => empty (lead (i+1) h)⟩

/-- Removing a matched row keeps all preceding misses in order.
    The second equality also covers the tail after the final hit. -/
theorem inverse_gap (hit : Nat → Bool) (before after : Codes) (row : Nat)
    (miss : ∀ n ∈ before, hit n = false) (found : hit row = true) :
    (before ++ row :: after).filter (fun n => !hit n) =
      before ++ after.filter (fun n => !hit n) ∧
    before.filter (fun n => !hit n) = before := by
  have keep : before.filter (fun n => !hit n) = before := by
    apply List.filter_eq_self.mpr
    intro n mem
    simp [miss n mem]
  exact ⟨by simp [List.filter_append, keep, found], keep⟩


/-- The shift and mask used in the scanner select twice the original
    bucket number. The final read uses two extra bytes of padding. -/
def headOffset (word : Nat) := (((word &&& 14671839) * 506952113) >>> 18) &&& 131070

theorem head_offset (word : Nat) :
    headOffset word = 2 * tripleKey word ∧ headOffset word + 4 ≤ 131074 := by
  have high : headOffset word >>> 1 = tripleKey word := by
    unfold headOffset tripleKey
    rw [Nat.shiftRight_and_distrib, ← Nat.shiftRight_add]
    rfl
  have low : headOffset word % 2 = 0 := by
    unfold headOffset
    rw [show 2 = 2^1 by decide, Nat.and_mod_two_pow, show 131070 % 2^1 = 0 by decide,
        Nat.and_zero]
  rw [Nat.shiftRight_eq_div_pow, show 2^1 = 2 by decide] at high
  have bound := (index_range word).2
  have eq := (Nat.mod_add_div (headOffset word) 2).symm
  rw [low, high, Nat.zero_add] at eq
  exact ⟨eq, by rw [eq]; omega⟩

/-- A low-bit mask preserves precisely the remainder. -/
theorem low_mask (x n : Nat) : x &&& (2^n-1) = x % 2^n := by
  induction n generalizing x with
  | zero => simp [Nat.mod_one]
  | succ n ih =>
    have pos := Nat.pow_pos (n := n) (by decide : 0 < 2)
    have mask : 2^(n+1)-1 = 1+2*(2^n-1) := by rw [Nat.pow_succ]; omega
    have upper := Nat.shiftRight_and_distrib (a := x) (b := 2^(n+1)-1) (i := 1)
    have lower := Nat.and_mod_two_pow (a := x) (b := 2^(n+1)-1) (n := 1)
    simp only [Nat.shiftRight_eq_div_pow, show 2^1 = 2 by decide, mask,
      Nat.add_mul_div_left _ _ (by decide : 0 < 2), show 1/2 = 0 by decide, Nat.zero_add, ih] at upper
    simp only [show 2^1 = 2 by decide, mask, Nat.add_mul_mod_self_left, show 1%2 = 1 by decide,
      Nat.and_one_is_mod, Nat.mod_mod] at lower
    rw [mask, ← Nat.mod_add_div (x &&& (1+2*(2^n-1))) 2, lower, upper, Nat.pow_succ]
    have eq := Nat.mod_add_div x 2
    have hi := Nat.mod_add_div (x/2) (2^n)
    have small := Nat.mod_lt (x/2) pos
    conv => rhs; rw [← eq, ← hi]
    rw [Nat.mul_add, ← Nat.add_assoc, ← Nat.mul_assoc, Nat.mul_comm 2 (2^n),
        Nat.add_mul_mod_self_left]
    symm
    apply Nat.mod_eq_of_lt
    have odd := Nat.mod_lt x (by decide : 0 < 2)
    omega

/-- Store slot+2 in little-endian order. Neighboring bytes in the
    load cannot affect the head, even in the final bucket. -/
theorem head_roundtrip (slot neighbor : Nat) (fits : slot < 65534) :
    (((slot+2) &&& 255) + 256*((slot+2) >>> 8) + 65536*neighbor) &&& 65535 = slot+2 := by
  rw [show 255 = 2^8-1 by decide, low_mask,
      show 65535 = 2^16-1 by decide, low_mask, Nat.shiftRight_eq_div_pow,
      Nat.mod_add_div, show 2^16 = 65536 by decide, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt (by omega : slot+2 < 65536)]

theorem chain_fields (id prev : Nat) (pattern : id < 4096) (head : prev < 65536) :
    let entry := id * 65536 + prev
    entry < 2^28 ∧ entry >>> 16 = id ∧ entry &&& 65535 = prev := by
  dsimp
  rw [Nat.shiftRight_eq_div_pow, show 65535 = 2^16-1 by decide, low_mask]
  rw [show 2^16 = 65536 by decide, Nat.add_comm, Nat.mul_comm id,
      Nat.add_mul_mod_self_left, Nat.add_mul_div_left _ _ (by decide : 0 < 65536),
      Nat.div_eq_of_lt head, Nat.zero_add, Nat.mod_eq_of_lt head]
  exact ⟨by omega, rfl, rfl⟩

/-- Dropping choices for columns beyond the four-byte prefix
    preserves every consumed bit and gives a mask the loop visits.
    If all four choices are wide, two columns already fill the prefix. -/
theorem retained_mask (mask choices used : Nat) (small : choices < 16)
    (allowed : mask &&& choices = mask) (wide : mask = 15 → used ≤ 2) :
    ∃ keep, keep ≤ choices ∧ keep < 15 ∧ keep &&& choices = keep ∧
      keep >>> used = 0 ∧ keep % 2^used = mask % 2^used := by
  have room := Nat.mod_lt mask (Nat.pow_pos (by decide : 0 < 2) (n := used))
  have bound : mask ≤ choices := by
    exact allowed ▸ (Nat.and_le_right (n := mask) (m := choices))
  have cap : mask % 2^used < 15 := by
    have dec := Nat.mod_le mask (2^used)
    by_cases eq : mask = 15
    · have few := Nat.pow_le_pow_right (by decide : 0 < 2) (wide eq)
      omega
    · omega
  refine ⟨mask % 2^used, Nat.le_trans (Nat.mod_le _ _) bound, cap, ?_, ?_, Nat.mod_mod _ _⟩
  · rw [← low_mask, Nat.and_comm mask, Nat.and_assoc, allowed]
  · rw [Nat.shiftRight_eq_div_pow, Nat.div_eq_of_lt room]

theorem prefix_same (lead left right : Codes) (full : 4 ≤ lead.length) :
    (lead ++ left).take 4 = (lead ++ right).take 4 := by
  rw [List.take_append_of_le_length full, List.take_append_of_le_length full]

theorem head_capacity (indexed separate seeds : Nat) (large : 40 ≤ indexed)
    (limit : indexed + separate ≤ 4096) (counts : seeds ≤ 15*indexed + 16*separate) :
    seeds ≤ 65496 ∧ ∀ slot < seeds, slot + 2 < 65536 := by
  constructor
  · omega
  · intro slot mem
    omega

/-- Every chosen tail and right spelling is represented in the product.
    Repeated equal tails can share their entry. -/
theorem tail_product (left right : Codes) (tail : Nat → Nat) (a b : Nat)
    (ha : a ∈ left) (hb : b ∈ right) :
    (tail a,b) ∈ pairs (left.map tail) right :=
  (pair_members _ _ _ _).mpr ⟨List.mem_map.mpr ⟨a,ha,rfl⟩,hb⟩

theorem product_budget (x y : Codes) (fits : x.length * y.length ≤ 15) :
    (pairs x y).length ≤ 15 := by
  have count : (pairs x y).length = x.length * y.length := by
    clear fits
    induction x with
    | nil => simp [pairs]
    | cons a xs ih =>
      change (y.map (fun b => (a,b)) ++ pairs xs y).length = _
      rw [List.length_append, List.length_map, ih, List.length_cons, Nat.add_mul, Nat.one_mul, Nat.add_comm]
  exact count ▸ fits

/-- A right spelling may contain more bytes. The filter can stop in its
    interior, but the exact comparison starts at the scalar boundary. -/
theorem shifted_prefix (left right rest : Codes) (tail : Nat) (wide : 3 ≤ right.length) :
    ((left ++ tail :: (right ++ rest)).drop left.length).take 4 =
      tail :: right.take 3 := by
  rw [List.drop_left]
  exact congrArg (List.cons tail) (List.take_append_of_le_length wide)

/-- For an initial three-byte key, mark every possible predecessor.
    Dropping that byte always recovers the same suffix key. -/
theorem solo_mark (suffix pad : Nat) (three : suffix < 2^24) (byte : pad < 256) :
    256*suffix + pad < 2^32 ∧ (256*suffix + pad) >>> 8 = suffix := by
  rw [Nat.shiftRight_eq_div_pow, show 2^8 = 256 by decide, Nat.add_comm (256*suffix),
      Nat.add_mul_div_left _ _ (by decide : 0 < 256), Nat.div_eq_of_lt byte]
  constructor <;> omega

theorem solo_skip (occurs marked : Nat → Prop)
    (suffix : ∀ i, occurs i → marked i)
    (lead : ∀ i, occurs (i+1) → marked i)
    (i : Nat) (empty : ¬ marked i) :
    ¬ occurs i ∧ ¬ occurs (i+1) :=
  ⟨fun h => empty (suffix i h), fun h => empty (lead i h)⟩

/-- The virtual predecessor of a first-byte key may be negative. Both
    the three byte reads and the exact comparison start in the block. -/
theorem probe_origin (origin atByte limit : Int) (start : origin ≤ atByte)
    (room : atByte < limit - 3) :
    let pos := atByte - 1
    origin ≤ pos + 1 ∧ pos + 3 < limit ∧ pos + 1 = atByte ∧
      (pos < origin → atByte = origin) := by
  dsimp
  rw [Int.sub_add_cancel]
  exact ⟨start, Int.lt_trans (Int.add_lt_add_right (Int.sub_lt_self _ (by decide)) 3)
    (Int.add_lt_of_lt_sub_right room), rfl, fun h => Int.le_antisymm (Int.sub_one_lt_iff.mp h) start⟩

/-- Columns between the filter and a guard may change spelling. Equal
    widths preserve the guard offset even when those bytes change. -/
theorem stable_span (left right : List Codes)
    (stable : left.map List.length = right.map List.length) :
    left.flatten.length = right.flatten.length := by
  rw [List.length_flatten, List.length_flatten, stable]

theorem guard_tail (before changed rest : Codes) (tail : Nat)
    (stable : before.length = changed.length) :
    (changed ++ tail :: rest)[before.length]? = some tail := by
  rw [stable, List.getElem?_append_right (Nat.le_refl _), Nat.sub_self]
  rfl

end UnicodeSearch
