import Select

/- Pure x86-64 unary functions. Each step has an immediate threshold,
   an immediate replacement, and the other arm is exactly the input.
   The selector resumes with the returned word in RAX. The saved return
   address and all surrounding memory are modeled as an arbitrary stack.
   Instruction decoding and the signed interpretation of CMP are assumed. -/
namespace RegisterChain

structure Step where
  op : Select.Op
  key : Int
  value : Int

def applyStep (s : Step) (x : Int) : Int :=
  if Select.holds x s.key s.op then s.value else x

/- Functions are declared oldest first. The caller transforms x before
   passing it to the previous function. -/
def source : List Step → Int → Int
  | [], x => x
  | s :: rest, x => applyStep s (source rest x)

structure State where
  ax : Int
  stack : List Int

def execute : List Step → State → Option State
  | [], state => some state
  | s :: rest, state => do
    let y ← Select.select s.op state.ax s.key false state.ax s.value
    execute rest {state with ax := y}

theorem machineStep (s : Step) (x : Int) :
    Select.select s.op x s.key false x s.value = some (applyStep s x) :=
  Select.exactResult s.op x s.key s.value x x s.value false rfl rfl

theorem backwards (ss : List Step) (s : Step) (x : Int) (stack : List Int) :
    execute (ss ++ [s]) ⟨x, stack⟩ =
    (execute ss ⟨x, stack⟩).map (fun q => {q with ax := applyStep s q.ax}) := by
  induction ss generalizing x with
  | nil => simp [execute, machineStep]
  | cons a rest ih => simp [execute, machineStep, ih]

theorem agreement (decls : List Step) (x : Int) (stack : List Int) :
    execute decls.reverse ⟨x, stack⟩ = some ⟨source decls x, stack⟩ := by
  induction decls with
  | nil => rfl
  | cons a rest ih => simp [List.reverse_cons, backwards, ih, source]

/- A call into the middle skips all later declarations. This also covers
   calls across a group boundary with any prior contents on the stack. -/
theorem internalEntry (older newer : List Step) (x : Int) (stack : List Int) :
    execute ((older ++ newer).reverse.drop newer.length) ⟨x, stack⟩ =
      some ⟨source older x, stack⟩ := by
  simpa using agreement older x stack

def entry (ds : List Step) : List Int → Option State
  | pc :: x :: tail => execute ds ⟨x, pc :: x :: tail⟩
  | _ => none

theorem fromLauncher (ds : List Step) (pc x : Int) (tail : List Int) :
    entry ds.reverse (pc :: x :: tail) =
      some ⟨source ds x, pc :: x :: tail⟩ := agreement ds x _

/- Every previous body occupied at least 18 bytes. The last one has
   at least 32 bytes plus LEAVE and RET before rewriting. The result
   includes at most five bytes for the adapter and five for its exit. -/
theorem boundedRewrite (n stub exit : Nat) (lo : 1 ≤ n) (hi : n ≤ 32)
    (s : stub ≤ 5) (e : exit ≤ 5) :
    (n-1)*40 + 32 < 32*40 ∧
    stub + 17*n + exit ≤ 18*(n-1) + 34 := by omega

theorem slot (n i stub : Nat) (ok : i < n) :
    stub + 17*i + 17 ≤ stub + 17*n ∧
    stub + 17*i + 17 = stub + 17*(i+1) := by omega

/- A jump follows the last comparison. Displacements are relative to
   the end of either the short or the long instruction. -/
theorem relocate (start target : Int) (before : target < start)
    (span : start - target ≤ 2^30) :
    let d := target-start-2
    if -128 ≤ d then
      -128 ≤ d ∧ d < 128 ∧ start+2+d = target
    else
      -(2^31) ≤ d-3 ∧ d-3 < 2^31 ∧ start+5+(d-3) = target := by
  dsimp
  split <;> omega

#print axioms agreement
#print axioms internalEntry
#print axioms fromLauncher
#print axioms boundedRewrite
#print axioms slot
#print axioms relocate
end RegisterChain
