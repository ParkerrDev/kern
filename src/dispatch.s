# Special case for identical local proofs. A callee can depend on an
# edited definition through a branch this particular call never takes.
# Only the compiler's unquoted SMT fragment reaches this scanner.
.bss
.balign 8
dispatch_budget: .quad 0
.text

# CF requests a fresh proof. Check every argument independently, even
# after accepting a call. An affected nullary reference always misses.
dispatch_affected:
    cmp qword ptr [scope_dirty],0
    je .Ldispatch_end
.Ldispatch_next:
    cmp rsi,rdi
    jae .Ldispatch_end
    mov rdx,rsi
    call scope_token
    bt [scope_bits],eax
    jnc .Ldispatch_next
    lea rcx,[rbp+r8+I_BODY]
    cmp rdx,rcx
    jbe .Ldispatch_miss
    cmp byte ptr [rdx-1],40
    jne .Ldispatch_miss
    cmp byte ptr [rsi-1],32
    jne .Ldispatch_miss
    mov rcx,[session_key]
    mov eax,[rcx+I_INDEX+rax*4]
    test eax,eax
    jz .Ldispatch_miss
    add rax,rcx
    push rsi
    push rdi
    call dispatch_call
    pop rdi
    pop rsi
    jnc .Ldispatch_next
.Ldispatch_miss:
    stc
    ret
.Ldispatch_end:
    clc
    ret

# rax = candidate export, [rdx,rsi) = call name including its space.
# Charge for the full record before any comparison. Limit combined work
# across repeated calls, regardless of branch shape and early exits.
dispatch_call:
    save
    mov rbx,rax
    mov ecx,[rbx+I_GLOBAL]
    lea r15,[rbx+I_BODY+rcx]
    mov eax,[rbx+I_LOCAL]
    lea rcx,[rcx+rax+I_BODY]
    cmp [dispatch_budget],rcx
    jb .Ldispatch_unknown
    sub [dispatch_budget],rcx
    mov rbp,rsi
    call dispatch_number
    jc .Ldispatch_unknown
    cmp byte ptr [rsi],32
    je 1f
    cmp byte ptr [rsi],41
    jne .Ldispatch_unknown
1:  mov r14,rax
    mov edi,[rbx+I_NAME]
    lea rdi,[rbx+rdi+I_BODY]
    mov rcx,rbp
    sub rcx,rdx
    lea rax,[rdi+rcx+9]            # "((v_ Int)"
    cmp rax,r15
    ja .Ldispatch_unknown
    mov rsi,rdx
    repe cmpsb
    jne .Ldispatch_unknown
    cmp dword ptr [rdi],0x5f762828 # "((v_"
    jne .Ldispatch_unknown
    lea r12,[rdi+2]
    mov rsi,r12
    lea rax,[r15-5]
2:  cmp rsi,rax
    ja .Ldispatch_unknown
    cmp byte ptr [rsi],32
    je 3f
    inc rsi
    jmp 2b
3:  cmp dword ptr [rsi],0x746e4920 # " Int"
    jne .Ldispatch_unknown
    cmp byte ptr [rsi+4],41
    jne .Ldispatch_unknown
    mov r13,rsi
    sub r13,r12
    mov edi,[rbx+I_LOCAL]
    add rdi,r15
    mov rsi,r15

# r12/r13 hold the first formal's exact spelling, r14 its literal value.
# Follow only leading ite nodes. At an unknown condition, conservatively
# include both arms and the condition. Never cross a let or other binder.
.Ldispatch_tree:
    mov rbx,rsi
    lea rax,[rsi+5]
    cmp rax,rdi
    ja .Ldispatch_scan
    cmp dword ptr [rsi],0x65746928 # "(ite"
    jne .Ldispatch_scan
    cmp byte ptr [rsi+4],32
    jne .Ldispatch_scan
    add rsi,5
    call dispatch_guard
    jc .Ldispatch_scan
    cmp rsi,rdi
    jae .Ldispatch_unknown
    cmp byte ptr [rsi],32
    jne .Ldispatch_unknown
    inc rsi
    mov rbx,rsi
    call dispatch_arm
    jc .Ldispatch_unknown
    test eax,eax
    jnz 1f
    inc rsi
    jmp .Ldispatch_tree
1:  mov rdi,rsi
.Ldispatch_scan:
    mov rsi,rbx
    call scope_affected
    done
.Ldispatch_unknown:
    stc
    done

# Consume exactly one generated term up to the separating space.
# Atoms, nested applications and negative numerals all use this grammar.
dispatch_arm:
    xor ecx,ecx
1:  cmp rsi,rdi
    jae .Ldispatch_miss
    mov dl,[rsi]
    cmp dl,40
    jne 2f
    inc ecx
2:  cmp dl,41
    jne 3f
    sub ecx,1
    jc .Ldispatch_miss
3:  cmp dl,32
    jne 4f
    test ecx,ecx
    jz 5f
4:  inc rsi
    jmp 1b
5:  cmp rsi,rbx
    jbe .Ldispatch_miss
    clc
    ret

# Accept one comparison or a conjunction of two, as produced for ranges.
dispatch_guard:
    lea rax,[rsi+5]
    cmp rax,rdi
    ja .Ldispatch_miss
    cmp dword ptr [rsi],0x646e6128 # "(and"
    jne dispatch_compare
    cmp byte ptr [rsi+4],32
    jne .Ldispatch_miss
    add rsi,5
    call dispatch_compare
    jc .Ldispatch_miss
    mov rbp,rax
    cmp rsi,rdi
    jae .Ldispatch_miss
    cmp byte ptr [rsi],32
    jne .Ldispatch_miss
    inc rsi
    call dispatch_compare
    jc .Ldispatch_miss
    cmp rsi,rdi
    jae .Ldispatch_miss
    cmp byte ptr [rsi],41
    jne .Ldispatch_miss
    inc rsi
    and eax,ebp
    ret

# Operator mask bits are less, equal, greater. Exactly one operand
# must be the first formal. Both operand orders use the same relation.
dispatch_compare:
    lea rax,[rsi+4]
    cmp rax,rdi
    ja .Ldispatch_miss
    cmp byte ptr [rsi],40
    jne .Ldispatch_miss
    mov ax,[rsi+1]
    add rsi,3
    mov edx,2
    cmp ax,0x203d                  # "= "
    je 2f
    mov edx,1
    cmp al,60
    je 1f
    mov edx,4
    cmp al,62
    jne .Ldispatch_miss
1:  cmp ah,32
    je 2f
    cmp ah,61
    jne .Ldispatch_miss
    cmp byte ptr [rsi],32
    jne .Ldispatch_miss
    inc rsi
    or edx,2
2:  cmp rsi,rdi
    jae .Ldispatch_miss
    cmp byte ptr [rsi],118         # "v"
    jne 3f
    call dispatch_formal
    jc .Ldispatch_miss
    cmp byte ptr [rsi],32
    jne .Ldispatch_miss
    inc rsi
    call dispatch_number
    jc .Ldispatch_miss
    cmp r14,rax
    jmp 4f
3:  call dispatch_number
    jc .Ldispatch_miss
    cmp byte ptr [rsi],32
    jne .Ldispatch_miss
    inc rsi
    call dispatch_formal
    jc .Ldispatch_miss
    cmp rax,r14
4:  mov ecx,1
    jb 5f
    mov ecx,2
    je 5f
    mov ecx,4
5:  cmp byte ptr [rsi],41
    jne .Ldispatch_miss
    inc rsi
    xor eax,eax
    test edx,ecx
    setnz al
    ret

# Both operand readers leave at least one delimiter byte for the caller.
dispatch_formal:
    lea rcx,[rsi+r13]
    cmp rcx,rdi
    jae .Ldispatch_miss
    push rdi
    mov rdi,r12
    mov rcx,r13
    repe cmpsb
    pop rdi
    jne .Ldispatch_miss
    clc
    ret

dispatch_number:
    cmp rsi,rdi
    jae .Ldispatch_miss
    xor eax,eax
    movzx ecx,byte ptr [rsi]
    sub ecx,48
    cmp ecx,9
    ja .Ldispatch_miss
1:  imul rax,rax,10
    jo .Ldispatch_miss
    add rax,rcx
    jo .Ldispatch_miss
    inc rsi
    cmp rsi,rdi
    jae .Ldispatch_miss
    movzx ecx,byte ptr [rsi]
    sub ecx,48
    cmp ecx,9
    jbe 1b
    clc
    ret
