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
    i64.const 8
    i64.shr_u
    i64.const 2731
    i64.mul
    i64.const 13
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
        i32.const 8
        i64x2.shr_u
        i64.const 2731
        i64x2.splat
        i64x2.mul
        i32.const 13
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
    (local i32 i32 i32 i32 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 v128 i32 i32 i32 i32 i32)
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
    local.get 0
    i32.const -4
    i32.and
    i32.const 1024
    local.get 0
    i32.const 1024
    i32.lt_u
    select
    i32.const 0
    local.get 2
    i32.wrap_i64
    i64.extend_i32_s
    local.get 2
    i64.eq
    select
    i32.const 0
    local.get 3
    i32.wrap_i64
    i64.extend_i32_s
    local.get 3
    i64.eq
    select
    i32.const 0
    local.get 4
    i32.wrap_i64
    i64.extend_i32_s
    local.get 4
    i64.eq
    select
    local.set 8
    local.get 2
    i32.wrap_i64
    i32x4.splat
    local.set 11
    local.get 3
    i32.wrap_i64
    i32x4.splat
    local.set 12
    local.get 4
    i32.wrap_i64
    i32x4.splat
    local.set 13
    i32.const 8
    i32x4.splat
    local.set 14
    i32.const 0
    i32x4.splat
    local.set 15
    i32.const 4
    i32x4.splat
    local.set 16
    i32.const 1023
    i32x4.splat
    local.set 19
    local.get 11
    local.get 15
    i32x4.max_s
    local.set 23
    local.get 23
    local.get 19
    i32x4.min_s
    local.set 25
    local.get 12
    local.get 15
    i32x4.max_s
    local.set 33
    local.get 33
    local.get 19
    i32x4.min_s
    local.set 35
    local.get 13
    local.get 15
    i32x4.max_s
    local.set 42
    local.get 42
    local.get 19
    i32x4.min_s
    local.set 44
    i32.const 31
    i32x4.splat
    local.set 46
    i32.const 32
    i32x4.splat
    local.set 48
    i32.const 260
    i32x4.splat
    local.set 57
    i32.const 175
    i32x4.splat
    local.set 60
    i32.const 2731
    i32x4.splat
    local.set 65
    i32.const 859671
    i32x4.splat
    local.set 80
    i32.const -15987445
    i32x4.splat
    local.set 82
    local.get 1
    i32.const 8
    i32.ge_u
    local.get 8
    i32.const 32768
    i32.le_u
    i32.and
    local.get 8
    i32.eqz
    i32.eqz
    i32.and
    if  ;; label = @1
      local.get 0
      i32.const 2
      i32.shl
      local.tee 89
      local.get 1
      i32.const 1
      i32.sub
      local.tee 88
      i32.mul
      local.tee 90
      local.tee 91
      local.get 8
      i32.const 2
      i32.shl
      i32.add
      local.set 92
      v128.const i32x4 0x03020100 0x01020304 0x00000000 0x00000000
      local.set 84
      i32.const 2031647
      i32x4.splat
      local.set 85
      i32.const 65538
      i32x4.splat
      local.set 86
      v128.const i32x4 0x00000000 0x00000001 0x00000002 0x00000003
      local.set 9
      loop  ;; label = @2
        local.get 9
        local.set 21
        local.get 21
        local.get 25
        i32x4.sub
        local.set 26
        local.get 26
        local.get 26
        i32x4.mul
        local.set 27
        local.get 21
        local.get 57
        i32x4.sub
        local.set 58
        local.get 58
        local.get 58
        i32x4.mul
        local.set 59
        local.get 91
        local.get 27
        i32.const 2048
        i32x4.splat
        i32x4.add
        i32.const 16383
        i32x4.splat
        v128.and
        local.get 59
        local.get 59
        i32.const 8
        i32x4.shr_u
        local.get 65
        i32x4.mul
        i32.const 13
        i32x4.shr_u
        i32.const 8
        i32x4.shl
        i32x4.add
        i32.const 4096
        i32x4.splat
        i32x4.add
        i32.const 15
        i32x4.shl
        v128.or
        v128.store align=4
        local.get 9
        i32.const 4
        i32x4.splat
        i32x4.add
        local.set 9
        local.get 91
        i32.const 16
        i32.add
        local.tee 91
        local.get 92
        i32.lt_u
        br_if 0 (;@2;)
      end
      loop  ;; label = @2
        local.get 6
        i32x4.splat
        local.set 10
        local.get 10
        local.get 19
        i32x4.min_s
        local.set 31
        local.get 31
        local.get 35
        i32x4.sub
        local.set 36
        local.get 36
        local.get 36
        i32x4.mul
        local.set 37
        local.get 37
        local.get 44
        i32.const 9
        i32x4.shl
        i32x4.add
        local.set 45
        local.get 31
        local.get 60
        i32x4.sub
        local.set 61
        local.get 61
        local.get 61
        i32x4.mul
        local.set 62
        local.get 62
        local.get 62
        i32.const 8
        i32x4.shr_u
        local.get 65
        i32x4.mul
        i32.const 13
        i32x4.shr_u
        i32.const 8
        i32x4.shl
        i32x4.add
        i32.const 256
        i32x4.splat
        i32x4.add
        local.get 44
        i32.const 10
        i32x4.shl
        i32x4.sub
        local.set 63
        local.get 45
        i32.const 16383
        i32x4.splat
        v128.and
        local.get 63
        i32.const 15
        i32x4.shl
        v128.or
        local.set 87
        local.get 90
        local.set 91
        local.get 92
        local.get 91
        i32.sub
        i32.const 64
        i32.ge_u
        if  ;; label = @3
          loop  ;; label = @4
            local.get 84
            local.get 91
            v128.load align=4
            local.get 87
            i32x4.add
            i32.const 9
            i32x4.shr_u
            local.get 85
            v128.and
            i8x16.swizzle
            local.get 86
            i32x4.dot_i16x8_s
            local.set 77
            local.get 14
            local.get 77
            i32x4.min_s
            local.set 79
            local.get 79
            local.get 80
            i32x4.mul
            local.set 81
            local.get 81
            local.get 82
            i32x4.add
            local.set 83
            local.get 7
            local.get 83
            v128.store align=4
            local.get 84
            local.get 91
            v128.load offset=16 align=4
            local.get 87
            i32x4.add
            i32.const 9
            i32x4.shr_u
            local.get 85
            v128.and
            i8x16.swizzle
            local.get 86
            i32x4.dot_i16x8_s
            local.set 77
            local.get 14
            local.get 77
            i32x4.min_s
            local.set 79
            local.get 79
            local.get 80
            i32x4.mul
            local.set 81
            local.get 81
            local.get 82
            i32x4.add
            local.set 83
            local.get 7
            local.get 83
            v128.store offset=16 align=4
            local.get 84
            local.get 91
            v128.load offset=32 align=4
            local.get 87
            i32x4.add
            i32.const 9
            i32x4.shr_u
            local.get 85
            v128.and
            i8x16.swizzle
            local.get 86
            i32x4.dot_i16x8_s
            local.set 77
            local.get 14
            local.get 77
            i32x4.min_s
            local.set 79
            local.get 79
            local.get 80
            i32x4.mul
            local.set 81
            local.get 81
            local.get 82
            i32x4.add
            local.set 83
            local.get 7
            local.get 83
            v128.store offset=32 align=4
            local.get 84
            local.get 91
            v128.load offset=48 align=4
            local.get 87
            i32x4.add
            i32.const 9
            i32x4.shr_u
            local.get 85
            v128.and
            i8x16.swizzle
            local.get 86
            i32x4.dot_i16x8_s
            local.set 77
            local.get 14
            local.get 77
            i32x4.min_s
            local.set 79
            local.get 79
            local.get 80
            i32x4.mul
            local.set 81
            local.get 81
            local.get 82
            i32x4.add
            local.set 83
            local.get 7
            local.get 83
            v128.store offset=48 align=4
            local.get 7
            i32.const 64
            i32.add
            local.set 7
            local.get 91
            i32.const 64
            i32.add
            local.set 91
            local.get 92
            local.get 91
            i32.sub
            i32.const 64
            i32.ge_u
            br_if 0 (;@4;)
          end
        end
        local.get 91
        local.get 92
        i32.lt_u
        if  ;; label = @3
          loop  ;; label = @4
            local.get 84
            local.get 91
            v128.load align=4
            local.get 87
            i32x4.add
            i32.const 9
            i32x4.shr_u
            local.get 85
            v128.and
            i8x16.swizzle
            local.get 86
            i32x4.dot_i16x8_s
            local.set 77
            local.get 14
            local.get 77
            i32x4.min_s
            local.set 79
            local.get 79
            local.get 80
            i32x4.mul
            local.set 81
            local.get 81
            local.get 82
            i32x4.add
            local.set 83
            local.get 7
            local.get 83
            v128.store align=4
            local.get 7
            i32.const 16
            i32.add
            local.set 7
            local.get 91
            i32.const 16
            i32.add
            local.tee 91
            local.get 92
            i32.lt_u
            br_if 0 (;@4;)
          end
        end
        local.get 8
        local.set 5
        local.get 0
        i32.const 1028
        i32.ge_u
        if  ;; label = @3
          local.get 83
          i32x4.extract_lane 3
          i32x4.splat
          local.set 9
          local.get 7
          local.get 0
          local.get 8
          i32.sub
          i32.const 2
          i32.shl
          i32.add
          local.set 5
          block  ;; label = @4
            loop  ;; label = @5
              local.get 7
              i32.const 64
              i32.add
              local.get 5
              i32.gt_u
              br_if 1 (;@4;)
              local.get 7
              local.get 9
              v128.store align=4
              local.get 7
              local.get 9
              v128.store offset=16 align=4
              local.get 7
              local.get 9
              v128.store offset=32 align=4
              local.get 7
              local.get 9
              v128.store offset=48 align=4
              local.get 7
              i32.const 64
              i32.add
              local.set 7
              br 0 (;@5;)
            end
          end
          block  ;; label = @4
            loop  ;; label = @5
              local.get 7
              i32.const 16
              i32.add
              local.get 5
              i32.ge_u
              br_if 1 (;@4;)
              local.get 7
              local.get 9
              v128.store align=4
              local.get 7
              i32.const 16
              i32.add
              local.set 7
              br 0 (;@5;)
            end
          end
          local.get 5
          i32.const 16
          i32.sub
          local.get 9
          v128.store align=4
          local.get 5
          local.set 7
          local.get 0
          local.set 5
        end
        local.get 5
        local.get 0
        i32.lt_u
        if  ;; label = @3
          loop  ;; label = @4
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
            br_if 0 (;@4;)
          end
        end
        local.get 6
        i32.const 1
        i32.add
        local.tee 6
        local.get 1
        i32.lt_u
        br_if 0 (;@2;)
      end
      return
    end
    loop  ;; label = @1
      i32.const 0
      local.set 5
      local.get 8
      if  ;; label = @2
        local.get 6
        i32x4.splat
        local.set 10
        local.get 10
        local.get 19
        i32x4.min_s
        local.set 31
        local.get 31
        local.get 35
        i32x4.sub
        local.set 36
        local.get 36
        local.get 36
        i32x4.mul
        local.set 37
        local.get 37
        local.get 44
        i32.const 9
        i32x4.shl
        i32x4.add
        local.set 45
        local.get 31
        local.get 60
        i32x4.sub
        local.set 61
        local.get 61
        local.get 61
        i32x4.mul
        local.set 62
        v128.const i32x4 0x00000000 0x00000001 0x00000002 0x00000003
        local.set 9
        loop  ;; label = @3
          local.get 9
          local.set 21
          local.get 21
          local.get 25
          i32x4.sub
          local.set 26
          local.get 26
          local.get 26
          i32x4.mul
          local.set 27
          local.get 27
          local.get 45
          i32x4.add
          local.set 38
          local.get 38
          i32.const 9
          i32x4.shr_u
          local.set 40
          local.get 40
          local.get 46
          v128.and
          local.set 47
          local.get 48
          local.get 47
          i32x4.sub
          local.set 49
          local.get 47
          local.get 49
          i32x4.min_s
          local.set 51
          local.get 16
          local.get 51
          i16x8.sub_sat_u
          local.set 54
          local.get 54
          local.get 54
          i32x4.add
          local.set 56
          local.get 21
          local.get 57
          i32x4.sub
          local.set 58
          local.get 58
          local.get 58
          i32x4.mul
          local.set 59
          local.get 59
          local.get 62
          i32x4.add
          local.set 63
          local.get 63
          i32.const 8
          i32x4.shr_u
          local.set 64
          local.get 64
          local.get 65
          i32x4.mul
          local.set 66
          local.get 66
          i32.const 13
          i32x4.shr_u
          local.set 68
          local.get 68
          local.get 44
          i32x4.sub
          local.set 69
          local.get 69
          local.get 46
          v128.and
          local.set 70
          local.get 48
          local.get 70
          i32x4.sub
          local.set 71
          local.get 70
          local.get 71
          i32x4.min_s
          local.set 73
          local.get 16
          local.get 73
          i16x8.sub_sat_u
          local.set 76
          local.get 56
          local.get 76
          i32x4.add
          local.set 77
          local.get 14
          local.get 77
          i32x4.min_s
          local.set 79
          local.get 79
          local.get 80
          i32x4.mul
          local.set 81
          local.get 81
          local.get 82
          i32x4.add
          local.set 83
          local.get 7
          local.get 83
          v128.store align=4
          local.get 7
          i32.const 16
          i32.add
          local.set 7
          local.get 9
          i32.const 4
          i32x4.splat
          i32x4.add
          local.set 9
          local.get 5
          i32.const 4
          i32.add
          local.tee 5
          local.get 8
          i32.lt_u
          br_if 0 (;@3;)
        end
        local.get 0
        i32.const 1028
        i32.ge_u
        if  ;; label = @3
          local.get 83
          i32x4.extract_lane 3
          i32x4.splat
          local.set 9
          local.get 7
          local.get 0
          local.get 8
          i32.sub
          i32.const 2
          i32.shl
          i32.add
          local.set 5
          block  ;; label = @4
            loop  ;; label = @5
              local.get 7
              i32.const 64
              i32.add
              local.get 5
              i32.gt_u
              br_if 1 (;@4;)
              local.get 7
              local.get 9
              v128.store align=4
              local.get 7
              local.get 9
              v128.store offset=16 align=4
              local.get 7
              local.get 9
              v128.store offset=32 align=4
              local.get 7
              local.get 9
              v128.store offset=48 align=4
              local.get 7
              i32.const 64
              i32.add
              local.set 7
              br 0 (;@5;)
            end
          end
          block  ;; label = @4
            loop  ;; label = @5
              local.get 7
              i32.const 16
              i32.add
              local.get 5
              i32.ge_u
              br_if 1 (;@4;)
              local.get 7
              local.get 9
              v128.store align=4
              local.get 7
              i32.const 16
              i32.add
              local.set 7
              br 0 (;@5;)
            end
          end
          local.get 5
          i32.const 16
          i32.sub
          local.get 9
          v128.store align=4
          local.get 5
          local.set 7
          local.get 0
          local.set 5
        end
      end
      local.get 5
      local.get 0
      i32.lt_u
      if  ;; label = @2
        loop  ;; label = @3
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
          br_if 0 (;@3;)
        end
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
