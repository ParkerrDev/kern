const values = memory.data(512, 8)
let cursor: usize = 0
let total: i64 = 0

export function push(x: i64): i64 {
  if (x < 0 || x > 65535) return -1
  const address = values + cursor * 8
  total = total - load<i64>(address) + x
  store<i64>(address, x)
  cursor = (cursor + 1) % 64
  return total
}

export function recent(age: i64): i64 {
  if (age < 0 || age >= 64) return -1
  return load<i64>(values + (cursor + 63 - usize(age)) % 64 * 8)
}

export function reset(): i64 {
  memory.fill(values, 0, 512)
  cursor = 0
  total = 0
  return 0
}
