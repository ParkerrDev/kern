# Task slots and calls use words. Within expressions allow f32 and f64
# to remain on the operand stack. No operation can distinguish a NaN's
# payload until to_bits. Canonicalize there and at raw memory boundaries.
.bss
wf_bits_end: .quad 0
wf_kind: .quad 0
.section .rodata
wf_ops:
    .byte 0x5b,0x61,0x5c,0x62,0x5d,0x63,0x5e,0x64,0x5f,0x65,0x60,0x66
    .byte 0x92,0xa0,0x93,0xa1,0x94,0xa2,0x95,0xa3,0x8c,0x9a,0x91,0x9f
wf_cast:
    .byte 0xb4,0xb9,0xb5,0xba,0xb6,0xbb
.text
w_task_width:
    wt 0x22,0
    wb 0x42,32,0x88,0x42,0,0x52
    ws_trap
    wt 0x20,0
    ret
w_task_bits:
    lea r9,[r13-F32]
    jmp wf_canonical
wf_storage:
    mov r9,[rbx+T_SORT]
    sub r9,F32
    cmp r9,1
    jbe wf_canonical
    ret
w_task_float_left:
    lea r9,[r12-F32]
    cmp r9,1
    jbe wf_decode
    ret
wf_decode:
    # If the previous instruction was the matching bit reinterpretation
    # emitted here, remove the pair. Never search inside immediates.
    cmp rdi,[wf_bits_end]
    jne 2f
    cmp r9,[wf_kind]
    jne 2f
    mov qword ptr [wf_bits_end],0
    lea rdi,[rdi+r9-2]
    ret
2:
    test r9d,r9d
    jnz 1f
    wb 0xa7,0xbe
    ret
1:  wb 0xbf
    ret
wf_encode:
    test r9d,r9d
    jnz 1f
    wb 0xbc,0xad
    jmp 2f
1:  wb 0xbd
2:  mov [wf_kind],r9
    mov [wf_bits_end],rdi
    ret
wf_canonical:
    wt 0x21,0
    mov eax,0x7fc00000
    test r9d,r9d
    jz 1f
    mov rax,0x7ff8000000000000
1:  call w_const
    wt 0x20,0
    wt 0x20,0
    call wf_magnitude
    wb 0x56,0x1b
    ret
wf_magnitude:
    # Clear the sign and compare the magnitude as an unsigned word
    # against the positive infinity bit pattern.
    mov eax,0x7fffffff
    test r9d,r9d
    jz 1f
    mov rax,0x7fffffffffffffff
1:  call w_const
    wb 0x83
    mov eax,0x7f800000
    test r9d,r9d
    jz 2f
    mov rax,0x7ff0000000000000
2:  jmp w_const

w_task_float:
    lea r8d,[rsi-arm_F32_EQ]
    mov r9d,r8d
    and r9d,1
    cmp r8d,20
    jae .Lwf_unary
    call wf_decode
    mov al,[wf_ops+r8]
    call w_byte
    cmp r8d,12
    jae wf_encode
    jmp ws_predicate
.Lwf_unary:
    cmp r8d,24
    jae 1f
    call wf_decode
    mov al,[wf_ops+r8]
    call w_byte
    jmp wf_encode
1:  cmp r8d,26
    jb wf_canonical
    cmp r8d,30
    jae .Lwf_cast
    call wf_magnitude
    mov al,0x54
    cmp r8d,28
    jb 2f
    mov al,0x56
2:  call w_byte
    jmp ws_predicate
.Lwf_cast:
    cmp r8d,36
    jae .Lwf_exact
    cmp r8d,34
    jb 1f
    xor r9d,1
    call wf_decode
    xor r9d,1
1:  mov al,[wf_cast+r8-30]
    call w_byte
    jmp wf_encode
.Lwf_exact:
    cmp r8d,37
    ja stream_policy
    # Trapping conversion rejects nonfinite and out-of-range inputs.
    # Converting back also rejects every nonintegral value, but accepts -0.
    wt 0x22,0
    call wf_decode
    test r9d,r9d
    jnz 1f
    wb 0xae
    wt 0x22,1
    wb 0xb4
    jmp 2f
1:  wb 0xb0
    wt 0x22,1
    wb 0xb9
2:  wt 0x20,0
    call wf_decode
    mov al,[wf_ops+r9+2]
    call w_byte
    ws_trap
    wt 0x20,1
    ret

# A public, uncalled, straight-line expression may use native parameters
# throughout. Accept only reads of the declared arguments with their exact
# decode, same-width nontrapping operators and a single final encode. No
# private state or callback is reachable, so only check the seal on entry.
# Do not commit any metadata until the whole typed expression matches.
wl_float:
    cmp dword ptr [rbx+12],0
    jne .Lwl_skip
    mov r12d,offset image
    lea rax,[r12+3]
    cmp r13,rax
    jb .Lwl_skip
    cmp byte ptr [r13-1],0x0b
    jne .Lwl_skip
    mov r8d,[rbx+8]                # arity and index of the float temporary
    wb 1,1                         # one local group, one temporary
    cmp ebp,4
    jne 1f
    sub r13,3
    cmp word ptr [r13],0xadbc      # i32.reinterpret_f32, i64.extend_i32_u
    jne .Lwl_skip
    wb 0x7d
    jmp 2f
1:  sub r13,2
    cmp byte ptr [r13],0xbd        # i64.reinterpret_f64
    jne .Lwl_skip
    wb 0x7c
2:  wb 0x23
    call ws_seal_index
    ws_trap
    cmp ebp,4
    jne 1f
    wb 0x43,0,0,0xc0,0x7f
    jmp 2f
1:  wb 0x44,0,0,0,0,0,0,0xf8,0x7f
2:  xor r10d,r10d                  # float stack depth, ignoring canonical NaN
.Lwlf_op:
    cmp r12,r13
    je .Lwlf_done
    ja .Lwl_skip
    movzx eax,byte ptr [r12]
    inc r12
    cmp al,0x20
    je .Lwlf_read
    test r10d,r10d
    jz .Lwl_skip
    mov edx,eax
    cmp ebp,4
    je 1f
    sub edx,14                    # align f64 opcodes with their f32 counterparts
1:  cmp edx,0x8c                  # neg
    je .Lwlf_emit
    cmp edx,0x91                  # sqrt
    je .Lwlf_emit
    sub edx,0x92                  # add, sub, mul, div
    cmp edx,3
    ja .Lwl_skip
    dec r10d
    jz .Lwl_skip
.Lwlf_emit:
    call w_byte
    jmp .Lwlf_op
.Lwlf_read:
    lea rdx,[r12+2]
    cmp rdx,r13
    ja .Lwl_skip
    movzx eax,byte ptr [r12]
    cmp eax,r8d
    jae .Lwl_skip
    cmp ebp,4
    jne 1f
    cmp rdx,r13
    je .Lwl_skip
    cmp word ptr [r12+1],0xbea7   # i32.wrap_i64, f32.reinterpret_i32
    jne .Lwl_skip
    inc rdx
    jmp 2f
1:  cmp byte ptr [r12+1],0xbf     # f64.reinterpret_i64
    jne .Lwl_skip
2:  mov r12,rdx
    inc r10d
    wb 0x20
    call w_byte
    jmp .Lwlf_op
.Lwlf_done:
    cmp r10d,1
    jne .Lwl_skip
    # select(canonical, value, value != value) preserves signed zero,
    # infinities and subnormals without a round trip through integer bits.
    mov rax,[w_simd]
    and rax,[w_batch]
    jz 1f
    lea eax,[r8-1]
    cmp eax,31
    ja 1f
    or byte ptr [wl_mode+r14],16   # one to 32 interleaved fields
    inc qword ptr [ws_vectors]
1:  mov eax,r8d
    wb 0x22
    call w_byte
    .rept 2
        wb 0x20
        call w_byte
    .endr
    cmp ebp,4
    jne 1f
    wb 0x5c
    add r8d,2*W_ARITIES
    jmp 2f
1:  wb 0x62
    add r8d,3*W_ARITIES
2:  wb 0x1b,0x0b
    mov [rbx+8],r8d
    mov dword ptr [rbx+12],-1     # cached bytes contain the float local group
    jmp wl_save

# The direct scalar entry has already excluded calls, observable state,
# faulting conversions and control flow. Each lane evaluates one row in
# the original order. Load a whole group before storing its 16-byte result.
# Locals 0..2 are the ordinary scalar tail's count, input and output cursors.
w_float_map:
    w_open
    wb 2,2,0x7f
    # The result can reuse slot 5 after all inputs have been consumed.
    mov eax,3
    cmp ebp,eax
    cmova eax,ebp
    cmp r12d,4
    jne 2f
    # Float32 transposes need two temporary columns for triples, four
    # for quadruples. Argument locals always start at index 3.
    cmp ebp,3
    jne 1f
    mov eax,5
    jmp 2f
1:  cmp ebp,4
    jne 2f
    mov eax,8
2:  call w_byte
    wb 0x7b
    call w_map_region
    mov r11d,4
    cmp r12d,4
    je 1f
    mov r11d,2
1:  wb 0x02,0x40,0x20,0,0x41
    mov eax,r11d
    call w_byte
    wb 0x49,0x0d,0,0x03,0x40
    cmp ebp,2
    jbe 2f
    cmp ebp,4
    ja 1f                          # wider groups load at their first use
    call w_float_columns
    jmp 1f
2:  wb 0x20,1,0xfd,0,0x44,1,0,0x21,3
    cmp ebp,2
    jne 1f
    wb 0x20,1,0xfd,0,0x44,1,16,0x21,4
    call w_float_split
1:  wb 0x20,2
    call w_float_lanes
    wb 0xfd,0x0b,0x44,1,0
    wb 0x20,1,0x41
    mov eax,ebp
    shl eax,4
    call w_signed                  # 64 and larger need two signed LEB bytes
    wb 0x6a,0x21,1,0x20,2,0x41,16,0x6a,0x21,2
    wb 0x20,0,0x41
    mov eax,r11d
    call w_byte
    wb 0x6b,0x22,0,0x41
    call w_byte
    wb 0x4f,0x0d,0,0x0b,0x0b
    wb 0x20,0,0x45,0x04,0x40,0x0f,0x0b
    jmp .Lmap_tail

# Multi-memory loads use the caller's scratch memory 1. Three or four
# float32 fields can use disjoint vector loads and two-input shuffles.
# The short f64 maps gather individual fields as before.
w_float_columns:
    cmp r12d,4
    je w_float_transpose
    xor r8d,r8d
1:  call w_float_gather
    inc r8d
    cmp r8d,ebp
    jb 1b
    ret

w_float_gather:
    cmp r12d,4
    jne .Lwfc_double
    wb 0x20,1,0x20,1,0x20,1,0x20,1
    wb 0xfd,0x5c,0x42,1          # v128.load32_zero
    lea eax,[r8*4]
    call w_unsigned
    .irp lane,1,2,3
        wb 0xfd,0x56,0x42,1
        imul eax,ebp,\lane
        add eax,r8d
        shl eax,2
        call w_unsigned
        wb \lane
    .endr
    jmp .Lwfc_save
.Lwfc_double:
    wb 0x20,1,0x20,1,0xfd,0x5d,0x43,1
    lea eax,[r8*8]
    call w_unsigned
    wb 0xfd,0x57,0x43,1
    lea eax,[r8+rbp]
    shl eax,3
    call w_unsigned
    wb 1
.Lwfc_save:
    wb 0x21
    lea eax,[r8+3]
    jmp w_byte

# A wide row is a sequence of square blocks, then up to three fields.
# A bit in ebx marks the first column of each loaded block or singleton.
# The first read can name any member. All writes here are local.set, so
# the input remains intact even when several results are on the stack.
w_float_need:
    mov r8d,eax
    mov edx,r11d                   # lanes, two or four
    neg edx
    and r8d,edx
    lea edx,[r8+r11]
    cmp edx,ebp
    ja 1f
    bts ebx,r8d
    jc 2f
    cmp r12d,4
    je w_float_four
    jmp w_float_two
1:  mov r8d,eax
    bts ebx,r8d
    jnc w_float_gather
2:  ret

# Local 3 + first column + position. The index never exceeds 34.
.macro wf_slot op,pos
    wb \op
    lea eax,[r8+3+\pos]
    call w_byte
.endm
.macro wf_block_load row,alignment
    wb 0x20,1,0xfd,0,\alignment,1
    imul eax,ebp,\row
    add eax,r8d
    imul eax,r12d
    call w_unsigned
    wf_slot 0x21,\row
.endm
.macro wf_permute left,right,a,b,c,d
    wf_slot 0x20,\left
    wf_slot 0x20,\right
    wb 0xfd,0x0d
    .irp lane,\a,\b,\c,\d
        wb 4*\lane,4*\lane+1,4*\lane+2,4*\lane+3
    .endr
.endm

# Interleave row pairs, then join their low and high halves. The
# second pass keeps all four columns on the stack until the last read.
w_float_four:
    .irp row,0,1,2,3
        wf_block_load \row,0x42
    .endr
    .irp pair,0,2
        wf_permute \pair,\pair+1,0,4,1,5
        wf_permute \pair,\pair+1,2,6,3,7
        wf_slot 0x21,\pair+1
        wf_slot 0x21,\pair
    .endr
    .irp half,0,1
        wf_permute \half,\half+2,0,1,4,5
        wf_permute \half,\half+2,2,3,6,7
    .endr
    .irp col,3,2,1,0
        wf_slot 0x21,\col
    .endr
    ret

w_float_two:
    wf_block_load 0,0x43
    wf_block_load 1,0x43
    wf_permute 0,1,0,1,4,5
    wf_permute 0,1,2,3,6,7
    wf_slot 0x21,1
    wf_slot 0x21,0
    ret

# Each selector names a whole float in the concatenated pair. No
# arithmetic is performed on the lane bits during deinterleaving.
.macro wf_shuffle left,right,a,b,c,d
    wb 0x20,\left,0x20,\right,0xfd,0x0d
    .irp lane,\a,\b,\c,\d
        wb 4*\lane,4*\lane+1,4*\lane+2,4*\lane+3
    .endr
.endm
w_float_transpose:
    .irp i,0,1,2
        wb 0x20,1,0xfd,0,0x44,1,16*\i,0x21,3+\i
    .endr
    cmp ebp,4
    je .Lwfc_four
    # ABC at three aligned offsets. The two temporaries hold
    # (x2,y2,x3,y3) and (y0,z0,y1,z1) in that order.
    wf_shuffle 4,5,2,3,5,6
    wb 0x21,6
    wf_shuffle 3,4,1,2,4,5
    wb 0x21,7
    wf_shuffle 3,6,0,3,4,6
    wf_shuffle 7,6,0,2,5,7
    wf_shuffle 7,5,1,3,4,7
    jmp .Lwfc_store
.Lwfc_four:
    wb 0x20,1,0xfd,0,0x44,1,48,0x21,6
    .irp pair,0,2
        wf_shuffle 3+\pair,4+\pair,0,1,4,5
        wb 0x21,7+\pair
        wf_shuffle 3+\pair,4+\pair,2,3,6,7
        wb 0x21,8+\pair
    .endr
    wf_shuffle 7,9,0,2,4,6
    wf_shuffle 7,9,1,3,5,7
    wf_shuffle 8,10,0,2,4,6
    wf_shuffle 8,10,1,3,5,7
    wb 0x21,6
.Lwfc_store:
    wb 0x21,5,0x21,4,0x21,3
    ret

# Deinterleave (x,y) pairs without changing the public row format.
w_float_split:
    wb 0x20,3,0x20,4,0xfd,0x0d
    cmp r12d,4
    jne 1f
    wb 0,1,2,3,8,9,10,11,16,17,18,19,24,25,26,27
    wb 0x21,5,0x20,3,0x20,4,0xfd,0x0d
    wb 4,5,6,7,12,13,14,15,20,21,22,23,28,29,30,31
    jmp 2f
1:  wb 0,1,2,3,4,5,6,7,16,17,18,19,20,21,22,23
    wb 0x21,5,0x20,3,0x20,4,0xfd,0x0d
    wb 8,9,10,11,12,13,14,15,24,25,26,27,28,29,30,31
2:  wb 0x21,4,0x20,5,0x21,3
    ret

# wl_copy retained the validated scalar entry in the cache. Skip its
# local group (3), seal check (6) and NaN literal (1 + width), then
# translate the expression up to the final tee, gets, ne, select and end.
w_float_lanes:
    xor ebx,ebx
    mov rax,r15
    shl rax,4
    mov r9,[w_meta+rax]
    mov r10d,[r9-4]
    lea r10,[r9+r10-9]
    lea r9,[r9+r12+10]
    cmp r12d,4
    jne 1f
    wb 0x43,0,0,0xc0,0x7f,0xfd,0x13
    jmp .Lwfv_next
1:  wb 0x44,0,0,0,0,0,0,0xf8,0x7f,0xfd,0x14
.Lwfv_next:
    cmp r9,r10
    ja stream_policy
    je .Lwfv_result
    movzx eax,byte ptr [r9]
    inc r9
    cmp al,0x20
    je .Lwfv_read
    cmp r12d,4
    jne 1f
    mov r8d,0xe1
    jmp 2f
1:  sub eax,14
    mov r8d,0xed
2:  cmp eax,0x8c                  # neg
    je 3f
    sub eax,0x91                  # sqrt, add, sub, mul, div
    cmp eax,4
    ja stream_policy
    lea r8d,[r8+rax+2]
3:  wb 0xfd
    mov eax,r8d
    call w_unsigned
    jmp .Lwfv_next
.Lwfv_read:
    cmp r9,r10
    jae stream_policy
    movzx eax,byte ptr [r9]
    inc r9
    cmp eax,ebp
    jae stream_policy
    cmp ebp,4
    jbe 1f
    push rax
    call w_float_need
    pop rax
1:  add eax,3
    wb 0x20
    call w_byte
    jmp .Lwfv_next
.Lwfv_result:
    wb 0x22,5,0x20,5,0x20,5,0xfd
    mov eax,0x42
    cmp r12d,4
    je 1f
    mov eax,0x48
1:  call w_byte
    wb 0xfd,0x52                  # canonicalize NaN lanes with bitselect
    ret
