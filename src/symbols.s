# The editor command snapshots names while each scope is still intact.
# Publish definitions only after the entire unit and all its laws check.
str index_cmd, "symbols"
str sym_fn, "fn"
str sym_enum, "enum"
str sym_layout, "layout"
str sym_field, "field"
str sym_variant, "variant"
str sym_raw, "raw fn"
str sym_law, "law"
str sym_never, "never"
str sym_def, "def"
str sym_proc, "proc"
str sym_global, "global"
str sym_param, "parameter"
str sym_rax, "rax"
str sym_let, "let"
str sym_keep, "keep"
str sym_var, "var"
str sym_buf, "buf"
str sym_words, "words"
str sym_map32, "map32"
str sym_u32pair, "u32 => u32"
str sym_borrow, "borrow"
str sym_borrow_mut, "borrow var"
str sym_array, "array"
str sym_i64, "i64"
str sym_u64, "u64"
str sym_f32, "f32"
str sym_f64, "f64"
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
s_register: .asciz ",\"register\":"
s_regs_x86: .ascii "r8\000\000r9\000\000r10\000r11\000rdi\000rsi\000rbx\000r12\000r13\000r14\000"
s_regs_arm: .ascii "x9\000\000x10\000x11\000x12\000x13\000x14\000x4\000\000x5\000\000x6\000\000x7\000\000"
s_frame:    .asciz ",\"frame\":"
s_address:  .asciz ",\"offset\":"
s_fntypes:  .quad sym_fn,sym_law,sym_never,sym_def
s_argtypes: .quad sym_i64,sym_bool,sym_int,sym_u8,sym_i32,sym_nat
.bss
symbols_base: .quad 0
symbols_end: .quad 0
symbols_imports: .quad 0
symbol_strings: .quad 0
.text
.equ S_MAX,262144
.equ S_NAMES,32*1024*1024
.equ S_SIZE,72
.equ S_REGISTER,64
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
    mov esi,S_SIZE*S_MAX+S_NAMES
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    syscall
    cmp rax,-4095
    jae io_error
    mov [symbols_base],rax
    mov [symbols_end],rax
    add rax,S_SIZE*S_MAX
    mov [symbol_strings],rax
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

symbol_layout:
    cmp qword ptr [symbols_base],0
    je 2f
    save
    call symbol_begin
    mov qword ptr [r12+S_KIND],offset sym_layout
    mov r14,[rbx+L_COUNT]
    mov [r12+S_COUNT],r14
    mov r15,[rbx]
    lea rax,[r15+2]
    mov [r12+S_TYPE],rax
    add rbx,L_FIELDS
1:  call symbol_begin
    mov qword ptr [r12+S_KIND],offset sym_field
    mov [r12+S_OWNER],r15
    mov rax,[rbx+LF_TYPE]
    add rax,2
    mov [r12+S_TYPE],rax
    mov rax,[rbx+LF_OFF]
    mov [r12+S_ADDR],rax
    add rbx,LF_SIZE
    dec r14
    jnz 1b
    done
2:  ret

symbol_enum:
    cmp qword ptr [symbols_base],0
    je 2f
    save
    mov r13,rbx
    call symbol_begin
    mov qword ptr [r12+S_KIND],offset sym_enum
    mov r14,[rbx+E_COUNT]
    mov [r12+S_COUNT],r14
    mov r15,[rbx]
    add r15,2
    mov [r12+S_TYPE],r15
    lea rbx,[r13+E_NAMES]
1:  call symbol_begin
    mov qword ptr [r12+S_KIND],offset sym_variant
    mov rax,[r13]
    mov [r12+S_OWNER],rax
    mov [r12+S_TYPE],r15
    add rbx,8
    dec r14
    jnz 1b
    done
2:  ret

symbol_function:
    cmp qword ptr [symbols_base],0
    je 2f
    save
    call symbol_begin
    mov rax,[rbx+F_KIND]
    sub rax,FN
    mov rdx,[s_fntypes+rax*8]
    cmp qword ptr [rbx+F_AXIOM],0
    je 8f
    mov edx,offset sym_axiom
8:
    mov [r12+S_KIND],rdx
    mov rax,[rbx+F_COUNT]
    mov [r12+S_COUNT],rax
    cmp qword ptr [rbx+F_KIND],FN
    jne 3f
    # Final placement of a pure function can follow its declaration.
    mov [r12+S_ADDR],rbx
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
    cmp qword ptr [rbx+F_NAT],0
    je 8f
    mov rdi,[rbx+F_SORT]
    call seq_spelling
    mov [r12+S_TYPE],rax
    jmp 1f
8:
    mov qword ptr [r12+S_TYPE],offset sym_int
    jmp 1f
5:  mov rax,[rbx+F_RET]
    cmp rax,ENUM_BASE
    jb 6f
    mov rax,[rax]
    add rax,2
    mov [r12+S_TYPE],rax
    jmp 1f
6:  mov qword ptr [r12+S_TYPE],offset sym_bool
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
    # Local names must survive recycling the declaration arena. Copy
    # the source position and the complete prefixed name together.
    push rdi                    # unwind uses rdi as its scope boundary
    mov rdi,[symbol_strings]
    mov rcx,rdi
    sub rcx,[symbols_base]
    cmp rcx,S_SIZE*S_MAX+S_NAMES-16-1027
    ja large
    mov rsi,[rbx]
    sub rsi,16
    movsq
    movsq
    mov [r12+8],rdi
1:  lodsb
    stosb
    test al,al
    jnz 1b
    mov [symbol_strings],rdi
    pop rdi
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
    cmp qword ptr [r13+F_KIND],FN
    jne 8f
    cmp qword ptr [r13+F_REG],0
    je 8f
    mov qword ptr [r12+S_FRAME],0
    mov qword ptr [r12+S_REGISTER],offset sym_rax
8:  mov rdx,[r13+F_COUNT]
    shr rax,3
    inc rdx
    sub rdx,rax
    cmp rdx,[r13+F_COUNT]
    jae large
    mov rax,[r13+F_TYPES+rdx*8]
    cmp rax,ENUM_BASE
    jae .Lsymbol_enum
    mov rax,[s_argtypes+rax*8]
    mov [r12+S_TYPE],rax
    jmp 6f
4:  mov rcx,[rbx+B_VAL]
    mov rax,[rcx+SORT]
    cmp rax,ENUM_BASE
    jb 5f
.Lsymbol_enum:
    mov rax,[rax]
    add rax,2
    mov [r12+S_TYPE],rax
    jmp 6f
5:  mov rcx,rax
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
    mov edx,offset sym_map32
    cmp rcx,T_MAP32
    jne 6f
    mov qword ptr [r12+S_TYPE],offset sym_u32pair
    jmp 7f
6:  mov edx,offset sym_words
    cmp rcx,T_WORDS
    je 4f
    mov edx,offset sym_buf
    cmp rcx,T_RECORD
    jne 5f
    mov rax,[rbx+T_SORT]
    mov rax,[rax]
    add rax,2
    mov [r12+S_TYPE],rax
    jmp 7f
5:  cmp rcx,T_BUF
    jne 2f
    mov qword ptr [r12+S_TYPE],offset sym_u8
    jmp 4f
2:
.ifndef MIRROR_FRAME
    cmp qword ptr [t_mirrors],0
    je .Lsymbol_frame
    call t_live_slot
    jae .Lsymbol_frame
    lea rdx,[s_regs_x86+4*rcx]
    cmp qword ptr [arm_target],0
    je .Lsymbol_reg
    lea rdx,[s_regs_arm+4*rcx]
.Lsymbol_reg:
    mov [r12+S_REGISTER],rdx
    xor eax,eax
.Lsymbol_frame:
.endif
    mov [r12+S_FRAME],rax
    mov rcx,[rbx+T_KIND]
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
3:  mov rax,[rbx+T_SORT]
    cmp rax,ENUM_BASE
    jb 6f
    mov rax,[rax]
    add rax,2
    mov [r12+S_TYPE],rax
    jmp 4f
6:  test rax,rax
    je 4f
    mov qword ptr [r12+S_TYPE],offset sym_bool
4:  cmp qword ptr [rbx+T_SORT],F32
    jne 8f
    mov qword ptr [r12+S_TYPE],offset sym_f32
    jmp 7f
8:  cmp qword ptr [rbx+T_SORT],F64
    jne 8f
    mov qword ptr [r12+S_TYPE],offset sym_f64
    jmp 7f
8:  cmp qword ptr [rbx+T_SORT],UWORD
    jne 7f
    mov qword ptr [r12+S_TYPE],offset sym_u64
7:  cmp qword ptr [rbx+T_PERMISSION],0
    je .Ltask_kind
    mov r8,[t_current]
    mov r8,[r8]
    mov [r12+S_OWNER],r8
    mov edx,offset sym_borrow
    cmp qword ptr [rbx+T_PERMISSION],T_SHARED
    je .Ltask_kind
    mov edx,offset sym_borrow_mut
.Ltask_kind:
    mov [r12+S_KIND],rdx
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
    field s_register
    mov rdi,[rbx+S_REGISTER]
    call json_value
    field s_address
    mov rdi,[rbx+S_ADDR]
    cmp qword ptr [rbx+S_KIND],offset sym_fn
    je 5f
    cmp qword ptr [rbx+S_KIND],offset sym_raw
    jne 6f
5:  mov rdi,[rdi+F_CODE]
    sub rdi,offset image
6:  cmp qword ptr [rbx+S_KIND],offset sym_field
    jne 3f
    call symbol_unsigned
    jmp 4f
3:  call symbol_nullable
4:  field json_end
    add rbx,S_SIZE
    jmp 1b
