str seq_word, "v_seq"
str seq_nil, "v_nil"
str seq_cons, "v_cons"
str seq_head, "v_head"
.bss
seq_mode: .quad 0
seq_head_sort: .quad 0
seq_head_used: .quad 0
seq_step_hints: .quad 0
.text

seq_mismatch:
    error "E57 expected matching sequence proof types"
seq_axis_error:
    error "E58 sequence recursion and induction require a list"

seq_reserved:
    mov rdi,r12
    mov esi,offset seq_nil
    call streq
    je shadow
    mov rdi,r12
    mov esi,offset seq_cons
    call streq
    je shadow
    mov rdi,r12
    mov esi,offset seq_head
    call streq
    je shadow
    ret

# Return an index from 0 through 25. The lexer prefixes names with v_.
seq_letter:
    call name
    cmp byte ptr [rax+3],0
    jne seq_mismatch
    movzx eax,byte ptr [rax+2]
    sub eax,65
    cmp eax,25
    ja seq_mismatch
    ret

seq_element:
    mov esi,offset ty_bool
    call nat_word
    jne seq_letter
    call next
    mov eax,26
    ret

seq_sort:
    want 58
    mov esi,offset ty_nat
    call nat_word
    jne 1f
    call next
    mov eax,5
    ret
1:  cmp qword ptr [tok],91
    jne 2f
    call next
    call seq_element
    push rax
    want 93
    pop rax
    add eax,S_LIST
    ret
2:  call seq_element
    cmp qword ptr [tok],62
    je 3f
    add eax,S_ITEM
    ret
3:  shl eax,5
    add eax,S_FUN
    push rax
    call next
    call seq_element
    pop rdx
    add eax,edx
    ret

# Symbol rows own a null-terminated spelling in the checked text arena.
seq_spelling:
    cmp edi,5
    jne 1f
    mov eax,offset sym_nat
    ret
1:  mov r8d,edi
    mov rdi,[heap]
    cmp rdi,offset script-10
    jae large
    push rdi
    cmp r8d,S_FUN
    jb 2f
    mov eax,r8d
    shr eax,5
    call seq_print_element
    mov al,62
    stosb
    jmp 3f
2:  cmp r8d,S_LIST
    jb 3f
    mov al,91
    stosb
3:  mov eax,r8d
    call seq_print_element
    cmp r8d,S_LIST
    jb 4f
    cmp r8d,S_FUN
    jae 4f
    mov al,93
    stosb
4:  xor eax,eax
    stosb
    mov [heap],rdi
    pop rax
    ret

seq_print_element:
    and eax,31
    cmp eax,26
    je 1f
    add eax,65
    stosb
    ret
1:  mov eax,0x6c6f6f62
    stosd
    ret

# EAX is the sort of the selected parameter. Only lists have a head.
seq_bind_head:
    sub eax,S_LIST
    cmp eax,26
    ja seq_axis_error
    add eax,S_ITEM
    mov [seq_head_sort],rax
    ret

# Each term parser returns its node in RAX and its sort in RDX.
seq_empty:
    want 40
    call seq_element
    add eax,S_LIST
    push rax
    want 41
    mov rdi,[rsp]
    call nat_leaf
    pop rdx
    ret

seq_prepend:
    save
    want 40
    call nat_term
    lea r12,[rdx+S_LIST-S_ITEM]
    sub edx,S_ITEM
    cmp edx,26
    ja seq_mismatch
    push rax
    want 44
    call nat_term
    cmp rdx,r12
    jne seq_mismatch
    mov rsi,rax
    pop rdi
    call seq_cell
    mov r13,rax
    want 41
    mov rax,r13
    mov rdx,r12
    done

seq_length_term:
    call next
    want 40
    call nat_term
    sub edx,S_LIST
    cmp edx,26
    ja seq_mismatch
    push rax
    want 41
    mov edi,N_LENGTH
    mov rsi,rsp
    mov edx,1
    call nat_intern
    pop rcx
    mov edx,5
    ret

# An application has two term children, the function itself and the
# argument. The function is an opaque total parameter, never executable.
seq_image:
    save
    mov r12,rdx
    mov r13,rax
    want 40
    call nat_term
    mov rcx,r12
    shr ecx,5
    cmp edx,ecx
    jne seq_mismatch
    push rax
    push r13
    want 41
    mov edi,N_IMAGE
    mov rsi,rsp
    mov edx,2
    call nat_intern
    add rsp,16
    and r12d,31
    lea rdx,[r12+S_ITEM]
    done

# RDI head, RSI tail. Child order is head followed by tail.
seq_cell:
    push rsi
    push rdi
    mov rsi,rsp
    mov edi,N_CONS
    mov edx,2
    call nat_intern
    add rsp,16
    ret

str seq_zip_word, "v_zip"
str seq_peer, "v_peer"
str seq_cases, "v_cases"
.bss
seq_zip: .quad 0
seq_splits: .quad 0
seq_branch: .quad 0
.text

# zip f(xs,ys,...) = empty | stop | step
# Only a nonempty first list can reach stop. Its head and tail are
# bound there, but there is neither a recursive result nor a peer.
seq_zip_stop:
    cmp qword ptr [rbx+F_COUNT],2
    jb arity
    mov rax,[rbx+F_TYPES+8]
    cmp rax,5
    je 1f
    sub rax,S_LIST
    cmp rax,26
    ja seq_mismatch
1:  or qword ptr [nat_seen],2
    want 124
    call nat_term
    cmp rdx,[rbx+F_SORT]
    jne seq_mismatch
    mov [rbx+F_STOP],rax
    ret

# Left associative Boolean operators. Each right operand goes through
# the ordinary parser depth and fuel limits.
.macro seq_binary lower,token,op
    call \lower
1:  cmp qword ptr [tok],\token
    jne 2f
    cmp rdx,S_BOOL
    jne seq_mismatch
    sub rsp,16
    mov [rsp],rax
    call next
    call \lower
    cmp rdx,S_BOOL
    jne seq_mismatch
    mov [rsp+8],rax
    mov edi,\op
    mov rsi,rsp
    mov edx,2
    call nat_intern
    add rsp,16
    mov edx,S_BOOL
    jmp 1b
2:  ret
.endm
seq_or:
    seq_binary seq_and,K_OR,N_OR
seq_and:
    seq_binary nat_atom,K_AND,N_AND

# RDI operation, RSI evaluated children, RDX arity. The reductions
# cover constants on either side, idempotence and double negation.
seq_logic:
    mov rax,[rsi]
    cmp edi,N_NOT
    je .Lseq_neg
    mov rcx,[rsi+8]
    cmp rax,rcx
    je 3f
    mov r8d,N_TRUE
    cmp edi,N_AND
    je 1f
    mov r8d,N_FALSE
1:  cmp [rax],r8
    je 2f
    cmp [rcx],r8
    je 3f
    xor r8d,N_FALSE ^ N_TRUE
    cmp [rax],r8
    je 3f
    cmp [rcx],r8
    jne nat_intern
2:  mov rax,rcx
3:  ret
.Lseq_neg:
    cmp qword ptr [rax],N_NOT
    je 1f
    cmp qword ptr [rax],N_FALSE
    je 2f
    cmp qword ptr [rax],N_TRUE
    jne nat_intern
    mov edi,N_FALSE
    jmp nat_leaf
1:  mov rax,[rax+16]
    ret
2:  mov edi,N_TRUE
    jmp nat_leaf

# A split is a constructor case analysis, never another assumption.
# The primary induction variable cannot be split a second time.
seq_split_axes:
    call next
    call name
    mov rdi,rax
    call nat_lookup
    cmp rax,[rbx+F_COUNT]
    jae missing
    cmp rax,[nat_axis]
    je .Lseq_duplicate
    bts [seq_splits],rax
    jc .Lseq_duplicate
    mov rax,[rbx+F_TYPES+rax*8]
    cmp rax,5
    je 1f
    cmp rax,S_BOOL
    je 1f
    sub rax,S_LIST
    cmp rax,26
    ja seq_mismatch
1:  cmp qword ptr [tok],44
    je seq_split_axes
    ret
.Lseq_duplicate:
    error "E58 duplicate proof case parameter"

# Enumerate every submask, including zero. Each call starts with a
# new environment and an empty rewrite table, sharing only the budget.
seq_cases_all:
    push rdi
    mov qword ptr [seq_branch],0
1:  mov rdi,[rsp]
    call nat_case
    mov rax,[seq_branch]
    sub rax,[seq_splits]
    and rax,[seq_splits]
    mov [seq_branch],rax
    jnz 1b
    pop rdi
    ret

# RSI=0 before installing the induction hypothesis. Empty cases get
# constants. A successor or cons keeps its predecessor or tail here.
# RSI=1 before the goal. Wrap every nonempty split independently.
seq_specialize:
    cmp qword ptr [seq_splits],0
    jne 1f
    ret
1:  save
    mov r15,[seq_splits]
    mov r13,rsi
    mov r12,rdi
    mov rbx,[current]
2:  bsf r14,r15
    btr r15,r14
    mov rdi,[rbx+F_TYPES+r14*8]
    test r13,r13
    jnz .Lseq_wrap
    cmp rdi,S_BOOL
    jne 3f
    mov edi,N_FALSE
    bt [seq_branch],r14
    adc edi,0
    jmp 4f
3:  bt [seq_branch],r14
    jc 6f
    cmp rdi,5
    jne 4f
    mov edi,N_ZERO
4:  call nat_leaf
    jmp 5f
.Lseq_wrap:
    cmp rdi,S_BOOL
    je 6f
    bt [seq_branch],r14
    jnc 6f
    cmp rdi,5
    jne .Lseq_wrap_list
    mov rax,[r12+r14*8]
    call nat_successor
    jmp 5f
.Lseq_wrap_list:
    lea rdi,[r14+N_SPLIT_HEAD]
    call nat_leaf
    mov rdi,rax
    mov rsi,[r12+r14*8]
    call seq_cell
5:  mov [r12+r14*8],rax
6:  test r15,r15
    jnz 2b
    done
