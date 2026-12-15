# Optional reuse of complete local proof scopes. The ordinary session still
# uses the whole-source key. The two formats never share a supervisor.
str incremental_flag, "--incremental"
.equ I_HEADER,8*KEY_FLAGS
.equ I_GLOBAL,0
.equ I_LOCAL,4
.equ I_COUNT,8
.equ I_NAME,12
.equ I_BODY,16
# Private scratch index at the unused end of the worker mapping.
.equ I_INDEX,KEY_MAX-4*65536
# Each declaration has one local section and at most three definitions.
# Allow another local section for a separate result spec.
.if I_HEADER+SCRIPT_LIMIT+I_BODY*(4*F_MAX+1)+8*Q_LIMIT > I_INDEX
    .error "scope keys exceed session storage"
.endif
.bss
.balign 8
incremental: .quad 0
scope_start: .quad 0
scope_prior: .quad 0
scope_covered: .quad 0
scope_dirty: .quad 0
# One bit per 16-bit symbol fingerprint. Collisions force more checking.
scope_bits: .skip 8192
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

# A record contains four u32s, two byte strings and one (relative check
# endpoint, expected polarity) pair per query. Include query-free scopes
# so their local work cannot hide a dependency in the next global slice.
# A nonzero name offset identifies an export. Its global bytes include
# the full signature, and its second string is the defining expression.
scope_definition:
    mov [scope_start],r10
    xor r8d,r8d
    jmp .Lscope_record
scope_close:
    cmp qword ptr [incremental],0
    je .Lscope_done
    mov r8,[nqueries]
    sub r8,[scope_covered]
    cmp r8,Q_LIMIT
    ja solver_error
    xor r11d,r11d
.Lscope_record:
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
    cmp rcx,I_INDEX
    ja large
    mov rcx,rax
    mov rax,r9
    sub rax,rsi
    mov [rdi+I_GLOBAL],eax
    mov rax,r10
    sub rax,r9
    mov [rdi+I_LOCAL],eax
    mov [rdi+I_COUNT],r8d
    test r11,r11
    jz 2f
    cmp r11,r9
    jae solver_error
    sub r11,rsi
    jbe solver_error
2:  mov [rdi+I_NAME],r11d
    add rdi,I_BODY
    rep movsb
    test r8,r8
    jz 2f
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
2:  mov [session_end],rdi
    mov [scope_prior],r10
    mov rax,[nqueries]
    mov [scope_covered],rax
.Lscope_done:
    ret

# r15 is the old cursor, rbp the new one. Validate both retained copies
# before interpreting even the first record.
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

# The emitter uses unquoted identifiers and separates SMT tokens with
# parentheses or whitespace. Consume one token, including its delimiter.
# Input [rsi,rdi), output a bit index in eax, clobbers ecx. The same
# operation reads an exported name and every possible use, even nullary
# calls, arguments to other functions and calls in generated contracts.
scope_token:
    xor eax,eax
1:  cmp rsi,rdi
    jae 2f
    movzx ecx,byte ptr [rsi]
    inc rsi
    cmp ecx,32
    jbe 2f
    cmp ecx,40
    je 2f
    cmp ecx,41
    je 2f
    imul eax,eax,33
    add eax,ecx
    jmp 1b
2:  movzx eax,ax
    ret

# CF means that the bytes may mention an affected symbol. Empty tokens
# can trigger a conservative hit when a symbol maps to bit zero.
scope_affected:
    cmp qword ptr [scope_dirty],0
    je 2f
1:  cmp rsi,rdi
    jae 2f
    call scope_token
    bt [scope_bits],eax
    jnc 1b
    ret
2:  clc
    ret

.include "src/dispatch.s"

# Differences in opaque globals or signatures still invalidate the tail.
# Otherwise propagate each change forward through all dependent exports.
# A local proof is reusable only if its bytes, checks and polarities match
# and no affected export can influence its result.
scope_match:
    xor eax,eax
    test r15,r15
    jz .Lmatch_done
    lea rdx,[r15+I_BODY]
    cmp rdx,r11
    ja .Ldrop_remaining
    cmp [r15+I_GLOBAL],r8d
    jne .Ldrop_remaining
    mov ecx,[r15+I_NAME]
    cmp ecx,[rbp+I_NAME]
    jne .Ldrop_remaining
    mov esi,[r15+I_LOCAL]
    add rsi,r8
    mov edi,[r15+I_COUNT]
    lea rsi,[rsi+rdi*8]
    add rdx,rsi
    cmp rdx,r11
    ja .Ldrop_remaining
    lea rsi,[r15+I_BODY]
    lea rdi,[rbp+I_BODY]
    mov rcx,r8
    test rcx,rcx
    jz 1f
    repe cmpsb
    jne .Ldrop_remaining
    lea rsi,[rbp+I_BODY]
    call scope_affected
    jc .Ldrop_remaining
1:  mov rcx,[r15+I_LOCAL]         # byte length and count
    lea rsi,[r15+r8+I_BODY]
    mov r15,rdx
    cmp rcx,[rbp+I_LOCAL]
    jne .Lscope_change
    mov rcx,rdx
    sub rcx,rsi
    repe cmpsb
    jne .Lscope_change
    lea rsi,[rbp+r8+I_BODY]
    lea rdi,[rsi+r9]
    test r10,r10
    jnz .Lscope_proof
    call scope_affected
    jnc .Lscope_clean
    # Only byte-identical exports with indirect dependencies qualify.
    mov rdx,rbp
    sub rdx,[session_key]
    jmp .Lscope_mark
.Lscope_proof:
    call dispatch_affected
    jc .Lscope_miss
.Lscope_clean:
    mov eax,1
    ret
.Lscope_change:
    xor edx,edx
.Lscope_mark:
    mov esi,[rbp+I_NAME]
    test esi,esi
    jz .Lscope_miss
    add rsi,rbp
    add rsi,I_BODY
    lea rdi,[rbp+r8+I_BODY]
    call scope_token
    bts [scope_bits],eax
    jnc 1f
    xor edx,edx                    # disable the slot after any collision
1:  mov rcx,[session_key]
    mov [rcx+I_INDEX+rax*4],edx
    mov byte ptr [scope_dirty],1
.Lscope_miss:
    xor eax,eax
.Lmatch_done:
    ret
.Ldrop_remaining:
    xor eax,eax
    xor r15d,r15d
    ret

# Consume the private worker's transcript once. Erase only a matched
# balanced scope. Blanks preserve every remaining diagnostic's Q_PREFIX.
# Keep fresh queries in source order, moving records only toward the front.
scope_filter:
    mov qword ptr [dispatch_budget],SCRIPT_LIMIT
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
    test r10,r10                  # never blank an export
    jz .Lscope_advance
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
