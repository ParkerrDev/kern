# Task slots and calls use words. Within expressions allow f32 and f64
# to remain on the operand stack. No operation can distinguish a NaN's
# payload until to_bits. Canonicalize there and at raw memory boundaries.
.bss
wf_end: .quad 0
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
    cmp rdi,[wf_end]
    jne 2f
    cmp r9,[wf_kind]
    jne 2f
    mov qword ptr [wf_end],0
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
    mov [wf_end],rdi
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
