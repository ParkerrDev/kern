import Base

def join(~A: Type, xs: List<A>, ys: List<A>) -> List<A>:
  match xs:
    case Nil{}:
      ys
    case x <> t:
      x <> join(~A, t, ys)

def rev(~A: Type, xs: List<A>) -> List<A>:
  match xs:
    case Nil{}:
      Nil{}
    case x <> t:
      join(~A, rev(~A, t), [x])

def images(~A: Type, ~B: Type, ~f: A -> B, xs: List<A>) -> List<B>:
  match xs:
    case Nil{}:
      Nil{}
    case x <> t:
      f(x) <> images(~A, ~B, ~f, t)

def Last(~A: Type, -xs: List<A>, -a: A) -> Type:
  &ys:List<A> -> {ys == xs : List<A>} & {rev(~A, join(~A, xs, [a])) == a <> rev(~A, xs) : List<A>}

def last_step(~A: Type, x: A, -t: List<A>, -a: A, v: Last(~A, t, a)) -> Last(~A, x <> t, a):
  (ys, eq, ih) = v
  (x <> ys, Equal.cong(List<A>, List<A>, u => x <> u, ys, t, eq),
    Equal.cong(List<A>, List<A>, u => join(~A, u, [x]), rev(~A, join(~A, t, [a])), a <> rev(~A, t), ih))

law last_view:
  for ~A: Type
  for xs: List<A>
  for -a: A
  Last(~A, xs, a)

def last_view(A, xs, a):
  match xs:
    case Nil{}:
      (Nil{}, {==}, {==})
    case x <> t:
      last_step(~A, x, t, a, last_view(~A, t, a))

def View(~A: Type, -xs: List<A>) -> Type:
  &ys:List<A> -> {ys == rev(~A, xs) : List<A>} & {rev(~A, rev(~A, xs)) == xs : List<A>}

def finish(~A: Type, x: A, -t: List<A>, -ys: List<A>, r: {ys == rev(~A, t) : List<A>},
           v: Last(~A, ys, x)) -> {rev(~A, rev(~A, t)) == t : List<A>} -> View(~A, x <> t):
  (zs, e, p) = v
  %r : {rev(~A, _) == t : List<A>} -> &w:List<A> -> {w == join(~A, _, [x]) : List<A>} & {rev(~A, join(~A, _, [x])) == x <> t : List<A>}
  ih => (join(~A, zs, [x]), Equal.cong(List<A>, List<A>, u => join(~A, u, [x]), zs, ys, e),
    Equal.trans(List<A>, rev(~A, join(~A, ys, [x])), x <> rev(~A, ys), x <> t, p,
      Equal.cong(List<A>, List<A>, u => x <> u, rev(~A, ys), t, ih)))

def rev_step(~A: Type, x: A, -t: List<A>, v: View(~A, t)) -> View(~A, x <> t):
  (ys, r, ih) = v
  finish(~A, x, t, ys, r, last_view(~A, ys, x))(ih)

law rev_view:
  for ~A: Type
  for xs: List<A>
  View(~A, xs)

def rev_view(A, xs):
  match xs:
    case Nil{}:
      (Nil{}, {==}, {==})
    case x <> t:
      rev_step(~A, x, t, rev_view(~A, t))

def extract(~A: Type, -xs: List<A>, v: View(~A, xs)) -> {rev(~A, rev(~A, xs)) == xs : List<A>}:
  (ys, eq, proof) = v
  proof

law reverse_twice:
  for ~A: Type
  for xs: List<A>
  {rev(~A, rev(~A, xs)) == xs : List<A>}

def reverse_twice(A, xs):
  extract(~A, xs, rev_view(~A, xs))

law map_length:
  for ~A: Type
  for ~B: Type
  for ~f: A -> B
  for xs: List<A>
  {List.length(&1, B, images(~A, ~B, ~f, xs)) == List.length(&1, A, xs) : Nat}

def map_length(A, B, f, xs):
  match xs:
    case Nil{}:
      {==}
    case x <> t:
      %map_length(~A, ~B, ~f, t) : {1n+List.length(&1, B, images(~A, ~B, ~f, t)) == 1n+_ : Nat}
      {==}

law append_assoc:
  for ~A: Type
  for xs: List<A>
  for ys: List<A>
  for zs: List<A>
  {join(~A, join(~A, xs, ys), zs) == join(~A, xs, join(~A, ys, zs)) : List<A>}

def append_assoc(A, xs, ys, zs):
  match xs:
    case Nil{}:
      {==}
    case x <> t:
      %append_assoc(~A, t, ys, zs) : {x <> join(~A, join(~A, t, ys), zs) == x <> _ : List<A>}
      {==}
