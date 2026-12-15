.text
fs_begin:
    .long .Lfs_dir - fs_begin
    .long .Lfs_entries - fs_begin
    .long .Lfs_meta - fs_begin
    .long .Lfs_target - fs_begin
    .long .Lfs_dirmeta - fs_begin
    .long .Lfs_childdir - fs_begin
    .long .Lfs_childmeta - fs_begin
    .long .Lfs_diskmeta - fs_begin
    .long .Lfs_childdisk - fs_begin

.Lfs_invalid:
    mov x0, #-22
    ret
.Lfs_long:
    mov x0, #-36
    ret
.Lfs_badfd:
    mov x0, #-9
    ret

.Lfs_entries:
    lsr x6, x0, #31
    cbnz x6, .Lfs_badfd
    cbz x2, .Lfs_invalid
    lsr x6, x2, #31
    cbnz x6, .Lfs_invalid
    cbz x1, .Lfs_invalid
    adds x6, x1, x2
    b.cs .Lfs_invalid
    mov x9, x0
    mov x8, #61
.Lfs_entries_again:
    mov x0, x9
    svc #0
    cmn x0, #4
    b.eq .Lfs_entries_again
    ret

// "." requires search permission on the directory, even for an open fd.
.Lfs_dirmeta:
    lsr x6, x0, #31
    cbnz x6, .Lfs_badfd
    cbz x1, .Lfs_invalid
    cmp x2, #10
    b.lo .Lfs_invalid
    lsr x6, x2, #60
    cbnz x6, .Lfs_invalid
    adds x6, x1, x2, lsl #3
    b.cs .Lfs_invalid
    mov x10, x0
    mov x4, x1
    sub sp, sp, #4096
    mov w6, #46
    strh w6, [sp]
    mov x1, sp
    mov x3, #0
    mov x8, #0x7ff
    b .Lfs_stat

// All child operations take a single component. Keep the count of
// metadata words in x7 until x6 is free after checking the descriptor.
.Lfs_childdisk:
    mov x7, x6
    mov x8, #0x707
    b .Lfs_child
.Lfs_childmeta:
    mov x7, x6
    mov x8, #0x7ff
    b .Lfs_child
.Lfs_childdir:
    mov x8, #56
.Lfs_child:
    lsr x6, x0, #31
    cbnz x6, .Lfs_badfd
    cbz x1, .Lfs_invalid
    tbnz x2, #63, .Lfs_invalid
    cmp x3, x2
    b.hi .Lfs_invalid
    mov x10, x0
    adds x0, x1, x3
    b.cs .Lfs_invalid
    sub x1, x2, x3
    mov x2, x4
    mov x3, #0
    cmp x8, #56
    b.eq .Lfs_slice
    mov x4, x5
    mov x5, x7
    b .Lfs_words

.Lfs_dir:
    cmp x3, #1
    b.hi .Lfs_invalid
    mov x8, #56
    mov x10, #-100
    b .Lfs_slice

.Lfs_diskmeta:
    mov x8, #0x707
    b .Lfs_follow
.Lfs_meta:
    mov x8, #0x7ff
.Lfs_follow:
    cmp x3, #1
    b.hi .Lfs_invalid
    mov x10, #-100
.Lfs_words:
    cmp x5, #7
    b.lo .Lfs_invalid
    cmp x8, #0x707
    b.eq .Lfs_extent
    cmp x5, #10
    b.lo .Lfs_invalid
.Lfs_extent:
    lsr x6, x5, #60
    cbnz x6, .Lfs_invalid
    lsl x5, x5, #3
    b .Lfs_output

.Lfs_target:
    cbz x4, .Lfs_invalid
    lsr x6, x4, #31
    cbnz x6, .Lfs_invalid
    mov x5, x4
    mov x4, x3
    mov x8, #78
    mov x10, #-100

// x4 and x5 hold the output address and byte capacity. Keep the path read-only.
.Lfs_output:
    cbz x4, .Lfs_invalid
    adds x6, x4, x5
    b.cs .Lfs_invalid
    cmp x6, x0
    b.ls .Lfs_slice
    adds x6, x0, x2
    b.cs .Lfs_invalid
    cmp x4, x6
    b.lo .Lfs_invalid

.Lfs_slice:
    cbz x0, .Lfs_invalid
    tbnz x1, #63, .Lfs_invalid
    cbz x2, .Lfs_invalid
    cmp x2, x1
    b.hi .Lfs_invalid
    adds x1, x0, x1
    b.cs .Lfs_invalid
    cmp x2, #4095
    b.hi .Lfs_long
    sub sp, sp, #4096
    mov x6, #0
.Lfs_copy:
    ldrb w7, [x0, x6]
    cbz w7, .Lfs_nul
    cmp w7, #47
    b.ne .Lfs_store
    tbz x10, #63, .Lfs_nul
.Lfs_store:
    strb w7, [sp, x6]
    add x6, x6, #1
    cmp x6, x2
    b.lo .Lfs_copy
    strb wzr, [sp, x6]
    mov x1, sp
    tbnz x10, #63, .Lfs_dispatch
    ldrh w6, [sp]
    cmp w6, #46
    b.eq .Lfs_nul
    cmp x2, #2
    b.ne .Lfs_dispatch
    mov w7, #0x2e2e
    cmp w6, w7
    b.eq .Lfs_nul
.Lfs_dispatch:
    cmp x8, #56
    b.eq .Lfs_open
    cmp x8, #78
    b.eq .Lfs_link

// statx(dirfd, path, flags, mask, scratch)
.Lfs_stat:
    mov x9, x4
    eor x2, x3, #1
    lsl x2, x2, #8
    mov x3, x8
    mov x8, #291
    sub sp, sp, #256
    mov x4, sp
.Lfs_stat_again:
    mov x0, x10
    svc #0
    cmn x0, #4
    b.eq .Lfs_stat_again
    tbnz x0, #63, .Lfs_stat_done
    ldr w6, [sp]
    cmp x3, #0x707
    b.eq .Lfs_disk
    mov w7, #0x35f
    and w6, w6, w7
    cmp w6, w7
    b.ne .Lfs_missing
    ldrh w6, [sp, #28]
    str x6, [x9]
    ldr w6, [sp, #16]
    str x6, [x9, #8]
    ldr w6, [sp, #20]
    str x6, [x9, #16]
    ldr w6, [sp, #24]
    str x6, [x9, #24]
    ldr x6, [sp, #40]
    str x6, [x9, #32]
    ldr x6, [sp, #112]
    str x6, [x9, #40]
    ldr x6, [sp, #32]
    str x6, [x9, #48]
    ldr w6, [sp, #136]
    str x6, [x9, #56]
    ldr w6, [sp, #140]
    str x6, [x9, #64]
    ldr w6, [sp, #120]
    str x6, [x9, #72]
    mov x0, #0
    b .Lfs_stat_done
.Lfs_disk:
    and w6, w6, w3
    cmp w6, w3
    b.ne .Lfs_missing
    ldrh w6, [sp, #28]
    ldr w7, [sp, #16]
    stp x6, x7, [x9]
    ldp x6, x7, [sp, #40]
    stp x6, x7, [x9, #16]
    ldr x6, [sp, #32]
    ldr w7, [sp, #136]
    stp x6, x7, [x9, #32]
    ldr w6, [sp, #140]
    str x6, [x9, #48]
    mov x0, #0
    b .Lfs_stat_done
.Lfs_missing:
    mov x0, #-61
.Lfs_stat_done:
    add sp, sp, #256
    b .Lfs_done

// AArch64 O_DIRECTORY and O_NOFOLLOW differ from their x86-64 values.
.Lfs_open:
    mov x2, #0x4000
    orr x2, x2, #0x80000
    cbnz x3, .Lfs_flags
    orr x2, x2, #0x8000
.Lfs_flags:
    mov x3, #0
.Lfs_open_again:
    mov x0, x10
    svc #0
    cmn x0, #4
    b.eq .Lfs_open_again
    b .Lfs_done

.Lfs_link:
    mov x2, x4
    mov x3, x5
.Lfs_link_again:
    mov x0, #-100
    svc #0
    cmn x0, #4
    b.eq .Lfs_link_again
    cmp x0, x3
    b.ne .Lfs_done
    mov x0, #-36
    b .Lfs_done
.Lfs_nul:
    mov x0, #-22
.Lfs_done:
    add sp, sp, #4096
    ret
fs_end:

// Only programs using searchdir include this separate openat2 adapter.
op_TSEARCHDIR:
    lsr x5, x0, #31
    cbnz x5, .Lsd_badfd
    cbz x1, .Lsd_invalid
    tbnz x2, #63, .Lsd_invalid
    adds x5, x1, x2
    b.cs .Lsd_invalid
    subs x2, x2, x3
    b.lo .Lsd_invalid
    cbz x4, .Lsd_invalid
    cmp x4, x2
    b.hi .Lsd_invalid
    cmp x4, #4093
    b.hi .Lsd_long
    add x1, x1, x3
    sub sp, sp, #4096
    mov x5, #0
.Lsd_copy:
    ldrb w6, [x1, x5]
    cbz w6, .Lsd_name
    cmp w6, #47
    b.eq .Lsd_name
    strb w6, [sp, x5]
    add x5, x5, #1
    cmp x5, x4
    b.lo .Lsd_copy
    strb wzr, [sp, x5]
    ldrh w6, [sp]
    cmp w6, #46
    b.eq .Lsd_name
    cmp x5, #2
    b.ne .Lsd_open
    mov w7, #0x2e2e
    cmp w6, w7
    b.eq .Lsd_name
.Lsd_open:
    mov x9, x0
    mov x1, sp
    add x6, x1, x5
    mov w7, #0x2e2f
    strh w7, [x6]
    strb wzr, [x6, #2]
    // Directory, no-follow, close-on-exec, zero mode and no symlinks.
    mov x6, #0xc000
    orr x6, x6, #0x80000
    mov x7, #4
    stp x6, xzr, [sp, #-32]!
    str x7, [sp, #16]
    mov x2, sp
    mov x3, #24
    mov x8, #437
.Lsd_retry:
    mov x0, x9
    svc #0
    cmn x0, #4
    b.eq .Lsd_retry
    add sp, sp, #32
    add sp, sp, #4096
    ret
.Lsd_name:
    add sp, sp, #4096
.Lsd_invalid:
    mov x0, #-22
    ret
.Lsd_long:
    mov x0, #-36
    ret
.Lsd_badfd:
    mov x0, #-9
    ret
