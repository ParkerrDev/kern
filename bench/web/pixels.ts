@inline function clamp(x: i64): i32 { return <i32>min<i64>(1023, max<i64>(0, x)) }
@inline function square(x: i32): i32 { return x*x }
@inline function ring(x: i32): i32 {
  const p = x & 31
  return max(0, 4-min(p,32-p))
}
@inline function splat(x: i32): v128 { return i32x4.splat(x) }
@inline function rings(x: v128): v128 {
  const p = v128.and(x,splat(31))
  const dist = i32x4.min_s(p,i32x4.sub(splat(32),p))
  return i32x4.max_s(splat(0),i32x4.sub(splat(4),dist))
}

export function frame(at: usize, w: u32, h: u32, x0: i64, y0: i64, t: i64): i32 {
  if (<u64>w*h > 384000) return -1
  if (!w || !h) return 0
  const cx = clamp(x0), cy = clamp(y0), phase = clamp(t)
  for (let y: u32=0; y<h; y++) {
    const a = square(clamp(y)-cy), b = square(clamp(y)-175)
    let x: u32 = 0
    let lanes = i32x4(0,1,2,3)
    for (; x+4<=w; x+=4) {
      const u = i32x4.min_s(lanes,splat(1023))
      lanes = i32x4.add(lanes,splat(4))
      const dx = i32x4.sub(u,splat(cx)), sx = i32x4.sub(u,splat(260))
      const i = i32x4.shr_u(i32x4.add(i32x4.mul(dx,dx),splat(a)),9)
      const k = i32x4.shr_u(i32x4.add(i32x4.mul(sx,sx),splat(b)),8)
      const j = i32x4.shr_u(i32x4.mul(k,splat(2731)),13)
      const l = rings(i32x4.add(i,splat(phase))), r = rings(i32x4.sub(j,splat(phase)))
      const glow = i32x4.min_s(splat(8),i32x4.add(i32x4.add(l,l),r))
      v128.store(at, i32x4.add(splat(-15987445),i32x4.mul(glow,splat(859671))))
      at += 16
    }
    for (; x<w; x++) {
      const l = ring((square(clamp(x)-cx)+a)/512 + phase)
      const r = ring((square(clamp(x)-260)+b)/768 - phase)
      store<i32>(at,-15987445+min(8,l+l+r)*859671)
      at += 4
    }
  }
  return 0
}
