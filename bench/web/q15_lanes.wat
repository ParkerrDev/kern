;; Encode each table position as its own value. Entry zero must be zero.
(module
  (memory (export "memory") 1)
  (func (export "lookup")
    i32.const 16
    v128.const i8x16 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15
    i32.const 0
    v128.load
    i32.const 1024
    i16x8.splat
    i16x8.sub
    i32.const 16
    i16x8.splat
    i16x8.relaxed_q15mulr_s
    i8x16.relaxed_swizzle
    v128.store))
