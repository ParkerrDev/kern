import Base

def cap(n: U32, high: Bool) -> U32:
  match high:
    case True{}:
      100
    case False{}:
      n

def clamp(s: String, n: U32) -> U32:
  match s:
    case SNil{}:
      n
    case SCon{Chr{x}, rest}:
      +v = U32.add(U32.mul(n, 10), U32.sub(x, 48))
      clamp(rest, cap(v, U32.is_gt(v, 100)))

def result(s: String, negative: Bool) -> IO(Unit):
  match negative:
    case True{}:
      IO.print("0")
    case False{}:
      IO.print(U32.show(clamp(s, 0)))

def run(args: List<String>) -> IO(Unit):
  match args:
    case Con{program, Con{SCon{+h, t}, Nil{}}}:
      result(SCon{h, t}, Char.is_eq(h, Chr{45}))
    case other:
      IO.print("invalid")

def main() -> IO(Unit):
  do IO<Unit>:
    args : List<String> <- IO.args()
    run(args)
