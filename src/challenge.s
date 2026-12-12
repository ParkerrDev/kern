# Strict mode asks a second question for each external property. Can any
# total i64 implementation of main falsify this property? If not, the
# property does not constrain the entry point under these assumptions.
.bss
strict_mode: .quad 0
.text
str strict_opt, "--strict"
str arbitrary, "Uv_main"
str replacement, "Wv_main"
str bind_result, "(let ((result "
str limit_result, ")) (ite (fits result) result 0)))\n"
str challenge_msg, "E52 law does not constrain main"
strict_usage:
    error "E51 strict mode requires --laws and forbids --raw"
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
challenge:
    save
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
5:  test r13,r13
    jz 6f
    smt reject_,s_true,space,r12,end3,test_sat
    mov edi,offset challenge_msg
    mov ecx,1
    call record
    smt topop
    done
6:  error "E52 strict law must directly constrain main"
