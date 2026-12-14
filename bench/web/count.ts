export function count(ptr: usize, n: u32, key: u8): u32 {
  let hits: u32 = 0
  for (let i: u32 = 0; i < n; i++) hits += u32(load<u8>(ptr + i) == key)
  return hits
}

export function lanes(ptr: usize, n: u32, key: u8): u32 {
  let hits: u32 = 0
  const value = i8x16.splat(key)
  while (n >= 16) {
    hits += popcnt(i8x16.bitmask(i8x16.eq(v128.load(ptr), value)))
    ptr += 16
    n -= 16
  }
  for (let i: u32 = 0; i < n; i++) hits += u32(load<u8>(ptr + i) == key)
  return hits
}
