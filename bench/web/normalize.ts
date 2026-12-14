// Copy full vectors without CR. Compact individual bytes only when needed.
export function normalize(src: usize, dst: usize, size: u32, state: usize): u32 {
  if (size > 65536) unreachable()
  let pos: u32 = 0
  if (load<u8>(state) && (!size || load<u8>(src) != 10)) {
    store<u8>(dst, 13)
    pos++
  }
  const pending = size > 0 && load<u8>(src + size - 1) == 13
  store<u8>(state, u8(pending))
  const n = size - u32(pending)
  const cr = i8x16.splat(13)
  let i: u32 = 0
  while (i < n) {
    if (i + 16 <= n) {
      const block = v128.load(src + i)
      if (!i8x16.bitmask(i8x16.eq(block, cr))) {
        v128.store(dst + pos, block)
        pos += 16
        i += 16
        continue
      }
    }
    const c = load<u8>(src + i)
    i++
    if (c == 13 && i < n && load<u8>(src + i) == 10) continue
    store<u8>(dst + pos, c)
    pos++
  }
  return pos
}
