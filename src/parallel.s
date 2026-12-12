# A single eager conjunction at the pure entry point. Linux snapshots
# the address space. The only returned data is a two-valued exit status.
str parallel_flag, "--parallel"
.bss
allow_parallel: .quad 0
parallel_seen: .quad 0
.section .rodata
pair_start:
    mov edi,17                  # clone(SIGCHLD, NULL, NULL, NULL, 0)
    xor esi,esi
    xor edx,edx
    xor r10d,r10d
    xor r8d,r8d
    mov eax,56
    syscall
    test rax,rax
    jns 1f
    mov edi,74
    mov eax,60
    syscall
    ud2
1:  .byte 0x0f,0x85             # parent skips to the right operand
pair_start_end:
pair_finish:
    lea edi,[rax+48]
    mov eax,60
    syscall
    ud2
pair_finish_end:
pair_join:
    mov r8,rax                  # right predicate
    mov rdi,[rsp]               # exact positive child PID
    mov rsi,rsp                 # reuse the private saved PID word for status
    xor edx,edx
    xor r10d,r10d
    mov eax,61                  # wait4(pid, &status, 0, NULL)
    syscall
    cmp rax,rdi
    jne 2f
    mov eax,[rsp]
    add rsp,8
    sub eax,0x3000
    jz 1f
    cmp eax,0x100
    jne 2f
1:  shr eax,8
    and eax,r8d
    jmp 3f
2:  mov edi,74
    mov eax,60
    syscall
    ud2
3:
pair_join_end:
.text
.macro pair_code op, block
    cmp qword ptr [arm_target],0
    je 1f
    arm \op
    jmp 2f
1:  mov esi,offset \block
    mov ecx,\block\()_end-\block
    call append_code
2:
.endm

parallel_policy:
    error "E81 --parallel requires one unconditional both in pure main and forbids --io and --raw"
parallel_pair:
    save
    cmp qword ptr [allow_parallel],1
    jne parallel_policy
    cmp qword ptr [parallel_seen],0
    jne parallel_policy
    cmp qword ptr [ghost],0
    jne parallel_policy
    cmp qword ptr [nesting],0
    jne parallel_policy
    mov rax,[current]
    cmp rax,[entry]
    jne parallel_policy
    inc qword ptr [parallel_seen]
    call next
    want 40
    pair_code PAIR,pair_start
    mov r12,[code_end]
    xor eax,eax
    call imm32
    # Disallow moves and nested splits. Do not assume either predicate
    # when checking the other, even if the first is statically false.
    inc qword ptr [nesting]
    call expr
    call is_bool
    mov r13,[rax]
    want 44
    pair_code FINISH,pair_finish
    mov rdi,r12
    call patch
    call push_result
    call expr
    call is_bool
    mov r14,[rax]
    dec qword ptr [nesting]
    want 41
    pair_code JOIN,pair_join
    cat rax,s_and,r13,space,r14,shut
    call boolean
    done
