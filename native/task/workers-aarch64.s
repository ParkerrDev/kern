// Same gate, stdout relay, private jobs and exact-PID join as x86-64.
// Private stack slots: two pipe pairs, 16 PIDs, wait status, parent PID,
// then 4096 bytes shared by the gate initialization and stdout forwarding.
.macro wg_close slot
    ldr w0,[sp,#\slot]
    mov x8,#57
    svc #0
.endm
// Ordered mode adds 16 private readers at offset 4192.
.macro wg_template ordered,direct=0,batched=0,capture=0
    sub sp,sp,#1,lsl #12
    sub sp,sp,#(96+64*\ordered)
.if \capture
    // Remaining capacity, next byte, requested width and bytes captured.
    ldp x13,x14,[x28],#16
    ldr x0,[x28],#8
    mov x15,#0
.endif
    mov x10,x0
    sub x0,x0,#1
    cmp x0,#16
    b.hs .Lwg_invalid\@
    mov x8,#172
    svc #0
    str x0,[sp,#88]
    mov x0,sp
    mov x1,#0
    mov x8,#59
    svc #0
    tbnz x0,#63,.Lwg_unavailable\@
    ldr w0,[sp]
    cmp w0,#2
    b.le .Lwg_drop_gate\@
.if \ordered
    mov x9,#0
.Lwg_spawn\@:
.endif
    add x0,sp,#8
    mov x1,#(0x80000*\batched)
    mov x8,#59
    svc #0
.if \ordered
    tbnz x0,#63,.Lwg_started\@
    ldr w0,[sp,#8]
    mov x1,#1031
    mov x2,#262144
    mov x8,#25
    svc #0
.else
    tbnz x0,#63,.Lwg_drop_gate\@
.if \direct
    // Decide once for the whole group. Check F_GETFL and F_GETPIPE_SZ.
    str wzr,[sp,#84]
    mov x0,#1
    mov x1,#3
    mov x2,#0
    mov x8,#25
    svc #0
    cmp x0,#1
    b.ne .Lwg_mode\@
    mov x0,#1
    mov x1,#1032
    mov x8,#25
    svc #0
    cmp x0,#1,lsl #12
    b.lt .Lwg_mode\@
    mov w0,#1
    str w0,[sp,#84]
.Lwg_mode\@:
.if \batched
    // Private relay writer, beyond the packet headers and reduction slots.
    ldr x1,[x26]
    ldr w0,[sp,#12]
    str w0,[x1,#1152]
.endif
.endif
    mov x9,#0
.Lwg_spawn\@:
.endif
    mov x0,#17
    mov x1,#0
    mov x2,#0
    mov x3,#0
    mov x4,#0
    mov x8,#220
    svc #0
    cbz x0,.Lwg_child\@
.if \ordered
    tbnz x0,#63,.Lwg_clone_failed\@
.else
    tbnz x0,#63,.Lwg_started\@
.endif
    add x11,sp,#16
    str w0,[x11,x9,lsl #2]
.if \ordered
    wg_close 12
    ldr w0,[sp,#8]
    add x11,sp,#1,lsl #12
    add x11,x11,#96
    str w0,[x11,x9,lsl #2]
.endif
    add x9,x9,#1
    cmp x9,x10
    b.lo .Lwg_spawn\@
.if \ordered
    b .Lwg_release\@
.Lwg_clone_failed\@:
    wg_close 8
    wg_close 12
.Lwg_started\@:
    cbnz x9,.Lwg_release\@
.else
.Lwg_started\@:
    wg_close 12
    cbnz x9,.Lwg_release\@
    wg_close 8
.endif
.Lwg_drop_gate\@:
    wg_close 0
    wg_close 4
.Lwg_unavailable\@:
    mov x0,#-1
    b .Lwg_done\@
.Lwg_release\@:
    wg_close 0
    mov x10,#0
    mov x11,x9
    add x1,sp,#96
1:  sub x11,x11,#1
    strb w9,[x1,x11]
    cbnz x11,1b
2:  ldr w0,[sp,#4]
    mov x2,x9
    mov x8,#64
    svc #0
    cmn x0,#4
    b.eq 2b
    cmp x0,x9
    b.eq 3f
    mov x10,#2
3:  wg_close 4
.if \ordered
    mov x12,#0
.Lwg_next\@:
    add x11,sp,#1,lsl #12
    add x11,x11,#96
    ldr w0,[x11,x12,lsl #2]
    str w0,[sp,#8]
    // Join failure drains and discards. Relay failure closes readers.
    tbnz x10,#2,.Lwg_eof\@
.if !\capture
    tbnz x10,#1,.Lwg_drain\@
.Lwg_splice\@:
    ldr w0,[sp,#8]
    mov x1,#0
    mov x2,#1
    mov x3,#0
    mov x4,#65536
    mov x5,#0
    mov x8,#76
    svc #0
    cmp x0,#0
    b.gt .Lwg_splice\@
    b.eq .Lwg_eof\@
    cmn x0,#4
    b.eq .Lwg_splice\@
.endif
.endif
.Lwg_drain\@:
    ldr w0,[sp,#8]
.if \capture
    mov x1,x14
    mov x2,x13
    cbnz x2,1f
    // Distinguish an exact fit from overflow with a one-byte probe.
    add x1,sp,#96
    mov x2,#1
1:
.else
    add x1,sp,#96
    mov x2,#4096
.endif
    mov x8,#63
    svc #0
    cmn x0,#4
    b.eq .Lwg_drain\@
    cbz x0,.Lwg_eof\@
    tbnz x0,#63,.Lwg_io_error\@
.if \capture
    subs x13,x13,x0
    b.lo .Lwg_io_error\@
    add x14,x14,x0
    add x15,x15,x0
.else
.if \ordered
    tbnz x10,#1,.Lwg_drain\@
.endif
    mov x2,x0
.Lwg_forward\@:
    mov x0,#1
    mov x8,#64
    svc #0
    cmn x0,#4
    b.eq .Lwg_forward\@
    cmp x0,#0
    b.le .Lwg_io_error\@
    add x1,x1,x0
    subs x2,x2,x0
    b.ne .Lwg_forward\@
.endif
    b .Lwg_drain\@
.Lwg_io_error\@:
.if \ordered
    mov x10,#4
.else
    mov x10,#2
.endif
.Lwg_eof\@:
    wg_close 8
.if \ordered
    add x11,sp,#16
    ldr w11,[x11,x12,lsl #2]
.else
.Lwg_join\@:
    sub x9,x9,#1
    add x11,sp,#16
    ldr w11,[x11,x9,lsl #2]
.endif
1:  mov x0,x11
    add x1,sp,#80
    mov x2,#0
    mov x3,#0
    mov x8,#260
    svc #0
    cmn x0,#4
    b.eq 1b
    cmp x0,x11
    b.ne 2f
    ldr w0,[sp,#80]
    subs w0,w0,#3,lsl #12
    b.eq 3f
    cmp w0,#256
    b.ne 2f
    orr x10,x10,#1
    b 3f
2:
.if \ordered
    orr x10,x10,#2
.else
    mov x10,#2
.endif
3:
.if \ordered
    add x12,x12,#1
    cmp x12,x9
    b.lo .Lwg_next\@
.else
    cbnz x9,.Lwg_join\@
.endif
.if \capture
    mov x0,x15
    cbz x10,.Lwg_done\@
.else
    mov x0,x10
    cmp x0,#1
    b.ls .Lwg_done\@
.endif
.Lwg_invalid\@:
    mov x0,#-2
    b .Lwg_done\@
.Lwg_child\@:
    mov x0,#1
    mov x1,#9
    mov x8,#167
    svc #0
    cbnz x0,.Lwg_bad_child\@
    mov x8,#173
    svc #0
    ldr x11,[sp,#88]
    cmp x0,x11
    b.ne .Lwg_bad_child\@
    wg_close 4
    wg_close 8
.if \ordered
    add x11,sp,#1,lsl #12
    add x11,x11,#96
    mov x12,#0
1:  cmp x12,x9
    b.hs 2f
    ldr w0,[x11,x12,lsl #2]
    mov x8,#57
    svc #0
    add x12,x12,#1
    b 1b
2:
.endif
.if \direct
    ldr w0,[sp,#84]
    cbnz w0,.Lwg_keep\@
.endif
    ldr w0,[sp,#12]
    mov x1,#1
    mov x2,#0
    mov x8,#24
    svc #0
    cmp x0,#1
    b.ne .Lwg_bad_child\@
.Lwg_keep\@:
.if !\batched
    wg_close 12
.endif
1:  ldr w0,[sp]
    add x1,sp,#96
    mov x2,#1
    mov x8,#63
    svc #0
    cmn x0,#4
    b.eq 1b
    cmp x0,#1
    b.ne .Lwg_bad_child\@
    wg_close 0
    ldrb w0,[sp,#96]
    cmp x9,x0
    b.hs .Lwg_bad_child\@
    add sp,sp,#(96+64*\ordered)
    add sp,sp,#1,lsl #12
    stp x0,x9,[x28,#-16]!
    bl .Lwg_job\@
    cmp x0,#1
    b.hi .Lwg_bad_child\@
    add x0,x0,#48
    b 1f
.Lwg_bad_child\@:
    mov x0,#74
1:  mov x8,#93
    svc #0
    brk #0
.Lwg_done\@:
    add sp,sp,#(96+64*\ordered)
    add sp,sp,#1,lsl #12
    b .+8
.Lwg_job\@:
.endm
op_TWORK:
    wg_template 0
op_TORDERED:
    wg_template 1
op_TCAPTURE:
    wg_template 1,0,0,1
op_TPIPEPOOL:
    wg_template 0,1
op_TBATCHPOOL:
    wg_template 0,1,1
.purgem wg_template
op_TWORK_OK:
    cmn x0,#1
    b.ge .+8
.purgem wg_close

// writebatch(src,capacity,count). Use a process lock on the private
// writer, released by Linux even if the child dies during the write.
op_TBATCH:
    cmp x2,x1
    b.hi .Lbatch_invalid
    mov x4,x2
    mov x2,x1
    mov x1,x0
    mov x0,#1
    mov x3,#0
    ldr x5,[x26]
    cbz x5,.Lbatch_write
    ldr w5,[x5,#1152]
    sub sp,sp,#64
    stp x1,x2,[sp,#32]
    stp x5,x30,[sp,#48]
    stp x0,xzr,[sp]
    stp xzr,xzr,[sp,#16]
    mov x1,#7
    mov x2,sp
    mov x8,#25
1:  mov x0,x5
    svc #0
    cmn x0,#4
    b.eq 1b
    tbnz x0,#63,3f
    mov x0,#1
    ldp x1,x2,[sp,#32]
    bl .Lbatch_write
    str x0,[sp,#32]
    mov x0,#2
    strh w0,[sp]
    mov x1,#6
    mov x2,sp
    mov x8,#25
2:  ldr x0,[sp,#48]
    svc #0
    cmn x0,#4
    b.eq 2b
    tbnz x0,#63,3f
    ldr x0,[sp,#32]
3:  ldr x30,[sp,#56]
    add sp,sp,#64
    ret
.Lbatch_invalid:
    mov x0,#-22
    ret
.Lbatch_write:
