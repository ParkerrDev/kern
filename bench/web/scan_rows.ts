// Compile together with count.ts.
export function rows(input: usize, output: usize, n: u32, mask: u32, width: u32, salt: u32): void {
  for (let i: u32 = 0; i < n; i++) {
    const size = width + ((i >> 4) & mask)
    const key = u8((i >> 11) + salt)
    store<u32>(output + i*4, lanes(input + (i & 15), size, key))
  }
}
