import Base

# Project a program's access trace onto one local array binding.
type Access is Data:
  BorrowAt{}
  TakeOwner{}

type State is Data:
  Owned{}
  Moved{}
  Rejected{}

def transition(s: State, a: Access) -> State:
  match s:
    case Owned{}:
      match a:
        case BorrowAt{}:
          Owned{}
        case TakeOwner{}:
          Moved{}
    case Moved{}:
      Rejected{}
    case Rejected{}:
      Rejected{}

def check(xs: List<Access>, s: State) -> State:
  match xs:
    case Nil{}:
      s
    case Con{a, rest}:
      check(rest, transition(s, a))

law stays_rejected:
  for xs: List<Access>
  {check(xs, Rejected{}) == Rejected{} : State}

def stays_rejected(xs):
  match xs:
    case Nil{}:
      {==}
    case Con{a, rest}:
      stays_rejected(rest)

law after_move:
  for a: Access
  for xs: List<Access>
  {check(Con{TakeOwner{}, Con{a, xs}}, Owned{}) == Rejected{} : State}

def after_move(a, xs):
  stays_rejected(xs)

law read_preserves:
  for xs: List<Access>
  {check(Con{BorrowAt{}, xs}, Owned{}) == check(xs, Owned{}) : State}

def read_preserves(xs):
  {==}
