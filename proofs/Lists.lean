import Init

/- The compiler uses equality choices for small lists and a chain of SMT
   stores for larger lists. This model assumes integer parsing, the ISA
   load and branch semantics, and a readable contiguous immutable image. -/
namespace StaticList

def stores (a : Nat → Int) (base : Nat) : List Int → Nat → Int
  | [] => a
  | w :: ws => stores (fun j => if j = base then w else a j) (base + 1) ws

def choices (base : Nat) (i : Int) : List Int → Int
  | [] => 0
  | w :: ws => if i = base then w else choices (base + 1) i ws

theorem chosen (ws : List Int) (base i : Nat) (h : i < ws.length) :
    choices base (↑(base + i)) ws = ws[i] := by
  induction ws generalizing base i with
  | nil => simp at h
  | cons w ws ih =>
    cases i with
    | zero => simp [choices]
    | succ i =>
      have hi : i < ws.length := by simpa using h
      rw [choices]
      split
      · omega
      rw [show base + i.succ = (base + 1) + i by omega, ih _ _ hi]
      simp

theorem before (a : Nat → Int) (ws : List Int) (base i : Nat) (h : i < base) :
    stores a base ws i = a i := by
  induction ws generalizing a base with
  | nil => rfl
  | cons w ws ih =>
    rw [stores, ih _ _ (by omega)]
    simp [Nat.ne_of_lt h]

theorem lookup (ws : List Int) (a : Nat → Int) (base i : Nat) (h : i < ws.length) :
    stores a base ws (base + i) = ws[i] := by
  induction ws generalizing a base i with
  | nil => simp at h
  | cons w ws ih =>
    cases i with
    | zero =>
      rw [stores, before _ _ _ _ (by omega)]
      simp
    | succ i =>
      have hi : i < ws.length := by simpa using h
      rw [stores, show base + i.succ = (base + 1) + i by omega, ih _ _ _ hi]
      simp

def unsigned (i : Int) := if i < 0 then i + 2^64 else i

theorem bounds (i : Int) (n : Nat) (lo : -(2^63) ≤ i) (size : n ≤ 256) :
    unsigned i < n ↔ 0 ≤ i ∧ i < n := by
  unfold unsigned
  split <;> omega

theorem wordInside (base n i : Nat) (h : i < n) :
    base ≤ base + 8*i ∧ base + 8*i + 7 < base + 8*n := by
  omega

theorem x86Relative (pc table : Nat) (ahead : pc + 4 ≤ table)
    (fits : table ≤ 2^24) :
    table - (pc + 4) < 2^31 ∧ pc + 4 + (table - (pc + 4)) = table := by
  omega

theorem armRelative (pc table : Nat) (ahead : pc ≤ table)
    (fits : table < 2^24) (aligned : (table - pc) % 4 = 0) :
    let d := table - pc
    d / 4096 < 4096 ∧ (d % 4096) / 4 < 1024 ∧
    pc + 4 * ((d % 4096) / 4) + 4096 * (d / 4096) = table := by
  dsimp
  omega

/- Each row in a nonempty scanned slice extends the signed hull and
   intersects the three exclusions with the values absent from that row. -/
structure Bounds where
  lo : Int
  hi : Int
  absent : Int → Prop

def extend (b : Bounds) (v : Int) : Bounds :=
  ⟨min b.lo v, max b.hi v, fun k => b.absent k ∧ k ≠ v⟩

def covers (b : Bounds) (x : Int) : Prop :=
  b.lo ≤ x ∧ x ≤ b.hi ∧ ¬b.absent x

theorem keepRow {b : Bounds} {x : Int} (v : Int) (h : covers b x) :
    covers (extend b v) x := by
  unfold covers at *
  simp only [extend]
  exact ⟨by omega, by omega, fun h' => h.2.2 h'.1⟩

theorem addRow (b : Bounds) (v : Int) : covers (extend b v) v := by
  simp only [covers, extend]
  exact ⟨by omega, by omega, fun h => h.2 rfl⟩

theorem scanRows (xs : List Int) (b : Bounds) (x : Int)
    (h : covers b x ∨ x ∈ xs) : covers (xs.foldl extend b) x := by
  induction xs generalizing b with
  | nil => simpa using h
  | cons v vs ih =>
    apply ih
    rcases h with old | mem
    · exact Or.inl (keepRow v old)
    · rcases List.mem_cons.mp mem with rfl | tail
      · exact Or.inl (addRow b _)
      · exact Or.inr tail

theorem sliceLookup (v : Int) (vs : List Int) (i : Nat) (h : i < (v :: vs).length) :
    covers ((v :: vs).foldl extend ⟨v, v, fun k => k = -1 ∨ k = 0 ∨ k = 1⟩)
      ((v :: vs)[i]) :=
  scanRows _ _ _ (Or.inr (List.getElem_mem h))

/- An empty cache entry uses zero. Both closed endpoints are below
   508 even for a maximum-size triangle index column. -/
def sliceKey (lo hi : Nat) := (hi + 1) * 65536 + lo

theorem sliceKeyFits (lo hi : Nat) (h : lo ≤ hi) (size : hi < 508) :
    0 < sliceKey lo hi ∧ sliceKey lo hi < 2^32 := by
  unfold sliceKey
  omega

theorem sliceKeyUnique {lo hi x y : Nat} (small : lo < 508) (other : x < 508)
    (same : sliceKey lo hi = sliceKey x y) : lo = x ∧ hi = y := by
  unfold sliceKey at same
  omega

/- A complete block can replace a row scan. The merged interval must
   cover both inputs, and only shared exclusions survive. -/
def merge (a b : Bounds) : Bounds :=
  ⟨min a.lo b.lo, max a.hi b.hi, fun k => a.absent k ∧ b.absent k⟩

theorem mergeCovers {a b : Bounds} {x : Int} (h : covers a x ∨ covers b x) :
    covers (merge a b) x := by
  simp only [merge, covers] at *
  rcases h with h | h
  · exact ⟨by omega, by omega, fun both => h.2.2 both.1⟩
  · exact ⟨by omega, by omega, fun both => h.2.2 both.2⟩

theorem mergeBlock (a : Bounds) (v : Int) (vs : List Int) (i : Nat)
    (h : i < (v :: vs).length) :
    covers (merge a ((v :: vs).foldl extend ⟨v,v,fun k => k = -1 ∨ k = 0 ∨ k = 1⟩))
      ((v :: vs)[i]) :=
  mergeCovers (Or.inr (sliceLookup v vs i h))

theorem alignedPrefix (lo hi : Nat) (wide : lo + 31 ≤ hi) :
    lo ≤ (lo + 15) / 16 * 16 ∧ (lo + 15) / 16 * 16 + 15 ≤ hi := by
  omega

theorem blockInside (lo start hi i : Nat) (left : lo ≤ start)
    (right : start + 15 ≤ hi) (offset : i < 16) :
    lo ≤ start + i ∧ start + i ≤ hi := by omega

theorem shortTail (start hi : Nat) (stop : hi < start + 15) :
    hi + 1 - start < 16 := by omega

end StaticList
