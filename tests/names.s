# Drive the actual lexer and scope operations with independently generated records.
.include "src/kern.s"
.bss
.balign 4096
    .skip 4096
.Lguard:
    .skip 4096
.section .rodata
cases:
    .incbin "cases.bin"
.text
.global name_test
name_test:
    # Place a three-byte name and terminator immediately before an
    # inaccessible page. A late split must take the implicit zero path.
    mov dword ptr [.Lguard-4],0x00785f76
    mov edi,offset .Lguard
    mov esi,4096
    xor edx,edx
    mov eax,10
    syscall
    test rax,rax
    jne .Ltest_fail
    mov qword ptr [heap],offset arena
    mov qword ptr [t_top],offset t_symbols
    mov qword ptr [bind_end],offset bindings
    mov ebx,offset cases
.Ltest_step:
    movzx eax,byte ptr [rbx]
    test eax,eax
    jz .Ltest_done
    movzx r12d,word ptr [rbx+1]
    movzx r13d,word ptr [rbx+3]
    lea rdi,[rbx+5]
    add rbx,5
    add rbx,r13
    test al,128
    jz .Ltest_action
    and al,127
    mov edi,offset .Lguard-4
.Ltest_action:
    cmp eax,2
    jbe .Ltest_lex
    cmp eax,3
    je .Ltest_bind
    cmp eax,4
    je .Ltest_pop
    push rdi
    call t_find
    pop rdi
    test rax,rax
    jz .Ltest_pure
    sub rax,offset t_symbols
    imul rcx,r12,T_SIZE
    sub rcx,T_SIZE
    cmp rax,rcx
    jne .Ltest_fail
    jmp .Ltest_local
.Ltest_pure:
    test r12,r12
    jnz .Ltest_fail
.Ltest_local:
    call find_binding
    test rax,rax
    jz .Ltest_missing
    sub rax,offset bindings
    imul rcx,r12,B_SIZE
    sub rcx,B_SIZE
    cmp rax,rcx
    jne .Ltest_fail
    jmp .Ltest_step
.Ltest_missing:
    test r12,r12
    jne .Ltest_fail
    jmp .Ltest_step
.Ltest_lex:
    dec eax
    mov [task_mode],rax
    mov [cursor],rdi
    call next
    cmp [tok],r12
    jne .Ltest_fail
    # In task mode the lookup result is the token itself. End every
    # prefixed spelling, including its NUL, right at the protected page.
    cmp qword ptr [task_mode],0
    je .Ltest_eof
    lea rcx,[r13+2]
    mov edi,offset .Lguard
    sub rdi,rcx
    mov rsi,[lexeme]
    mov [lexeme],rdi
    rep movsb
    mov r8,[cursor]
    call task_keyword
    cmp rax,r12
    jne .Ltest_fail
    cmp r8,[cursor]
    jne .Ltest_fail
    mov dword ptr [.Lguard-4],0x00785f76
.Ltest_eof:
    call next
    cmp qword ptr [tok],0
    jne .Ltest_fail
    jmp .Ltest_step
.Ltest_bind:
    push rdi
    mov esi,LET
    call t_add
    mov qword ptr [rax+T_USED],1
    pop rdi
    xor esi,esi
    xor ecx,ecx
    call bind
    mov qword ptr [rax+B_USED],1
    jmp .Ltest_step
.Ltest_pop:
    imul rdi,r12,T_SIZE
    add rdi,offset t_symbols
    call t_unwind
    imul rdi,r12,B_SIZE
    add rdi,offset bindings
    call unwind
    jmp .Ltest_step
.Ltest_fail:
    mov edi,1
    jmp .Ltest_exit
.Ltest_done:
    xor edi,edi
.Ltest_exit:
    mov eax,60
    syscall
