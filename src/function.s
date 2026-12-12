# Functions are checked in declaration order. A definition becomes visible
# only after its body and contracts have been elaborated.
.equ F_COUNT,8
.equ F_CODE,16
.equ F_KIND,24
.equ F_RAW,32
.equ F_RET,40
.equ F_REQ,48
.equ F_ARGS,56
.equ F_SIG,64
.equ F_ENS,72
.equ F_ABSTRACT,80
.equ F_TYPES,88
.equ F_NARROW,344
.equ F_FACTS,352
.equ F_NAMES,360
.equ F_SIZE,368
.bss
funcs: .skip F_SIZE*2048
current: .quad 0
entry: .quad 0
raw_fn: .quad 0
unique: .quad 0
laws_only: .quad 0
summarize: .quad 0
.text
str main_name, "v_main"
str out_name, "v_out"
str ty_int, "v_int"
str ty_i64, "v_i64"
str ty_bool, "v_bool"
str ty_u8, "v_u8"
str ty_i32, "v_i32"
str ty_nat, "v_nat"
str declare_, "(declare-const "
str define_, "(define-fun "
str declare_fn, "(declare-fun "
str fn_, "F"
str pred_, "P"
str post_, "E"
str facts_, "G"
str start_facts, "(G"
str start_fn, "(F"
str start_pred, "(P"
str start_post, "(E"
str sort_bool, " Bool "
str arg_out, "(v_out Int)"
str op_space, " ("
str end_space, ") "
str opaque_, "raw_"
str range8, "(and (<= 0 "
str hi8, ") (<= "
str end8, " 255))"
str range32, "(and (<= (- 2147483648) "
str end32, " 2147483647))"
str nat_, "(<= 0 "
str both_, "(and "
raw_error:
    error "E62 assembly requires raw fn and --raw, never proof context"
find_function:
    mov r8,offset funcs
    mov r9,rdi
1:  cmp r8,[current]
    jae 2f
    mov rdi,r9
    mov rsi,[r8]
    call streq
    je 3f
    add r8,F_SIZE
    jmp 1b
2:  xor eax,eax
    ret
3:  mov rax,r8
    ret
opaque:
    inc qword ptr [unique]
    mov rdi,[unique]
    call decimal
    mov r8,rdi
    cat rax,opaque_,r8
    smt declare_,rax,space,s_int,end1,assert_,s_fits,rax,end2
    jmp integer

# Result is a type tag. Refinements are checked at the function boundary.
read_type:
    xor eax,eax
    cmp qword ptr [tok],58
    jne 1f
    call next
    call name
    mov r8,rax
    .irp ty,i64,bool,int,u8,i32,nat
        mov rdi,r8
        mov esi,offset ty_\ty
        call streq
        je .Lt_\ty
    .endr
    error "E21 unknown type"
.Lt_i64: xor eax,eax
1:  ret
.Lt_bool: mov eax,1
    ret
.Lt_int: mov eax,2
    ret
.Lt_u8: mov eax,3
    ret
.Lt_i32: mov eax,4
    ret
.Lt_nat: mov eax,5
    ret
sort_name:
    cmp eax,1
    mov eax,offset s_int
    jne 1f
    mov eax,offset s_bool
1:  ret

parameters:
    save
    mov rbx,[current]
    mov qword ptr [rbx+F_ARGS],offset empty
    mov qword ptr [rbx+F_NAMES],offset empty
    mov qword ptr [rbx+F_SIG],offset empty
    mov qword ptr [rbx+F_REQ],offset s_true
    want 40
    cmp qword ptr [tok],41
    je .Lparams_end
.Lparam:
    call name
    mov r12,rax
    mov rdi,rax
    mov esi,offset out_name
    call streq
    je shadow
    call read_type
    mov r13,rax
    cmp qword ptr [rbx+F_KIND],FN
    jne 1f
    cmp eax,2
    je ghost_error
    cmp eax,5
    je ghost_error
1:  mov rcx,[rbx+F_COUNT]
    cmp rcx,32
    jae large
    mov [rbx+F_TYPES+rcx*8],rax
    inc qword ptr [rbx+F_COUNT]
    call sort_name
    mov r8,[rbx+F_ARGS]
    cat r8,r8,sopen,r12,space,rax,shut
    mov [rbx+F_ARGS],r8
    mov r8,[rbx+F_NAMES]
    cat r8,r8,space,r12
    mov [rbx+F_NAMES],r8
    mov r8,[rbx+F_SIG]
    cat r8,r8,space,rax
    mov [rbx+F_SIG],r8
    smt declare_,r12,space,rax,end1
    mov rax,r12
    xor edx,edx
    cmp r13,1
    sete dl
    call value
    mov r14,rax
    mov rdi,r12
    mov rsi,rax
    xor ecx,ecx
    call bind
    cmp r13,1
    je .Lparam_next
    cmp r13,2
    je .Lparam_next
    cmp r13,5
    je .Lnat
    mov qword ptr [r14+KNOWN],1
    cmp r13,3
    je .Lu8
    cmp r13,4
    je .Li32
    mov rax,0x8000000000000000
    mov [r14+LO],rax
    dec rax
    mov [r14+HI],rax
    cat rax,s_fits,r12,shut
    jmp .Ldomain
.Lnat:
    mov qword ptr [rbx+F_NARROW],1
    cat rax,nat_,r12,shut
    jmp .Ldomain
.Lu8:
    mov qword ptr [rbx+F_NARROW],1
    mov qword ptr [r14+LO],0
    mov qword ptr [r14+HI],255
    cat rax,range8,r12,hi8,r12,end8
    jmp .Ldomain
.Li32:
    mov qword ptr [rbx+F_NARROW],1
    mov qword ptr [r14+LO],-2147483648
    mov qword ptr [r14+HI],2147483647
    cat rax,range32,r12,hi8,r12,end32
.Ldomain:
    mov r8,[rbx+F_REQ]
    cat rax,both_,r8,space,rax,shut
    mov [rbx+F_REQ],rax
.Lparam_next:
    cmp qword ptr [tok],44
    jne .Lparams_end
    call next
    jmp .Lparam
.Lparams_end:
    want 41
    mov rcx,[rbx+F_COUNT]
    mov r8,offset bindings
1:  test rcx,rcx
    jz 2f
    lea rax,[rcx*8+8]
    mov [r8+B_SLOT],rax
    add r8,B_SIZE
    dec rcx
    jmp 1b
2:  mov r8,[rbx+F_REQ]
    smt assert_,r8,end1
    done
ghost_error:
    error "E22 mathematical values cannot enter runtime code"

invoke_fn:
    save
    call find_function
    test rax,rax
    jnz .Ldeclared
    # Preserve existing declarations. Only unresolved names use the prelude.
    mov rdi,r9
    mov esi,offset min_name
    call streq
    je 1f
    mov rdi,r9
    mov esi,offset max_name
    call streq
    jne missing
    mov ebx,1
    jmp extremum
1:  xor ebx,ebx
    jmp extremum
.Ldeclared:
    mov rbx,rax
    cmp qword ptr [rbx+F_KIND],FN
    jne 3f
    cmp qword ptr [laws_only],0
    je 1f
    inc qword ptr [laws_calls]
    jmp 1f
3:
    cmp qword ptr [rbx+F_KIND],DEF
    jne missing
    cmp qword ptr [ghost],0
    je ghost_error
1:  cmp qword ptr [rbx+F_RAW],0
    je 2f
    cmp qword ptr [raw_fn],0
    je raw_error
    cmp qword ptr [ghost],0
    jne raw_error
2:  mov r12,offset empty
    xor r13d,r13d
    call next
    cmp qword ptr [tok],41
    je .Largs_done
.Larg:
    cmp r13,[rbx+F_COUNT]
    jae arity
    call expr
    mov r8,[rbx+F_TYPES+r13*8]
    xor edx,edx
    cmp r8,1
    sete dl
    cmp [rax+SORT],rdx
    jne type_error
    mov r8,[rax]
    cat r12,r12,space,r8
    call push_result
    inc r13
    cmp qword ptr [tok],44
    jne .Largs_done
    call next
    jmp .Larg
.Largs_done:
    cmp r13,[rbx+F_COUNT]
    jne arity
    want 41
    mov r14,[rbx]
    cmp qword ptr [rbx+F_RAW],0
    jne .Lnative_call
    cmp qword ptr [rbx+F_REQ],offset s_true
    je .Lnative_call
    # Checked runtime integers already fit i64. Mathematical arguments may not.
    cmp qword ptr [ghost],0
    jne 1f
    cmp qword ptr [rbx+F_NARROW],0
    je .Lnative_call
1:  test r13,r13
    jz 2f
    cat rax,start_pred,r14,r12,shut
    jmp 3f
2:  cat rax,pred_,r14
3:
    mov edi,offset req_msg
    call prove
.Lnative_call:
    cmp qword ptr [arm_target],0
    je 3f
    call arm_call
    jmp 1f
3:
    emit 0xe8
    mov rax,[rbx+F_CODE]
    sub rax,[code_end]
    sub eax,4
    call imm32
    test r13,r13
    jz 1f
    emit 0x48,0x81,0xc4
    lea rax,[r13*8]
    call imm32
1:  cmp qword ptr [rbx+F_RAW],0
    je 2f
    call opaque
    done
2:  cat r15,start_fn,r14,r12,shut
    test r13,r13
    jnz 3f
    cat r15,fn_,r14
3:  cmp qword ptr [rbx+F_ABSTRACT],0
    je .Lpropagate
    cat rax,start_post,r14,r12,space,r15,shut
    jmp .Lfact
.Lpropagate:
    cmp qword ptr [rbx+F_FACTS],0
    je 4f
    test r13,r13
    jz 5f
    cat rax,start_facts,r14,r12,shut
    jmp .Lfact
5:  cat rax,facts_,r14
.Lfact:
    # A caller can use facts established by a nested fold only along the
    # path that reached it. Retain that path in the enclosing summary.
    mov r8,[guard]
    cat rax,implies_,r8,space,rax,shut
    smt assert_,rax,end1
    cmp qword ptr [summarize],0
    je 4f
    mov r8,[current]
    mov r9,[r8+F_FACTS]
    test r9,r9
    jz 6f
    cat rax,s_and,r9,space,rax,shut
6:  mov [r8+F_FACTS],rax
4:  mov rax,r15
    mov rdx,[rbx+F_RET]
    call value
    done
arity:
    error "E23 argument count mismatch"
str implies_, "(=> "
str start_eq, "(= "
str arg_bool, "(v_out Bool)"

declaration:
    save
    mov rax,[here]
    mov [map_decl],rax
    mov rbx,[current]
    cmp rbx,offset funcs+2048*F_SIZE
    jae large
    mov qword ptr [bind_end],offset bindings
    mov qword ptr [framesize],0
    mov qword ptr [guard],offset s_true
    mov qword ptr [ghost],1
    mov qword ptr [raw_fn],0
    cmp qword ptr [tok],RAW
    jne 1f
    cmp qword ptr [allow_raw],0
    je raw_error
    mov qword ptr [has_raw],1
    mov qword ptr [raw_fn],1
    mov qword ptr [rbx+F_RAW],1
    call next
    cmp qword ptr [tok],FN
    jne raw_error
1:  mov r12,[tok]
    cmp r12,FN
    jb bad_decl
    cmp r12,DEF
    ja bad_decl
    cmp qword ptr [laws_only],0
    je 2f
    cmp r12,LAW
    je 2f
    cmp r12,NEVER
    jne bad_decl
2:  mov [rbx+F_KIND],r12
    call next
    call name
    mov r13,rax
    mov [rbx],rax
    mov rdi,rax
    call find_function
    test rax,rax
    jnz shadow
    smt topush
    call parameters
    cmp r12,LAW
    je 3f
    cmp r12,NEVER
    je 3f
    call read_type
    cmp eax,1
    ja type_error
    mov [rbx+F_RET],rax
    test eax,eax
    jz 3f
    cmp qword ptr [raw_fn],0
    jne raw_error
3:  cmp qword ptr [tok],REQ
    jne 4f
    cmp qword ptr [raw_fn],0
    jne raw_error
    mov qword ptr [rbx+F_NARROW],1
    call next
    call expr
    call is_bool
    mov r8,[rax]
    smt assert_,r8,end1
    mov r9,[rbx+F_REQ]
    cat rax,s_and,r9,space,r8,shut
    mov [rbx+F_REQ],rax
    call consistent
4:  cmp qword ptr [tok],ENS
    jne .Lbody
    cmp r12,FN
    jne bad_decl
    cmp qword ptr [raw_fn],0
    jne raw_error
    call next
    mov rax,[rbx+F_RET]
    call sort_name
    smt declare_,out_name,space,rax,end1
    mov rax,offset out_name
    mov rdx,[rbx+F_RET]
    call value
    mov rsi,rax
    mov edi,offset out_name
    xor ecx,ecx
    call bind
    call expr
    call is_bool
    mov rax,[rax]
    mov [rbx+F_ENS],rax
    mov rdi,[bind_end]
    sub rdi,B_SIZE
    call unwind
.Lbody:
    want 61
    mov rdi,r13
    mov esi,offset main_name
    call streq
    jne .Lstart
    cmp r12,FN
    jne bad_main
    cmp qword ptr [rbx+F_RET],0
    jne bad_main
    cmp qword ptr [rbx+F_NARROW],0
    jne bad_main
    mov rcx,[rbx+F_COUNT]
    test rcx,rcx
    jz 1f
2:  dec rcx
    cmp qword ptr [rbx+F_TYPES+rcx*8],0
    jne bad_main
    test rcx,rcx
    jnz 2b
1:  mov [entry],rbx
.Lstart:
    cmp r12,FN
    jne .Lpure
    mov qword ptr [ghost],0
    mov rdx,[map_decl]
    call map_line
    mov rax,[code_end]
    mov [rbx+F_CODE],rax
    dual ENTER,0x55,0x48,0x89,0xe5,0x48,0x81,0xec
    mov rbp,[code_end]
    xor eax,eax
    call imm32
    cmp qword ptr [arm_target],0
    je 2f
    arm FRAME
2:
    cmp qword ptr [tok],FOLD
    jne .Lpure
    call fold
    jmp .Lreturn
.Lpure:
    mov qword ptr [summarize],1
    call expr
    mov qword ptr [summarize],0
.Lreturn:
    mov r14,rax
    cmp r12,LAW
    je .Llaw
    cmp r12,NEVER
    je .Llaw
    mov rax,[rbx+F_RET]
    cmp [r14+SORT],rax
    jne type_error
    cmp r12,FN
    jne .Lexport
    dual LEAVE,0xc9,0xc3
    mov rax,[framesize]
    mov [rbp],eax
    cmp qword ptr [arm_target],0
    je 2f
    shl dword ptr [rbp],2
    or dword ptr [rbp],0xd2800002
2:
    add rax,16
    add [stack_budget],rax
    cmp qword ptr [stack_budget],1048576
    jbe 1f
    error "E45 program exceeds the 1 MiB stack budget"
1:
    mov qword ptr [ghost],1
    cmp qword ptr [rbx+F_ENS],0
    je .Lexport
    mov r8,[r14]
    smt assert_,start_eq,out_name,space,r8,end2
    mov rax,[rbx+F_ENS]
    mov edi,offset ens_msg
    call prove
.Lexport:
    smt topop
    cmp qword ptr [raw_fn],0
    jne .Lfinish_fn
    mov r8,[rbx+F_ARGS]
    mov r9,[rbx+F_REQ]
    smt define_,pred_,r13,op_space,r8,end_space,s_bool,space,r9,end1
    cmp qword ptr [rbx+F_ABSTRACT],0
    jne .Labstract
    mov rax,[rbx+F_RET]
    call sort_name
    mov r9,[r14]
    smt define_,fn_,r13,op_space,r8,end_space,rax,space,r9,end1
    mov r9,[rbx+F_FACTS]
    test r9,r9
    jz .Lfinish_fn
    smt define_,facts_,r13,op_space,r8,end_space,s_bool,space,r9,end1
    jmp .Lfinish_fn
.Labstract:
    mov r9,[rbx+F_ENS]
    smt define_,post_,r13,op_space,r8,arg_out,end_space,s_bool,space,r9,end1
    mov r9,[rbx+F_SIG]
    smt declare_fn,fn_,r13,op_space,r9,end_space,s_int,end1
    jmp .Lfinish_fn
.Llaw:
    mov rax,r14
    call is_bool
    cmp qword ptr [strict_mode],0
    jne .Lrefute
    cmp qword ptr [mode],2
    je .Lrefute
    cmp qword ptr [rax+KNOWN],0
    je .Lrefute
    xor ecx,ecx
    cmp r12,LAW
    sete cl
    cmp [rax+LO],rcx
    je .Lcertified
.Lrefute:
    mov rax,[rax]
    mov edi,offset law_msg
    cmp r12,NEVER
    jne 1f
    cat rax,s_not,rax,shut
    mov edi,offset never_msg
1:  call prove
    cmp qword ptr [strict_mode],0
    je .Lcertified
    cmp qword ptr [laws_only],0
    je .Lcertified
    call challenge
.Lcertified:
    smt topop
.Lfinish_fn:
    call symbol_function
    mov edi,offset bindings
    call unwind
    add qword ptr [current],F_SIZE
    cmp qword ptr [tok],59
    jne 1f
    call next
1:  done
bad_main:
    error "E24 main requires unrestricted i64 parameters and an i64 result"
bad_decl:
    error "E25 expected fn, law, never or def"

str min_name, "v_min"
str max_name, "v_max"
str min_term, "(k_min "
str max_term, "(k_max "
# Both extrema are monotone in both inputs. Evaluate each argument once.
extremum:
    want 40
    call expr
    call is_int
    mov r12,rax
    call push_result
    want 44
    call expr
    call is_int
    mov r13,rax
    want 41
    dual EXTREMA,0x48,0x89,0xc1,0x58,0x48,0x39,0xc8
    test ebx,ebx
    jnz 1f
    dual MIN,0x48,0x0f,0x4f,0xc1
    mov r8,offset min_term
    jmp 2f
1:  dual MAX,0x48,0x0f,0x4c,0xc1
    mov r8,offset max_term
2:  mov r9,[r12]
    mov r10,[r13]
    cat rax,r8,r9,space,r10,shut
    call integer
    cmp qword ptr [r12+KNOWN],0
    je 5f
    cmp qword ptr [r13+KNOWN],0
    je 5f
    mov qword ptr [rax+KNOWN],1
    mov r8,[r12+LO]
    mov r9,[r12+HI]
    test ebx,ebx
    jnz 3f
    cmp r8,[r13+LO]
    cmovg r8,[r13+LO]
    cmp r9,[r13+HI]
    cmovg r9,[r13+HI]
    jmp 4f
3:  cmp r8,[r13+LO]
    cmovl r8,[r13+LO]
    cmp r9,[r13+HI]
    cmovl r9,[r13+HI]
4:  mov [rax+LO],r8
    mov [rax+HI],r9
5:  done
