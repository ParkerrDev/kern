# The editor command snapshots names while each scope is still intact.
# Publish definitions only after the entire unit and all its laws check.
str index_cmd, "symbols"
str sym_fn, "fn"
str sym_raw, "raw fn"
str sym_law, "law"
str sym_never, "never"
str sym_def, "def"
str sym_proc, "proc"
str sym_global, "global"
str sym_param, "parameter"
str sym_let, "let"
str sym_keep, "keep"
str sym_var, "var"
str sym_buf, "buf"
str sym_words, "words"
str sym_array, "array"
str sym_i64, "i64"
str sym_int, "int"
str sym_u8, "u8"
str sym_i32, "i32"
str sym_nat, "nat"
str sym_bool, "bool"
str sym_secret, "secret"
str sym_minus, "-"
.section .rodata
s_path:     .asciz "{\"path\":"
s_offset:   .asciz ",\"byte\":"
s_line:     .asciz ",\"line\":"
s_name:     .asciz ",\"name\":"
s_owner:    .asciz ",\"owner\":"
s_kind:     .asciz ",\"kind\":"
s_type:     .asciz ",\"type\":"
s_count:    .asciz ",\"count\":"
s_frame:    .asciz ",\"frame\":"
s_address:  .asciz ",\"offset\":"
s_fntypes:  .quad sym_fn,sym_law,sym_never,sym_def
s_argtypes: .quad sym_i64,sym_bool,sym_int,sym_u8,sym_i32,sym_nat
.bss
symbols_base: .quad 0
symbols_end: .quad 0
symbols_imports: .quad 0
.text
.equ S_MAX,131072
.equ S_SIZE,64
.equ S_OWNER,16
.equ S_KIND,24
.equ S_TYPE,32
.equ S_COUNT,40
.equ S_FRAME,48
.equ S_ADDR,56
symbols_init:
    mov qword ptr [json_mode],1
    mov eax,9
    xor edi,edi
    mov esi,S_SIZE*S_MAX
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    syscall
    cmp rax,-4095
    jae io_error
    mov [symbols_base],rax
    mov [symbols_end],rax
    ret

# rbx is the live function, local or task symbol, r12 the new row.
symbol_begin:
    mov r12,[symbols_end]
    mov rax,r12
    sub rax,[symbols_base]
    cmp rax,S_SIZE*S_MAX
    jae large
    add qword ptr [symbols_end],S_SIZE
    mov rax,[filename]
    mov [r12],rax
    mov rax,[rbx]
    mov [r12+8],rax
    mov qword ptr [r12+S_TYPE],offset sym_i64
    ret

symbol_function:
    cmp qword ptr [symbols_base],0
    je 2f
    save
    call symbol_begin
    mov rax,[rbx+F_KIND]
    sub rax,FN
    mov rdx,[s_fntypes+rax*8]
    mov [r12+S_KIND],rdx
    mov rax,[rbx+F_COUNT]
    mov [r12+S_COUNT],rax
    cmp qword ptr [rbx+F_KIND],FN
    jne 3f
    mov rax,[rbx+F_CODE]
    sub rax,offset image
    mov [r12+S_ADDR],rax
    cmp qword ptr [rbx+F_RAW],0
    je 4f
    mov qword ptr [r12+S_KIND],offset sym_raw
4:  cmp qword ptr [rbx+F_RET],0
    je 1f
    jmp 5f
3:  cmp qword ptr [rbx+F_KIND],DEF
    jne 5f
    cmp qword ptr [rbx+F_RET],0
    jne 5f
    mov qword ptr [r12+S_TYPE],offset sym_int
    jmp 1f
5:  mov qword ptr [r12+S_TYPE],offset sym_bool
1:  done
2:  ret

# Capture a pure binding before unwind reuses it. Static "out" has no
# identifier token of its own and is never a public declaration.
symbol_binding:
    cmp qword ptr [symbols_base],0
    je 9f
    cmp qword ptr [rax],offset out_name
    je 9f
    push rax
    save
    mov rbx,rax
    call symbol_begin
    mov r13,[current]
    mov rax,[r13]
    mov [r12+S_OWNER],rax
    mov qword ptr [r12+S_KIND],offset sym_let
    mov rax,[rbx+B_SLOT]
    cmp qword ptr [r13+F_KIND],FN
    jne 2f
    # Parameters are parsed before executable code. A logical let in
    # a contract has no readable location in the resulting frame.
    test rax,rax
    jg 1f
    cmp qword ptr [rbx+B_GHOST],0
    jne 2f
1:  mov [r12+S_FRAME],rax
    cmp qword ptr [rbx+B_KEEP],0
    je 3f
    mov qword ptr [r12+S_KIND],offset sym_keep
    jmp 3f
2:  mov qword ptr [r12+S_TYPE],offset sym_int
3:  test rax,rax
    jle 4f
    mov qword ptr [r12+S_KIND],offset sym_param
    mov rdx,[r13+F_COUNT]
    shr rax,3
    inc rdx
    sub rdx,rax
    cmp rdx,[r13+F_COUNT]
    jae large
    mov rax,[r13+F_TYPES+rdx*8]
    mov rax,[s_argtypes+rax*8]
    mov [r12+S_TYPE],rax
    jmp 6f
4:  mov rcx,[rbx+B_VAL]
    mov rcx,[rcx+SORT]
    test rcx,rcx
    jz 6f
    mov qword ptr [r12+S_TYPE],offset sym_bool
    dec rcx
    jz 6f
    mov [r12+S_COUNT],rcx
    mov qword ptr [r12+S_TYPE],offset sym_array
6:  pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    pop rax
9:  ret

symbol_task:
    cmp qword ptr [symbols_base],0
    je 9f
    cmp rax,[symbols_imports]
    jb 9f
    push rax
    save
    mov rbx,rax
    call symbol_begin
    mov rax,[rbx+F_COUNT]
    mov [r12+S_COUNT],rax
    mov rcx,[rbx+T_KIND]
    mov rax,[rbx+F_CODE]
    mov edx,offset sym_proc
    cmp rcx,T_PROC
    jne 1f
    sub rax,offset image
    mov [r12+S_ADDR],rax
    jmp 4f
1:  mov edx,offset sym_secret
    cmp rcx,T_SECRET
    jne 5f
    mov [r12+S_TYPE],rdx
    jmp 4f
5:  mov edx,offset sym_global
    cmp rcx,T_GLOBAL
    je 4f
    mov edx,offset sym_words
    cmp rcx,T_WORDS
    je 4f
    mov edx,offset sym_buf
    cmp rcx,T_BUF
    jne 2f
    mov qword ptr [r12+S_TYPE],offset sym_u8
    jmp 4f
2:  mov [r12+S_FRAME],rax
    mov r8,[t_current]
    mov r8,[r8]
    mov [r12+S_OWNER],r8
    mov edx,offset sym_param
    test rax,rax
    jg 4f
    mov edx,offset sym_var
    cmp rcx,LET
    jne 3f
    mov edx,offset sym_let
3:  cmp qword ptr [rbx+T_SORT],0
    je 4f
    mov qword ptr [r12+S_TYPE],offset sym_bool
4:  mov [r12+S_KIND],rdx
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    pop rax
9:  ret

# The JSON quoting routine writes to stdout only after checking succeeded.
symbol_print:
    mov rsi,rdi
    xor edx,edx
1:  cmp byte ptr [rsi+rdx],0
    je 2f
    inc rdx
    jmp 1b
2:  mov edi,1
    jmp write_all
symbol_unsigned:
    call decimal
    jmp symbol_print
symbol_nullable:
    test rdi,rdi
    jz 1f
    jns symbol_unsigned
    push rdi
    mov edi,offset sym_minus
    call symbol_print
    pop rdi
    neg rdi
    jmp symbol_unsigned
1:  mov edi,offset json_null
    jmp symbol_print

.macro field label
    mov edi,offset \label
    call symbol_print
.endm
symbols_publish:
    mov qword ptr [json_fd],1
    mov rbx,[symbols_base]
1:  cmp rbx,[symbols_end]
    jae success
    mov r12,[rbx+8]
    field s_path
    mov rdi,[rbx]
    call json_value
    field s_offset
    mov rdi,[r12-8]
    call symbol_unsigned
    field s_line
    mov rdi,[r12-16]
    call symbol_unsigned
    field s_name
    lea rdi,[r12+2]
    call json_value
    field s_owner
    mov rdi,[rbx+S_OWNER]
    test rdi,rdi
    jz 2f
    add rdi,2
2:  call json_value
    field s_kind
    mov rdi,[rbx+S_KIND]
    call json_value
    field s_type
    mov rdi,[rbx+S_TYPE]
    call json_value
    field s_count
    mov rdi,[rbx+S_COUNT]
    call symbol_unsigned
    field s_frame
    mov rdi,[rbx+S_FRAME]
    call symbol_nullable
    field s_address
    mov rdi,[rbx+S_ADDR]
    call symbol_nullable
    field json_end
    add rbx,S_SIZE
    jmp 1b
