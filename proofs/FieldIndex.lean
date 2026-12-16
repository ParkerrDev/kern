import Init

namespace FieldIndex

-- capacity is a power of two. The active slice starts at capacity - 1024.
theorem layout (c i : Nat) (lo : 1024 ≤ c) (hi : c ≤ 262144) (h : i < c) :
    c - 1024 + i < 523264 ∧ c - 1024 + c = 2*c - 1024 := by omega

theorem grow (c d : Nat) (scale : c * 2^d = 262144) (room : c < 262144) :
    0 < d ∧ 2*c ≤ 262144 ∧ 2*c * 2^(d-1) = 262144 := by
  cases d with
  | zero => simp at scale; omega
  | succ k =>
    rw [Nat.pow_succ, ← Nat.mul_assoc] at scale
    have h := Nat.mul_le_mul_left c (Nat.one_le_pow k 2 (by decide))
    simp only [Nat.mul_one] at h
    refine ⟨by omega, by omega, ?_⟩
    simp only [Nat.succ_sub_one, Nat.mul_assoc, Nat.mul_comm, Nat.mul_left_comm] at scale ⊢
    exact scale

theorem occupancy (c used : Nat) (lo : 1024 ≤ c) (room : used < 131072)
    (half : 2*used ≤ c) (even : c % 2 = 0) :
    let next := if 2*used = c then 2*c else c
    2*(used+1) ≤ next ∧ (2*used = c → c < 262144) := by
  dsimp
  split <;> omega

def entry (hash id : Nat) := (hash <<< 18) + id

theorem unpack (hash id : Nat) (h : hash < 262144) (lo : 0 < id) (hi : id ≤ 131072) :
    0 < entry hash id ∧ entry hash id < 2^36 ∧ entry hash id >>> 18 = hash ∧
    (entry hash id &&& (2^18 - 1)) - 1 = id - 1 := by
  rw [Nat.and_two_pow_sub_one_eq_mod, Nat.shiftRight_eq_div_pow]
  simp only [entry, Nat.shiftLeft_eq]
  omega

theorem relocate (hash id d : Nat) (hi : id ≤ 131072) :
    entry hash id >>> (18+d) = hash >>> d := by
  rw [Nat.shiftRight_eq_div_pow, Nat.pow_add, ← Nat.div_div_eq_div_mul,
      Nat.shiftRight_eq_div_pow]
  have hh : entry hash id / 2^18 = hash := by
    simp only [entry, Nat.shiftLeft_eq]
    omega
  rw [hh]

theorem home (hash c d : Nat) (scale : c * 2^d = 262144) (h : hash < 262144) :
    hash >>> d < c := by
  rw [Nat.shiftRight_eq_div_pow, Nat.div_lt_iff_lt_mul (by exact Nat.pow_pos (by decide))]
  omega

theorem advance (s b : Nat) (h : s < 2^b) :
    ((s+1) &&& (2^b-1)) = if s+1 = 2^b then 0 else s+1 := by
  rw [Nat.and_two_pow_sub_one_eq_mod]
  split
  · rename_i e; rw [e, Nat.mod_self]
  · exact Nat.mod_eq_of_lt (by omega)

-- The linear probe from any home slot reaches any vacant slot in one pass.
theorem reaches (s v c : Nat) (hs : s < c) (hv : v < c) :
    ∃ k < c, (s+k) % c = v := by
  by_cases h : s ≤ v
  · exact ⟨v-s, by omega, by rw [Nat.add_sub_of_le h, Nat.mod_eq_of_lt hv]⟩
  · refine ⟨c-s+v, by omega, ?_⟩
    rw [show s+(c-s+v) = v+c by omega, Nat.add_mod_right, Nat.mod_eq_of_lt hv]

-- Lookup can stop at an empty slot. A live entry must have no such hole
-- between its home and the position at which it was placed.
def live (t : Nat → Nat) (c s k e : Nat) :=
  t ((s+k) % c) = e ∧ e ≠ 0 ∧ ∀ j < k, t ((s+j) % c) ≠ 0

def place (t : Nat → Nat) (p x i : Nat) := if i = p then x else t i

theorem insert (t : Nat → Nat) (c s k x : Nat) (nz : x ≠ 0)
    (path : ∀ j < k, t ((s+j) % c) ≠ 0) :
    live (place t ((s+k) % c) x) c s k x := by
  refine ⟨by simp [place], nz, ?_⟩
  intro j hj
  unfold place
  split
  · exact nz
  · exact path j hj

theorem preserve (t : Nat → Nat) (c s k e p x : Nat) (h : live t c s k e)
    (vacant : t p = 0) : live (place t p x) c s k e := by
  have same (i : Nat) (nz : t i ≠ 0) : place t p x i = t i := by
    have diff : i ≠ p := by intro eq; exact nz (eq ▸ vacant)
    simp [place, diff]
  obtain ⟨hit, nz, path⟩ := h
  refine ⟨(same _ (by rw [hit]; exact nz)).trans hit, nz, ?_⟩
  intro j hj
  rw [same _ (path j hj)]
  exact path j hj

-- The compact representation uses the old entry arithmetic with a 14-bit tag.
def tag (hash : Nat) := hash &&& (2^14-1)
def cut (hash offset : Nat) := (hash <<< 24) + offset

theorem slotBytes (s c : Nat) (hi : c ≤ 262144) (inside : s < c) :
    4*s+4 ≤ 4*c ∧ 4*c ≤ 1048576 := by omega

theorem clearPair (c i : Nat) (cap : c ≤ 131072) (within : 2*i < c) (even : c%2=0) :
    8*i+8 ≤ 4*c ∧ 4*c ≤ 4*(2*c) ∧ 4*(2*c) ≤ 1048576 := by omega

theorem packed (hash id : Nat) (lo : 0 < id) (hi : id ≤ 131072) :
    0 < entry (tag hash) id ∧ entry (tag hash) id < 2^32 ∧
    entry (tag hash) id >>> 18 = tag hash ∧
    (entry (tag hash) id &&& (2^18-1)) - 1 = id - 1 := by
  have ht : tag hash < 2^14 := by
    unfold tag
    rw [Nat.and_two_pow_sub_one_eq_mod]
    exact Nat.mod_lt _ (by decide)
  obtain ⟨nz, _, decoded, key⟩ := unpack (tag hash) id (by omega) lo hi
  refine ⟨nz, ?_, decoded, key⟩
  simp only [entry, Nat.shiftLeft_eq]
  omega

theorem unpackCut (hash offset : Nat) (h : hash < 262144) (b : offset ≤ 8388608) :
    cut hash offset < 2^42 ∧ cut hash offset >>> 24 = hash ∧
    (cut hash offset &&& (2^24-1)) = offset := by
  rw [Nat.and_two_pow_sub_one_eq_mod, Nat.shiftRight_eq_div_pow]
  simp only [cut, Nat.shiftLeft_eq]
  omega

def filled (t : Nat → Nat) : Nat → Nat
  | 0 => 0
  | i+1 => filled t i + (if t i = 0 then 0 else 1)

theorem vacancy (t : Nat → Nat) (c : Nat) (room : filled t c < c) :
    ∃ v < c, t v = 0 := by
  induction c with
  | zero => omega
  | succ i ih =>
    by_cases h : t i = 0
    · exact ⟨i, by omega, h⟩
    · simp [filled, h] at room
      obtain ⟨v, hv, hole⟩ := ih room
      exact ⟨v, by omega, hole⟩

theorem addSlot (t : Nat → Nat) (p x c : Nat) (vacant : t p = 0) (nz : x ≠ 0) :
    filled (place t p x) c = filled t c + (if p < c then 1 else 0) := by
  induction c with
  | zero => simp [filled]
  | succ i ih =>
    rw [filled, filled, ih]
    by_cases h : i = p
    · subst i; simp [place, vacant, nz]
    · simp only [place, h, ↓reduceIte]
      simp only [show (p < i+1) = (p < i) from propext (by omega)]
      omega

-- Return the earliest hole among the first n probes, or n if all are full.
def seek (t : Nat → Nat) (c s : Nat) : Nat → Nat
  | 0 => 0
  | i+1 =>
    let k := seek t c s i
    if k < i ∨ t ((s+i)%c) = 0 then k else i+1

theorem scan (t : Nat → Nat) (c s n : Nat) :
    let k := seek t c s n
    k ≤ n ∧ (k < n → t ((s+k)%c) = 0) ∧ ∀ j < k, t ((s+j)%c) ≠ 0 := by
  induction n with
  | zero => simp [seek]
  | succ i ih =>
    obtain ⟨bound, hit, path⟩ := ih
    simp only [seek]
    split
    · rename_i h
      refine ⟨by omega, fun _ => ?_, path⟩
      by_cases lt : seek t c s i < i
      · exact hit lt
      · rw [show seek t c s i = i by omega]
        exact h.resolve_left lt
    · rename_i h
      refine ⟨by omega, by omega, ?_⟩
      intro j hj
      by_cases last : j = i
      · subst j; exact fun e => h (.inr e)
      · exact path j (by omega)

def rebuilt (c : Nat) (start code : Nat → Nat) : Nat → Nat → Nat
  | 0 => fun _ => 0
  | i+1 =>
    let t := rebuilt c start code i
    let k := seek t c (start i) c
    place t ((start i + k)%c) (code i)

theorem rehash (c : Nat) (start code : Nat → Nat) (n : Nat) (room : n ≤ c)
    (homes : ∀ i < n, start i < c) (entries : ∀ i < n, code i ≠ 0) :
    let t := rebuilt c start code n
    filled t c = n ∧ ∀ i < n, ∃ k < c, live t c (start i) k (code i) := by
  induction n with
  | zero =>
    have empty (m : Nat) : filled (fun _ => 0) m = 0 := by
      induction m <;> simp_all [filled]
    simp [rebuilt, empty]
  | succ i ih =>
    let t := rebuilt c start code i
    let k := seek t c (start i) c
    obtain ⟨size, keep⟩ := ih (by omega) (fun j h => homes j (by omega))
      (fun j h => entries j (by omega))
    obtain ⟨v, hv, zero⟩ := vacancy t c (by change filled t c = i at size; omega)
    obtain ⟨j, hj, pos⟩ := reaches (start i) v c (homes i (by omega)) hv
    obtain ⟨_, hit, path⟩ := scan t c (start i) c
    have inside : k < c := by
      apply Nat.lt_of_not_ge
      intro h
      exact path j (by change j < k; omega) (by rw [pos]; exact zero)
    have nz := entries i (by omega)
    have free := hit inside
    have within : (start i + k)%c < c := Nat.mod_lt _ (by omega)
    simp only [rebuilt]
    refine ⟨?_, ?_⟩
    · rw [addSlot _ _ _ _ free nz, size]
      simp [show (start i + seek t c (start i) c)%c < c from within, t]
    · intro a ha
      by_cases eq : a = i
      · subst a
        exact ⟨k, inside, insert t c (start i) k (code i) nz path⟩
      · obtain ⟨l, hl, old⟩ := keep a (by omega)
        exact ⟨l, hl, preserve _ _ _ _ _ _ _ old free⟩

-- Rebuild from the dense cuts. Each original hash still locates a live
-- entry whose one-based id recovers the original key, even with tag ties.
theorem compactRehash (hash offset : Nat → Nat) (c d n : Nat)
    (scale : c * 2^d = 262144) (room : 2*n ≤ c) (capacity : c ≤ 262144)
    (hashes : ∀ i < n, hash i < 262144) (bounds : ∀ i < n, offset i ≤ 8388608) :
    let saved := fun i => cut (hash i) (offset i) >>> 24
    let t := rebuilt c (fun i => saved i >>> d) (fun i => entry (tag (saved i)) (i+1)) n
    filled t c = n ∧ ∀ i < n, ∃ k < c,
      live t c (hash i >>> d) k (entry (tag (hash i)) (i+1)) ∧
      (t (((hash i >>> d)+k)%c) &&& (2^18-1)) - 1 = i := by
  intro saved t
  have exactHash (i : Nat) (hi : i < n) : saved i = hash i :=
    (unpackCut _ _ (hashes i hi) (bounds i hi)).2.1
  obtain ⟨size, liveKeys⟩ := rehash c (fun i => saved i >>> d)
    (fun i => entry (tag (saved i)) (i+1)) n (by omega)
    (fun i hi => by rw [exactHash i hi]; exact home _ _ _ scale (hashes i hi))
    (fun i hi => Nat.ne_of_gt (packed (saved i) (i+1) (by omega) (by omega)).1)
  refine ⟨size, ?_⟩
  intro i hi
  obtain ⟨k, hk, found⟩ := liveKeys i hi
  change live t c (saved i >>> d) k (entry (tag (saved i)) (i+1)) at found
  rw [exactHash i hi] at found
  refine ⟨k, hk, found, ?_⟩
  rw [found.1]
  exact (packed (hash i) (i+1) (by omega) (by omega)).2.2.2

end FieldIndex
