import Init

/- A block reads its entire source before its first write. The results
   below hold for arbitrary byte values and splits, including empty ones.
   Addresses are natural numbers in checked, nonwrapping spans. -/
namespace ByteCopy

abbrev Memory := Nat → BitVec 8

def move (m : Memory) (dst src n : Nat) : Memory := fun i =>
  if dst ≤ i ∧ i < dst+n then m (src+(i-dst)) else m i

theorem forward (m : Memory) (dst src a b : Nat) (order : dst ≤ src) :
    move (move m dst src a) (dst+a) (src+a) b = move m dst src (a+b) := by
  funext i
  simp only [move]
  repeat' split
  all_goals first | rfl | omega | congr 1 <;> omega

theorem backward (m : Memory) (dst src a b : Nat) (order : src ≤ dst) :
    move (move m (dst+a) (src+a) b) dst src a = move m dst src (a+b) := by
  funext i
  simp only [move]
  repeat' split
  all_goals first | rfl | omega | congr 1 <;> omega

def low (m : Memory) (dst src : Nat) : List Nat → Memory
  | [] => m
  | width::rest => low (move m dst src width) (dst+width) (src+width) rest

def high (m : Memory) (dst src : Nat) : List Nat → Memory
  | [] => m
  | width::rest => move (high m (dst+width) (src+width) rest) dst src width

theorem increasing (m : Memory) (dst src : Nat) (parts : List Nat) (h : dst ≤ src) :
    low m dst src parts = move m dst src parts.sum := by
  induction parts generalizing m dst src with
  | nil =>
    funext i
    have empty : ¬ (dst ≤ i ∧ i < dst) := by omega
    simp [low, move, empty]
  | cons a as ih =>
    rw [low, ih _ _ _ (by omega), List.sum_cons, forward _ _ _ _ _ h]

theorem decreasing (m : Memory) (dst src : Nat) (parts : List Nat) (h : src ≤ dst) :
    high m dst src parts = move m dst src parts.sum := by
  induction parts generalizing m dst src with
  | nil =>
    funext i
    have empty : ¬ (dst ≤ i ∧ i < dst) := by omega
    simp [high, move, empty]
  | cons a as ih =>
    rw [high, ih _ _ _ (by omega), List.sum_cons, backward _ _ _ _ _ h]

/- In a disjoint copy, an early one-byte move changes neither the source
   of the final copy nor any address outside the destination. -/
theorem early (m : Memory) (dst src n off : Nat) (fits : off < n)
    (apart : dst+n ≤ src ∨ src+n ≤ dst) :
    move (move m (dst+off) (src+off) 1) dst src n = move m dst src n := by
  funext i
  simp only [move]
  repeat' split
  all_goals first | rfl | omega

theorem pages (m : Memory) (dst src n : Nat) (offsets : List Nat)
    (fits : ∀ i ∈ offsets, i < n) (apart : dst+n ≤ src ∨ src+n ≤ dst) :
    move (offsets.foldl (fun mem i => move mem (dst+i) (src+i) 1) m) dst src n =
      move m dst src n := by
  induction offsets generalizing m with
  | nil => rfl
  | cons i is ih =>
    simp only [List.foldl_cons]
    rw [ih _ (fun k hk => fits k (by simp [hk])), early _ _ _ _ _ (fits i (by simp)) apart]

theorem page_step (remaining n : Nat) (h : 0 < remaining) (bound : remaining ≤ n) :
    remaining-1 < n ∧ remaining-4096 < remaining := by omega

/- Each block runs its own pass over the last byte of each complete
   or partial 4 KiB group before the forward string move. -/
def touches (n : Nat) : List Nat :=
  if n=0 then [] else (n-1) :: touches (n-4096)
termination_by n
decreasing_by omega

theorem touchesFit (n i : Nat) (mem : i ∈ touches n) : i < n := by
  induction n using Nat.strongRecOn with
  | ind n ih =>
    rw [touches] at mem
    split at mem
    · simp at mem
    · rw [List.mem_cons] at mem
      rcases mem with eq | rest
      · omega
      · have h := ih (n-4096) (by omega) rest
        omega

theorem tileStep (n : Nat) (positive : 0 < n) :
    let width := min n 16384
    let left := n-width
    0 < width ∧ width ≤ 16384 ∧ left < n ∧ left+width=n ∧
    (left ≠ 0 → width=16384) := by
  dsimp only
  omega

/- For disjoint spans either direction is legal. R9 counts the prefix
   that remains after subtracting the next block. -/
theorem disjointTail (m : Memory) (dst src a b : Nat)
    (apart : dst+(a+b) ≤ src ∨ src+(a+b) ≤ dst) :
    move (move m (dst+a) (src+a) b) dst src a = move m dst src (a+b) := by
  funext i
  simp only [move]
  repeat' split
  all_goals first | rfl | omega | congr 1 <;> omega

def tiled (m : Memory) (dst src n : Nat) : Memory :=
  if n=0 then m else
    let width := min n 16384
    let left := n-width
    let staged := (touches width).foldl
      (fun mem i => move mem (dst+left+i) (src+left+i) 1) m
    tiled (move staged (dst+left) (src+left) width) dst src left
termination_by n
decreasing_by omega

theorem tiledCopy (m : Memory) (dst src n : Nat)
    (apart : dst+n ≤ src ∨ src+n ≤ dst) :
    tiled m dst src n = move m dst src n := by
  induction n using Nat.strongRecOn generalizing m with
  | ind n ih =>
    rw [tiled]
    split
    · funext i
      simp_all [move]
      omega
    · let width := min n 16384
      let left := n-width
      have decomp : left+width=n := by unfold left width; omega
      have smaller : left<n := by unfold left width; omega
      have sub : dst+left+width ≤ src+left ∨ src+left+width ≤ dst+left := by omega
      have rest : dst+left ≤ src ∨ src+left ≤ dst := by omega
      have all : dst+(left+width) ≤ src ∨ src+(left+width) ≤ dst := by omega
      rw [ih left smaller _ rest, pages _ _ _ _ _ (fun i h => touchesFit width i h) sub,
          disjointTail _ _ _ _ _ all,decomp]

theorem alignment (dst n : Nat) (h : 768 ≤ n) :
    let front := (16-dst%16)%16
    let back := (dst+n)%16
    (dst+front)%16 = 0 ∧ (dst+n-back)%16 = 0 ∧
    128 ≤ n-front ∧ 128 ≤ n-back := by
  dsimp only
  omega

/- The last vector can cover some of the same destination bytes as
   the last full group. Its source was saved before the first group. -/
def finish (original current : Memory) (dst src n : Nat) : Memory := fun i =>
  if dst+(n-16) ≤ i ∧ i < dst+n then original (src+(n-16)+(i-(dst+(n-16))))
  else current i

theorem window (m : Memory) (dst src n prefixLen : Nat)
    (cover : n-16 ≤ prefixLen) (bound : prefixLen ≤ n) :
    finish m (move m dst src prefixLen) dst src n = move m dst src n := by
  funext i
  simp only [finish, move]
  repeat' split
  all_goals first | rfl | omega | congr 1 <;> omega

theorem window_step (n used : Nat) (h : used < n-16) :
    used+16 < n ∧ n-(used+16) < n-used := by omega


/- Both saved windows are taken from the original memory. If they
   overlap, every byte in their intersection still has a single value. -/
def saved (original current : Memory) (dst src n front back : Nat) : Memory := fun i =>
  if dst ≤ i ∧ i < dst+n ∧ (i < dst+front ∨ dst+n ≤ i+back)
  then original (src+(i-dst)) else current i

theorem ends (m : Memory) (dst src n w : Nat) (cover : n ≤ 2*w) :
    saved m m dst src n w w = move m dst src n := by
  funext i
  simp only [saved,move]
  repeat' split
  all_goals first | rfl | omega

theorem middle (m : Memory) (dst src n front back first count : Nat)
    (start : first ≤ front) (stop : first + count ≤ n)
    (cover : n ≤ first + count + back) :
    saved m (move m (dst+first) (src+first) count) dst src n front back =
      move m dst src n := by
  funext i
  simp only [saved,move]
  repeat' split
  all_goals first | rfl | omega | congr 1 <;> omega

/- Each nonempty baseline snapshot uses two in-bounds windows. The
   shared 128-byte block writes the prefix before the saved suffix. -/
theorem snapshot (m : Memory) (dst src n : Nat) (pos : 0 < n) (bound : n ≤ 256) :
    let w := if n < 2 then 1 else if n < 4 then 2 else if n < 8 then 4
      else if n < 16 then 8 else if n ≤ 32 then 16 else if n ≤ 64 then 32
      else if n ≤ 128 then 64 else 128
    w ≤ n ∧ n ≤ 2*w ∧
      saved m (move m dst src w) dst src n 0 w = move m dst src n := by
  dsimp only
  have cover : ∀ w, w ≤ n → n ≤ 2*w →
      saved m (move m dst src w) dst src n 0 w = move m dst src n := by
    intro w fit full
    simpa using middle m dst src n 0 w 0 w (by omega) (by omega) (by omega)
  refine ⟨?_, ?_, cover _ ?_ ?_⟩
  all_goals repeat' split
  all_goals omega

/- Even at exactly sixteen bytes the forward loop writes one vector
   before restoring the saved end. Both stores have the same value. -/
theorem forwardTail (m : Memory) (dst src n : Nat) (enough : 16 ≤ n) :
    let count := max 1 ((n-1)/16)
    0 < count ∧ (count-1)*16 ≤ n-16 ∧ n-16 ≤ count*16 ∧ count*16 ≤ n ∧
      finish m (move m dst src (count*16)) dst src n = move m dst src n := by
  dsimp only
  refine ⟨by omega, by omega, by omega, by omega, ?_⟩
  apply window <;> omega

/- The descending tail leaves between one and sixteen low bytes.
   Restore the saved first vector after all complete high vectors. -/
theorem reverseWindow (m : Memory) (dst src n : Nat) (enough : 16 ≤ n) :
    let count := ((n-1)/16)*16
    let first := n-count
    0 < first ∧ first ≤ 16 ∧ first+count = n ∧
      saved m (move m (dst+first) (src+first) count) dst src n 16 0 =
        move m dst src n := by
  dsimp only
  refine ⟨by omega, by omega, by omega, ?_⟩
  apply middle <;> omega

/- Compare the saved 128-byte window with the first aligned group.
   Each valid peel gives a strict ordering, even at the cutoff. -/
theorem groupOrder (dst n peel : Nat) (large : 256 < n) (gap : peel < 32) :
    dst + peel < dst + n - 128 ∧ dst < dst + n - 128 - peel := by
  omega

/- Measure from the end used to begin the loop, in either direction.
   Even the last rounded group stays inside the validated span. -/
theorem alignedGroups (n peel : Nat) (large : 256 < n) (gap : peel < 32) :
    let remaining := n - 128 - peel
    let groups := (remaining + 127) / 128
    0 < groups ∧ peel + groups*128 ≤ n ∧
    n ≤ peel + groups*128 + 128 ∧ (groups-1)*128 < remaining := by
  dsimp only
  omega

/- The forward loop compares the next destination with the saved
   suffix. The test holds exactly for the groups still to copy. -/
theorem forwardLimit (dst n peel done : Nat) :
    let groups := (n - 128 - peel + 127) / 128
    dst + peel + done*128 < dst + n - 128 ↔ done < groups := by
  dsimp only
  omega

/- Subtraction followed by an add wraps modulo the word size. The
   checked source and destination each have at least 32 bytes left. -/
theorem closeGap (dst src : Nat) (hd : dst+32 ≤ 2^64) (hs : src+32 ≤ 2^64) :
    (dst + 2^64 - src + 31) % (2^64) ≤ 62 ↔
      dst < src+32 ∧ src < dst+32 := by
  omega

/- In an overlap the distance is below the checked length in either
   direction. This excludes a false short distance across address zero. -/
theorem closeGroup (dst src n : Nat) (hd : dst+n ≤ 2^64) (hs : src+n ≤ 2^64)
    (left : dst < src+n) (right : src < dst+n) :
    (dst + 2^64 - src + 127) % (2^64) ≤ 254 ↔
      dst < src+128 ∧ src < dst+128 := by
  omega

theorem sameLane (dst src : Nat) (hs : src < 2^64) :
    (dst + 2^64 - src) % 32 = 0 ↔ dst % 32 = src % 32 := by
  omega

end ByteCopy
