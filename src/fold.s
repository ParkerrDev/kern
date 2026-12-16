# A fold is the whole function body. Its bound is evaluated once. The
# arbitrary step is scoped separately from the exit-state assumption.
str inv_def, "(define-fun Inv (("
str inv_sep, " Int)("
str inv_body, " Int)) Bool "
str inv_start, "(Inv 0 "
str inv_step, "(Inv (+ 1 "
str inv_call, "(Inv "
str final_name, "fold_result"
str nonneg_msg, "E41 fold count may be negative"
str init_msg, "E42 invariant fails at entry"
str step_msg, "E43 invariant not preserved"
str bound_step, ") (< "
str inv_guard, "(assert (and (<= 0 "
str step_tail, ") "
fold:
    save
    mov rbx,[current]
    cmp qword ptr [rbx+F_ENS],0
    je .Lbad_fold
    cmp qword ptr [rbx+F_RET],0
    jne .Lbad_fold
    mov qword ptr [rbx+F_ABSTRACT],1
    call next
    call name
    mov r12,rax
    want K_IN
    call expr
    call is_int
    mov rbx,rax
    mov r14,[rax]
    ordinary_range rbx,ecx
    jne 1f
    cmp qword ptr [rbx+LO],0
    jge 2f
1:  cat rax,nat_,r14,shut
    mov edi,offset nonneg_msg
    call prove
2:  call slot
    mov rbp,rax
    call store_slot
    # Reserve all three before parsing an initializer with its own locals.
    call slot
    call slot
    want 44
    call name
    mov r13,rax
    want 61
    call expr
    call is_int
    mov r15,[rax]
    lea rax,[rbp-8]
    call store_slot
    xor eax,eax
    call literal
    lea rax,[rbp-16]
    call store_slot
    # rbp = limit offset, rbp-8 = accumulator, rbp-16 = index.
    push [bind_end]
    mov rax,r12
    call integer
    mov rdi,r12
    mov rsi,rax
    lea rcx,[rbp-16]
    call bind
    mov rax,r13
    call integer
    mov rdi,r13
    mov rsi,rax
    lea rcx,[rbp-8]
    call bind
    smt declare_,r12,space,s_int,end1,declare_,r13,space,s_int,end1
    want INV
    mov qword ptr [ghost],1
    # Capture the invariant before installing any step-only bounds.
    sub rsp,GUARD_SIZE
    push rbx
    lea rbx,[rsp+8]
    call capture_condition
    mov r8,[rax]
    smt inv_def,r12,inv_sep,r13,inv_body,r8,end1
    cat rax,inv_start,r15,shut
    mov edi,offset init_msg
    call prove
    smt topush,inv_guard,r12,bound_step,r12,space,r14,end3
    smt assert_,s_fits,r13,end2,assert_,inv_call,r12,space,r13,end2
    pop rdi
    call fold_domains
    mov qword ptr [ghost],0
    web loop
    mov r15,[code_end]
    lea rax,[rbp-16]
    call load_slot
    web limit
    cmp qword ptr [arm_target],0
    je 1f
    mov rax,rbp
    call arm_address
    arm LOOP
    jmp 2f
1:
    emit 0x48,0x3b,0x85
    mov rax,rbp
    call imm32
    emit 0x0f,0x8d
2:
    push [code_end]
    xor eax,eax
    call imm32
    inc qword ptr [nesting]
    mov edi,1
    call guarded_block
    dec qword ptr [nesting]
    call is_int
    mov r8,[rax]
    cat rax,inv_step,r12,step_tail,r8,shut
    mov edi,offset step_msg
    call prove
    smt topop
    lea rax,[rbp-8]
    call store_slot
    web next
    cmp qword ptr [arm_target],0
    je 1f
    lea rax,[rbp-16]
    call arm_address
    arm INC
    mov rax,r15
    call arm_branch
    jmp 2f
1:
    emit 0x48,0xff,0x85
    lea rax,[rbp-16]
    call imm32
    emit 0xe9
    mov rax,r15
    sub rax,[code_end]
    sub eax,4
2:
    call imm32
    pop rdi
    call patch
    add rsp,GUARD_SIZE
    lea rax,[rbp-8]
    call load_slot
    pop rdi
    call unwind
    smt declare_,final_name,space,s_int,end1,assert_,s_fits,final_name,end2
    smt assert_,inv_call,r14,space,final_name,end2
    mov rax,offset final_name
    call integer
    done
.Lbad_fold:
    error "E44 fold needs an integer function with ens"


# The step assumes a signed accumulator and 0 <= i < count. RDI
# describes the count evaluated before the loop. Keep a conservative
# upper bound when no interval is known or the loop cannot execute.
fold_domains:
    mov rdx,[bind_end]
    mov rcx,[rdx-B_SIZE+B_VAL]
    mov rdx,[rdx-2*B_SIZE+B_VAL]
    mov rax,0x8000000000000000
    mov qword ptr [rcx+KNOWN],1
    mov [rcx+LO],rax
    dec rax
    mov [rcx+HI],rax
    ordinary_range rdi,ecx
    jne 1f
    cmp qword ptr [rdi+HI],0
    cmovg rax,[rdi+HI]
1:  dec rax
    mov qword ptr [rdx+KNOWN],1
    mov qword ptr [rdx+LO],0
    mov [rdx+HI],rax
    ret
