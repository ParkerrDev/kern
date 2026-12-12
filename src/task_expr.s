# Return sort 0 for integers and 1 for Booleans. Every expression
# leaves exactly one value in the target result register.
t_int:
    call t_expr
    test eax,eax
    jnz need_int
    ret
t_expr:
    mov edi,1
t_prec:
    save
    inc qword ptr [depth]
    cmp qword ptr [depth],128
    ja large
    mov ebp,edi
    call t_atom
    mov r12,rax
.Lte_more:
    mov r13,offset operators
    mov rax,[tok]
1:  cmp dword ptr [r13],0
    je .Lte_done
    cmp [r13],eax
    je 2f
    add r13,32
    jmp 1b
2:  mov r14d,[r13+4]
    cmp r14d,ebp
    jb .Lte_done
    call next
    cmp r14d,2
    jbe .Lte_short
    call push_result
    lea edi,[r14+1]
    call t_prec
    cmp rax,r12
    jne type_error
    cmp r14d,3
    je 3f
    test eax,eax
    jnz need_int
3:  dual SWAP,0x48,0x89,0xc1,0x58
    cmp r14d,4
    ja .Lte_math
    cmp qword ptr [arm_target],0
    jne 4f
    movzx ecx,byte ptr [r13+16]
    lea rsi,[r13+17]
    call append_code
    jmp 5f
4:  mov rsi,r13
    sub rsi,offset operators+64
    shr rsi,5
    add esi,arm_EQ
    call arm_emit
5:  mov r12d,1
    jmp .Lte_more
.Lte_math:
    cmp dword ptr [r13],43
    jne 1f
    dual TADD,0x48,0x01,0xc8,0x0f,0x80
    jmp 3f
1:  cmp dword ptr [r13],45
    jne 2f
    dual TSUB,0x48,0x29,0xc8,0x0f,0x80
    jmp 3f
2:  cmp dword ptr [r13],42
    jne .Lte_div
    dual TMUL,0x48,0x0f,0xaf,0xc1,0x0f,0x80
3:  call t_reject
    jmp .Lte_more
.Lte_div:
    dual TDIVNZ,0x48,0x85,0xc9,0x0f,0x84
    call t_reject
    # Check MIN / -1 even when only the remainder was requested.
    dual TDIVOK,0x48,0x83,0xf9,0xff,0x75,0x13,0x48,0xba,0,0,0,0,0,0,0,0x80,0x48,0x39,0xd0,0x0f,0x84
    call t_reject
    cmp dword ptr [r13],47
    jne 1f
    dual QUOT,0x48,0x99,0x48,0xf7,0xf9
    jmp .Lte_more
1:  dual REM,0x48,0x99,0x48,0xf7,0xf9,0x48,0x89,0xd0
    jmp .Lte_more
.Lte_short:
    cmp r12,1
    jne type_error
    dual TEST,0x48,0x85,0xc0
    cmp r14d,1
    jne 1f
    dual JNZ,0x0f,0x85
    jmp 2f
1:  dual JZ,0x0f,0x84
2:  call t_hole
    mov r15,rax
    lea edi,[r14+1]
    call t_prec
    cmp eax,1
    jne type_error
    mov rdi,r15
    call patch
    jmp .Lte_more
.Lte_done:
    mov rax,r12
    dec qword ptr [depth]
    done

t_atom:
    save
    mov r12,[tok]
    cmp r12,ID
    je .Lta_id
    cmp r12,NUM
    je .Lta_num
    cmp r12,45
    je .Lta_neg
    cmp r12,33
    je .Lta_not
    cmp r12,TRUE
    je .Lta_bool
    cmp r12,FALSE
    je .Lta_bool
    cmp r12,40
    je .Lta_paren
    cmp r12,LEN_FN
    je .Lta_len
    cmp r12,T_BIT
    je .Lta_bit
    cmp r12,T_ERRNO
    je .Lta_errno
    cmp r12,T_IS
    je .Lta_builtin
    cmp r12,T_PUT
    je .Lta_builtin
    cmp r12,T_ARGC
    jb task_syntax
    cmp r12,T_READ
    ja task_syntax
.Lta_builtin:
    call t_builtin
    done
.Lta_bit:
    call next
    want 40
    call t_int
    call push_result
    want 44
    call t_int
    want 41
    dual SWAP,0x48,0x89,0xc1,0x58
    dual TAND,0x48,0x21,0xc8
    jmp .Lta_int
.Lta_errno:
    cmp qword ptr [t_errno],0
    je task_handler
    call next
    want 40
    want 41
    mov rax,[t_errno]
    call load_slot
    dual NEG,0x48,0xf7,0xd8
    jmp .Lta_int
.Lta_id:
    call t_lookup
    mov rbx,rax
    mov r13,[rbx+T_KIND]
    cmp r13,T_PROC
    je .Lta_user
    cmp r13,T_BUF
    je .Lta_get
    cmp r13,T_WORDS
    je .Lta_get
    cmp r13,T_GLOBAL
    jne 1f
    call t_address
    dual LOAD,0x48,0x8b,0x02
    jmp .Lta_int
1:  mov rax,[rbx+F_CODE]
    call load_slot
    mov rax,[rbx+T_SORT]
    done
.Lta_get:
    want 91
    call t_int
    want 93
    call t_get
    jmp .Lta_int
.Lta_user:
    call t_user
    mov rax,[rbx+T_SORT]
    done
.Lta_num:
    xor edi,edi
    call number
    jmp .Lta_int
.Lta_neg:
    call next
    cmp qword ptr [tok],NUM
    jne 1f
    mov edi,1
    call number
    jmp .Lta_int
1:  mov edi,7
    call t_prec
    test eax,eax
    jnz need_int
    dual TNEG,0x48,0xf7,0xd8,0x0f,0x80
    call t_reject
    jmp .Lta_int
.Lta_not:
    call next
    mov edi,7
    call t_prec
    cmp eax,1
    jne type_error
    dual NOT,0x48,0x83,0xf0,1
    mov eax,1
    done
.Lta_bool:
    call next
    xor eax,eax
    cmp r12,TRUE
    sete al
    call literal
    mov eax,1
    done
.Lta_paren:
    call next
    call t_expr
    mov r13,rax
    want 41
    mov rax,r13
    done
.Lta_len:
    call next
    want 40
    call t_lookup
    cmp qword ptr [rax+T_KIND],T_BUF
    je 1f
    cmp qword ptr [rax+T_KIND],T_WORDS
    jne task_buffer
1:  mov rax,[rax+F_COUNT]
    call literal
    want 41
.Lta_int:
    xor eax,eax
    done

t_user:
    save
    want 40
    xor r12d,r12d
    cmp qword ptr [tok],41
    je 2f
1:  call t_int
    call push_result
    inc r12
    cmp r12,[rbx+F_COUNT]
    ja arity
    cmp qword ptr [tok],44
    jne 2f
    call next
    jmp 1b
2:  cmp r12,[rbx+F_COUNT]
    jne arity
    want 41
    call t_proc_call
    done

# A buffer parameter expands to two machine words. The only permitted
# data operations are a scalar, a byte buffer or a literal string.
.section .rodata
t_args:
    .asciz ""
    .asciz "ib"
    .asciz "bi"
    .asciz "ibii"
    .asciz "ibii"
    .asciz "i"
    .asciz "ii"
    .asciz "ii"
    .asciz "bis"
    .asciz "bii"
    .asciz "ib"
    .asciz "biiw"
    .asciz "bib"
    .asciz "bis"
    .asciz "obii"
.text
t_builtin:
    save
    xor ebp,ebp
    jmp .Ltb_start
t_bearer:
    save
    cmp qword ptr [allow_net],1
    jne task_secret
    call next
    want 40
    call t_get_any
    cmp qword ptr [rax+T_KIND],T_SECRET
    jne task_secret
    mov qword ptr [rax+T_USED],1
    want 44
    # Private operation 11 cannot be spelled through the general net API.
    mov eax,11
    call literal
    call push_result
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    call t_buf_args
    want 44
    call t_int
    call push_result
    want 41
    xor eax,eax
    call literal
    call push_result
    mov edi,15
    mov esi,5
    mov edx,1
    call t_adapter
    done
t_try_builtin:
    save
    mov ebp,1
    cmp qword ptr [tok],T_DIR
    jb .Ltb_start
    cmp qword ptr [tok],T_TARGET
    ja .Ltb_start
    call t_fs_init
.Ltb_start:
    mov r12,[tok]
    cmp r12,T_NET
    jne 6f
    cmp qword ptr [allow_net],1
    jne task_net
    mov r12d,14
    jmp 7f
6:  cmp r12,T_PUT
    jne 8f
    mov r12d,13
    jmp 7f
8:
    sub r12,T_ARGC
7:  mov r13,offset t_args
    mov rcx,r12
1:  test rcx,rcx
    jz 3f
2:  inc r13
    cmp byte ptr [r13-1],0
    jne 2b
    dec rcx
    jmp 1b
3:  call next
    want 40
    xor r14d,r14d
.Ltb_loop:
    movzx r15d,byte ptr [r13]
    test r15d,r15d
    jz .Ltb_end
    test r14,r14
    jz 1f
    want 44
1:  inc r13
    inc r14
    cmp r15d,111
    jne 6f
    cmp qword ptr [tok],NUM
    jne task_net
    xor edi,edi
    call number
    cmp qword ptr [rax+LO],10
    ja task_net
    mov rdx,[rax+LO]
    mov [t_net_op],rdx
    call push_result
    jmp .Ltb_loop
6:
    cmp r15d,105
    jne 2f
    call t_int
    call push_result
    jmp .Ltb_loop
2:  inc r14
    cmp r15d,115
    je 3f
    call t_lookup
    mov rbx,rax
    cmp r15d,119
    je 4f
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    jmp 5f
4:  cmp qword ptr [rbx+T_KIND],T_WORDS
    jne type_error
    cmp qword ptr [rbx+F_COUNT],10
    jb task_size
5:
    call t_buf_args
    jmp .Ltb_loop
3:  xor edi,edi
    call t_string
    jmp .Ltb_loop
.Ltb_end:
    want 41
    mov rdi,r12
    cmp rdi,8
    jb 1f
    inc rdi
1:  mov rsi,r14
    mov edx,ebp
    call t_adapter
    xor eax,eax
    cmp r12,8
    sete al
    done
