# Machine operations for the effectful task subset. The compiler never
# takes a code address or an instruction selector from a running program.
.bss
t_io: .quad 0
t_equal: .quad 0
t_error: .quad 0
t_bytes: .quad 0
t_main: .quad 0
t_fs: .quad 0
t_status: .quad 0
t_errno: .quad 0
.text
task_init:
    add qword ptr [stack_budget],8192-320
    mov qword ptr [t_bytes],8
    mov rax,[code_end]
    mov [t_io],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset io_begin
    mov ecx,tx_end-io_begin
    call append_code
    mov edx,tx_equal-io_begin
    add rdx,rax
    mov [t_equal],rdx
    mov edx,tx_error-io_begin
    add rdx,rax
    mov [t_error],rdx
    mov edx,tx_status-io_begin
    mov ecx,[t_status]
    mov [rax+rdx],ecx
    ret
1:  arm TIO
    mov rax,[code_end]
    mov [t_equal],rax
    arm TEQUAL
    mov rax,[code_end]
    mov [t_error],rax
    arm TERROR
    mov rax,[code_end]
    arm TDIE
    cmp qword ptr [t_status],1
    jne 2f
    mov dword ptr [rax],0xd2800020
2:  ret

t_interrupt:
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_interrupt
    mov ecx,tx_int_end-tx_interrupt
    call append_code
    jmp 2f
1:  arm TINT
2:  dual TOK,0x48,0x85,0xc0,0x0f,0x88
    jmp t_reject

# Copy the filesystem adapters once, behind an unconditional jump.
# The code is shared even when the first use is in a skipped branch.
t_fs_init:
    cmp qword ptr [t_fs],0
    jne 3f
    dual JMP,0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [t_fs],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset fs_begin
    mov ecx,fs_end-fs_begin
    call append_code
    jmp 2f
1:  arm TFS
2:  pop rdi
    call patch
3:
    ret

task_finish:
    cmp qword ptr [allow_net],0
    jne t_module
    mov r9,[code_end]
    lea rax,[r9+16]
    sub rax,offset image
    mov [image+24],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_start
    mov ecx,tx_finish-tx_start
    call append_code
    neg eax
    sub eax,7
    mov [r9+19],eax
    jmp 2f
1:  arm TSTART
    mov word ptr [image+18],183
    mov qword ptr [image+112],65536
    add eax,4
    call arm_image_page
    or eax,3
    mov [r9+20],eax
2:  mov eax,[t_bytes]
    mov [r9],eax
    mov rax,[t_main]
    sub rax,offset image
    mov [r9+4],eax
    mov rax,[t_io]
    mov edx,[rax+32]
    add rax,rdx
    sub rax,offset image
    mov [r9+8],eax
    mov rax,[t_error]
    sub rax,offset image
    mov [r9+12],eax
    jmp seal_image

# A module has no ELF entry point. Its host binds the exact length,
# initializes the mapping and supplies the transport call address.
t_module:
    mov dword ptr [image],0x314d544b
    cmp qword ptr [arm_target],0
    je 1f
    mov word ptr [image+18],183
1:  mov rax,[t_main]
    sub rax,offset image
    mov [image+24],rax
    mov rax,[t_bytes]
    mov [image+32],rax
    emit 75,82,78,49
    jmp seal_image

# rax is the compiler's pointer to the beginning of an earlier block.
t_call:
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0xe8
    jmp t_relative
1:  call arm_branch
    bts eax,31
    jmp imm32
t_jump:
    dual JMP,0xe9
t_relative:
    cmp qword ptr [arm_target],0
    jne 1f
    sub rax,[code_end]
    sub eax,4
    jmp imm32
1:  call arm_branch
    jmp imm32
t_reject:
    mov rax,[t_error]
    jmp t_relative
t_hole:
    mov rax,[code_end]
    push rax
    xor eax,eax
    call imm32
    pop rax
    ret
t_prologue:
    dual ENTER,0x55,0x48,0x89,0xe5,0x48,0x81,0xec
    call t_hole
    cmp qword ptr [arm_target],0
    je 1f
    arm FRAME
1:  ret
t_frame:
    mov rax,[framesize]
    add [stack_budget],rax
    add qword ptr [stack_budget],16
    cmp qword ptr [stack_budget],1048576
    ja large
    cmp qword ptr [arm_target],0
    je 1f
    shl eax,2
    or eax,0xd2800002
1:  mov [rdi],eax
    ret

# rbx points to the callee. The caller owns the argument slots.
t_proc_call:
    mov rax,[rbx+F_CODE]
    call t_call
    mov rax,[rbx+F_COUNT]
    test rax,rax
    jz 2f
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x81,0xc4
    shl eax,3
    jmp imm32
1:  shl eax,13
    or eax,0x9100039c
    jmp imm32
2:  ret

# Input in rbx. The buffer extent is always compiler-owned. The mapped
# base is callee-saved. No value in the task language can name a pointer.
t_address:
    mov rax,[rbx+F_CODE]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0xba
    call imm32
    emit 0x4c,0x01,0xfa
    ret
1:  mov ecx,0xd2800002
    call arm_immediate
    arm TBASE
    ret
t_buf_args:
    call t_address
    dual TPTR,0x48,0x89,0xd0
    call push_result
    mov rax,[rbx+F_COUNT]
    call literal
    jmp push_result

# Index is unsigned-checked for both loads and stores. Length is a
# count of elements, with the scale selected only from declaration kind.
t_get:
    call t_address
    mov rax,[rbx+F_COUNT]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x3d
    call imm32
    emit 0x0f,0x83
    jmp 2f
1:  mov ecx,0xd2800003
    call arm_immediate
    arm TREAD
2:  call t_reject
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne 3f
    dual TGET,0x48,0x0f,0xb6,0x04,0x02
    ret
3:  dual INDEX,0x48,0x8b,0x04,0xc2
    ret
t_put:
    dual TPOP1,0x59
    call t_address
    mov rax,[rbx+F_COUNT]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x81,0xf9
    call imm32
    emit 0x0f,0x83
    jmp 2f
1:  mov ecx,0xd2800003
    call arm_immediate
    arm TWRITE
2:  call t_reject
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne 3f
    dual TU8,0x48,0x3d,255,0,0,0,0x0f,0x87
    call t_reject
    dual TPUT,0x88,0x04,0x0a
    ret
3:  dual TSET,0x48,0x89,0x04,0xca
    ret

# edi selects the adapter. esi is its machine arity including hidden
# extents. Pop the prepared operands in reverse evaluation order.
t_io_call:
    xor edx,edx
t_adapter:
    push rdx
    push rdi
    mov eax,esi
    cmp eax,6
    jb 7f
    dual TPOP5,0x41,0x59
7:
    cmp eax,5
    jb 1f
    dual TPOP4,0x41,0x58
1:  cmp eax,4
    jb 2f
    dual TPOP3,0x59
2:  cmp eax,3
    jb 3f
    dual TPOP2,0x5a
3:  cmp eax,2
    jb 4f
    dual TPOP1,0x5e
4:  test eax,eax
    jz 5f
    dual POP,0x5f
5:  pop rdi
    cmp edi,14
    je .Ladapter_put
    cmp edi,15
    je .Ladapter_net
    mov rax,[t_equal]
    cmp edi,9
    je 6f
    mov rax,[t_io]
    jb 7f
    sub edi,10
    mov rax,[t_fs]
7:
    mov edx,[rax+rdi*4]
    add rax,rdx
6:  call t_call
.Ladapter_check:
    pop rdx
    test edx,edx
    jnz 8f
    dual TOK,0x48,0x85,0xc0,0x0f,0x88
    jmp t_reject
8:  ret
.Ladapter_put:
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_put
    mov ecx,tx_put_end-tx_put
    call append_code
    jmp .Ladapter_check
1:  arm TCOPY
    jmp .Ladapter_check
.Ladapter_net:
    # Save the private expression stack across an aligned ABI call.
    dual TNET,0x49,0x89,0xe4,0x48,0x83,0xe4,0xf0,0x41,0xff,0xd5,0x4c,0x89,0xe4
    jmp .Ladapter_check

# STRING is copied as non-executed data in the RX image. No runtime
# address escapes to user code. Append LF for say and fail (edi = 1).
t_string:
    save
    cmp qword ptr [tok],STRING
    jne task_syntax
    mov r12,rdi
    dual JMP,0xe9
    call t_hole
    mov r13,rax
    mov r14,[code_end]
    mov rsi,[lexeme]
    xor ecx,ecx
1:  cmp byte ptr [rsi+rcx],0
    je 2f
    inc ecx
    jmp 1b
2:  mov r15,rcx
    call append_code
    test r12,r12
    jz 3f
    emit 10
    inc r15
3:  mov rax,[code_end]
    sub rax,offset image
    test eax,3
    jz 4f
    emit 0
    jmp 3b
4:  mov rdi,r13
    call patch
    mov rax,r14
    cmp qword ptr [arm_target],0
    jne 5f
    emit 0x48,0x8d,0x05
    call t_relative
    jmp 6f
5:  sub rax,[code_end]
    sar eax,2
    and eax,0x7ffff
    shl eax,5
    or eax,0x10000000
    call imm32
6:  call push_result
    mov rax,r15
    call literal
    call push_result
    call next
    mov rax,r15
    done
