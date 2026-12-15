export function clip(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    store<i32>(p+4*i,min<i32>(100,max<i32>(0,load<i32>(p+4*i))))
  }
}
export function lower(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    store<i32>(p+4*i,min<i32>(load<i32>(p+8*i),load<i32>(p+8*i+4)))
  }
}
@inline function channel(x:i32):i32 { return min<i32>(255,max<i32>(0,x)) }
export function middle(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+12*i
    const a = load<i32>(x), b = load<i32>(x+4), c = load<i32>(x+8)
    store<i32>(p+4*i,max<i32>(min<i32>(a,b),min<i32>(max<i32>(a,b),c)))
  }
}
export function ascending(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+12*i
    const a = load<i32>(x), b = load<i32>(x+4), c = load<i32>(x+8)
    store<i32>(p+4*i,i32(a <= b && b <= c))
  }
}
export function choose(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+12*i
    const a = load<i32>(x), b = load<i32>(x+4), c = load<i32>(x+8)
    store<i32>(p+4*i,(a & c) | (b & ~c))
  }
}
export function intensity(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+12*i
    const a = load<i32>(x), b = load<i32>(x+4), c = load<i32>(x+8)
    store<i32>(p+4*i,(77*channel(a)+150*channel(b)+29*channel(c)+128)>>8)
  }
}
export function median64(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+24*i
    const a = load<i64>(x), b = load<i64>(x+8), c = load<i64>(x+16)
    store<i64>(p+8*i,max<i64>(min<i64>(a,b),min<i64>(max<i64>(a,b),c)))
  }
}
export function choose64(p:usize,n:u32):void {
  for (let i:u32=0; i<n; ++i) {
    const x = p+24*i
    const a = load<i64>(x), b = load<i64>(x+8), c = load<i64>(x+16)
    store<i64>(p+8*i,(a & c) | (b & ~c))
  }
}
