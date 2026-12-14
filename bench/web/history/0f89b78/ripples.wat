(module
  (type (;0;) (func (param i64 i64 i64 i64 i64) (result i64)))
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
  (export "main" (func 0)))
