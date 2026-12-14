import Base

def union(xs: List<Bool>, ys: List<Bool>) -> List<Bool>:
  match xs:
    case Nil{}:
      ys
    case a <> xt:
      match ys:
        case Nil{}:
          a <> xt
        case b <> yt:
          (a || b) <> union(xt, yt)

def member(xs: List<Bool>, i: Nat) -> Bool:
  match xs:
    case Nil{}:
      False{}
    case a <> xt:
      match i:
        case 0n:
          a
        case 1n+j:
          member(xt, j)

law idempotent:
  for xs: List<Bool>
  {union(xs, xs) == xs : List<Bool>}

def idempotent(xs):
  match xs:
    case Nil{}:
      {==}
    case a <> xt:
      match a:
        case True{}:
          Equal.cong(List<Bool>, List<Bool>, t => True{} <> t, union(xt, xt), xt, idempotent(xt))
        case False{}:
          Equal.cong(List<Bool>, List<Bool>, t => False{} <> t, union(xt, xt), xt, idempotent(xt))

law right_false:
  for a: Bool
  {a == (a || False{}) : Bool}

def right_false(a):
  match a:
    case False{}:
      {==}
    case True{}:
      {==}

law membership:
  for xs: List<Bool>
  for ys: List<Bool>
  for i: Nat
  {member(union(xs, ys), i) == (member(xs, i) || member(ys, i)) : Bool}

def membership(xs, ys, i):
  match xs:
    case Nil{}:
      {==}
    case a <> xt:
      match ys:
        case Nil{}:
          right_false(member(a <> xt, i))
        case b <> yt:
          match i:
            case 0n:
              {==}
            case 1n+j:
              membership(xt, yt, j)
