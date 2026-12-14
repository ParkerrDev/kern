;; A row uses the low four bits for alignment, the next seven for the
;; variable length, and the next eight for the key. One i32 per answer.
(func (export "batch") (param $rows i32) (param $mask i32) (param $width i32) (param $salt i32)
  (local $i i32)
  loop
    local.get $i i32.const 2 i32.shl
    local.get $i i32.const 15 i32.and i32.const 80 i32.add
    local.get $i i32.const 4 i32.shr_u local.get $mask i32.and local.get $width i32.add
    local.get $i i32.const 11 i32.shr_u local.get $salt i32.add i32.const 255 i32.and
    call $query
    i32.store offset=327680
    local.get $i i32.const 1 i32.add local.tee $i local.get $rows i32.lt_u br_if 0
  end)
