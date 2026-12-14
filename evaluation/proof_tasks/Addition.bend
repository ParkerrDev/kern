import Base

def plus(x: Nat, y: Nat) -> Nat:
  match x:
    case 0n:
      y
    case 1n+p:
      1n+plus(p, y)

law right_zero:
  for x: Nat
  {plus(x, 0n) == x : Nat}

def right_zero(x):
  match x:
    case 0n:
      {==}
    case 1n+p:
      %right_zero(p) : {1n+plus(p, 0n) == 1n+_ : Nat}
      {==}

law associative:
  for x: Nat
  for y: Nat
  for z: Nat
  {plus(plus(x, y), z) == plus(x, plus(y, z)) : Nat}

def associative(x, y, z):
  match x:
    case 0n:
      {==}
    case 1n+p:
      %associative(p, y, z) : {1n+plus(plus(p, y), z) == 1n+_ : Nat}
      {==}

law right_step:
  for x: Nat
  for y: Nat
  {plus(x, 1n+y) == 1n+plus(x, y) : Nat}

def right_step(x, y):
  match x:
    case 0n:
      {==}
    case 1n+p:
      %right_step(p, y) : {1n+plus(p, 1n+y) == 1n+_ : Nat}
      {==}

def reverse_eq(-x: Nat, -y: Nat, e: {x == y : Nat}) -> {y == x : Nat}:
  %e : {_ == x : Nat}
  {==}

law commutative:
  for +x: Nat
  for +y: Nat
  {plus(x, y) == plus(y, x) : Nat}

def commutative(x, y):
  match x:
    case 0n:
      %right_zero(y) : {_ == plus(y, 0n) : Nat}
      {==}
    case 1n+p:
      %reverse_eq(plus(y, 1n+p), 1n+plus(y, p), right_step(y, p)) : {1n+plus(p, y) == _ : Nat}
      %commutative(p, y) : {1n+plus(p, y) == 1n+_ : Nat}
      {==}
