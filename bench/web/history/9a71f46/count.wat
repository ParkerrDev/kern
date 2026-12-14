(module (func $count (param i64 i64 i64 i64 i64) (result i64)
    (local i32 i32 i32 i32 v128 v128 v128 v128 i32 v128)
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
    local.set 14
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
          local.get 14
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
        i32.const 3968
        local.get 6
        i32.const -128
        i32.and
        local.get 6
        i32.const 3968
        i32.ge_u
        select
        local.set 7
        local.get 5
        local.get 7
        i32.add
        local.set 13
        loop  ;; label = @3
          local.get 9
          local.get 5
          v128.load align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.get 5
          v128.load offset=16 align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.set 9
          local.get 10
          local.get 5
          v128.load offset=32 align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.get 5
          v128.load offset=48 align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.set 10
          local.get 11
          local.get 5
          v128.load offset=64 align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.get 5
          v128.load offset=80 align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.set 11
          local.get 12
          local.get 5
          v128.load offset=96 align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.get 5
          v128.load offset=112 align=1
          local.get 14
          i8x16.eq
          i8x16.add
          local.set 12
          local.get 5
          i32.const 128
          i32.add
          local.tee 5
          local.get 13
          i32.lt_u
          br_if 0 (;@3;)
        end
        local.get 9
        local.get 10
        i8x16.add
        local.get 11
        local.get 12
        i8x16.add
        i8x16.add
        i8x16.neg
        i16x8.extadd_pairwise_i8x16_u
        i32x4.extadd_pairwise_i16x8_u
        local.tee 9
        i32x4.extract_lane 0
        local.get 9
        i32x4.extract_lane 1
        i32.add
        local.get 9
        i32x4.extract_lane 2
        local.get 9
        i32x4.extract_lane 3
        i32.add
        i32.add
        local.get 8
        i32.add
        local.set 8
        local.get 6
        local.get 7
        i32.sub
        local.tee 6
        i32.const 256
        i32.ge_u
        br_if 0 (;@2;)
      end
    end
    local.get 6
    i32.const 64
    i32.ge_u
    if  ;; label = @1
      loop  ;; label = @2
        local.get 8
        local.get 5
        v128.load align=1
        local.get 14
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        local.get 5
        v128.load offset=16 align=1
        local.get 14
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        i32.add
        local.get 5
        v128.load offset=32 align=1
        local.get 14
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        i32.add
        local.get 5
        v128.load offset=48 align=1
        local.get 14
        i8x16.eq
        i8x16.bitmask
        i32.popcnt
        i32.add
        i32.add
        local.set 8
        local.get 5
        i32.const 64
        i32.add
        local.set 5
        local.get 6
        i32.const 64
        i32.sub
        local.tee 6
        i32.const 64
        i32.ge_u
        br_if 0 (;@2;)
      end
    end
    local.get 6
    i32.eqz
    if  ;; label = @1
      local.get 8
      i64.extend_i32_u
      return
    end
    local.get 6
    i32.const 16
    i32.ge_u
    if  ;; label = @1
      loop  ;; label = @2
        local.get 8
        local.get 5
        v128.load align=1
        local.get 14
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
        local.get 14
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
      (memory (export "memory") 18)
      (func (export "count") (param i32 i32 i32) (result i32) local.get 0 i64.extend_i32_u local.get 1 i64.extend_i32_u i64.const 0
        local.get 1 i64.extend_i32_u local.get 2 i64.extend_i32_u call $count i32.wrap_i64))
