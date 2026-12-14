import Init

/- Packed RGBA8 pages for KRS6 and KRI5. Coordinates are exact integers
   after validation and the local wrap bounds in Image.lean. The model
   excludes floating-point conversion, colors, stream I/O and scheduling. -/
namespace ImagePages

inductive Profile where
  | full | compact

def Profile.side : Profile → Nat
  | .full => 2048
  | .compact => 512

def Profile.pages : Profile → Nat
  | .full => 10
  | .compact => 4

def Profile.bytes : Profile → Nat
  | .full => 40 * 1024 * 1024
  | .compact => 4 * 1024 * 1024

def Profile.records : Profile → Nat
  | .full => 65536
  | .compact => 4096

structure Page where
  width : Nat
  height : Nat

def Page.area (p : Page) := p.width * p.height

def Page.valid (p : Page) (q : Profile) :=
  1 ≤ p.width ∧ p.width ≤ q.side ∧ 1 ≤ p.height ∧ p.height ≤ q.side

/- The table is read only at indices below the page count. Base addresses
   count pixels in memory. The wire includes two additional u32 per page. -/
abbrev Table := Nat → Page

def base (t : Table) : Nat → Nat
  | 0 => 0
  | i+1 => base t i + (t i).area

def guard (q : Profile) (used : Nat) (p : Page) :=
  4 * used + 4 * p.area ≤ q.bytes

structure Admitted (q : Profile) (t : Table) (n : Nat) : Prop where
  count : 1 ≤ n ∧ n ≤ q.pages
  valid : ∀ i, i < n → (t i).valid q
  checked : ∀ i, i < n → guard q (base t i) (t i)

theorem ordered (t : Table) (i j : Nat) (h : i ≤ j) : base t i ≤ base t j := by
  induction h with
  | refl => exact Nat.le_refl _
  | step _ ih =>
    rw [base]
    exact Nat.le_trans ih (Nat.le_add_right _ _)

theorem guardIff (q : Profile) (t : Table) (n : Nat) :
    (∀ i, i < n → guard q (base t i) (t i)) ↔ 4 * base t n ≤ q.bytes := by
  constructor
  · intro checks
    cases n with
    | zero => simp [base]
    | succ i =>
      have h := checks i (by omega)
      rw [base, Nat.mul_add]
      exact h
  · intro total i hi
    have h := ordered t (i+1) n hi
    rw [base] at h
    unfold guard
    omega

theorem endpoint {q : Profile} {t : Table} {n : Nat} (ok : Admitted q t n)
    (i : Nat) (hi : i ≤ n) : 4 * base t i ≤ q.bytes := by
  have full := (guardIff q t n).mp ok.checked
  have order := ordered t i n hi
  omega

/- Even a rejected page must fit the arithmetic of the guard before the
   loader decides whether to read any of its texels. -/
theorem preflight (q : Profile) (used : Nat) (p : Page)
    (prev : 4 * used ≤ q.bytes) (dims : p.valid q) :
    4 * used + 4 * p.area < 2^31 := by
  have bound := Nat.mul_le_mul dims.2.1 dims.2.2.2
  unfold Page.area
  cases q <;> simp only [Profile.side, Profile.bytes] at * <;> omega

theorem selectPage {q : Profile} {t : Table} {n : Nat} (ok : Admitted q t n)
    (i : Nat) (hi : i < n) :
    i < q.pages ∧ base t i < base t (i+1) ∧ 4 * base t (i+1) ≤ q.bytes := by
  have dims := ok.valid i hi
  have pos := Nat.mul_pos dims.1 dims.2.2.1
  refine ⟨Nat.lt_of_lt_of_le hi ok.count.2, ?_, endpoint ok _ hi⟩
  rw [base]
  exact Nat.lt_add_of_pos_right pos

theorem chunk {q : Profile} {t : Table} {n : Nat} (ok : Admitted q t n)
    (i pos got : Nat) (hi : i < n) (remaining : pos < 4 * (t i).area)
    (fits : got ≤ 4 * (t i).area - pos) :
    let start := 4 * base t i + pos
    4 * base t i ≤ start ∧ start < 4 * base t (i+1) ∧
    start + got ≤ 4 * base t (i+1) ∧ start + got ≤ q.bytes := by
  have bound := endpoint ok (i+1) hi
  simp only [base] at bound ⊢
  omega

def address (t : Table) (i x y : Nat) (k : Fin 4) :=
  4 * (base t i + y * (t i).width + x) + k.val

theorem localByte (t : Table) (i x y : Nat) (k : Fin 4)
    (hx : x < (t i).width) (hy : y < (t i).height) :
    4 * base t i ≤ address t i x y k ∧ address t i x y k < 4 * base t (i+1) := by
  have row := Nat.mul_le_mul_right (t i).width (show y+1 ≤ (t i).height from hy)
  rw [Nat.add_mul, Nat.one_mul, Nat.mul_comm (t i).height] at row
  simp only [address, base, Page.area]
  omega

structure Slot where
  u : Nat
  v : Nat
  width : Nat
  height : Nat

def Slot.fits (s : Slot) (p : Page) :=
  s.u + s.width ≤ p.width ∧ s.v + s.height ≤ p.height

def tap (t : Table) (i : Nat) (s : Slot) (x y : Nat) (k : Fin 4) :=
  let origin := base t i + s.v * (t i).width + s.u
  let column := origin + x
  let row := y * (t i).width
  (row + column) * 4 + k.val

theorem tapAddress (t : Table) (i : Nat) (s : Slot) (x y : Nat) (k : Fin 4) :
    tap t i s x y k = address t i (s.u+x) (s.v+y) k := by
  simp only [tap, address, Nat.add_mul]
  omega

theorem tapBounds {q : Profile} {t : Table} {n : Nat} (ok : Admitted q t n)
    (i : Nat) (hi : i < n) (s : Slot) (fits : s.fits (t i))
    (x y : Nat) (hx : x < s.width) (hy : y < s.height) (k : Fin 4) :
    let a := tap t i s x y k
    4 * base t i ≤ a ∧ a < 4 * base t (i+1) ∧ a < q.bytes := by
  unfold Slot.fits at fits
  have hit := localByte t i (s.u+x) (s.v+y) k (by omega) (by omega)
  have limit := endpoint ok (i+1) hi
  simp only [tapAddress]
  omega

theorem disjoint (t : Table) (i j a b : Nat) (different : i ≠ j)
    (left : 4 * base t i ≤ a ∧ a < 4 * base t (i+1))
    (right : 4 * base t j ≤ b ∧ b < 4 * base t (j+1)) : a ≠ b := by
  by_cases h : i < j
  · have sep := ordered t (i+1) j h
    omega
  · have sep := ordered t (j+1) i (by omega)
    omega

def packetBytes (t : Table) (n aw ah records matrices : Nat) :=
  40 + aw * ah + 4 + 8 * n + 4 * base t n + 128 * records + 80 * matrices

def header (t : Table) (i aw ah : Nat) :=
  40 + aw * ah + 4 + 8 * i + 4 * base t i

theorem stride (t : Table) (i aw ah : Nat) :
    header t (i+1) aw ah = header t i aw ah + 8 + 4 * (t i).area := by
  simp only [header, base]
  omega

/- Each decoded byte corresponds to a payload byte after its own page
   header and strictly before the following page or the first record. -/
theorem wireByte (t : Table) (n i aw ah records matrices a : Nat) (hi : i < n)
    (hit : 4 * base t i ≤ a ∧ a < 4 * base t (i+1)) :
    let wire := 40 + aw * ah + 4 + 8 * (i+1) + a
    header t i aw ah + 8 ≤ wire ∧ wire < header t (i+1) aw ah ∧
    wire < packetBytes t n aw ah records matrices - (128 * records + 80 * matrices) := by
  have last := ordered t (i+1) n hi
  simp only [header, packetBytes]
  omega

def inputLimit (q : Profile) :=
  40 + q.side * q.side + 4 + 8 * q.pages + q.bytes + (128 + 80) * q.records

theorem packet {q : Profile} {t : Table} {n : Nat} (ok : Admitted q t n)
    (aw ah records matrices : Nat) (w : aw ≤ q.side) (h : ah ≤ q.side)
    (count : records ≤ q.records) (m : matrices ≤ records) :
    packetBytes t n aw ah records matrices ≤ inputLimit q := by
  have glyphs := Nat.mul_le_mul w h
  have pages := ok.count.2
  have total := endpoint ok n (Nat.le_refl _)
  unfold packetBytes inputLimit
  omega

theorem limits :
    inputLimit .compact = 5308492 ∧ inputLimit .full = 59768956 := by decide

theorem tight :
    let compact : Table := fun _ => ⟨512, 512⟩
    let full : Table := fun _ => ⟨1024, 1024⟩
    4 * base compact 4 = Profile.compact.bytes ∧
    4 * base full 10 = Profile.full.bytes ∧
    packetBytes compact 4 512 512 4096 4096 = inputLimit .compact ∧
    packetBytes full 10 2048 2048 65536 65536 = inputLimit .full := by decide

end ImagePages
