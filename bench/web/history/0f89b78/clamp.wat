(module
  (type (;0;) (func (param i64) (result i64)))
  (func (;0;) (type 0) (param i64) (result i64)
    local.get 0
    i64.const 0
    local.get 0
    i64.const 0
    i64.gt_s
    select
    local.tee 0
    i64.const 100
    local.get 0
    i64.const 100
    i64.lt_s
    select)
  (export "main" (func 0)))
