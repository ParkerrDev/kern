(module
  (type (;0;) (func (result i64)))
  (type (;1;) (func (param i64) (result i64)))
  (type (;2;) (func (param i64 i64) (result i64)))
  (type (;3;) (func (param i64 i64 i64 i64 i64) (result i64)))
  (type (;4;) (func (param i64 i64 i64 i64 i64 i64 i64 i64) (result i64)))
  (func (;0;) (type 2) (param i64 i64) (result i64)
    (local i64 i64 i64 i64 i64 i64)
    local.get 0
    local.set 5
    local.get 0
    local.set 6
    block  ;; label = @1
      loop  ;; label = @2
        local.get 5
        local.get 1
        i64.lt_s
        i32.eqz
        br_if 1 (;@1;)
        local.get 5
        local.tee 2
        i64.const 65536
        i64.ge_u
        if  ;; label = @3
          unreachable
        end
        local.get 2
        i32.wrap_i64
        i64.load8_u offset=80
        local.set 7
        local.get 5
        local.tee 2
        i64.const 1
        i64.add
        local.tee 4
        local.get 2
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 4
        local.set 5
        local.get 7
        i64.const 13
        i64.eq
        if  ;; label = @3
          local.get 5
          local.get 1
          i64.lt_s
          if  ;; label = @4
            local.get 5
            local.tee 2
            i64.const 65536
            i64.ge_u
            if  ;; label = @5
              unreachable
            end
            local.get 2
            i32.wrap_i64
            i64.load8_u offset=80
            i64.const 10
            i64.eq
            if  ;; label = @5
              i64.const 10
              local.set 7
              local.get 5
              local.tee 2
              i64.const 1
              i64.add
              local.tee 4
              local.get 2
              i64.lt_s
              if  ;; label = @6
                unreachable
              end
              local.get 4
              local.set 5
            end
          end
        end
        local.get 6
        local.get 7
        local.set 3
        local.tee 2
        i64.const 65536
        i64.ge_u
        if  ;; label = @3
          unreachable
        end
        local.get 2
        i32.wrap_i64
        local.get 3
        i64.const 56
        i64.shl
        i64.const 56
        i64.shr_u
        local.get 3
        i64.ne
        if  ;; label = @3
          unreachable
        end
        local.get 3
        i64.store8 offset=80
        local.get 6
        local.tee 2
        i64.const 1
        i64.add
        local.tee 4
        local.get 2
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 4
        local.set 6
        br 0 (;@2;)
      end
    end
    i64.const 1
    i64.const 80
    i64.const 65536
    local.get 0
    local.get 6
    local.get 0
    local.set 3
    local.tee 2
    local.get 3
    i64.sub
    local.set 4
    local.get 4
    local.get 2
    i64.xor
    local.get 2
    local.get 3
    i64.xor
    i64.and
    i64.const 0
    i64.lt_s
    if  ;; label = @1
      unreachable
    end
    local.get 4
    call 5
    drop
    i64.const 0)
  (func (;1;) (type 1) (param i64) (result i64)
    (local i64 i64 i64 i64 i64 i64 i64)
    i32.const 0
    i64.load offset=65624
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
        call 6
        drop
      end
    end
    i64.const 0
    i64.const 13
    local.set 2
    local.tee 1
    i64.const 2
    i64.ge_u
    if  ;; label = @1
      unreachable
    end
    local.get 1
    i32.wrap_i64
    local.get 2
    i64.const 56
    i64.shl
    i64.const 56
    i64.shr_u
    local.get 2
    i64.ne
    if  ;; label = @1
      unreachable
    end
    local.get 2
    i64.store8 offset=65616
    i64.const 1
    i64.const 10
    local.set 2
    local.tee 1
    i64.const 2
    i64.ge_u
    if  ;; label = @1
      unreachable
    end
    local.get 1
    i32.wrap_i64
    local.get 2
    i64.const 56
    i64.shl
    i64.const 56
    i64.shr_u
    local.get 2
    i64.ne
    if  ;; label = @1
      unreachable
    end
    local.get 2
    i64.store8 offset=65616
    local.get 0
    local.set 4
    i64.const 0
    local.set 1
    i32.const 0
    local.get 1
    i64.store offset=65624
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
      i64.store offset=65624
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
    i64.const 0
    local.set 5
    i64.const 0
    local.set 6
    block  ;; label = @1
      loop  ;; label = @2
        local.get 5
        local.get 4
        i64.lt_s
        i32.eqz
        br_if 1 (;@1;)
        i64.const 80
        i64.const 65536
        local.get 5
        local.get 4
        local.get 5
        local.set 2
        local.tee 1
        local.get 2
        i64.sub
        local.set 3
        local.get 3
        local.get 1
        i64.xor
        local.get 1
        local.get 2
        i64.xor
        i64.and
        i64.const 0
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 3
        i64.const 65616
        i64.const 2
        i64.const 0
        i64.const 2
        call 7
        local.set 7
        local.get 7
        local.get 5
        local.set 2
        local.tee 1
        local.get 2
        i64.sub
        local.set 3
        local.get 3
        local.get 1
        i64.xor
        local.get 1
        local.get 2
        i64.xor
        i64.and
        i64.const 0
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 3
        i64.const 8
        i64.lt_s
        if  ;; label = @3
          local.get 6
          i64.const 0
          i64.ne
          if  ;; label = @4
            local.get 5
            local.get 4
            call 0
            return
          end
          i64.const 1
          local.set 6
        else
          i64.const 0
          local.set 6
        end
        local.get 7
        local.get 5
        i64.gt_s
        if  ;; label = @3
          i64.const 1
          i64.const 80
          i64.const 65536
          local.get 5
          local.get 7
          local.get 5
          local.set 2
          local.tee 1
          local.get 2
          i64.sub
          local.set 3
          local.get 3
          local.get 1
          i64.xor
          local.get 1
          local.get 2
          i64.xor
          i64.and
          i64.const 0
          i64.lt_s
          if  ;; label = @4
            unreachable
          end
          local.get 3
          call 5
          drop
        end
        local.get 7
        local.tee 1
        i64.const 1
        i64.add
        local.tee 3
        local.get 1
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 3
        local.set 5
        br 0 (;@2;)
      end
    end
    i64.const 0)
  (func (;2;) (type 0) (result i64)
    (local i64 i64 i64 i64 i64)
    i64.const 0
    i64.const 80
    i64.const 65536
    i64.const 0
    i64.const 65536
    call 4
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
        call 1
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
        call 4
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
    i64.load offset=65624
    i64.const 0
    i64.ne
    if  ;; label = @1
      i64.const 1
      i64.const 13
      call 6
      drop
    end
    i64.const 0)
  (func (;3;) (type 2) (param i64 i64) (result i64)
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
      call 2
    else
      local.get 0
      call 1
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
  (func (;5;) (type 3) (param i64 i64 i64 i64 i64) (result i64)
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
  (func (;6;) (type 2) (param i64 i64) (result i64)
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
  (func (;7;) (type 4) (param i64 i64 i64 i64 i64 i64 i64 i64) (result i64)
    (local i32 i32 i32 i32 i32 i32 i32 v128 v128)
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
    local.set 8
    local.get 6
    local.get 5
    i64.gt_u
    local.get 7
    local.get 5
    local.get 6
    i64.sub
    i64.gt_u
    i32.or
    if  ;; label = @1
      unreachable
    end
    local.get 4
    local.get 6
    i64.add
    i32.wrap_i64
    local.set 9
    local.get 7
    local.get 3
    i64.le_u
    if  ;; label = @1
      local.get 7
      i64.eqz
      if  ;; label = @2
        local.get 2
        return
      end
      local.get 8
      local.get 3
      local.get 7
      i64.sub
      i32.wrap_i64
      i32.add
      local.set 10
      local.get 8
      i32.const 15
      i32.add
      local.get 10
      i32.le_u
      if  ;; label = @2
        local.get 7
        i32.wrap_i64
        i32.const 1
        i32.sub
        local.set 14
        local.get 9
        v128.load8_splat
        local.set 15
        local.get 9
        local.get 14
        i32.add
        v128.load8_splat
        local.set 16
        block  ;; label = @3
          local.get 14
          i32.const 1
          i32.eq
          if  ;; label = @4
            block  ;; label = @5
              block  ;; label = @6
                local.get 8
                i32.const 63
                i32.add
                local.get 10
                i32.gt_u
                br_if 1 (;@5;)
                loop  ;; label = @7
                  local.get 8
                  v128.load align=1
                  local.get 15
                  i8x16.eq
                  local.get 8
                  v128.load offset=1 align=1
                  local.get 16
                  i8x16.eq
                  v128.and
                  i8x16.bitmask
                  local.tee 12
                  br_if 1 (;@6;)
                  local.get 8
                  i32.const 16
                  i32.add
                  local.set 8
                  local.get 8
                  v128.load align=1
                  local.get 15
                  i8x16.eq
                  local.get 8
                  v128.load offset=1 align=1
                  local.get 16
                  i8x16.eq
                  v128.and
                  i8x16.bitmask
                  local.tee 12
                  br_if 1 (;@6;)
                  local.get 8
                  i32.const 16
                  i32.add
                  local.set 8
                  local.get 8
                  v128.load align=1
                  local.get 15
                  i8x16.eq
                  local.get 8
                  v128.load offset=1 align=1
                  local.get 16
                  i8x16.eq
                  v128.and
                  i8x16.bitmask
                  local.tee 12
                  br_if 1 (;@6;)
                  local.get 8
                  i32.const 16
                  i32.add
                  local.set 8
                  local.get 8
                  v128.load align=1
                  local.get 15
                  i8x16.eq
                  local.get 8
                  v128.load offset=1 align=1
                  local.get 16
                  i8x16.eq
                  v128.and
                  i8x16.bitmask
                  local.tee 12
                  br_if 1 (;@6;)
                  local.get 8
                  i32.const 16
                  i32.add
                  local.set 8
                  local.get 8
                  i32.const 63
                  i32.add
                  local.get 10
                  i32.le_u
                  br_if 0 (;@7;)
                  local.get 8
                  i32.const 15
                  i32.add
                  local.get 10
                  i32.gt_u
                  br_if 4 (;@3;)
                  br 2 (;@5;)
                end
              end
              local.get 8
              local.get 12
              i32.ctz
              i32.add
              i64.extend_i32_u
              local.get 0
              i64.sub
              return
            end
          end
          loop  ;; label = @4
            local.get 8
            v128.load align=1
            local.get 15
            i8x16.eq
            local.get 8
            local.get 14
            i32.add
            v128.load align=1
            local.get 16
            i8x16.eq
            v128.and
            i8x16.bitmask
            local.tee 12
            if  ;; label = @5
              local.get 14
              i32.const 1
              i32.le_u
              if  ;; label = @6
                local.get 8
                local.get 12
                i32.ctz
                i32.add
                i64.extend_i32_u
                local.get 0
                i64.sub
                return
              end
              loop  ;; label = @6
                local.get 8
                local.get 12
                i32.ctz
                i32.add
                local.set 13
                block  ;; label = @7
                  i32.const 1
                  local.set 11
                  block  ;; label = @8
                    loop  ;; label = @9
                      local.get 11
                      local.get 14
                      i32.ge_u
                      br_if 1 (;@8;)
                      local.get 13
                      local.get 11
                      i32.add
                      i32.load8_u
                      local.get 9
                      local.get 11
                      i32.add
                      i32.load8_u
                      i32.ne
                      br_if 2 (;@7;)
                      local.get 11
                      i32.const 1
                      i32.add
                      local.set 11
                      br 0 (;@9;)
                    end
                  end
                  local.get 13
                  i64.extend_i32_u
                  local.get 0
                  i64.sub
                  return
                end
                local.get 12
                local.get 12
                i32.const 1
                i32.sub
                i32.and
                local.tee 12
                br_if 0 (;@6;)
              end
            end
            local.get 8
            i32.const 16
            i32.add
            local.tee 8
            i32.const 15
            i32.add
            local.get 10
            i32.le_u
            br_if 0 (;@4;)
          end
        end
        local.get 8
        local.get 10
        i32.gt_u
        if  ;; label = @3
          local.get 2
          local.get 3
          i64.add
          return
        end
      end
      local.get 7
      i64.const 2
      i64.eq
      if  ;; label = @2
        local.get 9
        i32.load16_u align=1
        local.set 11
        loop  ;; label = @3
          local.get 8
          i32.load16_u align=1
          local.get 11
          i32.eq
          if  ;; label = @4
            local.get 8
            i64.extend_i32_u
            local.get 0
            i64.sub
            return
          end
          local.get 8
          i32.const 1
          i32.add
          local.tee 8
          local.get 10
          i32.le_u
          br_if 0 (;@3;)
        end
        local.get 2
        local.get 3
        i64.add
        return
      end
      loop  ;; label = @2
        i32.const 0
        local.set 11
        block  ;; label = @3
          loop  ;; label = @4
            local.get 8
            local.get 11
            i32.add
            i32.load8_u
            local.get 9
            local.get 11
            i32.add
            i32.load8_u
            i32.ne
            br_if 1 (;@3;)
            local.get 11
            i32.const 1
            i32.add
            local.tee 11
            local.get 7
            i32.wrap_i64
            i32.lt_u
            br_if 0 (;@4;)
            local.get 8
            i64.extend_i32_u
            local.get 0
            i64.sub
            return
          end
        end
        local.get 8
        i32.const 1
        i32.add
        local.tee 8
        local.get 10
        i32.le_u
        br_if 0 (;@2;)
      end
    end
    local.get 2
    local.get 3
    i64.add)
  (memory (;0;) 1 32767)
  (global (;0;) (mut i64) (i64.const 0))
  (global (;1;) (mut i64) (i64.const 0))
  (global (;2;) (mut i64) (i64.const 0))
  (global (;3;) (mut i64) (i64.const 0))
  (global (;4;) i32 (i32.const 65632))
  (global (;5;) (mut i32) (i32.const 0))
  (global (;6;) i32 (i32.const 80))
  (global (;7;) i32 (i32.const 65536))
  (export "memory" (memory 0))
  (export "inputOffset" (global 6))
  (export "inputCapacity" (global 7))
  (export "outputOffset" (global 4))
  (export "step" (func 3)))
