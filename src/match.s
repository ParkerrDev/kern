# Closed, fieldless types. A value carries its descriptor as its compiler
# sort and a zero-based tag in native code. No address enters user code.
.equ E_COUNT,8
.equ E_NAMES,16
.equ E_LIMIT,64
.equ E_SIZE,E_NAMES+8*E_LIMIT
.bss
.balign 8
enums: .skip 256*E_SIZE
.data
enum_end: .quad enums
.section .rodata
bool_cases: .quad ty_bool,2,false_case,true_case
false_case: .asciz "v_false"
true_case: .asciz "v_true"
.text

# rdi is an identifier. The type namespace is separate from value names.
find_enum:
    mov r8,offset enums
    mov r9,rdi
1:  cmp r8,[enum_end]
    jae 2f
    mov rdi,r9
    mov rsi,[r8]
    call streq
    je 3f
    add r8,E_SIZE
    jmp 1b
2:  xor eax,eax
    ret
3:  mov rax,r8
    ret

# rdi descriptor, rsi identifier. Return tag or -1.
variant_index:
    mov r8,rdi
    mov r9,rsi
    xor ecx,ecx
1:  cmp rcx,[r8+E_COUNT]
    jae 2f
    mov rdi,[r8+E_NAMES+rcx*8]
    mov rsi,r9
    call streq
    je 3f
    inc ecx
    jmp 1b
2:  mov rax,-1
    ret
3:  mov eax,ecx
    ret

enum_decl:
    save
    cmp qword ptr [laws_only],0
    jne bad_decl
    mov rbx,[enum_end]
    cmp rbx,offset enums+256*E_SIZE
    jae large
    call next
    call name
    mov [rbx],rax
    mov r8,rax
    call primitive_type
    test rax,rax
    jns shadow
    mov rdi,[rbx]
    call find_layout
    test rax,rax
    jnz shadow
    mov rdi,[rbx]
    call find_enum
    test rax,rax
    jnz shadow
    want 123
    cmp qword ptr [tok],125
    je .Lempty_enum
1:  cmp qword ptr [rbx+E_COUNT],E_LIMIT
    jae .Lwide_enum
    call name
    mov r12,rax
    mov rdi,rbx
    mov rsi,rax
    call variant_index
    test rax,rax
    jns shadow
    mov rcx,[rbx+E_COUNT]
    mov [rbx+E_NAMES+rcx*8],r12
    inc qword ptr [rbx+E_COUNT]
    cmp qword ptr [tok],44
    jne 2f
    call next
    cmp qword ptr [tok],125
    jne 1b
2:  want 125
    call symbol_enum
    add qword ptr [enum_end],E_SIZE
    cmp qword ptr [tok],59
    jne 3f
    call next
3:  done
.Lempty_enum:
    error "E83 enum needs at least one variant"
.Lwide_enum:
    error "E83 enum exceeds 64 variants"

# Restrict arbitrary parameters and the result variable in contracts.
enum_domain:
    push rsi
    mov rdi,[rdi+E_COUNT]
    call decimal
    mov r8,rdi
    pop r9
    cat rax,idx_low,r9,idx_high,r9,space,r8,close2
    ret

constructor:
    push rdi
    call find_layout
    pop rdi
    test rax,rax
    jnz layout_property
    save
    call find_enum
    test rax,rax
    jz missing
    mov rbx,rax
    want 46
    call name
    mov rsi,rax
    mov rdi,rbx
    call variant_index
    test rax,rax
    js unknown_variant
    mov r12,rax
    call literal
    mov rdi,r12
    call decimal
    mov r8,rdi
    cat rax,r8
    mov rdx,rbx
    call value
    done
unknown_variant:
    error "E84 unknown variant for this type"

# In a pattern the subject determines the type. A qualifier, if
# present, must resolve to the identical descriptor.
pattern:
    cmp r13,offset bool_cases
    jne 2f
    mov rax,[tok]
    cmp rax,TRUE
    je 1f
    cmp rax,FALSE
    jne unknown_variant
1:  push rax
    call next
    pop rcx
    xor eax,eax
    cmp rcx,TRUE
    sete al
    ret
2:  call name
    cmp qword ptr [tok],46
    jne 3f
    mov rdi,rax
    call find_enum
    cmp rax,r13
    jne unknown_variant
    call next
    call name
3:  mov rsi,rax
    mov rdi,r13
    call variant_index
    test rax,rax
    js unknown_variant
    ret

# Both comparison instructions leave the subject register intact for
# the next test. The only remaining tag falls through unconditionally.
match_test:
    cmp qword ptr [arm_target],0
    jne 1f
    shl eax,24
    or eax,0xf88348               # cmp rax,imm8
    call imm32
    emit 0x0f,0x85
    jmp t_hole
1:  shl eax,10
    or eax,0xf100001f             # cmp x0,#tag
    call imm32
    arm JNZ
    jmp t_hole

# Task expressions have a sort but no logical meaning.
match_operand:
    cmp qword ptr [task_mode],0
    je expr
    call t_expr
    mov rdx,rax
    mov eax,offset empty
    jmp value

# Keep a bounded table on the compiler stack. Each nested match owns
# its own coverage mask, outer proof guard, and patch sites.
.equ M_GUARD,0
.equ M_SORT,8
.equ M_SKIP,16
.equ M_ARMS,24
.equ M_TEST,0
.equ M_TERM,8
.equ M_EXIT,16
.equ M_SIZE,24
.equ M_FRAME,M_ARMS+M_SIZE*E_LIMIT
match_expr:
    save
    call next
    call match_operand
    web subject
    mov r12,rax
    mov r13,[rax+SORT]
    cmp r13,ENUM_BASE
    jae 1f
    cmp r13,1
    jne .Lbad_subject
    mov r13,offset bool_cases
1:  want 123
    sub rsp,M_FRAME
    mov rbp,rsp
    mov rax,[guard]
    mov [rbp+M_GUARD],rax
    lea rbx,[rbp+M_ARMS]
    xor r14d,r14d
    xor r15d,r15d
    inc qword ptr [nesting]
.Larm:
    call t_clear_bounds
    cmp qword ptr [tok],125
    je .Lmatch_end
    call pattern
    bts r15,rax
    jc .Lduplicate_arm
    inc r14
    # A fresh bit in a declared domain implies r14 <= E_LIMIT.
    cmp qword ptr [task_mode],0
    jne 1f
    push rax
    call guard_arm
    pop rax
1:  cmp r14,[r13+E_COUNT]
    je 2f
    web case
    call match_test
    mov [rbp+M_SKIP],rax
2:  want 58
    call match_operand
    mov r8,[rax]
    mov [rbx+M_TERM],r8
    mov rax,[rax+SORT]
    cmp qword ptr [task_mode],0
    je 6f
    cmp rax,UWORD
    jb 6f
    cmp rax,F64
    jbe 5f
6:  call scalar_sort
5:  cmp r14,1
    jne 3f
    mov [rbp+M_SORT],rax
3:  cmp rax,[rbp+M_SORT]
    jne type_error
    cmp r14,[r13+E_COUNT]
    je 4f
    web else
    dual JMP,0xe9
    call t_hole
    mov [rbx+M_EXIT],rax
    mov rdi,[rbp+M_SKIP]
    call patch
4:  add rbx,M_SIZE
    cmp qword ptr [tok],44
    jne .Lmatch_end
    call next
    jmp .Larm
.Lmatch_end:
    call t_clear_bounds
    cmp r14,[r13+E_COUNT]
    jne .Lmissing_arm
    want 125
    dec qword ptr [nesting]
    mov rax,[rbp+M_GUARD]
    mov [guard],rax
    lea rbx,[rbp+M_ARMS]
    mov rax,offset empty
    cmp qword ptr [task_mode],0
    jne 1f
    call match_term
1:  mov rdx,[rbp+M_SORT]
    call value
    mov r12,rax
2:  dec r14
    jz 3f
    web end
    mov rdi,[rbx+M_EXIT]
    call patch
    add rbx,M_SIZE
    jmp 2b
3:  mov rax,r12
    add rsp,M_FRAME
    done
.Lbad_subject:
    error "E85 match requires an enum or bool"
.Lduplicate_arm:
    error "E86 repeated match arm"
str missing_arm, "E87 match is missing case "
.Lmissing_arm:
    not r15
    bsf rcx,r15
    mov r8,[r13+E_NAMES+rcx*8]
    add r8,2
    cat rax,missing_arm,r8
    mov rdi,rax
    jmp fail

# Even the last arm receives its precise guard for local obligations.
guard_arm:
    cmp r13,offset bool_cases
    jne 2f
    mov r9,offset s_true
    test rax,rax
    jnz 1f
    mov r9,offset s_false
1:  jmp 3f
2:  mov rdi,rax
    call decimal
    mov r9,rdi
3:  mov r8,[r12]
    cat rax,start_eq,r8,space,r9,shut
    mov [rbx+M_TEST],rax
    mov r8,[rbp+M_GUARD]
    cat rax,s_and,r8,space,rax,shut
    mov [guard],rax
    ret

# Write one nested ite chain without repeatedly copying the suffix.
match_term:
    mov rdi,[heap]
    mov rcx,r14
    mov r8,rbx
1:  dec rcx
    jz 2f
    mov r9,[r8+M_TEST]
    mov r10,[r8+M_TERM]
    parts s_ite,r9,space,r10,space
    add r8,M_SIZE
    jmp 1b
2:  mov r9,[r8+M_TERM]
    parts r9
    mov rcx,r14
3:  dec rcx
    jz 4f
    parts shut
    jmp 3b
4:  mov rax,[heap]
    inc rdi
    mov [heap],rdi
    ret
