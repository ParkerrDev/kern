export function clip(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    store<u8>(p+i,min<u8>(100,load<u8>(p+i)))
  }
}
export function lower(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    store<u8>(p+i,min<u8>(load<u8>(p+2*i),load<u8>(p+2*i+1)))
  }
}
export function middle(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+3*i
    const a = load<u8>(x), b = load<u8>(x+1), c = load<u8>(x+2)
    store<u8>(p+i,max<u8>(min<u8>(a,b),min<u8>(max<u8>(a,b),c)))
  }
}
export function ascending(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+3*i
    const a = load<u8>(x), b = load<u8>(x+1), c = load<u8>(x+2)
    store<u8>(p+i,u8(a <= b && b <= c))
  }
}
export function choose(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+3*i
    const a = load<u8>(x), b = load<u8>(x+1), c = load<u8>(x+2)
    store<u8>(p+i,(a & c) | (b & ~c))
  }
}
export function intensity(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+3*i
    const a = load<u8>(x), b = load<u8>(x+1), c = load<u8>(x+2)
    store<u8>(p+i,u8((77*u32(a)+150*u32(b)+29*u32(c)+128)>>8))
  }
}
