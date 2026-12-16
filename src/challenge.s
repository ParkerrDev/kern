# Strict mode asks a second question for each external property. Can any
# total i64 implementation of main falsify this property? If not, the
# property does not constrain the entry point under these assumptions.
.bss
strict_mode: .quad 0
.text
.equ SPEC_MODE,2
str strict_opt, "--strict"
str spec_opt, "--spec"
str arbitrary, "Uv_main"
str replacement, "Wv_main"
str bind_result, "(let ((result "
str limit_result, ")) (ite (fits result) result 0)))\n"
str challenge_msg, "E52 law does not constrain main"
strict_usage:
    error "E51 strict checking requires main and --laws or --spec, and forbids --raw"
declare_alternative:
    save
    mov rbx,[entry]
    test rbx,rbx
    jz strict_usage
    mov r8,[rbx+F_SIG]
    mov r9,[rbx+F_ARGS]
    smt declare_fn,arbitrary,op_space,r8,end_space,s_int,end1
    smt define_,replacement,op_space,r9,end_space,s_int,space,bind_result
    mov r12,[rbx+F_COUNT]
    test r12,r12
    jz 2f
    mov r8,[rbx+F_NAMES]
    smt sopen,arbitrary,r8
    smt shut
    jmp 4f
2:  smt arbitrary
4:  smt limit_result
    done

# Work on a copy of a generated Boolean term. Only rewrite full identifier
# tokens, never a longer function name or a parameter containing Fv_main.
# Private to challenge. Return the copy in r12 and match count in r13.
rewrite_main:
    cat r12,rax
    mov rbx,r12
    xor r13d,r13d
1:  cmp byte ptr [rbx],0
    je 5f
    cmp byte ptr [rbx],70
    jne 4f
    cmp rbx,r12
    je 2f
    cmp byte ptr [rbx-1],40
    je 2f
    cmp byte ptr [rbx-1],32
    jne 4f
2:  lea rdi,[rbx+1]
    mov esi,offset main_name
    mov ecx,6
    repe cmpsb
    jne 4f
    mov al,[rbx+7]
    test al,al
    jz 3f
    cmp al,41
    je 3f
    cmp al,32
    jne 4f
3:  mov byte ptr [rbx],87
    inc r13
4:  inc rbx
    jmp 1b
5:  ret

challenge:
    save
    call rewrite_main
    test r13,r13
    jz 6f
    mov r14,r12
    # The original premise stays asserted for the actual program. A
    # replacement must also satisfy it at the same inputs. Otherwise
    # repeating the premise as the conclusion would pass strict mode.
    mov rax,[current]
    cmp qword ptr [rax+F_NARROW],PARAM_SOLVER
    jne 1f
    mov rax,[rax+F_REQ]
    call rewrite_main
    test r13,r13
    jnz 2f
1:  mov r12d,offset s_true
2:  smt reject_,r12,space,r14,end3,test_sat
    mov edi,offset challenge_msg
    mov ecx,1
    call record
    smt topop
    done
6:  error "E52 strict law must directly constrain main"

# A specification describes the entire input-output relation of main.
# Its file is last. Discard the program namespaces before parsing it so
# an implementation cannot supply helpers, types or even shadow a builtin.
str spec_name, "v_spec"
str wrong_result, "E34 main returns a result forbidden by the specification"
str other_result, "E69 specification permits a different result for the same input"
spec_syntax:
    error "E51 expected one spec(...) = Boolean relation on unrestricted i64 inputs and out"
check_spec:
    save
    mov r15,[entry]
    test r15,r15
    jz strict_usage
    mov rbx,[current]
    call declaration_room
    mov qword ptr [f_root],0
    mov qword ptr [enum_end],offset enums
    mov qword ptr [layout_count],0
    mov qword ptr [bind_end],offset bindings
    mov qword ptr [framesize],0
    mov qword ptr [ghost],1
    mov qword ptr [guard],offset s_true
    mov qword ptr [rbx+F_KIND],LAW
    cmp qword ptr [tok],ID
    jne spec_syntax
    mov rdi,[lexeme]
    mov [rbx],rdi
    mov esi,offset spec_name
    call streq
    jne spec_syntax
    call next
    call scope_open
    smt topush
    call parameters
    mov rcx,[rbx+F_COUNT]
    cmp rcx,[r15+F_COUNT]
    jne arity
1:  test rcx,rcx
    jz 2f
    dec rcx
    cmp qword ptr [rbx+F_TYPES+rcx*8],0
    jne spec_syntax
    jmp 1b
2:  cmp qword ptr [tok],61
    jne spec_syntax
    call next
    smt declare_,out_name,space,s_int,end1,assert_,s_fits,out_name,end2
    mov eax,offset out_name
    call integer
    mov rsi,rax
    mov edi,offset out_name
    xor ecx,ecx
    call bind
    call expr
    call is_bool
    mov r13,[rax]
    cmp qword ptr [tok],59
    jne 3f
    call next
3:  cmp qword ptr [tok],0
    jne spec_syntax
    call symbol_function
    mov edi,offset bindings
    call unwind
    # Keep main's facts out of the relation's own safety obligations.
    # Add proved fold summaries as at an unconditional call site.
    mov r12,[rbx+F_NAMES]
    cmp qword ptr [rbx+F_COUNT],0
    je 1f
    cat r14,start_fn,main_name,r12,shut
    jmp 2f
1:  cat r14,fn_,main_name
2:  cmp qword ptr [r15+F_ABSTRACT],0
    je 3f
    smt assert_,start_post,main_name,r12,space,r14,end2
    jmp 5f
3:  cmp qword ptr [r15+F_FACTS],0
    je 5f
    cmp qword ptr [rbx+F_COUNT],0
    je 4f
    smt assert_,start_facts,main_name,r12,end2
    jmp 5f
4:  smt assert_,facts_,main_name,end1
5:  cat rax,s_fits,r14,shut
    mov edi,offset overflow_msg
    call prove
    # Both implications quantify over all input tuples and all i64
    # outputs. An alternative accepted output is an E69 witness.
    cat r12,start_eq,out_name,space,r14,shut
    cat rax,implies_,r12,space,r13,shut
    mov edi,offset wrong_result
    call prove
    cat rax,implies_,r13,space,r12,shut
    mov edi,offset other_result
    call prove
    smt topop
    call scope_close
    inc qword ptr [laws_calls]
    done
