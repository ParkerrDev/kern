(module
  (type (;0;) (func (result i64)))
  (type (;1;) (func (param i64 i64) (result i64)))
  (type (;2;) (func (param i64 i64 i64 i64 i64) (result i64)))
  (func (;0;) (type 1) (param i64 i64) (result i64)
    i64.const 80
    i64.const 262144
    local.get 0
    i64.const 64
    local.get 1
    call 5)
  (func (;1;) (type 0) (result i64)
    (local i64 i64 i64 i64 i64)
    i64.const 0
    i64.const 80
    i64.const 262144
    i64.const 0
    i64.const 262144
    call 3
    local.tee 0
    i64.const 0
    i64.lt_s
    if  ;; label = @1
      unreachable
    end
    local.get 0
    i64.const 262144
    i64.ne
    if  ;; label = @1
      i64.const 1
      return
    end
    i64.const 0
    local.set 3
    block  ;; label = @1
      loop  ;; label = @2
        local.get 3
        i64.const 4096
        i64.lt_s
        i32.eqz
        br_if 1 (;@1;)
        local.get 3
        local.tee 0
        i64.const -144115188075855872
        i64.sub
        i64.const 288230376151711743
        i64.gt_u
        if  ;; label = @3
          unreachable
        end
        local.get 0
        i64.const 64
        i64.mul
        local.set 4
        local.get 3
        local.get 4
        local.get 4
        local.tee 0
        i64.const 262144
        i64.ge_u
        if  ;; label = @3
          unreachable
        end
        local.get 0
        i32.wrap_i64
        i64.load8_u offset=80
        call 0
        local.set 1
        local.tee 0
        i64.const 4096
        i64.ge_u
        if  ;; label = @3
          unreachable
        end
        local.get 0
        i32.wrap_i64
        local.get 1
        i64.const 56
        i64.shl
        i64.const 56
        i64.shr_u
        local.get 1
        i64.ne
        if  ;; label = @3
          unreachable
        end
        local.get 1
        i64.store8 offset=262224
        local.get 3
        local.tee 0
        i64.const 1
        i64.add
        local.tee 2
        local.get 0
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 2
        local.set 3
        br 0 (;@2;)
      end
    end
    i64.const 1
    i64.const 262224
    i64.const 4096
    i64.const 0
    i64.const 4096
    call 4
    drop
    i64.const 0)
  (func (;2;) (type 1) (param i64 i64) (result i64)
    (local i64)
    global.get 0
    i64.const 0
    i64.ne
    if  ;; label = @1
      unreachable
    end
    local.get 0
    i64.const 536870912
    i64.gt_u
    local.get 1
    i64.const 536870912
    i64.gt_u
    i32.or
    if  ;; label = @1
      unreachable
    end
    global.get 4
    i64.extend_i32_u
    local.get 0
    i64.add
    local.get 1
    i64.add
    memory.size
    i64.extend_i32_u
    i64.const 16
    i64.shl
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    global.get 4
    i64.extend_i32_u
    global.set 0
    local.get 0
    global.set 1
    global.get 0
    local.get 0
    i64.add
    global.set 2
    local.get 1
    global.set 3
    call 1
    local.tee 2
    i64.const 255
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    local.get 1
    global.get 3
    i64.sub
    i64.const 0
    local.get 2
    i64.sub
    local.get 2
    i64.eqz
    select)
  (func (;3;) (type 2) (param i64 i64 i64 i64 i64) (result i64)
    local.get 3
    local.get 2
    i64.gt_u
    local.get 4
    local.get 2
    local.get 3
    i64.sub
    i64.gt_u
    i32.or
    if  ;; label = @1
      i64.const -22
      return
    end
    local.get 0
    i64.const 0
    i64.ne
    if  ;; label = @1
      i64.const -9
      return
    end
    local.get 4
    global.get 1
    local.get 4
    global.get 1
    i64.lt_u
    select
    local.set 4
    local.get 1
    local.get 3
    i64.add
    i32.wrap_i64
    global.get 0
    i32.wrap_i64
    local.get 4
    i32.wrap_i64
    memory.copy
    global.get 0
    local.get 4
    i64.add
    global.set 0
    global.get 1
    local.get 4
    i64.sub
    global.set 1
    local.get 4)
  (func (;4;) (type 2) (param i64 i64 i64 i64 i64) (result i64)
    local.get 3
    local.get 2
    i64.gt_u
    local.get 4
    local.get 2
    local.get 3
    i64.sub
    i64.gt_u
    i32.or
    local.get 0
    i64.const 1
    i64.ne
    i32.or
    local.get 4
    global.get 3
    i64.gt_u
    i32.or
    if  ;; label = @1
      unreachable
    end
    global.get 2
    i32.wrap_i64
    local.get 1
    local.get 3
    i64.add
    i32.wrap_i64
    local.get 4
    i32.wrap_i64
    memory.copy
    global.get 2
    local.get 4
    i64.add
    global.set 2
    global.get 3
    local.get 4
    i64.sub
    global.set 3
    i64.const 0)
  (func (;5;) (type 2) (param i64 i64 i64 i64 i64) (result i64)
    (local i32 i32 i32 i32 v128 v128 v128 v128 v128 i32 v128)
    local.get 2
    local.get 1
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    local.get 3
    local.get 1
    local.get 2
    i64.sub
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    local.get 0
    local.get 2
    i64.add
    i32.wrap_i64
    local.set 5
    local.get 4
    i64.const 255
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    local.get 3
    i32.wrap_i64
    local.set 6
    local.get 4
    i32.wrap_i64
    i8x16.splat
    local.set 15
    local.get 6
    i32.const 256
    i32.ge_u
    if  ;; label = @1
      local.get 6
      i32.const 512
      i32.ge_u
      if  ;; label = @2
        i32.const 0
        local.get 5
        i32.sub
        i32.const 15
        i32.and
        local.tee 7
        if  ;; label = @3
          local.get 5
          v128.load align=1
          local.get 15
          i8x16.eq
          i8x16.bitmask
          i32.const 1
          local.get 7
          i32.shl
          i32.const 1
          i32.sub
          i32.and
          i32.popcnt
          local.set 8
          local.get 5
          local.get 7
          i32.add
          local.set 5
          local.get 6
          local.get 7
          i32.sub
          local.set 6
        end
      end
      loop  ;; label = @2
        v128.const i32x4 0x00000000 0x00000000 0x00000000 0x00000000
        local.tee 9
        local.tee 10
        local.tee 11
        local.set 12
        i32.const 8064
        local.get 6
        i32.const -128
        i32.and
        local.get 6
        i32.const 8064
        i32.ge_u
        select
        local.set 7
        local.get 5
        local.get 7
        i32.add
        local.set 14
        loop  ;; label = @3
          local.get 9
          local.get 5
          v128.load align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.get 5
          v128.load offset=16 align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.set 9
          local.get 10
          local.get 5
          v128.load offset=32 align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.get 5
          v128.load offset=48 align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.set 10
          local.get 11
          local.get 5
          v128.load offset=64 align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.get 5
          v128.load offset=80 align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.set 11
          local.get 12
          local.get 5
          v128.load offset=96 align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.get 5
          v128.load offset=112 align=1
          local.get 15
          i8x16.eq
          i8x16.sub
          local.set 12
          local.get 5
          i32.const 128
          i32.add
          local.tee 5
          local.get 14
          i32.lt_u
          br_if 0 (;@3;)
        end
        local.get 9
        local.get 10
        i8x16.add
        i16x8.extadd_pairwise_i8x16_u
        local.get 11
        local.get 12
        i8x16.add
        i16x8.extadd_pairwise_i8x16_u
        i16x8.add
        i32x4.extadd_pairwise_i16x8_s
        local.get 13
        i32x4.add
        local.set 13
        local.get 6
        local.get 7
        i32.sub
        local.tee 6
        i32.const 256
        i32.ge_u
        br_if 0 (;@2;)
      end
      local.get 13
      i32x4.extract_lane 0
      local.get 13
      i32x4.extract_lane 1
      i32.add
      local.get 13
      i32x4.extract_lane 2
      local.get 13
      i32x4.extract_lane 3
      i32.add
      i32.add
      local.get 8
      i32.add
      local.set 8
    end
    local.get 6
    i32.const 64
    i32.ge_u
    if  ;; label = @1
      loop  ;; label = @2
        local.get 8
        local.get 5
        v128.load align=1
        local.get 15
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        local.get 5
        v128.load offset=16 align=1
        local.get 15
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        i32.add
        local.get 5
        v128.load offset=32 align=1
        local.get 15
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        i32.add
        local.get 5
        v128.load offset=48 align=1
        local.get 15
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        i32.add
        i32.add
        local.set 8
        local.get 6
        i32.const 64
        i32.sub
        local.tee 6
        i32.eqz
        if  ;; label = @3
          local.get 8
          i64.extend_i32_u
          return
        end
        local.get 5
        i32.const 64
        i32.add
        local.set 5
        local.get 6
        i32.const 64
        i32.ge_u
        br_if 0 (;@2;)
      end
    end
    local.get 6
    i32.const 16
    i32.ge_u
    if  ;; label = @1
      loop  ;; label = @2
        local.get 8
        local.get 5
        v128.load align=1
        local.get 15
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        i32.add
        local.set 8
        local.get 5
        i32.const 16
        i32.add
        local.set 5
        local.get 6
        i32.const 16
        i32.sub
        local.tee 6
        i32.const 16
        i32.ge_u
        br_if 0 (;@2;)
      end
    end
    local.get 3
    i64.const 16
    i64.ge_u
    if  ;; label = @1
      local.get 6
      if  ;; label = @2
        local.get 5
        local.get 6
        i32.add
        i32.const 16
        i32.sub
        v128.load align=1
        local.get 15
        i8x16.eq
        i8x16.bitmask
        i32.const 16
        local.get 6
        i32.sub
        i32.shr_u
        i32.popcnt
        local.get 8
        i32.add
        local.set 8
      end
      local.get 8
      i64.extend_i32_u
      return
    end
    block  ;; label = @1
      loop  ;; label = @2
        local.get 6
        i32.eqz
        br_if 1 (;@1;)
        local.get 5
        i32.load8_u
        local.get 4
        i32.wrap_i64
        i32.eq
        local.get 8
        i32.add
        local.set 8
        local.get 5
        i32.const 1
        i32.add
        local.set 5
        local.get 6
        i32.const 1
        i32.sub
        local.set 6
        br 0 (;@2;)
      end
    end
    local.get 8
    i64.extend_i32_u)
  (memory (;0;) 1 32767)
  (global (;0;) (mut i64) (i64.const 0))
  (global (;1;) (mut i64) (i64.const 0))
  (global (;2;) (mut i64) (i64.const 0))
  (global (;3;) (mut i64) (i64.const 0))
  (global (;4;) i32 (i32.const 266320))
  (export "memory" (memory 0))
  (export "inputOffset" (global 4))
  (export "run" (func 2)))
