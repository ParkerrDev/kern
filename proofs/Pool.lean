import Init

namespace Pool

abbrev Worker := Fin 16

structure Packet where
  data : List UInt8
  positive : 0 < data.length
  bounded : data.length ≤ 8192

inductive Slot where
  | free
  | filling (producer : Worker)
  | ready (packet : Packet)
  | copying (consumer : Worker) (packet : Packet)

/- Only successful atomic claims change ownership. A rejected offer
   and an empty poll leave every slot unchanged. -/
inductive Move : Worker → Slot → Slot → List Packet → List Packet → Prop where
  | reserve (w) : Move w .free (.filling w) [] []
  | publish (w p) : Move w (.filling w) (.ready p) [p] []
  | claim (w p) : Move w (.ready p) (.copying w p) [] []
  | release (w p) : Move w (.copying w p) .free [] [p]

theorem writer_only {w v s a b} (h : Move w (.filling v) s a b) : w = v := by
  cases h
  rfl

theorem reader_only {w v p s a b} (h : Move w (.copying v p) s a b) :
    w = v ∧ b = [p] := by
  cases h
  exact ⟨rfl,rfl⟩

theorem claim_exact {w p s a b} (h : Move w (.ready p) s a b) :
    s = .copying w p ∧ a = [] ∧ b = [] := by
  cases h
  exact ⟨rfl,rfl,rfl⟩

/- Any weight works. It may count a specific byte string, all packets,
   or the number of payload bytes, irrespective of arrival order. -/
def weight (f : Packet → Nat) : Slot → Nat
  | .ready p | .copying _ p => f p
  | _ => 0

def queued (f : Packet → Nat) (slots : List Slot) := (slots.map (weight f)).sum
def sent (f : Packet → Nat) (ps : List Packet) := (ps.map f).sum

inductive Run : List Slot → List Slot → List Packet → List Packet → Prop where
  | init (xs) : Run xs xs [] []
  | next {initial before after left right w adds removes inputs outputs}
      (prior : Run initial (left ++ before :: right) inputs outputs)
      (change : Move w before after adds removes) :
      Run initial (left ++ after :: right) (adds ++ inputs) (removes ++ outputs)

theorem capacity_preserved {xs ys a b} (h : Run xs ys a b) : ys.length = xs.length := by
  induction h with
  | init => rfl
  | next _ _ ih =>
    rw [← ih]
    simp

theorem balance (f : Packet → Nat) {xs ys a b} (h : Run xs ys a b) :
    queued f xs + sent f a = queued f ys + sent f b := by
  induction h with
  | init => rfl
  | next _ change ih =>
    cases change <;> simp [queued,sent,weight,List.sum_append] at ih ⊢ <;> omega

def closed := List.replicate 16 Slot.free

theorem no_loss (f : Packet → Nat) {a b} (h : Run closed closed a b) :
    sent f a = sent f b :=
  Nat.add_left_cancel (balance f h)

theorem same_multiplicity (data : List UInt8) {a b} (h : Run closed closed a b) :
    sent (fun p => if p.data = data then 1 else 0) a =
    sent (fun p => if p.data = data then 1 else 0) b :=
  no_loss _ h

def header (i : Fin 16) := 64*i.val
def base (i : Fin 16) := 4096+8192*i.val

theorem header_inside (i : Fin 16) : header i + 4 ≤ 4096 := by
  unfold header
  omega

theorem headers_separate {i j : Fin 16} (h : i.val < j.val) : header i + 4 ≤ header j := by
  unfold header
  omega

theorem packets_separate {i j : Fin 16} (h : i.val < j.val) (p : Packet) :
    base i + p.data.length ≤ base j := by
  have := p.bounded
  unfold base
  omega

theorem within_map (i : Fin 16) (p : Packet) :
    4096 ≤ base i ∧ base i + p.data.length ≤ 135168 := by
  have := p.bounded
  unfold base
  constructor <;> omega

theorem fits_receiver (p : Packet) {capacity : Nat} (h : 8192 ≤ capacity) :
    0 < p.data.length ∧ p.data.length ≤ capacity :=
  ⟨p.positive, Nat.le_trans p.bounded h⟩

theorem job_fits {depth path : Nat} (hd : depth ≤ 6) (hp : path ≤ 4095) :
    16 + 24 * depth + path ≤ 4255 := by omega

/- A copy step loads a disjoint block and stores it before advancing
   both cursors. Payload bytes beyond the final cursor stay private. -/
abbrev Bytes := List UInt8

def chunks (width : Nat) : Nat → Bytes → Bytes → Bytes
  | 0, _, dst => dst
  | k + 1, src, dst =>
    src.take width ++ chunks width k (src.drop width) (dst.drop width)

theorem split_reads {i j : Nat} {l : Bytes} :
    l.take (i+j) = l.take i ++ (l.drop i).take j := by
  induction i generalizing l with
  | zero => simp
  | succ i ih =>
    cases l with
    | nil => simp
    | cons a rest =>
      rw [Nat.succ_add, List.take_succ_cons, List.take_succ_cons, List.drop_succ_cons, ih]
      rfl

theorem chunk_result (width k : Nat) (src dst : Bytes) :
    chunks width k src dst = src.take (width*k) ++ dst.drop (width*k) := by
  induction k generalizing src dst with
  | zero => simp [chunks]
  | succ k ih =>
    rw [chunks, ih, List.drop_drop, Nat.mul_succ, Nat.add_comm (width*k),
        split_reads, List.append_assoc]

/- Prefix of words followed by the residual bytes. At width one this
   describes the byte string move. AArch64 uses width eight. -/
def transfer (width n : Nat) (src dst : Bytes) : Bytes :=
  let wordBytes := width * (n / width)
  chunks width (n / width) src [] ++
    chunks 1 (n % width) (src.drop wordBytes) (dst.drop wordBytes)

theorem transfer_result (width n : Nat) (src dst : Bytes) :
    transfer width n src dst = src.take n ++ dst.drop n := by
  have sum : width * (n / width) + n % width = n := Nat.div_add_mod n width
  unfold transfer
  dsimp only
  rw [chunk_result, List.drop_nil, List.append_nil, chunk_result, Nat.one_mul,
      List.drop_drop, sum, ← List.append_assoc, ← split_reads, sum]

theorem transfer_bounds (width n : Nat) (src dst : Bytes)
    (hs : n ≤ src.length) (hd : n ≤ dst.length) :
    (transfer width n src dst).length = dst.length ∧
    (transfer width n src dst).drop n = dst.drop n := by
  rw [transfer_result]
  constructor
  · rw [List.length_append, List.length_take_of_le hs, List.length_drop]
    omega
  · simpa only [List.length_take_of_le hs] using
      List.drop_left (l₁ := src.take n) (l₂ := dst.drop n)

theorem packet_roundtrip (w n : Nat) (src slot dst : Bytes)
    (hs : n ≤ src.length) (hp : n ≤ slot.length) (hd : n ≤ dst.length) :
    (transfer w n src slot).length = slot.length ∧
    (transfer w n (transfer w n src slot) dst).length = dst.length ∧
    transfer w n (transfer w n src slot) dst = src.take n ++ dst.drop n := by
  have size := (transfer_bounds w n src slot hs hp).1
  refine ⟨size, (transfer_bounds w n _ dst (size.symm ▸ hp) hd).1, ?_⟩
  rw [transfer_result, transfer_result]
  have h := List.take_left (l₁ := src.take n) (l₂ := slot.drop n)
  rw [List.length_take_of_le hs] at h
  rw [h]

theorem copy_offsets {n i j width : Nat} (hw : 0 < width) :
    (i < n / width → width*i + width ≤ n) ∧
    (j < n % width → width * (n / width) + j < n) ∧
    n % width < width := by
  have sum := Nat.div_add_mod n width
  refine ⟨?_, ?_, Nat.mod_lt n hw⟩
  · intro hi
    have bound := Nat.mul_le_mul_left width (Nat.succ_le_of_lt hi)
    rw [Nat.mul_succ] at bound
    omega
  · omega

end Pool
