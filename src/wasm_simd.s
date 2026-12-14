# Pair consecutive rows of a pure scalar kernel. The caller explicitly
# selects SIMD. Refuse any instruction without a lane-wise equivalent.
w_simd_usage:
    error "E08 --simd requires --target wasm32 --batch and a straight-line integer kernel without calls, remaining division or variable shifts"

w_vector_locals:
    test rbp,rbp
    jz w_simd_usage
    wb 2,2,0x7f
    mov rax,r15
    shl rax,4
    mov eax,[w_meta+rax+12]
    add rax,rbp
    call w_unsigned
    wb 0x7b
    ret

# Keep the interleaved map ABI. Read both complete rows before writing
# any lanes. The preflight in w_map applies to the entire region.
w_vector_loop:
    wb 0x02,0x40,0x03,0x40
    wb 0x20,0,0x41,2,0x49,0x0d,1  # exit at zero or one row
    xor ebx,ebx
1:  wb 0x20,1
    cmp rbp,1
    jne 2f
    wb 0xfd,0,3,0                 # contiguous unary v128.load
    jmp 3f
2:  wb 0x20,1,0xfd,0x0a,3
    lea rax,[rbx*8]
    call w_unsigned
    wb 0xfd,0x57,3
    lea rax,[rbx+rbp]
    shl rax,3
    call w_unsigned
    wb 1                          # second row into high lane
3:  wb 0x21
    lea rax,[rbx+3]
    call w_unsigned
    inc ebx
    cmp rbx,rbp
    jb 1b
    wb 0x20,2
    call w_vector_body
    wb 0xfd,0x0b,3,0              # v128.store
    wb 0x20,1,0x41
    mov rax,rbp
    shl rax,4
    call w_signed
    wb 0x6a,0x21,1
    wb 0x20,2,0x41,16,0x6a,0x21,2
    wb 0x20,0,0x41,2,0x6b,0x21,0
    wb 0x0c,0,0x0b,0x0b
    wb 0x20,0,0x45,0x04,0x40,0x0f,0x0b
    ret

.section .rodata
# Scalar opcode and corresponding SIMD subopcode. Comparisons produce
# masks. Normalize only at i64.extend_i32_u, never before bitselect.
w_lanes:
    .byte 0x51,0xd6, 0x52,0xd7, 0x53,0xd8, 0x55,0xd9
    .byte 0x57,0xda, 0x59,0xdb, 0x7c,0xce, 0x7d,0xd1
    .byte 0x7e,0xd5, 0x83,0x4e, 0x84,0x50, 0x85,0x51
    .byte 0x71,0x4e, 0x72,0x50, 0x1b,0x52
w_lanes_end:
.text
w_vector_body:
    mov rax,r15
    shl rax,4
    mov r9,[w_meta+rax]
    mov r10,[w_meta+rax+16]
    dec r10                       # exclude the function end
.Llane_step:
    cmp r9,r10
    ja w_simd_usage
    je .Llane_done
    mov al,[r9]
    inc r9
    cmp al,0x42
    je .Llane_constant
    cmp al,0xad
    je .Llane_normalize
    cmp al,0x50
    je .Llane_zero
    cmp al,0x20
    jb .Llane_opcode
    cmp al,0x22
    jbe .Llane_local
.Llane_opcode:
    mov esi,offset w_lanes
1:  cmp al,[rsi]
    je 2f
    add rsi,2
    cmp rsi,offset w_lanes_end
    jb 1b
    jmp w_simd_usage
2:  movzx eax,byte ptr [rsi+1]
    wb 0xfd
    call w_unsigned
    jmp .Llane_step
.Llane_normalize:
    wb 0x42,1,0xfd,0x12,0xfd,0x4e
    jmp .Llane_step
.Llane_zero:
    wb 0x42,0,0xfd,0x12,0xfd,0xd6,1
    jmp .Llane_step
.Llane_done:
    ret

.Llane_constant:
    lea rsi,[r9-1]
1:  cmp r9,r10
    jae w_simd_usage
    inc r9
    test byte ptr [r9-1],128
    jnz 1b
    mov rcx,r9
    sub rcx,rsi
    # Constant right shifts take one scalar i32 count for both lanes.
    # All compiler-emitted shifts have counts in [0,63].
    cmp rcx,2
    jne 2f
    cmp byte ptr [rsi+1],63
    ja 2f
    cmp r9,r10
    jae 2f
    cmp byte ptr [r9],0x87
    je 3f
    cmp byte ptr [r9],0x88
    jne 2f
3:  mov al,[rsi+1]
    wb 0x41
    call w_byte
    wb 0xfd
    mov al,[r9]
    add al,0x45                   # shr_s -> 0xcc, shr_u -> 0xcd
    call w_byte
    wb 1
    inc r9
    jmp .Llane_step
2:
    call w_copy
    wb 0xfd,0x12                  # i64x2.splat
    jmp .Llane_step

# Frame and arity limits keep scalar local numbers below 16384.
# Skip count and two i32 cursors in the vector map function.
.Llane_local:
    call w_byte
    cmp r9,r10
    jae w_simd_usage
    movzx eax,byte ptr [r9]
    inc r9
    test al,128
    jz 1f
    cmp r9,r10
    jae w_simd_usage
    movzx edx,byte ptr [r9]
    inc r9
    test dl,128
    jnz w_simd_usage
    and eax,127
    shl edx,7
    or eax,edx
1:  add eax,3
    call w_unsigned
    jmp .Llane_step
