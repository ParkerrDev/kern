import Base

def result(x: Maybe<&2, U32>, y: Maybe<&2, U32>, z: Maybe<&2, U32>) -> IO(Unit):
  match x y z:
    case Some{+a} Some{+b} Some{c}:
      n = Bool.to_u32(Bool.and(U32.is_le(a, b), U32.is_le(b, c)))
      IO.print(U32.show(n))
    case bad bad2 bad3:
      IO.print("invalid")

def run(args: List<String>) -> IO(Unit):
  match args:
    case Con{program, Con{x, Con{y, Con{z, Nil{}}}}}:
      result(U32.read(x), U32.read(y), U32.read(z))
    case other:
      IO.print("invalid")

def main() -> IO(Unit):
  do IO<Unit>:
    args : List<String> <- IO.args()
    run(args)
