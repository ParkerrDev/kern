# A separate, explicitly effectful entry form. No task can be used as
# a proof premise, a mathematical function or a strict release.
.equ T_BUF,300
.equ T_WORDS,301
.equ T_VAR,302
.equ T_PROC,303
.equ T_WHILE,304
.equ T_RETURN,305
.equ T_ARGC,306
.equ T_ARG,307
.equ T_OPEN,308
.equ T_READ,309
.equ T_WRITE,310
.equ T_CLOSE,311
.equ T_NUMBER,312
.equ T_BYTE,313
.equ T_IS,314
.equ T_DIR,315
.equ T_ENTRIES,316
.equ T_META,317
.equ T_TARGET,318
.equ T_SAY,319
.equ T_FAIL,320
.equ T_WARN,321
.equ T_TRY,322
.equ T_ERRNO,323
.equ T_BIT,324
.equ T_PUT,325
.equ T_NET,326
.equ T_SECRET,327
.equ T_BEARER,328
.equ T_GLOBAL,329
.equ T_KIND,24
.equ T_USED,32
.equ T_SORT,40
.equ T_LINE,48
.equ T_SIZE,56
.section .rodata
task_name: .asciz "v_task"
task_words:
    .asciz "buf","words","var","proc","while","return","argc","arg","open","read"
    .asciz "write","close","number","byte","is","dir","entries","meta","target"
    .asciz "say","fail","warn","try","errno","bit","put","net","secret","bearer",""
.bss
task_mode: .quad 0
allow_io: .quad 0
allow_net: .quad 0
t_net_op: .quad 0
t_has_secret: .quad 0
t_current: .quad 0
t_top: .quad 0
t_symbols: .skip 4096*T_SIZE
.text
task_keyword:
    mov r10d,T_BUF
    mov r11d,offset task_words
1:  mov rdi,[lexeme]
    add rdi,2
    mov rsi,r11
    call streq
    je 3f
2:  inc r11
    cmp byte ptr [r11-1],0
    jne 2b
    inc r10d
    cmp byte ptr [r11],0
    jne 1b
    mov eax,ID
    ret
3:  mov eax,r10d
    ret

task_policy:
    error "E70 task needs --io and excludes laws, raw code, SMT and strict releases"
task_syntax:
    error "E71 invalid task statement or expression"
task_return:
    error "E72 procedure needs a final integer return"
task_readonly:
    error "E73 cannot assign to this binding"
task_buffer:
    error "E74 expected a declared byte buffer"
task_size:
    error "E75 invalid capacity or more than 512 MiB of storage"
task_main:
    error "E76 last procedure must be main()"
task_order:
    error "E77 control flow after return"
task_handler:
    error "E78 try needs a checked operation and a returning error block"
task_net:
    error "E79 task net requires --io --net and a linked network host"
task_import:
    error "E80 task helpers require unrestricted i64 parameters and no pure main"

# Task symbols reuse the count and address fields from pure functions.
# rdi = name, rsi = kind for creation.
t_find:
    mov r9,rdi
    mov r8,[t_top]
1:  cmp r8,offset t_symbols
    je 2f
    sub r8,T_SIZE
    mov rdi,r9
    mov rsi,[r8]
    call streq
    jne 1b
    mov rax,r8
    ret
2:  xor eax,eax
    ret
t_add:
    push rsi
    call t_find
    pop rsi
    test rax,rax
    jnz shadow
    mov rax,[t_top]
    cmp rax,offset t_symbols+4096*T_SIZE
    jae large
    mov [rax],r9
    mov [rax+T_KIND],rsi
    mov qword ptr [rax+F_COUNT],0
    mov qword ptr [rax+F_CODE],0
    mov qword ptr [rax+T_USED],0
    mov qword ptr [rax+T_SORT],0
    mov rcx,[here]
    mov [rax+T_LINE],rcx
    add qword ptr [t_top],T_SIZE
    ret
t_get_name:
    call t_get_any
    cmp qword ptr [rax+T_KIND],T_SECRET
    je task_secret
    ret
task_secret:
    error "E82 one opaque secret is allowed in task net and only bearer may consume it"
t_get_any:
    call name
    mov rdi,rax
    call t_find
    test rax,rax
    jz missing
    cmp rax,[t_current]
    je missing
    ret
t_lookup:
    call t_get_name
    mov qword ptr [rax+T_USED],1
    ret
t_unwind:
    mov rax,[t_top]
1:  cmp rax,rdi
    jbe 2f
    sub rax,T_SIZE
    call symbol_task
    cmp qword ptr [rax+T_USED],0
    jne 1b
    mov rcx,[rax+T_LINE]
    mov [here],rcx
    error "E16 unused binding"
2:  mov [t_top],rdi
    ret

# Bind earlier checked native functions without exporting a mathematical
# definition or an unchecked precondition into the effectful context.
t_helpers:
    save
    cmp qword ptr [entry],0
    jne task_import
    mov ebx,offset funcs
1:  cmp rbx,[current]
    jae 5f
    cmp qword ptr [rbx+F_KIND],FN
    jne 4f
    cmp qword ptr [rbx+F_NARROW],0
    jne task_import
    cmp qword ptr [rbx+F_RAW],0
    jne task_policy
    mov rcx,[rbx+F_COUNT]
2:  test rcx,rcx
    jz 3f
    dec rcx
    cmp qword ptr [rbx+F_TYPES+rcx*8],0
    jne task_import
    jmp 2b
3:  mov rdi,[rbx]
    mov esi,T_PROC
    call t_add
    mov rcx,[rbx+F_CODE]
    mov [rax+F_CODE],rcx
    mov rcx,[rbx+F_RET]
    mov [rax+T_SORT],rcx
    mov rcx,[rbx+F_COUNT]
    mov [rax+F_COUNT],rcx
4:  add rbx,F_SIZE
    jmp 1b
5:  done

task_parse:
    cmp qword ptr [allow_io],1
    jne task_policy
    cmp qword ptr [mode],2
    je task_policy
    mov rax,[strict_mode]
    or rax,[lawsfile]
    or rax,[allow_raw]
    or rax,[laws_only]
    jnz task_policy
    mov qword ptr [task_mode],1
    mov qword ptr [t_top],offset t_symbols
    mov qword ptr [ghost],0
    call t_helpers
    mov rax,[t_top]
    mov [symbols_imports],rax
    cmp qword ptr [current],offset funcs
    je 1f
    call map_here
1:
    call next
    mov qword ptr [t_status],2
    cmp qword ptr [tok],T_NET
    jne 4f
    cmp qword ptr [allow_net],1
    jne task_net
    call next
    jmp 3f
4:  cmp qword ptr [allow_net],0
    jne task_net
    cmp qword ptr [tok],40
    jne 3f
    call next
    cmp qword ptr [tok],NUM
    jne task_syntax
    mov rax,[lexeme]
    cmp word ptr [rax],49
    jne task_syntax
    dec qword ptr [t_status]
    call next
    want 41
3:  call task_init
    want 123
.Lt_decl:
    mov r12,[tok]
    cmp r12,T_PROC
    je .Lt_functions
    cmp r12,T_SECRET
    jne .Lt_storage
    cmp qword ptr [allow_net],1
    jne task_secret
    inc qword ptr [t_has_secret]
    cmp qword ptr [t_has_secret],1
    jne task_secret
    call next
    call name
    mov rdi,rax
    mov esi,T_SECRET
    call t_add
    want 59
    jmp .Lt_decl
.Lt_storage:
    cmp r12,T_BUF
    jb task_syntax
    cmp r12,T_VAR
    ja task_syntax
    call next
    call name
    mov rdi,rax
    mov rsi,r12
    call t_add
    mov rbx,rax
    mov rcx,[t_bytes]
    add rcx,7
    and rcx,-8
    mov [rbx+F_CODE],rcx
    mov eax,8
    cmp r12,T_VAR
    jne 1f
    mov qword ptr [rbx+T_KIND],T_GLOBAL
    jmp 2f
1:  want 91
    cmp qword ptr [tok],NUM
    jne task_size
    mov qword ptr [ghost],1
    xor edi,edi
    call number
    mov qword ptr [ghost],0
    mov r13,[rax+LO]
    test r13,r13
    jz task_size
    cmp r13,536870912
    ja task_size
    mov [rbx+F_COUNT],r13
    want 93
    mov rax,r13
    cmp r12,T_WORDS
    jne 2f
    shl rax,3
2:  add rax,[rbx+F_CODE]
    cmp rax,536870912
    ja task_size
    mov [t_bytes],rax
    want 59
    jmp .Lt_decl
.Lt_functions:
    call t_procedure
    cmp qword ptr [t_main],0
    jne 1f
    cmp qword ptr [tok],T_PROC
    je .Lt_functions
    jmp task_main
1:  cmp qword ptr [tok],125
    jne task_main
    call next
    cmp qword ptr [tok],0
    jne task_syntax
    mov edi,offset t_symbols
    call t_unwind
    ret

t_procedure:
    save
    call map_here
    call next
    call name
    mov rdi,rax
    mov esi,T_PROC
    call t_add
    mov rbx,rax
    mov [t_current],rax
    mov rax,[code_end]
    mov [rbx+F_CODE],rax
    mov qword ptr [framesize],0
    mov r12,[t_top]
    want 40
    cmp qword ptr [tok],41
    je 2f
1:  inc qword ptr [rbx+F_COUNT]
    cmp qword ptr [rbx+F_COUNT],32
    ja large
    call name
    mov rdi,rax
    mov esi,LET
    call t_add
    cmp qword ptr [tok],44
    jne 2f
    call next
    jmp 1b
2:  want 41
    mov rdi,[rbx]
    mov esi,offset main_name
    call streq
    jne 3f
    cmp qword ptr [rbx+F_COUNT],0
    jne task_main
    mov rax,[rbx+F_CODE]
    mov [t_main],rax
    mov qword ptr [rbx+T_USED],1
3:  mov rcx,[rbx+F_COUNT]
    mov rdx,r12
4:  test rcx,rcx
    jz 5f
    lea rax,[rcx*8+8]
    mov [rdx+F_CODE],rax
    add rdx,T_SIZE
    dec rcx
    jmp 4b
5:  call t_prologue
    mov r13,rax
    cmp qword ptr [t_main],0
    je 6f
    cmp qword ptr [t_status],1
    jne 6f
    call t_interrupt
6:
    call t_block
    test eax,eax
    jz task_return
    mov rdi,r13
    call t_frame
    mov rdi,r12
    call t_unwind
    done

t_block:
    save
    inc qword ptr [nesting]
    cmp qword ptr [nesting],128
    ja large
    mov r12,[t_top]
    want 123
    xor r13d,r13d
1:  cmp qword ptr [tok],125
    je 2f
    test r13,r13
    jnz task_order
    call t_statement
    mov r13,rax
    jmp 1b
2:  call next
    mov rdi,r12
    call t_unwind
    dec qword ptr [nesting]
    mov rax,r13
    done
t_statement:
    save
    call map_here
    mov r12,[tok]
    cmp r12,IF
    je .Lt_if
    cmp r12,T_WHILE
    je .Lt_loop
    cmp r12,T_RETURN
    je .Lt_return
    cmp r12,LET
    je .Lt_local
    cmp r12,T_VAR
    je .Lt_local
    cmp r12,ID
    je .Lt_assign
    cmp r12,T_SAY
    je .Lt_say
    cmp r12,T_FAIL
    je .Lt_say
    cmp r12,T_WARN
    je .Lt_say
    cmp r12,T_TRY
    je .Lt_try
    cmp r12,T_WRITE
    jb task_syntax
    cmp r12,T_BYTE
    ja task_syntax
    call t_builtin
    jmp .Lt_semi
.Lt_return:
    call next
    call t_int
    want 59
    dual LEAVE,0xc9,0xc3
    mov eax,1
    done
.Lt_local:
    call next
    call name
    mov r13,rax
    want 61
    call t_expr
    mov r14,rax
    call slot
    mov r15,rax
    call store_slot
    mov rdi,r13
    mov rsi,r12
    call t_add
    mov [rax+F_CODE],r15
    mov [rax+T_SORT],r14
    jmp .Lt_semi
.Lt_assign:
    call t_get_name
    mov rbx,rax
    mov r13,[rbx+T_KIND]
    cmp r13,T_PROC
    je .Lt_invoke
    cmp r13,T_BUF
    je .Lt_put
    cmp r13,T_WORDS
    je .Lt_put
    cmp r13,LET
    je task_readonly
    want 61
    call t_expr
    cmp rax,[rbx+T_SORT]
    jne type_error
    cmp r13,T_GLOBAL
    jne 1f
    call t_address
    dual STORE,0x48,0x89,0x02
    jmp .Lt_semi
1:  mov rax,[rbx+F_CODE]
    call store_slot
    jmp .Lt_semi
.Lt_invoke:
    cmp qword ptr [rbx+T_SORT],0
    jne need_int
    mov qword ptr [rbx+T_USED],1
    call t_user
    dual TZERO,0x48,0x85,0xc0,0x0f,0x85
    call t_reject
    jmp .Lt_semi
.Lt_put:
    want 91
    call t_int
    call push_result
    want 93
    want 61
    call t_int
    call t_put
    jmp .Lt_semi
.Lt_say:
    call next
    want 40
    xor eax,eax
    cmp r12,T_SAY
    setne al
    inc eax
    call literal
    call push_result
    mov edi,1
    call t_string
    mov r13,rax
    xor eax,eax
    call literal
    call push_result
    mov rax,r13
    call literal
    call push_result
    mov edi,4
    mov esi,5
    call t_io_call
    want 41
    cmp r12,T_FAIL
    jne .Lt_semi
    dual TEXIT,0xbf,2,0,0,0,0xb8,231,0,0,0,0x0f,5,0x0f,0x0b
.Lt_semi:
    want 59
.Lt_done:
    xor eax,eax
    done
.Lt_try:
    call next
    xor r13d,r13d
    cmp qword ptr [tok],LET
    jne 1f
    call next
    call name
    mov r13,rax
    want 61
1:  mov r12,[tok]
    cmp r12,T_BEARER
    jne .Lt_regular_attempt
    test r13,r13
    jnz task_secret
    call t_bearer
    jmp 5f
.Lt_regular_attempt:
    cmp r12,T_NET
    je 3f
    cmp r12,T_CLOSE
    je 2f
    cmp r12,T_META
    je 2f
    cmp r12,T_OPEN
    je 4f
    cmp r12,T_READ
    je 4f
    cmp r12,T_DIR
    jb task_handler
    cmp r12,T_TARGET
    ja task_handler
4:  test r13,r13
    jz task_handler
    jmp 3f
2:  test r13,r13
    jnz task_handler
3:  call t_try_builtin
    cmp r12,T_NET
    jne 5f
    # Receive and TLS inspection return lengths. Other operations return status.
    cmp qword ptr [t_net_op],3
    sete al
    cmp qword ptr [t_net_op],10
    sete dl
    or al,dl
    test r13,r13
    setnz dl
    cmp al,dl
    jne task_handler
5:
    call slot
    mov r14,rax
    call store_slot
    dual TNEGATIVE,0x48,0x85,0xc0,0x0f,0x89
    call t_hole
    mov r15,rax
    want ELSE
    push [t_errno]
    mov [t_errno],r14
    call t_block
    pop [t_errno]
    test eax,eax
    jz task_handler
    mov rdi,r15
    call patch
    test r13,r13
    jz .Lt_done
    mov rdi,r13
    mov esi,LET
    call t_add
    mov [rax+F_CODE],r14
    jmp .Lt_done
.Lt_loop:
    mov r13,[code_end]
    call t_condition
    mov r14,rax
    call t_block
    mov rax,r13
    call t_jump
    mov rdi,r14
    call patch
    jmp .Lt_done
.Lt_if:
    call t_condition
    mov r14,rax
    call t_block
    cmp qword ptr [tok],ELSE
    jne 1f
    dual JMP,0xe9
    call t_hole
    mov r15,rax
    mov rdi,r14
    call patch
    call next
    call t_block
    mov r14,r15
1:  mov rdi,r14
    call patch
    jmp .Lt_done
t_condition:
    call next
    call t_expr
    cmp eax,1
    jne type_error
    dual IF_FALSE,0x48,0x85,0xc0,0x0f,0x84
    jmp t_hole

.include "src/task_expr.s"
