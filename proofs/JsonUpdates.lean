import Init

namespace JsonUpdates

/- Assume compact rows, validated token boundaries and unique decoded keys.
   The model covers byte ranges, without a parser or an arithmetic evaluator. -/
abbrev Bytes := List UInt8

def edit (row : Bytes) (atByte len : Nat) (value : Bytes) :=
  row.take atByte ++ value ++ row.drop (atByte + len)

theorem splice (left old right value : Bytes) :
    edit (left ++ old ++ right) left.length old.length value = left ++ value ++ right := by
  simp [edit, List.append_assoc]

def tail (members : List Bytes) : Bytes :=
  members.flatMap fun m => 44 :: m

def body : List Bytes → Bytes
  | [] => []
  | m :: ms => m ++ tail ms

theorem delete_only (key : Bytes) :
    edit (body [key]) 0 key.length [] = body [] := by
  simp [edit, body, tail]

theorem delete_first (key next : Bytes) (rest : List Bytes) :
    edit (body (key :: next :: rest)) 0 (key.length + 1) [] = body (next :: rest) := by
  simp [edit, body, tail]

theorem delete_later (first key : Bytes) (earlier later : List Bytes) :
    edit (body (first :: (earlier ++ key :: later))) (body (first :: earlier)).length
      (1 + key.length) [] = body (first :: (earlier ++ later)) := by
  have h := splice (body (first :: earlier)) (44 :: key) (tail later) []
  simpa [body, tail, List.append_assoc, Nat.add_comm] using h

/- A prefix of already present parents needs neither the corresponding
   opening fragments nor the same number of final closing braces. -/
def nested (parts : List Bytes) (value : Bytes) : Bytes :=
  parts.flatten ++ value ++ List.replicate parts.length 125

theorem suffix (parents missing : List Bytes) (value : Bytes) :
    nested (parents ++ missing) value =
    parents.flatten ++ nested missing value ++ List.replicate parents.length 125 := by
  simp [nested, Nat.add_comm parents.length, List.append_assoc]

theorem trim (parents missing : List Bytes) (value : Bytes) :
    let patch := nested (parents ++ missing) value
    (patch.take (patch.length - parents.length)).drop parents.flatten.length =
      nested missing value := by
  rw [suffix]
  dsimp only
  rw [List.length_append, List.length_replicate, Nat.add_sub_cancel, List.take_left, List.drop_left]

theorem append_member (first added : Bytes) (rest : List Bytes) :
    body (first :: rest) ++ (44 :: added) = body (first :: (rest ++ [added])) := by
  simp [body, tail, List.append_assoc]

end JsonUpdates
