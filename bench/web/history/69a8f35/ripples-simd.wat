(module
  (type (;0;) (func (param i64 i64 i64 i64 i64) (result i64)))
  (type (;1;) (func (param i32)))
  (type (;2;) (func (param i32 i32 i64 i64 i64)))
  (func (;0;) (type 0) (param i64 i64 i64 i64 i64) (result i64)
    (local i64)
    i64.const 8
    i64.const 0
    i64.const 4
    local.get 0
    i64.const 0
    local.get 0
    i64.const 0
    i64.gt_s
    select
    local.tee 0
    i64.const 1023
    local.tee 5
    local.get 0
    local.get 5
    i64.lt_s
    select
    local.tee 0
    local.get 2
    i64.const 0
    local.get 2
    i64.const 0
    i64.gt_s
    select
    local.tee 2
    local.get 5
    local.get 2
    local.get 5
    i64.lt_s
    select
    i64.sub
    local.tee 2
    local.get 2
    i64.mul
    local.get 1
    i64.const 0
    local.get 1
    i64.const 0
    i64.gt_s
    select
    local.tee 1
    local.get 5
    local.get 1
    local.get 5
    i64.lt_s
    select
    local.tee 1
    local.get 3
    i64.const 0
    local.get 3
    i64.const 0
    i64.gt_s
    select
    local.tee 2
    local.get 5
    local.get 2
    local.get 5
    i64.lt_s
    select
    i64.sub
    local.tee 2
    local.get 2
    i64.mul
    i64.add
    i64.const 9
    i64.shr_u
    local.get 4
    i64.const 0
    local.get 4
    i64.const 0
    i64.gt_s
    select
    local.tee 2
    local.get 5
    local.get 2
    local.get 5
    i64.lt_s
    select
    local.tee 2
    i64.add
    i64.const 31
    i64.and
    local.tee 3
    i64.const 32
    local.get 3
    i64.sub
    local.tee 4
    local.get 3
    local.get 4
    i64.lt_s
    select
    i64.sub
    local.tee 3
    i64.const 0
    local.get 3
    i64.gt_s
    select
    i64.const 2
    i64.mul
    i64.const 0
    i64.const 4
    local.get 0
    i64.const 260
    i64.sub
    local.tee 0
    local.get 0
    i64.mul
    local.get 1
    i64.const 175
    i64.sub
    local.tee 0
    local.get 0
    i64.mul
    i64.add
    i64.const 699051
    i64.mul
    i64.const 29
    i64.shr_u
    local.get 2
    i64.sub
    i64.const 31
    i64.and
    local.tee 0
    i64.const 32
    local.get 0
    i64.sub
    local.tee 1
    local.get 0
    local.get 1
    i64.lt_s
    select
    i64.sub
    local.tee 0
    i64.const 0
    local.get 0
    i64.gt_s
    select
    i64.add
    local.tee 0
    i64.const 8
    local.get 0
    i64.lt_s
    select
    i64.const 859671
    i64.mul
    i64.const 4278979851
    i64.add)
  (func (;1;) (type 1) (param i32)
    (local i32 i32 v128 v128 v128 v128 v128 v128)
    local.get 0
    i32.eqz
    if  ;; label = @1
      return
    end
    local.get 0
    memory.size
    i32.const 13
    i32.shl
    i32.const 5
    i32.div_u
    i32.gt_u
    if  ;; label = @1
      unreachable
    end
    block  ;; label = @1
      loop  ;; label = @2
        local.get 0
        i32.const 2
        i32.lt_u
        br_if 1 (;@1;)
        local.get 1
        local.get 1
        v128.load64_splat
        v128.load64_lane offset=40 1
        local.set 3
        local.get 1
        local.get 1
        v128.load64_splat offset=8
        v128.load64_lane offset=48 1
        local.set 4
        local.get 1
        local.get 1
        v128.load64_splat offset=16
        v128.load64_lane offset=56 1
        local.set 5
        local.get 1
        local.get 1
        v128.load64_splat offset=24
        v128.load64_lane offset=64 1
        local.set 6
        local.get 1
        local.get 1
        v128.load64_splat offset=32
        v128.load64_lane offset=72 1
        local.set 7
        local.get 2
        i64.const 8
        i64x2.splat
        i64.const 0
        i64x2.splat
        i64.const 4
        i64x2.splat
        local.get 3
        i64.const 0
        i64x2.splat
        local.get 3
        i64.const 0
        i64x2.splat
        i64x2.gt_s
        v128.bitselect
        local.tee 3
        i64.const 1023
        i64x2.splat
        local.tee 8
        local.get 3
        local.get 8
        i64x2.lt_s
        v128.bitselect
        local.tee 3
        local.get 5
        i64.const 0
        i64x2.splat
        local.get 5
        i64.const 0
        i64x2.splat
        i64x2.gt_s
        v128.bitselect
        local.tee 5
        local.get 8
        local.get 5
        local.get 8
        i64x2.lt_s
        v128.bitselect
        i64x2.sub
        local.tee 5
        local.get 5
        i64x2.mul
        local.get 4
        i64.const 0
        i64x2.splat
        local.get 4
        i64.const 0
        i64x2.splat
        i64x2.gt_s
        v128.bitselect
        local.tee 4
        local.get 8
        local.get 4
        local.get 8
        i64x2.lt_s
        v128.bitselect
        local.tee 4
        local.get 6
        i64.const 0
        i64x2.splat
        local.get 6
        i64.const 0
        i64x2.splat
        i64x2.gt_s
        v128.bitselect
        local.tee 5
        local.get 8
        local.get 5
        local.get 8
        i64x2.lt_s
        v128.bitselect
        i64x2.sub
        local.tee 5
        local.get 5
        i64x2.mul
        i64x2.add
        i32.const 9
        i64x2.shr_u
        local.get 7
        i64.const 0
        i64x2.splat
        local.get 7
        i64.const 0
        i64x2.splat
        i64x2.gt_s
        v128.bitselect
        local.tee 5
        local.get 8
        local.get 5
        local.get 8
        i64x2.lt_s
        v128.bitselect
        local.tee 5
        i64x2.add
        i64.const 31
        i64x2.splat
        v128.and
        local.tee 6
        i64.const 32
        i64x2.splat
        local.get 6
        i64x2.sub
        local.tee 7
        local.get 6
        local.get 7
        i64x2.lt_s
        v128.bitselect
        i64x2.sub
        local.tee 6
        i64.const 0
        i64x2.splat
        local.get 6
        i64x2.gt_s
        v128.bitselect
        i64.const 2
        i64x2.splat
        i64x2.mul
        i64.const 0
        i64x2.splat
        i64.const 4
        i64x2.splat
        local.get 3
        i64.const 260
        i64x2.splat
        i64x2.sub
        local.tee 3
        local.get 3
        i64x2.mul
        local.get 4
        i64.const 175
        i64x2.splat
        i64x2.sub
        local.tee 3
        local.get 3
        i64x2.mul
        i64x2.add
        i64.const 699051
        i64x2.splat
        i64x2.mul
        i32.const 29
        i64x2.shr_u
        local.get 5
        i64x2.sub
        i64.const 31
        i64x2.splat
        v128.and
        local.tee 3
        i64.const 32
        i64x2.splat
        local.get 3
        i64x2.sub
        local.tee 4
        local.get 3
        local.get 4
        i64x2.lt_s
        v128.bitselect
        i64x2.sub
        local.tee 3
        i64.const 0
        i64x2.splat
        local.get 3
        i64x2.gt_s
        v128.bitselect
        i64x2.add
        local.tee 3
        i64.const 8
        i64x2.splat
        local.get 3
        i64x2.lt_s
        v128.bitselect
        i64.const 859671
        i64x2.splat
        i64x2.mul
        i64.const 4278979851
        i64x2.splat
        i64x2.add
        v128.store align=8
        local.get 1
        i32.const 80
        i32.add
        local.set 1
        local.get 2
        i32.const 16
        i32.add
        local.set 2
        local.get 0
        i32.const 2
        i32.sub
        local.set 0
        br 0 (;@2;)
      end
    end
    local.get 0
    i32.eqz
    if  ;; label = @1
      return
    end
    loop  ;; label = @1
      local.get 2
      local.get 1
      i64.load
      local.get 1
      i64.load offset=8
      local.get 1
      i64.load offset=16
      local.get 1
      i64.load offset=24
      local.get 1
      i64.load offset=32
      call 0
      i64.store
      local.get 1
      i32.const 40
      i32.add
      local.set 1
      local.get 2
      i32.const 8
      i32.add
      local.set 2
      local.get 0
      i32.const 1
      i32.sub
      local.tee 0
      br_if 0 (;@1;)
    end)
  (func (;2;) (type 2) (param i32 i32 i64 i64 i64)
    (local i32 i32 i32)
    local.get 0
    i32.eqz
    local.get 1
    i32.eqz
    i32.or
    if  ;; label = @1
      return
    end
    local.get 0
    i64.extend_i32_u
    local.get 1
    i64.extend_i32_u
    i64.mul
    memory.size
    i64.extend_i32_u
    i64.const 14
    i64.shl
    i64.gt_u
    if  ;; label = @1
      unreachable
    end
    loop  ;; label = @1
      i32.const 0
      local.set 5
      loop  ;; label = @2
        local.get 7
        local.get 5
        i64.extend_i32_u
        local.get 6
        i64.extend_i32_u
        local.get 2
        local.get 3
        local.get 4
        call 0
        i64.store32
        local.get 7
        i32.const 4
        i32.add
        local.set 7
        local.get 5
        i32.const 1
        i32.add
        local.tee 5
        local.get 0
        i32.lt_u
        br_if 0 (;@2;)
      end
      local.get 6
      i32.const 1
      i32.add
      local.tee 6
      local.get 1
      i32.lt_u
      br_if 0 (;@1;)
    end)
  (memory (;0;) 1 32767)
  (export "main" (func 0))
  (export "memory" (memory 0))
  (export "map" (func 1))
  (export "render" (func 2)))
