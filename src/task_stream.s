# Loop versioning for x86-64 word streams. A rotated i < parameter loop
# always keeps its checked body. Build a second body in scratch only if
# every instruction belongs to the small straight-line subset below.
# Entry tests can fail without raising an error or touching user memory.
.ifdef TASK_SHIFT
.bss
stream_limit: .quad 0
stream_base: .quad 0
stream_table: .quad 0
stream_capacity: .quad 0
stream_count: .quad 0
stream_body: .skip 512
.text

# R14 points at the entry fixup. R15 holds the original comparison.
# R12 reads the scalar body up to R13. RBP writes at most one byte
# per input byte. All failure exits leave the original code intact.
t_stream_loop:
    cmp qword ptr [arm_target],0
    jne .Lstream_back
    cmp qword ptr [t_opt],0
    je .Lstream_back
    cmp dword ptr [rbx],60
    jne .Lstream_back
    mov eax,r15d
    cmp ah,9
    jne .Lstream_back
    mov rax,[code_end]
    sub rax,r14
    sub rax,4
    cmp rax,512
    ja .Lstream_back
    save
    mov r13,[code_end]
    lea r12,[r14+4]
    mov ebp,offset stream_body
    mov qword ptr [stream_base],0
    mov qword ptr [stream_count],0
    mov qword ptr [stream_limit],0
    movzx eax,r15b
    movzx r9d,byte ptr [mirror_rm+rax-1]
    cmp eax,4
    ja 1f
    add r9d,8
1:  mov r8d,0x7fc8               # RBX, RSI, RDI and R8 through R14
    jmp .Lstream_next
.Lstream_back:
    ret
.Lstream_skip:
    mov rdi,r14
    done

# R8D is the register read whitelist. RAX joins only after a complete
# definition. RCX and RDX are reserved for loop invariants. The induction
# register R9D is read-only until a single final INC.
.Lstream_next:
    mov rcx,r13
    sub rcx,r12
    cmp rcx,3
    jb .Lstream_skip
    movzx eax,byte ptr [r12]
    and al,0xf8
    cmp al,0x48
    jne .Lstream_skip
    movzx edx,byte ptr [r12+1]
    movzx eax,byte ptr [r12+2]
    mov r10d,eax
    shr r10d,3
    and r10d,7
    test byte ptr [r12],4
    jz 1f
    or r10d,8
1:  mov r11d,eax
    and r11d,7
    test byte ptr [r12],1
    jz 2f
    or r11d,8
2:  cmp edx,0x8d
    je .Lstream_lea
    cmp eax,0xc0
    jb .Lstream_memory
    cmp edx,0x81
    je .Lstream_bound
    cmp edx,0xff
    je .Lstream_end
    cmp edx,0x31
    jne 3f
    test r10d,r10d
    jnz 3f
    test r11d,r11d
    jz .Lstream_bit
3:  cmp r11d,r9d
    je .Lstream_skip
    cmp edx,0xf7
    jne 4f
    cmp r10d,2                    # NOT
    jne .Lstream_skip
    jmp .Lstream_rmw
4:  bt r8d,r10d
    jnc .Lstream_skip
    cmp edx,0x89                   # MOV
    je .Lstream_definition
    cmp edx,1                      # ADD, OR, AND, SUB, XOR
    je .Lstream_rmw
    cmp edx,9
    je .Lstream_rmw
    cmp edx,0x21
    je .Lstream_rmw
    cmp edx,0x29
    je .Lstream_rmw
    cmp edx,0x31
    jne .Lstream_skip
.Lstream_rmw:
    bt r8d,r11d
    jnc .Lstream_skip
    jmp .Lstream_three
.Lstream_definition:
    test r11d,r11d
    jnz .Lstream_rmw
    or r8d,1
.Lstream_three:
    mov ecx,3
.Lstream_copy:
    mov rsi,r12
    mov rdi,rbp
    rep movsb
    mov r12,rsi
    mov rbp,rdi
    jmp .Lstream_next

# Exact LEA dst,[source+source+0]. REX.X and REX.B must agree.
.Lstream_lea:
    cmp ecx,5
    jb .Lstream_skip
    and eax,0xc7
    cmp eax,0x44
    jne .Lstream_skip
    cmp byte ptr [r12+4],0
    jne .Lstream_skip
    movzx eax,byte ptr [r12]
    and eax,3
    jz 1f
    cmp eax,3
    jne .Lstream_skip
    mov eax,8
1:  movzx edx,byte ptr [r12+3]
    mov esi,edx
    and esi,7
    lea edi,[rsi+rsi*8]
    cmp edi,edx
    jne .Lstream_skip
    or eax,esi
    bt r8d,eax
    jnc .Lstream_skip
    cmp r10d,r9d
    je .Lstream_skip
    test r10d,r10d
    jnz 2f
    or r8d,1
2:  bt r8d,r10d
    jnc .Lstream_skip
.ifdef TASK_SCAN
    # No displacement is needed for doubling except with base bits 101.
    # R13 would turn into a missing base followed by a disp32.
    and eax,7
    cmp eax,5
    je 3f
    mov eax,[r12]
    and eax,0xffbfffff
    mov [rbp],eax
    add rbp,4
    add r12,5
    jmp .Lstream_next
3:
.endif
    mov ecx,5
    jmp .Lstream_copy

# Only ordinary word loads, merges and stores via [R15 + i*8 + disp].
# An incoming parameter followed by a byte-indexed lookup is distinct.
.Lstream_memory:
    cmp ecx,8
    jb .Lstream_skip
    cmp word ptr [r12],0x8b48
    jne 1f
    cmp eax,0x85
    je .Lstream_table
1:  and eax,0xc7
    cmp eax,0x84
    jne .Lstream_skip
    test byte ptr [r12],1
    jz .Lstream_skip
    movzx eax,byte ptr [r12+3]
    and eax,0xc7
    cmp eax,0xc7
    jne .Lstream_skip
    mov rsi,r12
    lea rdi,[r12+3]
    call t_stream_index
    jne .Lstream_skip
    bt r8d,r10d
    jnc .Lstream_skip
    cmp edx,0x89
    je 2f
    cmp r10d,r9d
    je .Lstream_skip
    cmp edx,0x8b
    je 2f
    cmp edx,0x0b
    je 2f
    cmp edx,0x23
    je 2f
    cmp edx,0x33
    je 2f
    cmp edx,3
    jne .Lstream_skip
2:  mov ecx,8
    jmp .Lstream_copy

# SIB index including REX.X.
t_stream_index:
    movzx eax,byte ptr [rdi]
    shr eax,3
    and eax,7
    test byte ptr [rsi],2
    jz 1f
    or eax,8
1:  cmp eax,r9d
    ret

# Validate an unsigned error edge ending at RSI.
t_stream_edge:
    cmp word ptr [rsi-6],0x830f
    jne 1f
    movsxd rax,dword ptr [rsi-4]
    add rax,rsi
    cmp rax,[t_error]
1:  ret

.Lstream_bound:
    cmp ecx,13
    jb .Lstream_skip
    cmp r10d,7
    jne .Lstream_skip
    cmp r11d,r9d
    jne .Lstream_skip
    lea rsi,[r12+13]
    call t_stream_edge
    jne .Lstream_skip
    mov eax,[r12+3]
    test eax,eax
    jle .Lstream_skip
    mov rdx,[stream_limit]
    test rdx,rdx
    jz 1f
    cmp rax,rdx
    cmova rax,rdx
1:  mov [stream_limit],rax
    mov r12,rsi
    jmp .Lstream_next

# Validate the complete table[parameter + bytes[i]] load. The guard
# in the entry path covers the entire byte range without speculating
# any user loads. The original path handles partial ranges and overflow.
.Lstream_table:
    cmp ecx,39
    jb .Lstream_skip
    cmp qword ptr [stream_base],0
    jne .Lstream_skip
    mov eax,[r12+3]
    call t_stream_parameter
    jc .Lstream_skip
    mov [stream_base],rax
    mov eax,[r12+7]
    and eax,0xfffffffd
    cmp eax,0x8cb60f41
    jne .Lstream_skip
    mov al,[r12+11]
    and al,0xc7
    cmp al,7
    jne .Lstream_skip
    lea rsi,[r12+7]
    lea rdi,[r12+11]
    call t_stream_index
    jne .Lstream_skip
    cmp dword ptr [r12+16],0x48c80148
    jne .Lstream_skip
    cmp byte ptr [r12+20],0x3d
    jne .Lstream_skip
    mov eax,[r12+21]
    cmp eax,256
    jl .Lstream_skip
    sub eax,256
    mov [stream_capacity],rax
    lea rsi,[r12+31]
    call t_stream_edge
    jne .Lstream_skip
    mov eax,[rsi]
    and eax,0xffc7fffb
    cmp eax,0xc7848b49
    jne .Lstream_skip
    movzx edx,byte ptr [rsi+2]
    shr edx,3
    and edx,7
    test byte ptr [rsi],4
    jz 2f
    or edx,8
2:  cmp edx,r9d
    je .Lstream_skip
    and r8d,-2                    # RAX now holds just the byte
    bt r8d,edx
    jnc .Lstream_skip
    mov eax,[rsi+4]
    mov [stream_table],rax
    mov rax,[r12+7]
    mov [rbp],rax
    mov al,[r12+15]
    mov [rbp+8],al
    mov byte ptr [rbp+3],0x84    # movzx eax,byte ptr [...]
    mov eax,[rsi]
    and eax,0x0038ff04
    or eax,0xc2040048            # mov reg,[rdx+rax*8]
    mov [rbp+9],eax
    add rbp,13
    add r12,39
    jmp .Lstream_next

t_stream_parameter:
    test eax,7
    jnz 1f
    cmp eax,16
    jb 1f
    cmp eax,264
    ja 1f
    clc
    ret
1:  stc
    ret

# XOR RAX,RAX, parameter load, optional count check, BT and SETC.
# The count is immutable. Check it once per loop visit even if a prior
# dominating shift already established the original scalar bound.
.Lstream_bit:
    cmp ecx,17
    jb .Lstream_skip
    cmp dword ptr [r12+2],0x8d8b48c0
    jne .Lstream_skip
    mov eax,[r12+6]
    call t_stream_parameter
    jc .Lstream_skip
    cmp qword ptr [stream_count],0
    je 1f
    cmp [stream_count],rax
    jne .Lstream_skip
1:  mov [stream_count],rax
    add r12,10
    cmp dword ptr [r12],0x40f98348
    jne 2f
    cmp ecx,27
    jb .Lstream_skip
    lea rsi,[r12+10]
    call t_stream_edge
    jne .Lstream_skip
    mov r12,rsi
2:  mov eax,[r12]
    and eax,0xf8fffffe
    cmp eax,0xc8a30f48
    jne .Lstream_skip
    movzx edx,byte ptr [r12+3]
    and edx,7
    test byte ptr [r12],1
    jz 3f
    or edx,8
3:  bt r8d,edx
    jnc .Lstream_skip
    # The low byte is ModRM. Only the SETC bytes are fixed.
    mov eax,[r12+3]
    shr eax,8
    cmp eax,0xc0920f
    jne .Lstream_skip
    mov word ptr [rbp],0xc031     # xor eax,eax
    add rbp,2
    or r8d,1
    mov ecx,7
    jmp .Lstream_copy

.Lstream_end:
    cmp ecx,3
    jne .Lstream_skip
    test r10d,r10d
    jnz .Lstream_skip
    cmp r11d,r9d
    jne .Lstream_skip
    cmp qword ptr [stream_limit],0
    je .Lstream_skip
    mov rax,[stream_base]
    or rax,[stream_count]
    jz .Lstream_skip
    mov ax,[r12]
    mov [rbp],ax
    mov al,[r12+2]
    mov [rbp+2],al
    add rbp,3
    sub rbp,offset stream_body
    mov ebx,r9d

    # Scalar fall-through and failed entry checks use the ordinary
    # conditional back edge. No fast-path instruction can branch to it
    # until all word stores for the current iteration are complete.
    emit 0xe9
    call t_hole
    mov r12,rax
    mov rdi,r14
    call patch
    lea r13,[r12-1]
    shr r15,32
    mov rax,r15
    call t_opt_load
    emit 0x48,0x3d
    mov rax,[stream_limit]
    call imm32
    emit 0x0f,0x87
    mov rax,r13
    call t_relative
    emit 0x48,0x39,0xc0           # cmp index,stop
    call t_stream_rm
    emit 0x0f,0x83
    mov rax,r13
    call t_relative
    cmp qword ptr [stream_base],0
    je 1f
    emit 0x48,0x8b,0x95
    mov rax,[stream_base]
    call imm32
    emit 0x48,0x81,0xfa
    mov rax,[stream_capacity]
    call imm32
    emit 0x0f,0x87
    mov rax,r13
    call t_relative
    emit 0x49,0x8d,0x94,0xd7      # lea rdx,[r15+rdx*8+table]
    mov rax,[stream_table]
    call imm32
1:  cmp qword ptr [stream_count],0
    je 2f
    emit 0x48,0x8b,0x8d
    mov rax,[stream_count]
    call imm32
    emit 0x48,0x83,0xf9,64,0x0f,0x83
    mov rax,r13
    call t_relative
2:  mov r14,[code_end]
    mov esi,offset stream_body
    mov rcx,rbp
    call append_code
    emit 0x48,0x3b,0x85           # cmp index,[rbp+stop]
    cmp ebx,8
    jb 3f
    or byte ptr [rdi-3],4
3:  shl ebx,3
    and ebx,56
    or [rdi-1],bl
    mov rax,r15
    cmp eax,127
    ja 4f
    xor byte ptr [rdi-1],0xc0
    emit 0
    mov [rdi-1],r15b
    jmp 5f
4:  call imm32
5:  emit 0x0f,0x85
    mov rax,r14
    call t_relative
    mov rdi,r12
    done

t_stream_rm:
    mov eax,ebx
    and eax,7
    or [rdi-1],al
    cmp ebx,8
    jb 1f
    or byte ptr [rdi-3],1
1:  ret
.endif
