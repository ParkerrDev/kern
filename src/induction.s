# Equality kernel for proof-only declarations. Terms in the
# table are immutable. Equality is pointer identity after a full key check.
# A term has an operation, arity and that many children. Operations 1..16
# are free slots, 17 the recursive result and 18 and 19 the fresh elements.
.equ N_ARITY,16
.equ N_PREV,17
.equ N_HEAD,18
.equ N_PEER,19
.equ N_ZERO,20
.equ N_SUCC,21
.equ N_CONS,22
.equ N_IMAGE,23
.equ N_LENGTH,24
.equ N_FALSE,25
.equ N_TRUE,26
.equ N_NOT,27
.equ N_AND,28
.equ N_OR,29
# Fresh secondary heads are values, never parsed as terms.
.equ N_SPLIT_HEAD,96
.equ N_DEF,1
.equ N_REC,2
.equ N_LAW,3
.equ N_SIZE,16+N_ARITY*8
.equ N_ENV,N_PEER*8
.equ N_HINTS,32
# First-order proof sorts. A to Z are independent, arbitrary element
# types. They keep their identities across declarations. A list sort
# also serves as the interned operation for its empty constructor.
.equ S_ITEM,32
.equ S_LIST,64
.equ S_BOOL,S_ITEM+26
.equ S_BITS,S_LIST+26
.equ S_FUN,1024
# Proof declarations use only the first 16 of the 32 parameter slots.
.equ F_SORT,F_TYPES+N_ARITY*8
.equ F_SEQ,F_SORT+8
.equ F_STOP,F_SEQ+8
.data
nat_fuel: .quad 1048576
nat_free: .quad nat_nodes
.bss
nat_nodes: .skip N_SIZE*32768
nat_slots: .skip 65536*8
nat_depth: .quad 0
nat_hints: .skip N_HINTS*8
nat_count: .quad 0
nat_rules: .skip (N_HINTS+1)*16
nat_used: .quad 0
nat_axis: .quad 0
nat_line: .quad 0
.text
nat_limit:
    error "E53 equational proof exceeds its checking budget"

# RDI is the operation, RSI a vector of RDX arguments. Even an adversarial
# collision chain is charged against the same per-compilation budget.
nat_intern:
    cmp rdx,N_ARITY
    ja nat_limit
    mov r8,rdi
    mov r9,rsi
    mov r10,rdi
    mov rcx,rdx
1:  test rcx,rcx
    jz 2f
    dec rcx
    ror r10d,13
    xor r10,[r9+rcx*8]
    imul r10,r10,16777619
    jmp 1b
2:  imul r10d,r10d,0x9e3779b1
    shr r10d,16
3:  sub qword ptr [nat_fuel],1
    jc nat_limit
    mov rax,[nat_slots+r10*8]
    test rax,rax
    jz 5f
    cmp [rax],r8
    jne 4f
    cmp [rax+8],rdx
    jne 4f
    lea rdi,[rax+16]
    mov rsi,r9
    mov rcx,rdx
    repe cmpsq
    je 6f
4:  inc r10w
    jmp 3b
5:  mov rax,[nat_free]
    cmp rax,offset nat_nodes+N_SIZE*32768
    jae nat_limit
    add qword ptr [nat_free],N_SIZE
    mov [nat_slots+r10*8],rax
    mov [rax],r8
    mov [rax+8],rdx
    lea rdi,[rax+16]
    mov rsi,r9
    mov rcx,rdx
    rep movsq
6:  ret

nat_leaf:
    xor edx,edx
    jmp nat_intern
nat_successor:
    push rax
    mov edi,N_SUCC
    mov rsi,rsp
    mov edx,1
    call nat_intern
    pop rcx
    ret

nat_enter:
    sub qword ptr [nat_fuel],1
    jc nat_limit
    inc qword ptr [nat_depth]
    cmp qword ptr [nat_depth],256
    ja nat_limit
    ret

# Evaluate a term in an environment of already evaluated arguments. The
# caller owns the environment. Recursion may only modify our private copy.
nat_eval:
    save
    call nat_enter
    mov rbx,rdi
    mov r12,rsi
    mov rax,[rbx]
    cmp rax,N_PEER
    ja 1f
    mov rax,[r12+rax*8-8]
    jmp .Lnat_rewrite
1:  sub rsp,N_ENV
    mov rdi,rbx
    mov rsi,r12
    mov rdx,rsp
    call nat_children
    mov rdi,[rbx]
    mov rsi,rsp
    mov rdx,[rbx+8]
    cmp rdi,N_LENGTH
    je 1f
    cmp rdi,N_NOT
    jb 4f
    cmp rdi,N_OR
    ja 4f
    call seq_logic
    jmp 3f
4:  cmp rdi,S_BITS
    ja 2f
    call nat_intern
    jmp 3f
1:  mov rdi,[rsp]
    call seq_length
    jmp 3f
2:  call nat_apply
3:  add rsp,N_ENV
.Lnat_rewrite:
    # A single oriented ground equality suffices. No search or assumption
    # about confluence. Failing to reach the same term rejects the law.
    mov rcx,[nat_used]
1:  test rcx,rcx
    jz 2f
    sub rcx,16
    cmp rax,[nat_rules+rcx]
    jne 1b
    mov rax,[nat_rules+rcx+8]
2:  dec qword ptr [nat_depth]
    done

# Length unfolds on constructors only. Each tail passes the same
# depth, fuel and rewriting checks as an explicit recursive call.
seq_length:
    save
    call nat_enter
    cmp qword ptr [rdi],N_CONS
    je 1f
    cmp qword ptr [rdi],S_LIST
    jb 2f
    cmp qword ptr [rdi],S_BITS
    ja 2f
    mov edi,N_ZERO
    call nat_leaf
    jmp .Lnat_rewrite
1:  mov rdi,[rdi+24]
    call seq_length
    call nat_successor
    jmp .Lnat_rewrite
2:  push rdi
    mov edi,N_LENGTH
    mov rsi,rsp
    mov edx,1
    call nat_intern
    pop rcx
    jmp .Lnat_rewrite

# RDI application term, RSI environment, RDX destination argument array.
nat_children:
    save
    mov rbx,rdi
    mov r12,rsi
    mov r13,rdx
    xor r14d,r14d
1:  cmp r14,[rbx+8]
    jae 2f
    mov rdi,[rbx+r14*8+16]
    mov rsi,r12
    call nat_eval
    mov [r13+r14*8],rax
    inc r14
    jmp 1b
2:  done

# RDI definition, RSI private vector. For f(succ(k),a), replace the
# first argument with k and bind prev to f(k,a) in the step expression.
# Recursion on an unknown head stays symbolic.
nat_apply:
    save
    call nat_enter
    mov rbx,rdi
    mov r12,rsi
    cmp qword ptr [rbx+F_NAT],N_DEF
    je .Lnat_base
    mov rax,[r12]
    cmp qword ptr [rbx+F_SEQ],0
    je 1f
    mov rcx,[rbx+F_TYPES]
    cmp [rax],rcx
    je .Lnat_base
    cmp qword ptr [rax],N_CONS
    jne .Lnat_stuck
    mov rcx,[rax+16]
    mov [r12+(N_HEAD-1)*8],rcx
    mov rax,[rax+24]
    cmp qword ptr [rbx+F_STOP],0
    je 2f
    # The left list is nonempty. Refuse to inspect a symbolic peer.
    mov rdx,[r12+8]
    mov rcx,[rbx+F_TYPES+8]
    cmp rcx,5
    je .Lzip_index
    cmp [rdx],rcx
    je .Lzip_stop
    cmp qword ptr [rdx],N_CONS
    jne .Lnat_stuck
    mov rcx,[rdx+16]
    mov [r12+(N_PEER-1)*8],rcx
    mov rcx,[rdx+24]
    jmp .Lzip_tail
.Lzip_index:
    cmp qword ptr [rdx],N_ZERO
    je .Lzip_stop
    cmp qword ptr [rdx],N_SUCC
    jne .Lnat_stuck
    mov rcx,[rdx+16]
.Lzip_tail:
    mov [r12+8],rcx
    jmp 2f
.Lzip_stop:
    mov [r12],rax
    mov rdi,[rbx+F_STOP]
    jmp .Lnat_body
1:  cmp qword ptr [rax],N_ZERO
    je .Lnat_base
    cmp qword ptr [rax],N_SUCC
    jne .Lnat_stuck
    mov rax,[rax+16]
2:  mov [r12],rax
    sub rsp,N_ENV
    mov rdi,rsp
    mov rcx,[rbx+F_COUNT]
    rep movsq
    mov rdi,rbx
    mov rsi,rsp
    call nat_apply
    add rsp,N_ENV
    mov [r12+(N_PREV-1)*8],rax
    mov rdi,[rbx+F_RIGHT]
    jmp .Lnat_body
.Lnat_base:
    mov rdi,[rbx+F_LEFT]
.Lnat_body:
    mov rsi,r12
    call nat_eval
    jmp .Lnat_applied
.Lnat_stuck:
    mov rdx,[rbx+F_COUNT]
    call nat_intern
.Lnat_applied:
    dec qword ptr [nat_depth]
    done

# Instantiate both sides in precisely the same scope.
nat_sides:
    save
    mov rbx,rdi
    mov r12,rsi
    mov rdi,[rbx+F_LEFT]
    call nat_eval
    mov r13,rax
    mov rsi,r12
    mov rdi,[rbx+F_RIGHT]
    call nat_eval
    mov rdx,rax
    mov rax,r13
    done

nat_add_rule:
    call nat_sides
    mov rcx,[nat_used]
    cmp rcx,N_HINTS*16
    ja nat_limit
    mov [nat_rules+rcx],rax
    mov [nat_rules+rcx+8],rdx
    add qword ptr [nat_used],16
    ret

# EDI selects conversion (0), base (1) or successor (2). Every hint is
# an explicit instance of a law checked strictly earlier. In the step,
# the only additional equality is the current law at the predecessor.
nat_case:
    save
    mov ebp,edi
    mov rbx,[current]
    mov qword ptr [nat_used],0
    sub rsp,N_ENV
    mov r12,rsp
    xor r13d,r13d
    cmp qword ptr [rbx+F_COUNT],0
    je 2f
1:  lea rdi,[r13+1]
    call nat_leaf
    mov [r12+r13*8],rax
    inc r13
    cmp r13,[rbx+F_COUNT]
    jb 1b
    mov r14,[nat_axis]
    cmp ebp,1
    jne 2f
    mov edi,N_ZERO
    cmp qword ptr [rbx+F_SEQ],0
    je 7f
    mov rdi,[rbx+F_TYPES+r14*8]
7:  call nat_leaf
    mov [r12+r14*8],rax
2:  mov rdi,r12
    xor esi,esi
    call seq_specialize
    cmp ebp,2
    jne 7f
    cmp qword ptr [rbx+F_SEQ],0
    je 7f
    # Install the hypothesis on the symbolic tail before specializing
    # any earlier lemma. Its right side may itself need the hypothesis.
    mov edi,N_HEAD
    call nat_leaf
    mov [r12+(N_HEAD-1)*8],rax
    mov rdi,rbx
    mov rsi,r12
    call nat_add_rule
7:  xor r13d,r13d
3:  cmp r13,[nat_count]
    jae 4f
    cmp ebp,1
    jne 7f
    bt [seq_step_hints],r13
    jc 8f
7:  sub rsp,N_ENV
    mov r15,[nat_hints+r13*8]
    mov rdi,r15
    mov rsi,r12
    mov rdx,rsp
    call nat_children
    mov rdi,[r15]
    mov rsi,rsp
    call nat_add_rule
    add rsp,N_ENV
8:  inc r13
    jmp 3b
4:  cmp ebp,2
    jne 5f
    cmp qword ptr [rbx+F_SEQ],0
    je 7f
    mov rdi,[r12+(N_HEAD-1)*8]
    mov rsi,[r12+r14*8]
    call seq_cell
    jmp 8f
7:  mov rdi,rbx
    mov rsi,r12
    call nat_add_rule
    mov rax,[r12+r14*8]
    call nat_successor
8:  mov [r12+r14*8],rax
5:  mov rdi,r12
    mov esi,1
    call seq_specialize
    mov rdi,rbx
    mov rsi,r12
    call nat_sides
    add rsp,N_ENV
    mov qword ptr [nat_used],0
    cmp rax,rdx
    je 6f
    cmp ebp,1
    je .Lnat_zero_fail
    cmp ebp,2
    je .Lnat_succ_fail
    error "E54 equality did not reduce to identical terms"
.Lnat_zero_fail:
    error "E55 induction base case failed"
.Lnat_succ_fail:
    cmp qword ptr [rbx+F_SEQ],0
    je 1f
    error "E56 induction cons case failed"
1:  error "E56 induction successor case failed"
6:  done
