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

end FieldIndex
