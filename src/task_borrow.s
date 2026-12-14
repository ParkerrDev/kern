# A storage declaration owns two effect bits, read and write. A borrow
# keeps the original bit index and address. Locals have no storage bits.
# No runtime address, new stack slot or lifetime token is produced.
.equ T_SHARED,1
.equ T_EXCLUSIVE,2
.bss
t_storage_bits: .quad 0
t_effect_bytes: .quad 0
t_forbidden: .skip 4096/4
.text
t_bad_storage:
    error "E95 borrow requires a task buffer, words array, map32 or global variable"
str t_loan_blocked, "E96 active borrow prevents this access to "
str t_loan_shared, "E97 write requires exclusive access to "
str t_loan_call, "E98 call to "
str t_loan_root, " conflicts with active borrow of "
str t_update_root, " conflicts with reserved update of "
t_conflict:
    mov r8d,offset t_loan_blocked
    jmp .Lloan_name
t_not_writable:
    mov r8d,offset t_loan_shared
.Lloan_name:
    mov r9,[rbx]
    add r9,2
    cat rax,r8,r9
    mov rdi,rax
    jmp fail

# Resolve the first conflicting bit to an original storage name.
# The scan is only on the error path. Skip imports and the one
# optional secret, which has no ordinary storage index.
t_call_conflict:
    and rdx,[t_forbidden+rcx]
    bsf rdx,rdx
    and edx,-2
    lea rdx,[rdx+rcx*8]
    mov r8,[rax]
    add r8,2
    mov rsi,[symbols_imports]
1:  cmp rsi,[t_current]
    jae t_bad_storage
    cmp [rsi+T_STORAGE],rdx
    je 2f
    add rsi,T_SIZE
    jmp 1b
2:  mov r9,[rsi]
    add r9,2
    mov r10d,offset t_loan_root
    cmp qword ptr [rsi+T_LOANS],0
    jne 3f
    mov r10d,offset t_update_root
3:  cat rax,t_loan_call,r8,r10,r9
    mov rdi,rax
    jmp fail

# Each task procedure has 32 parameter sorts followed by a bitmap
# rounded up to whole words. The lexer can reuse arena memory, so
# explicitly initialize the bitmap even on a fresh declaration.
t_signature:
    mov rcx,[t_storage_bits]
    add rcx,63
    shr rcx,6
    lea rax,[rcx*8]
    mov [t_effect_bytes],rax
    mov rdi,[heap]
    lea rdx,[rdi+rax+256]
    cmp rdx,offset script
    ja large
    mov [rbx+T_PARAMS],rdi
    mov [heap],rdx
    add rdi,256
    xor eax,eax
    rep stosq
    ret

# Direct calls are acyclic. Earlier procedures have complete summaries,
# including effects of borrows, calls and paths that may not execute.
# Imported pure helpers cannot access task storage. Preserve RAX.
t_call_effects:
    cmp rax,[symbols_imports]
    jb 2f
    mov rcx,[t_effect_bytes]
    test rcx,rcx
    jz 2f
    mov rsi,[rax+T_PARAMS]
    mov rdi,[t_current]
    mov rdi,[rdi+T_PARAMS]
1:  sub rcx,8
    mov rdx,[rsi+rcx+256]
    test [t_forbidden+rcx],rdx
    jnz t_call_conflict
    or [rdi+rcx+256],rdx
    test rcx,rcx
    jnz 1b
2:  ret

# RBX is a storage name. A negative loan count means one exclusive
# child. A positive count means that many simultaneous shared children.
t_access_read:
    cmp qword ptr [rbx+T_LOANS],0
    jl t_conflict
    mov rdx,[rbx+T_STORAGE]
    jmp .Leffect
t_access_write:
    cmp qword ptr [rbx+T_PERMISSION],T_SHARED
    je t_not_writable
    cmp qword ptr [rbx+T_LOANS],0
    jne t_conflict
    cmp qword ptr [rbx+T_PERMISSION],T_EXCLUSIVE
    jne 1f
    mov qword ptr [rbx+T_USED],1
1:  mov rdx,[rbx+T_STORAGE]
    or rdx,1
.Leffect:
    cmp rdx,[t_storage_bits]
    jae t_bad_storage
    mov rcx,[t_current]
    mov rcx,[rcx+T_PARAMS]
    bts [rcx+256],rdx
    ret

# borrow [var] local = storage { ... }
# Check acquisition even if the body only consults the length. No
# reborrow can increase the permission of its source. The block owns
# the alias, and any nested loans must end before this one ends.
t_borrow:
    save
    mov r12d,T_SHARED
    cmp qword ptr [tok],T_VAR
    jne 1f
    mov r12d,T_EXCLUSIVE
    call next
1:  call name
    mov r13,rax
    want 61
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_STORAGE],-1
    je t_bad_storage
    mov rbp,[rbx+T_LOANS]
    cmp r12,T_SHARED
    jne 2f
    call t_access_read
    inc qword ptr [rbx+T_LOANS]
    jmp 3f
2:  call t_access_write
    cmp qword ptr [rbx+T_UPDATE],0
    jne t_update_busy
    mov qword ptr [rbx+T_LOANS],-1
3:  mov rdi,r13
    mov rsi,[rbx+T_KIND]
    call t_add
    mov r13,rax
    mov [rax+T_PERMISSION],r12
    .irp field,F_CODE,F_COUNT,T_SORT,T_STORAGE
        mov rcx,[rbx+\field]
        mov [rax+\field],rcx
    .endr

    # A call can only reach the original global, never a local alias.
    # Block writes during shared loans and both operations during
    # exclusive loans. Save one word for exact lexical restoration.
    mov rcx,[rbx+T_STORAGE]
    mov rdx,rcx
    shr rdx,6
    lea r15,[t_forbidden+rdx*8]
    mov r14,[r15]
    mov eax,2
    cmp r12,T_SHARED
    je 4f
    inc eax
4:  shl rax,cl
    or [r15],rax
    call t_block
    mov [r15],r14
    mov [rbx+T_LOANS],rbp
    mov rdi,r13
    mov r13,rax
    call t_unwind
    mov rax,r13
    done

# let value into target = expression;
# Reserve before parsing the initializer, including through task calls.
# Keep the reservation after the store to forbid duplicate writes.
.bss
t_outstanding: .quad 0
.text
str t_into, "v_into"
str t_without, "v_without"
str t_reserved, "E65 update requires a free mutable scalar: "
str t_wrong_write, "E66 expected one same-block write of "
str t_unwritten, "E67 missing write of "
str t_abandon, "E68 return must use without to abandon pending update "
str t_dest, " into "

t_update_busy:
    mov r8d,offset t_reserved
    jmp .Lloan_name

t_reserve_update:
    cmp r12,LET
    jne task_syntax
    call name
    mov rdi,rax
    mov esi,offset t_into
    call streq
    jne task_syntax
    call t_get_name
    mov rbx,rax
    cmp qword ptr [rbx+T_UPDATE],0
    jne t_update_busy
    cmp qword ptr [rbx+T_KIND],T_VAR
    je 1f
    cmp qword ptr [rbx+T_KIND],T_GLOBAL
    jne t_update_busy
    mov rcx,[rbx+T_PERMISSION]
    or rcx,[rbx+T_LOANS]
    jnz t_update_busy
    mov rcx,[rbx+T_STORAGE]
    inc rcx
    bts [t_forbidden],rcx
1:  mov rax,rbx
    ret

t_bind_update:
    mov rcx,[rbp+T_SORT]
    cmp rcx,[rax+T_SORT]
    jne type_error
    mov [rax+T_UPDATE],rbp
    mov [rbp+T_UPDATE],rax
    mov rcx,[nesting]
    mov [rax+T_DUE],rcx
    inc qword ptr [t_outstanding]
    ret

# Resolve exactly one identifier, including the delimiter. An expression
# beginning with the right name is not evidence of storing its value.
t_writeback:
    mov rcx,[rbx+T_UPDATE]
    mov rdx,[nesting]
    cmp [rcx+T_DUE],rdx
    jne .Lbad_write
    cmp qword ptr [tok],ID
    jne .Lbad_write
    call t_get_name
    cmp [rbx+T_UPDATE],rax
    jne .Lbad_write
    cmp qword ptr [tok],59
    jne .Lbad_write
    mov qword ptr [rax+T_USED],1
    mov qword ptr [rax+T_DUE],0
    dec qword ptr [t_outstanding]
    mov rax,[rax+F_CODE]
    call t_local_read
    xor r8d,r8d
    mov rax,[rbx+T_SORT]
    ret
.Lbad_write:
    mov rax,[rbx+T_UPDATE]
    mov r8d,offset t_wrong_write
    jmp .Lupdate_error

# A return only cancels obligations on its own path. The parser must
# still see a store for each in the enclosing fallthrough continuation.
# Check in reverse declaration order, skipping completed updates.
t_check_abandon:
    save
    mov rbx,[t_top]
    mov r12,[t_outstanding]
    mov r13d,offset t_without
1:  sub rbx,T_SIZE
    cmp rbx,[t_current]
    jbe task_syntax
    cmp qword ptr [rbx+T_KIND],LET
    jne 1b
    cmp qword ptr [rbx+T_DUE],0
    je 1b
    test r13,r13
    jz 2f
    cmp qword ptr [tok],ID
    jne .Lneed_without
    call name
    mov rdi,rax
    mov rsi,r13
    call streq
    jne .Lneed_without
    xor r13d,r13d
    jmp 3f
2:  cmp qword ptr [tok],44
    jne .Lneed_without
    call next
3:  cmp qword ptr [tok],ID
    jne .Lneed_without
    call name
    mov rdi,rax
    mov rsi,[rbx]
    call streq
    jne .Lneed_without
    dec r12
    jnz 1b
    done
.Lneed_without:
    mov r8d,offset t_abandon
    jmp .Lloan_name

# Preserve the unwind cursor and lower bound. A global with an active
# reservation cannot have a pre-existing loan. Nested loans are gone.
t_release_update:
    mov rcx,[rax+T_UPDATE]
    cmp qword ptr [rax+T_DUE],0
    jne 2f
    mov qword ptr [rcx+T_UPDATE],0
    mov rcx,[rcx+T_STORAGE]
    cmp rcx,-1
    je 1f
    inc rcx
    btr [t_forbidden],rcx
1:  ret
2:  mov rdx,[rax+T_LINE]
    mov [here],rdx
    mov r8d,offset t_unwritten
.Lupdate_error:
    mov r9,[rax]
    add r9,2
    mov rcx,[rax+T_UPDATE]
    mov r10,[rcx]
    add r10,2
    cat rax,r8,r9,t_dest,r10
    mov rdi,rax
    jmp fail
