(module
  (type (;0;) (func (result i64)))
  (type (;1;) (func (param i64) (result i64)))
  (type (;2;) (func (param i64 i64) (result i64)))
  (type (;3;) (func (param i64 i64 i64 i64 i64) (result i64)))
  (type (;4;) (func (param i64 i64 i64 i64 i64 i64) (result i64)))
  (func (;0;) (type 1) (param i64) (result i64)
    (local i64 i64 i64 i64 i64)
    i32.const 0
    i64.load offset=65616
    i64.const 0
    i64.ne
    if  ;; label = @1
      i64.const 0
      local.tee 1
      i64.const 65536
      i64.ge_u
      if  ;; label = @2
        unreachable
      end
      local.get 1
      i32.wrap_i64
      i64.load8_u offset=80
      i64.const 10
      i64.ne
      if  ;; label = @2
        i64.const 1
        i64.const 13
        call 5
        drop
      end
    end
    local.get 0
    local.set 4
    i64.const 0
    local.set 1
    i32.const 0
    local.get 1
    i64.store offset=65616
    local.get 0
    local.tee 1
    i64.const 1
    i64.sub
    local.tee 3
    local.get 1
    i64.gt_s
    if  ;; label = @1
      unreachable
    end
    local.get 3
    local.tee 1
    i64.const 65536
    i64.ge_u
    if  ;; label = @1
      unreachable
    end
    local.get 1
    i32.wrap_i64
    i64.load8_u offset=80
    i64.const 13
    i64.eq
    if  ;; label = @1
      i64.const 1
      local.set 1
      i32.const 0
      local.get 1
      i64.store offset=65616
      local.get 0
      local.tee 1
      i64.const 1
      i64.sub
      local.tee 3
      local.get 1
      i64.gt_s
      if  ;; label = @2
        unreachable
      end
      local.get 3
      local.set 4
    end
    i64.const 80
    i64.const 65536
    i64.const 0
    local.get 4
    i64.const 13
    i64.const 10
    call 6
    local.set 5
    i64.const 1
    i64.const 80
    i64.const 65536
    i64.const 0
    local.get 5
    call 4
    drop
    i64.const 0)
  (func (;1;) (type 0) (result i64)
    (local i64 i64 i64 i64 i64)
    i64.const 0
    i64.const 80
    i64.const 65536
    i64.const 0
    i64.const 65536
    call 3
    local.tee 0
    i64.const 0
    i64.lt_s
    if  ;; label = @1
      unreachable
    end
    local.get 0
    local.set 3
    block  ;; label = @1
      loop  ;; label = @2
        local.get 3
        i64.const 0
        i64.gt_s
        i32.eqz
        br_if 1 (;@1;)
        local.get 3
        call 0
        local.set 4
        local.get 4
        i64.const 0
        i64.ne
        if  ;; label = @3
          local.get 4
          return
        end
        i64.const 0
        i64.const 80
        i64.const 65536
        i64.const 0
        i64.const 65536
        call 3
        local.tee 0
        i64.const 0
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 0
        local.set 3
        br 0 (;@2;)
      end
    end
    i32.const 0
    i64.load offset=65616
    i64.const 0
    i64.ne
    if  ;; label = @1
      i64.const 1
      i64.const 13
      call 5
      drop
    end
    i64.const 0)
  (func (;2;) (type 2) (param i64 i64) (result i64)
    (local i64)
    global.get 5
    if  ;; label = @1
      unreachable
    end
    local.get 0
    i64.const 65536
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
    i32.const 1
    global.set 5
    global.get 0
    i64.eqz
    if  ;; label = @1
      i32.const 65624
      i32.const 0
      i32.const 2048
      memory.init 0
      data.drop 0
    end
    global.get 4
    i64.extend_i32_u
    global.set 0
    global.get 0
    global.set 2
    local.get 1
    global.set 3
    local.get 0
    i64.eqz
    if (result i64)  ;; label = @1
      call 1
    else
      local.get 0
      call 0
    end
    local.tee 2
    i64.const 255
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    local.get 2
    i64.eqz
    if  ;; label = @1
      global.get 1
      i64.eqz
      i32.eqz
      if  ;; label = @2
        unreachable
      end
      local.get 0
      i64.eqz
      global.set 5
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
  (func (;3;) (type 3) (param i64 i64 i64 i64 i64) (result i64)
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
  (func (;4;) (type 3) (param i64 i64 i64 i64 i64) (result i64)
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
  (func (;5;) (type 2) (param i64 i64) (result i64)
    local.get 0
    i64.const 1
    i64.ne
    local.get 1
    i64.const 255
    i64.gt_u
    i32.or
    global.get 3
    i64.eqz
    i32.or
    if  ;; label = @1
      unreachable
    end
    global.get 2
    i32.wrap_i64
    local.get 1
    i32.wrap_i64
    i32.store8
    global.get 2
    i64.const 1
    i64.add
    global.set 2
    global.get 3
    i64.const 1
    i64.sub
    global.set 3
    i64.const 0)
  (func (;6;) (type 4) (param i64 i64 i64 i64 i64 i64) (result i64)
    (local i32 i32 i32 i32 i32 i32 i32 i32 i32 v128 v128 v128 v128)
    local.get 2
    local.get 1
    i64.gt_u
    local.get 3
    local.get 1
    local.get 2
    i64.sub
    i64.gt_u
    i32.or
    if  ;; label = @1
      unreachable
    end
    local.get 0
    local.get 2
    i64.add
    i32.wrap_i64
    local.set 6
    local.get 4
    local.get 5
    i64.or
    i64.const 255
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    local.get 6
    local.set 8
    local.get 6
    local.get 3
    i32.wrap_i64
    i32.add
    local.set 9
    global.get 4
    i32.const 2048
    i32.sub
    local.set 11
    local.get 4
    i32.wrap_i64
    i8x16.splat
    local.set 15
    local.get 5
    i32.wrap_i64
    i8x16.splat
    local.set 16
    block  ;; label = @1
      loop  ;; label = @2
        local.get 9
        local.get 6
        i32.sub
        i32.const 65
        i32.lt_u
        br_if 1 (;@1;)
        local.get 6
        v128.load align=1
        local.get 15
        i8x16.eq
        local.get 6
        v128.load offset=1 align=1
        local.get 16
        i8x16.eq
        v128.and
        local.get 6
        v128.load offset=16 align=1
        local.get 15
        i8x16.eq
        local.get 6
        v128.load offset=17 align=1
        local.get 16
        i8x16.eq
        v128.and
        v128.or
        local.get 6
        v128.load offset=32 align=1
        local.get 15
        i8x16.eq
        local.get 6
        v128.load offset=33 align=1
        local.get 16
        i8x16.eq
        v128.and
        v128.or
        local.get 6
        v128.load offset=48 align=1
        local.get 15
        i8x16.eq
        local.get 6
        v128.load offset=49 align=1
        local.get 16
        i8x16.eq
        v128.and
        v128.or
        v128.any_true
        br_if 1 (;@1;)
        local.get 6
        i32.const 64
        i32.add
        local.set 6
        br 0 (;@2;)
      end
    end
    local.get 6
    local.set 7
    block  ;; label = @1
      loop  ;; label = @2
        local.get 9
        local.get 6
        i32.sub
        i32.const 16
        i32.le_u
        br_if 1 (;@1;)
        local.get 6
        v128.load align=1
        local.tee 17
        local.get 15
        i8x16.eq
        local.get 6
        v128.load offset=1 align=1
        local.get 16
        i8x16.eq
        v128.and
        i8x16.bitmask
        local.tee 12
        if  ;; label = @3
          local.get 12
          i32.const 255
          i32.and
          local.set 13
          local.get 12
          i32.const 8
          i32.shr_u
          local.set 14
          local.get 17
          local.get 11
          local.get 14
          i32.const 3
          i32.shl
          i32.add
          local.get 11
          local.get 13
          i32.const 3
          i32.shl
          i32.add
          v128.load64_zero
          v128.load64_lane 1
          v128.const i32x4 0x00000000 0x00000000 0x08080808 0x08080808
          i8x16.add
          i8x16.swizzle
          local.set 18
          local.get 7
          local.get 18
          v128.store64_lane align=1 0
          local.get 7
          i32.const 8
          i32.add
          local.get 13
          i32.popcnt
          i32.sub
          local.tee 7
          local.get 18
          v128.store64_lane align=1 1
          local.get 7
          i32.const 8
          i32.add
          local.get 14
          i32.popcnt
          i32.sub
          local.set 7
        else
          local.get 7
          local.get 6
          i32.ne
          if  ;; label = @4
            local.get 7
            local.get 17
            v128.store align=1
          end
          local.get 7
          i32.const 16
          i32.add
          local.set 7
        end
        local.get 6
        i32.const 16
        i32.add
        local.set 6
        br 0 (;@2;)
      end
    end
    block  ;; label = @1
      loop  ;; label = @2
        local.get 6
        local.get 9
        i32.ge_u
        br_if 1 (;@1;)
        local.get 6
        i32.load8_u
        local.set 10
        local.get 6
        i32.const 1
        i32.add
        local.set 6
        local.get 10
        local.get 4
        i32.wrap_i64
        i32.eq
        local.get 6
        local.get 9
        i32.lt_u
        i32.and
        if  ;; label = @3
          local.get 6
          i32.load8_u
          local.get 5
          i32.wrap_i64
          i32.eq
          br_if 1 (;@2;)
        end
        local.get 7
        local.get 10
        i32.store8
        local.get 7
        i32.const 1
        i32.add
        local.set 7
        br 0 (;@2;)
      end
    end
    local.get 7
    local.get 9
    i32.ne
    if  ;; label = @1
      local.get 7
      i32.const 0
      local.get 9
      local.get 7
      i32.sub
      memory.fill
    end
    local.get 7
    local.get 8
    i32.sub
    i64.extend_i32_u)
  (memory (;0;) 1 32767)
  (global (;0;) (mut i64) (i64.const 0))
  (global (;1;) (mut i64) (i64.const 0))
  (global (;2;) (mut i64) (i64.const 0))
  (global (;3;) (mut i64) (i64.const 0))
  (global (;4;) i32 (i32.const 67672))
  (global (;5;) (mut i32) (i32.const 0))
  (global (;6;) i32 (i32.const 80))
  (global (;7;) i32 (i32.const 65536))
  (export "memory" (memory 0))
  (export "inputOffset" (global 6))
  (export "inputCapacity" (global 7))
  (export "outputOffset" (global 4))
  (export "step" (func 2))
  (data (;0;) "\00\01\02\03\04\05\06\07\01\02\03\04\05\06\07\00\00\02\03\04\05\06\07\00\02\03\04\05\06\07\00\00\00\01\03\04\05\06\07\00\01\03\04\05\06\07\00\00\00\03\04\05\06\07\00\00\03\04\05\06\07\00\00\00\00\01\02\04\05\06\07\00\01\02\04\05\06\07\00\00\00\02\04\05\06\07\00\00\02\04\05\06\07\00\00\00\00\01\04\05\06\07\00\00\01\04\05\06\07\00\00\00\00\04\05\06\07\00\00\00\04\05\06\07\00\00\00\00\00\01\02\03\05\06\07\00\01\02\03\05\06\07\00\00\00\02\03\05\06\07\00\00\02\03\05\06\07\00\00\00\00\01\03\05\06\07\00\00\01\03\05\06\07\00\00\00\00\03\05\06\07\00\00\00\03\05\06\07\00\00\00\00\00\01\02\05\06\07\00\00\01\02\05\06\07\00\00\00\00\02\05\06\07\00\00\00\02\05\06\07\00\00\00\00\00\01\05\06\07\00\00\00\01\05\06\07\00\00\00\00\00\05\06\07\00\00\00\00\05\06\07\00\00\00\00\00\00\01\02\03\04\06\07\00\01\02\03\04\06\07\00\00\00\02\03\04\06\07\00\00\02\03\04\06\07\00\00\00\00\01\03\04\06\07\00\00\01\03\04\06\07\00\00\00\00\03\04\06\07\00\00\00\03\04\06\07\00\00\00\00\00\01\02\04\06\07\00\00\01\02\04\06\07\00\00\00\00\02\04\06\07\00\00\00\02\04\06\07\00\00\00\00\00\01\04\06\07\00\00\00\01\04\06\07\00\00\00\00\00\04\06\07\00\00\00\00\04\06\07\00\00\00\00\00\00\01\02\03\06\07\00\00\01\02\03\06\07\00\00\00\00\02\03\06\07\00\00\00\02\03\06\07\00\00\00\00\00\01\03\06\07\00\00\00\01\03\06\07\00\00\00\00\00\03\06\07\00\00\00\00\03\06\07\00\00\00\00\00\00\01\02\06\07\00\00\00\01\02\06\07\00\00\00\00\00\02\06\07\00\00\00\00\02\06\07\00\00\00\00\00\00\01\06\07\00\00\00\00\01\06\07\00\00\00\00\00\00\06\07\00\00\00\00\00\06\07\00\00\00\00\00\00\00\01\02\03\04\05\07\00\01\02\03\04\05\07\00\00\00\02\03\04\05\07\00\00\02\03\04\05\07\00\00\00\00\01\03\04\05\07\00\00\01\03\04\05\07\00\00\00\00\03\04\05\07\00\00\00\03\04\05\07\00\00\00\00\00\01\02\04\05\07\00\00\01\02\04\05\07\00\00\00\00\02\04\05\07\00\00\00\02\04\05\07\00\00\00\00\00\01\04\05\07\00\00\00\01\04\05\07\00\00\00\00\00\04\05\07\00\00\00\00\04\05\07\00\00\00\00\00\00\01\02\03\05\07\00\00\01\02\03\05\07\00\00\00\00\02\03\05\07\00\00\00\02\03\05\07\00\00\00\00\00\01\03\05\07\00\00\00\01\03\05\07\00\00\00\00\00\03\05\07\00\00\00\00\03\05\07\00\00\00\00\00\00\01\02\05\07\00\00\00\01\02\05\07\00\00\00\00\00\02\05\07\00\00\00\00\02\05\07\00\00\00\00\00\00\01\05\07\00\00\00\00\01\05\07\00\00\00\00\00\00\05\07\00\00\00\00\00\05\07\00\00\00\00\00\00\00\01\02\03\04\07\00\00\01\02\03\04\07\00\00\00\00\02\03\04\07\00\00\00\02\03\04\07\00\00\00\00\00\01\03\04\07\00\00\00\01\03\04\07\00\00\00\00\00\03\04\07\00\00\00\00\03\04\07\00\00\00\00\00\00\01\02\04\07\00\00\00\01\02\04\07\00\00\00\00\00\02\04\07\00\00\00\00\02\04\07\00\00\00\00\00\00\01\04\07\00\00\00\00\01\04\07\00\00\00\00\00\00\04\07\00\00\00\00\00\04\07\00\00\00\00\00\00\00\01\02\03\07\00\00\00\01\02\03\07\00\00\00\00\00\02\03\07\00\00\00\00\02\03\07\00\00\00\00\00\00\01\03\07\00\00\00\00\01\03\07\00\00\00\00\00\00\03\07\00\00\00\00\00\03\07\00\00\00\00\00\00\00\01\02\07\00\00\00\00\01\02\07\00\00\00\00\00\00\02\07\00\00\00\00\00\02\07\00\00\00\00\00\00\00\01\07\00\00\00\00\00\01\07\00\00\00\00\00\00\00\07\00\00\00\00\00\00\07\00\00\00\00\00\00\00\00\01\02\03\04\05\06\00\01\02\03\04\05\06\00\00\00\02\03\04\05\06\00\00\02\03\04\05\06\00\00\00\00\01\03\04\05\06\00\00\01\03\04\05\06\00\00\00\00\03\04\05\06\00\00\00\03\04\05\06\00\00\00\00\00\01\02\04\05\06\00\00\01\02\04\05\06\00\00\00\00\02\04\05\06\00\00\00\02\04\05\06\00\00\00\00\00\01\04\05\06\00\00\00\01\04\05\06\00\00\00\00\00\04\05\06\00\00\00\00\04\05\06\00\00\00\00\00\00\01\02\03\05\06\00\00\01\02\03\05\06\00\00\00\00\02\03\05\06\00\00\00\02\03\05\06\00\00\00\00\00\01\03\05\06\00\00\00\01\03\05\06\00\00\00\00\00\03\05\06\00\00\00\00\03\05\06\00\00\00\00\00\00\01\02\05\06\00\00\00\01\02\05\06\00\00\00\00\00\02\05\06\00\00\00\00\02\05\06\00\00\00\00\00\00\01\05\06\00\00\00\00\01\05\06\00\00\00\00\00\00\05\06\00\00\00\00\00\05\06\00\00\00\00\00\00\00\01\02\03\04\06\00\00\01\02\03\04\06\00\00\00\00\02\03\04\06\00\00\00\02\03\04\06\00\00\00\00\00\01\03\04\06\00\00\00\01\03\04\06\00\00\00\00\00\03\04\06\00\00\00\00\03\04\06\00\00\00\00\00\00\01\02\04\06\00\00\00\01\02\04\06\00\00\00\00\00\02\04\06\00\00\00\00\02\04\06\00\00\00\00\00\00\01\04\06\00\00\00\00\01\04\06\00\00\00\00\00\00\04\06\00\00\00\00\00\04\06\00\00\00\00\00\00\00\01\02\03\06\00\00\00\01\02\03\06\00\00\00\00\00\02\03\06\00\00\00\00\02\03\06\00\00\00\00\00\00\01\03\06\00\00\00\00\01\03\06\00\00\00\00\00\00\03\06\00\00\00\00\00\03\06\00\00\00\00\00\00\00\01\02\06\00\00\00\00\01\02\06\00\00\00\00\00\00\02\06\00\00\00\00\00\02\06\00\00\00\00\00\00\00\01\06\00\00\00\00\00\01\06\00\00\00\00\00\00\00\06\00\00\00\00\00\00\06\00\00\00\00\00\00\00\00\01\02\03\04\05\00\00\01\02\03\04\05\00\00\00\00\02\03\04\05\00\00\00\02\03\04\05\00\00\00\00\00\01\03\04\05\00\00\00\01\03\04\05\00\00\00\00\00\03\04\05\00\00\00\00\03\04\05\00\00\00\00\00\00\01\02\04\05\00\00\00\01\02\04\05\00\00\00\00\00\02\04\05\00\00\00\00\02\04\05\00\00\00\00\00\00\01\04\05\00\00\00\00\01\04\05\00\00\00\00\00\00\04\05\00\00\00\00\00\04\05\00\00\00\00\00\00\00\01\02\03\05\00\00\00\01\02\03\05\00\00\00\00\00\02\03\05\00\00\00\00\02\03\05\00\00\00\00\00\00\01\03\05\00\00\00\00\01\03\05\00\00\00\00\00\00\03\05\00\00\00\00\00\03\05\00\00\00\00\00\00\00\01\02\05\00\00\00\00\01\02\05\00\00\00\00\00\00\02\05\00\00\00\00\00\02\05\00\00\00\00\00\00\00\01\05\00\00\00\00\00\01\05\00\00\00\00\00\00\00\05\00\00\00\00\00\00\05\00\00\00\00\00\00\00\00\01\02\03\04\00\00\00\01\02\03\04\00\00\00\00\00\02\03\04\00\00\00\00\02\03\04\00\00\00\00\00\00\01\03\04\00\00\00\00\01\03\04\00\00\00\00\00\00\03\04\00\00\00\00\00\03\04\00\00\00\00\00\00\00\01\02\04\00\00\00\00\01\02\04\00\00\00\00\00\00\02\04\00\00\00\00\00\02\04\00\00\00\00\00\00\00\01\04\00\00\00\00\00\01\04\00\00\00\00\00\00\00\04\00\00\00\00\00\00\04\00\00\00\00\00\00\00\00\01\02\03\00\00\00\00\01\02\03\00\00\00\00\00\00\02\03\00\00\00\00\00\02\03\00\00\00\00\00\00\00\01\03\00\00\00\00\00\01\03\00\00\00\00\00\00\00\03\00\00\00\00\00\00\03\00\00\00\00\00\00\00\00\01\02\00\00\00\00\00\01\02\00\00\00\00\00\00\00\02\00\00\00\00\00\00\02\00\00\00\00\00\00\00\00\01\00\00\00\00\00\00\01\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00\00"))
