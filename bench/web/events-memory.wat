(module
  (type (;0;) (func (result i64)))
  (type (;1;) (func (param i64) (result i64)))
  (type (;2;) (func))
  (func (;0;) (type 1) (param i64) (result i64)
    (local i64 i64 i64)
    local.get 0
    i64.const 65535
    i64.gt_u
    if  ;; label = @1
      i64.const -1
      return
    end
    i32.const 0
    i64.load offset=600
    i32.const 0
    i64.load offset=592
    local.tee 1
    i64.const 64
    i64.ge_u
    if  ;; label = @1
      unreachable
    end
    local.get 1
    i32.wrap_i64
    i32.const 8
    i32.mul
    i64.load offset=80 align=1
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
    if  ;; label = @1
      unreachable
    end
    local.get 3
    local.get 0
    local.set 2
    local.tee 1
    local.get 2
    i64.add
    local.set 3
    local.get 3
    local.get 1
    i64.xor
    local.get 3
    local.get 2
    i64.xor
    i64.and
    i64.const 0
    i64.lt_s
    if  ;; label = @1
      unreachable
    end
    local.get 3
    local.set 1
    i32.const 0
    local.get 1
    i64.store offset=600
    i32.const 0
    i64.load offset=592
    local.get 0
    local.set 2
    local.tee 1
    i64.const 64
    i64.ge_u
    if  ;; label = @1
      unreachable
    end
    local.get 1
    i32.wrap_i64
    i32.const 8
    i32.mul
    local.get 2
    i64.store offset=80 align=1
    i32.const 0
    i64.load offset=592
    local.tee 1
    i64.const 1
    i64.add
    local.tee 3
    local.get 1
    i64.lt_s
    if  ;; label = @1
      unreachable
    end
    local.get 3
    i64.const 63
    i64.and
    local.set 1
    i32.const 0
    local.get 1
    i64.store offset=592
    i32.const 0
    i64.load offset=600)
  (func (;1;) (type 1) (param i64) (result i64)
    (local i64 i64 i64)
    local.get 0
    i64.const 64
    i64.ge_u
    if  ;; label = @1
      i64.const -1
      return
    end
    i32.const 0
    i64.load offset=592
    local.tee 1
    i64.const 63
    i64.add
    local.tee 3
    local.get 1
    i64.lt_s
    if  ;; label = @1
      unreachable
    end
    local.get 3
    local.get 0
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
    if  ;; label = @1
      unreachable
    end
    local.get 3
    i64.const 63
    i64.and
    local.tee 1
    i64.const 64
    i64.ge_u
    if  ;; label = @1
      unreachable
    end
    local.get 1
    i32.wrap_i64
    i32.const 8
    i32.mul
    i64.load offset=80 align=1)
  (func (;2;) (type 0) (result i64)
    (local i64 i64 i64 i64)
    i64.const 0
    local.set 3
    block  ;; label = @1
      loop  ;; label = @2
        local.get 3
        i64.const 64
        i64.lt_s
        i32.eqz
        br_if 1 (;@1;)
        local.get 3
        i64.const 0
        local.set 1
        local.tee 0
        i64.const 64
        i64.ge_u
        if  ;; label = @3
          unreachable
        end
        local.get 0
        i32.wrap_i64
        i32.const 8
        i32.mul
        local.get 1
        i64.store offset=80 align=1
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
    i64.const 0
    local.set 0
    i32.const 0
    local.get 0
    i64.store offset=592
    i64.const 0
    local.set 0
    i32.const 0
    local.get 0
    i64.store offset=600
    i64.const 0)
  (func (;3;) (type 0) (result i64)
    call 2)
  (func (;4;) (type 1) (param i64) (result i64)
    global.get 5
    if  ;; label = @1
      unreachable
    end
    i32.const 1
    global.set 5
    local.get 0
    call 0
    i32.const 0
    global.set 5)
  (func (;5;) (type 1) (param i64) (result i64)
    global.get 5
    if  ;; label = @1
      unreachable
    end
    i32.const 1
    global.set 5
    local.get 0
    call 1
    i32.const 0
    global.set 5)
  (func (;6;) (type 0) (result i64)
    global.get 5
    if  ;; label = @1
      unreachable
    end
    i32.const 1
    global.set 5
    call 2
    i32.const 0
    global.set 5)
  (func (;7;) (type 2)
    call 3
    i64.const 0
    i64.ne
    if  ;; label = @1
      unreachable
    end)
  (memory (;0;) 1 1)
  (global (;0;) (mut i64) (i64.const 0))
  (global (;1;) (mut i64) (i64.const 0))
  (global (;2;) (mut i64) (i64.const 0))
  (global (;3;) (mut i64) (i64.const 0))
  (global (;4;) i32 (i32.const 608))
  (global (;5;) (mut i32) (i32.const 0))
  (export "push" (func 4))
  (export "recent" (func 5))
  (export "reset" (func 6))
  (start 7))
