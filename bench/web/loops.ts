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
  return i16x8.sub_sat_u(splat(4),dist)
}

@inline function cached(at: usize, offset: v128): v128 {
  const pair = i32x4.add(v128.load(at),offset)
  const index = v128.and(i32x4.shr_u(pair,9),splat(0x1f001f))
  const table = i8x16(0,1,2,3,4,3,2,1,0,0,0,0,0,0,0,0)
  const sum = i32x4.dot_i16x8_s(i8x16.swizzle(table,index),splat(65538))
  return i32x4.add(splat(-15987445),i32x4.mul(i32x4.min_s(splat(8),sum),splat(859671)))
}

@inline function rows(at: usize, w: u32, start: u32, stop: u32, cx: i32, cy: i32,
                      phase: i32, cache: usize, reuse: bool): void {
  const prefix = min<u32>(w,1024)
  for (let y=start; y<stop; y++) {
    const a = square(clamp(y)-cy) + (phase<<9), b = square(clamp(y)-175)
    const row = b + (b/768)*256 + 256 - (phase<<10)
    const offset = (a & 16383) | (row << 15)
    let x: u32 = 0
    let lanes = i32x4(0,1,2,3)
    let color = splat(0)
    if (reuse) {
      const shift = splat(offset)
      for (; x+16<=prefix; x+=16) {
        const ptr = cache+x*4
        v128.store(at,cached(ptr,shift))
        v128.store(at+16,cached(ptr+16,shift))
        v128.store(at+32,cached(ptr+32,shift))
        color = cached(ptr+48,shift)
        v128.store(at+48,color)
        at += 64
      }
      for (; x+4<=prefix; x+=4) {
        color = cached(cache+x*4,shift)
        v128.store(at,color)
        at += 16
      }
    } else {
      for (; x+4<=prefix; x+=4) {
        const u = lanes
        lanes = i32x4.add(lanes,splat(4))
        const dx = i32x4.sub(u,splat(cx)), sx = i32x4.sub(u,splat(260))
        const i = i32x4.shr_u(i32x4.add(i32x4.mul(dx,dx),splat(a)),9)
        const k = i32x4.shr_u(i32x4.add(i32x4.mul(sx,sx),splat(b)),8)
        const j = i32x4.sub(i32x4.shr_u(i32x4.mul(k,splat(2731)),13),splat(phase))
        const l = rings(i), r = rings(j)
        const glow = i32x4.min_s(splat(8),i32x4.add(i32x4.add(l,l),r))
        color = i32x4.add(splat(-15987445),i32x4.mul(glow,splat(859671)))
        v128.store(at,color)
        at += 16
      }
    }
    if (w>1024) {
      const word = i32x4.extract_lane(color,3), repeat = splat(word)
      for (; x+16<=w; x+=16) {
        v128.store(at,repeat)
        v128.store(at+16,repeat)
        v128.store(at+32,repeat)
        v128.store(at+48,repeat)
        at += 64
      }
      for (; x+4<=w; x+=4) {
        v128.store(at,repeat)
        at += 16
      }
      for (; x<w; x++) {
        store<i32>(at,word)
        at += 4
      }
    }
    for (; x<w; x++) {
      const l = ring((square(clamp(x)-cx)+a)/512)
      const r = ring((square(clamp(x)-260)+b)/768 - phase)
      store<i32>(at,-15987445+min(8,l+l+r)*859671)
      at += 4
    }
  }
}

export function frame(at: usize, w: u32, h: u32, x0: i64, y0: i64, t: i64): i32 {
  if (<u64>w*h > 384000) return -1
  if (!w || !h) return 0
  const cx = clamp(x0), cy = clamp(y0), phase = clamp(t)
  if (w >= 4 && h >= 8) {
    const cache = at+(h-1)*w*4
    let lanes = i32x4(0,1,2,3)
    for (let x: u32=0; x+4<=min<u32>(w,1024); x+=4) {
      const u = lanes
      lanes = i32x4.add(lanes,splat(4))
      const dx = i32x4.sub(u,splat(cx)), sx = i32x4.sub(u,splat(260))
      const low = v128.and(i32x4.add(i32x4.mul(dx,dx),splat(2048)),splat(16383))
      const v = i32x4.mul(sx,sx)
      const q = i32x4.shr_u(i32x4.mul(i32x4.shr_u(v,8),splat(2731)),13)
      const high = i32x4.add(i32x4.add(v,i32x4.shl(q,8)),splat(4096))
      v128.store(cache+x*4,v128.or(low,i32x4.shl(high,15)))
    }
    rows(at,w,0,h,cx,cy,phase,cache,true)
  } else {
    rows(at,w,0,h,cx,cy,phase,0,false)
  }
  return 0
}
