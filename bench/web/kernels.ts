export function clamp(x: i64): i64 { return min<i64>(max<i64>(x, 0), 100) }
export function median(a: i64, b: i64, c: i64): i64 {
  return max<i64>(min<i64>(a, b), min<i64>(max<i64>(a, b), c))
}
export function between(a: i64, b: i64, c: i64): i64 { return i64(a <= b && b <= c) }
export function quotient(x: i64): i64 { return x / 7 }
export function remainder(x: i64): i64 { return x % 32 }
export function mask(a: i64, b: i64, m: i64): i64 { return (a & m) | (b & ~m) }
@inline function limit(x: i64): i64 { return min<i64>(max<i64>(x, 0), 1023) }
@inline function wave(x: i64, y: i64, d: i64, t: i64): i64 {
  const p = ((x*x + y*y)/d + t) % 32
  return max<i64>(0, 4-min<i64>(p,32-p))
}
export function ripples(x: i64, y: i64, cx: i64, cy: i64, t: i64): i64 {
  const u = limit(x), v = limit(y), phase = limit(t)
  const i = wave(u-limit(cx), v-limit(cy), 512, phase)
  const j = wave(u-260, v-175, 768, 1024-phase)
  return 4278979851 + min<i64>(8,2*i+j)*859671
}
