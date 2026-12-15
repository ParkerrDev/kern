# Optional reuse of complete local proof scopes. The ordinary session still
# uses the whole-source key. The two formats never share a supervisor.
str incremental_flag, "--incremental"
.equ I_HEADER,8*KEY_FLAGS
.equ I_GLOBAL,0
.equ I_LOCAL,4
.equ I_COUNT,8
.equ I_BODY,12
.if I_HEADER+SCRIPT_LIMIT+(I_BODY+8)*Q_LIMIT > KEY_MAX
    .error "scope keys exceed session storage"
.endif
.bss
.balign 8
incremental: .quad 0
scope_start: .quad 0
scope_prior: .quad 0
scope_covered: .quad 0
.text

# Each call pair brackets one outer SMT push/pop. Exported definitions
# follow the pop and belong to the global context of subsequent scopes.
scope_open:
    cmp qword ptr [incremental],0
    je 1f
    mov rax,[nqueries]
    cmp rax,[scope_covered]
    jne solver_error
    mov rax,[script_end]
    mov [scope_start],rax
1:  ret

# Append [global size, local size, count], the two byte slices and one
# (relative check endpoint, expected polarity) pair per query. Omit
# query-free scopes conservatively by leaving them in the next global slice.
scope_close:
    cmp qword ptr [incremental],0
    je .Lscope_done
    mov r8,[nqueries]
    sub r8,[scope_covered]
    jz .Lscope_done
    cmp r8,Q_LIMIT
    ja solver_error
    mov rsi,[scope_prior]
    test rsi,rsi
    jnz 1f
    mov esi,offset script
1:  mov r9,[scope_start]
    mov r10,[script_end]
    cmp r9,rsi
    jb solver_error
    cmp r10,r9
    jbe solver_error
    mov rdi,[session_end]
    mov rax,r10
    sub rax,rsi
    lea rcx,[rax+r8*8+I_BODY]
    add rcx,rdi
    sub rcx,[session_key]
    cmp rcx,KEY_MAX
    ja large
    mov rcx,rax
    mov rax,r9
    sub rax,rsi
    mov [rdi+I_GLOBAL],eax
    mov rax,r10
    sub rax,r9
    mov [rdi+I_LOCAL],eax
    mov [rdi+I_COUNT],r8d
    add rdi,I_BODY
    rep movsb
    imul rsi,[scope_covered],Q_SIZE
    add rsi,offset queries
1:  mov rax,[rsi+Q_PREFIX]
    cmp rax,r9
    jbe solver_error
    cmp rax,r10
    ja solver_error
    sub rax,r9
    stosd
    mov rax,[rsi+Q_POLARITY]
    cmp rax,1
    ja solver_error
    stosd
    add rsi,Q_SIZE
    dec r8
    jnz 1b
    mov [session_end],rdi
    mov [scope_prior],r10
    mov rax,[nqueries]
    mov [scope_covered],rax
.Lscope_done:
    ret

# r15 is the old cursor, rbp the new one. A global difference invalidates
# every later scope. A local difference only consumes this pair. Validate
# the two retained copies before interpreting even the first record.
scope_previous:
    xor r15d,r15d
    mov rax,[rbx+C_LENGTH]
    mov qword ptr [rbx+C_LENGTH],0
    cmp rax,I_HEADER
    jbe .Lprevious_done
    cmp rax,KEY_MAX
    ja .Lprevious_done
    mov rdx,rax
    not rdx
    cmp rdx,[rbx+C_INVERSE]
    jne .Lprevious_done
    lea rsi,[rbx+C_FIRST]
    lea rdi,[rbx+C_SECOND]
    lea r11,[rsi+rax]
    mov rcx,rax
    repe cmpsb
    jne .Lprevious_done
    lea rsi,[rbx+C_FIRST]
    mov rdi,[session_key]
    # The last profile word counts all queries. Local counts are checked
    # independently, so changing one proof need not discard its neighbours.
    mov ecx,I_HEADER-8
    repe cmpsb
    jne .Lprevious_done
    lea r15,[rsi+8]
.Lprevious_done:
    ret

scope_match:
    xor eax,eax
    test r15,r15
    jz .Lmatch_done
    lea rdx,[r15+I_BODY]
    cmp rdx,r11
    ja .Ldrop_remaining
    mov ecx,[r15+I_GLOBAL]
    cmp ecx,[rbp+I_GLOBAL]
    jne .Ldrop_remaining
    mov esi,[r15+I_LOCAL]
    add rsi,rcx
    mov edi,[r15+I_COUNT]
    lea rsi,[rsi+rdi*8]
    add rdx,rsi
    cmp rdx,r11
    ja .Ldrop_remaining
    lea rsi,[r15+I_BODY]
    lea rdi,[rbp+I_BODY]
    # The preamble always makes the first global slice nonempty.
    test rcx,rcx
    jz 1f
    repe cmpsb
    jne .Ldrop_remaining
1:  mov rcx,[r15+I_LOCAL]         # both u32 fields: byte length and count
    mov r15,rdx
    cmp rcx,[rbp+I_LOCAL]
    jne .Lmatch_done
    mov rcx,rdx
    sub rcx,rsi
    repe cmpsb
    sete al
.Lmatch_done:
    ret
.Ldrop_remaining:
    xor r15d,r15d
    ret

# Consume the private worker's transcript once. Erase only a matched
# balanced scope. Blanks preserve every remaining diagnostic's Q_PREFIX.
# Keep fresh queries in source order, moving records only toward the front.
scope_filter:
    call scope_previous
    mov rbp,[session_key]
    add rbp,I_HEADER
    mov r12d,offset queries
    mov r13,r12
    mov r14d,offset script
.Lscope_next:
    mov r8d,[rbp+I_GLOBAL]
    mov r9d,[rbp+I_LOCAL]
    mov r10d,[rbp+I_COUNT]
    add r14,r8
    call scope_match
    imul rcx,r10,Q_SIZE
    test eax,eax
    jnz .Lscope_reuse
    mov rdi,r13
    mov rsi,r12
    shr rcx,3
    rep movsq
    mov r12,rsi
    mov r13,rdi
    jmp .Lscope_advance
.Lscope_reuse:
    add [rbx+C_REUSED],r10
    add r12,rcx
    mov rdi,r14
    mov rcx,r9
    mov al,32
    rep stosb
.Lscope_advance:
    add r14,r9
    lea rbp,[rbp+r8+I_BODY]
    add rbp,r9
    lea rbp,[rbp+r10*8]
    cmp rbp,[session_end]
    jb .Lscope_next
    jne solver_error
    mov rax,[rbx+C_REUSED]
    sub [nqueries],rax
    imul rax,[nqueries],Q_SIZE
    add rax,offset queries
    cmp rax,r13
    jne solver_error
    ret

session_dispatch:
    cmp qword ptr [incremental],0
    je session_verify
    cmp qword ptr [nqueries],0
    je verify
    save
    mov rbx,[session_page]
    mov rax,[nqueries]
    mov [rbx+C_QUERIES],rax
    cmp qword ptr [session_solver],0
    je .Ledit_fresh
    call session_provider
    mov rax,[nqueries]
    cmp rax,[scope_covered]
    jne .Ledit_fresh
    cmp qword ptr [policy_path],0
    jne .Ledit_fresh
    mov rdi,[session_key]
    xor eax,eax
    cmp qword ptr [lawsfile],0
    setne al
    stosq
    profile_words 1
    call scope_filter
    push rbx
    call verify
    pop rbx
    call session_provider
    mov r13,[session_end]
    sub r13,[session_key]
    .irp slot,C_FIRST,C_SECOND
        lea rdi,[rbx+\slot]
        mov rsi,[session_key]
        mov rcx,r13
        rep movsb
    .endr
    mov rax,r13
    not rax
    mov [rbx+C_INVERSE],rax
    mov [rbx+C_LENGTH],r13
    mov eax,2
    mov rcx,[rbx+C_REUSED]
    test rcx,rcx
    jz 1f
    mov eax,3
    cmp rcx,[rbx+C_QUERIES]
    je 1f
    inc eax
1:  mov [rbx+C_RESULT],rax
    done
.Ledit_fresh:
    mov qword ptr [rbx+C_LENGTH],0
    mov qword ptr [rbx+C_RESULT],1
    call verify
    done
