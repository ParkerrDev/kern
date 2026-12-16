# Each theorem becomes a refutation. Keep the exact script for replay.
.section .rodata
preamble:
.ascii "(set-option :timeout 3000)\n(set-option :produce-models true)\n"
.ascii "(define-fun fits ((x Int)) Bool (and (<= (- 9223372036854775808) x) (<= x 9223372036854775807)))\n"
.ascii "(define-fun mag ((x Int)) Int (ite (< x 0) (- x) x))\n"
.ascii "(define-fun k_min ((x Int)(y Int)) Int (ite (< x y) x y))\n"
.ascii "(define-fun k_max ((x Int)(y Int)) Int (ite (> x y) x y))\n"
.ascii "(define-fun k_median ((x Int)(y Int)(z Int)) Int (k_max (k_min x y) (k_min (k_max x y) z)))\n"
.ascii "(define-fun quot ((x Int)(y Int)) Int (ite (= (< x 0) (< y 0)) (div (mag x) (mag y)) (- (div (mag x) (mag y)))))\n"
.asciz "(define-fun k_rem ((x Int)(y Int)) Int (- x (* y (quot x y))))\n"
preamble_end:
str sopen, "("
str shut, ")"
str close2, "))"
str end1, ")\n"
str end2, "))\n"
str end3, ")))\n"
str topush, "(push)\n"
str topop, "(pop)\n"
str test_sat, "(check-sat)\n"
str test_model, "(get-model)\n"
str assert_, "(assert "
str reject_, "(push)\n(assert (not (=> "
str s_true, "true"
str s_false, "false"
str s_not, "(not "
str s_and, "(and "
str s_ite, "(ite "
str s_fits, "(fits "
str s_zero, "0"
str s_neg, "(- "
str s_int, "Int"
str s_bool, "Bool"
str overflow_msg, "E30 arithmetic can exceed i64"
str div_msg, "E31 divisor may be zero"
str req_msg, "E32 call violates the input contract"
str ens_msg, "E33 result violates ens"
str law_msg, "E34 law is false"
str never_msg, "E35 reachable case contradicts never"
str prove_msg, "E36 proof failed"
str vacuous_msg, "E37 contradictory input contract"
str guard_msg, "E38 solver returned unknown or malformed evidence"
str range_msg, "E39 argument can exceed i64"
.bss
guard: .quad 0
nqueries: .quad 0
.equ Q_LINE,8
.equ Q_FILE,16
.equ Q_POLARITY,24
.equ Q_PREFIX,32
.equ Q_SIZE,40
.equ Q_LIMIT,32768
.equ ANSWER_LIMIT,1048576
.equ SAT_LINE,0x0a746173
.equ SAT_WIDTH,4
.equ UNSAT_HEAD,0x61736e75
.equ UNSAT_TAIL,0x0a74
.equ UNSAT_WIDTH,6
queries: .skip Q_SIZE*Q_LIMIT
answer_end: .quad 0
answer: .skip ANSWER_LIMIT+1
solverfile: .skip 8192
status: .quad 0
.text
# rax is a Boolean formula, rdi the diagnostic.
prove:
    push rdi
    push rax
    mov r8,[guard]
    smt reject_,r8,space,rax,end3,test_sat
    pop rax
    pop rdi
    xor ecx,ecx
    call record
    smt topop
    ret
consistent:
    smt test_sat
    mov edi,offset vacuous_msg
    mov ecx,1
record:
    mov r8,[nqueries]
    cmp r8,Q_LIMIT
    jae large
    inc qword ptr [nqueries]
    imul r8,r8,Q_SIZE
    add r8,offset queries
    mov [r8],rdi
    mov r9,[last_line]
    mov [r8+Q_LINE],r9
    mov r9,[filename]
    mov [r8+Q_FILE],r9
    mov [r8+Q_POLARITY],rcx
    mov r9,[script_end]
    mov [r8+Q_PREFIX],r9
    ret

str memname, "metallang"
makefd:
    mov eax,319
    mov edi,offset memname
    mov esi,1
    syscall
    test rax,rax
    js solver_error
    ret
rewind:
    mov eax,8
    xor esi,esi
    xor edx,edx
    syscall
    test rax,rax
    js solver_error
    ret
str solver_arg, "-in"
str solver_local, "/.venv/bin/z3"
str solver_sys, "/usr/bin/z3"
str self, "/proc/self/exe"
.data
solver_args: .quad solverfile,solver_arg,0
.text
# No shell. Resolve the private solver relative to the compiler itself.
solver_path:
    mov eax,89
    mov edi,offset self
    mov esi,offset solverfile
    mov edx,4096
    syscall
    test rax,rax
    jle solver_error
1:  dec rax
    js solver_error
    cmp byte ptr [solverfile+rax],47
    jne 1b
    lea rdi,[solverfile+rax]
    mov esi,offset solver_local
2:  lodsb
    stosb
    test al,al
    jnz 2b
    ret
solver_error:
    error "E40 proof backend failed, install z3 or run make solver"
# Feed the script through anonymous files. Never accept partial output.
solve:
    save
    call solver_path
    call makefd
    mov r12,rax
    call makefd
    mov r13,rax
    mov rdi,r12
    mov esi,offset script
    mov rdx,[script_end]
    sub rdx,rsi
    call write_all
    mov rdi,r12
    call rewind
    mov eax,57
    syscall
    test rax,rax
    js solver_error
    jz .Lchild
    mov rdi,rax
    mov eax,61
    mov esi,offset status
    xor edx,edx
    xor r10d,r10d
    syscall
    test rax,rax
    js solver_error
    cmp dword ptr [status],0
    jne solver_error
    mov rdi,r13
    call rewind
    mov r14,offset answer
.Lanswer_more:
    mov rsi,r14
    mov edx,offset answer+ANSWER_LIMIT
    sub rdx,rsi
    jz solver_error
    xor eax,eax
    syscall
    test rax,rax
    js solver_error
    jz .Lanswer_complete
    add r14,rax
    jmp .Lanswer_more
.Lanswer_complete:
    mov [answer_end],r14
    mov byte ptr [r14],0
    # A byte inside the provider's response can never mark its end.
    mov edi,offset answer
    mov rcx,r14
    sub rcx,rdi
    jz solver_error
    xor eax,eax
    repne scasb
    je solver_error
    mov eax,3
    mov rdi,r12
    syscall
    mov eax,3
    mov rdi,r13
    syscall
    done
.Lchild:
    mov eax,33
    mov rdi,r12
    xor esi,esi
    syscall
    mov eax,33
    mov rdi,r13
    mov esi,1
    syscall
    cmp qword ptr [json_mode],0
    je 1f
    # Keep provider diagnostics out of the compiler's JSON stream.
    mov eax,33
    mov rdi,r13
    mov esi,2
    syscall
1:
    cmp qword ptr [session_solver],0
    jne session_solve
    mov eax,59
    mov edi,offset solverfile
    mov esi,offset solver_args
    xor edx,edx
    syscall
    mov eax,59
    mov edi,offset solver_sys
    syscall
    jmp bad_exit

verify:
    cmp qword ptr [nqueries],0
    je .Lverified
    call solve
    mov r12,offset answer
    mov r13,offset queries
    mov r14,[nqueries]
.Lread:
    mov rdx,[answer_end]
    sub rdx,r12
    cmp rdx,SAT_WIDTH
    jb .Lunknown
    xor eax,eax
    cmp dword ptr [r12],SAT_LINE
    jne 1f
    add r12,SAT_WIDTH
    inc eax
    jmp 2f
1:  cmp rdx,UNSAT_WIDTH
    jb .Lunknown
    cmp dword ptr [r12],UNSAT_HEAD
    jne .Lunknown
    cmp word ptr [r12+4],UNSAT_TAIL
    jne .Lunknown
    add r12,UNSAT_WIDTH
2:  cmp rax,[r13+Q_POLARITY]
    jne .Lwrong
    add r13,Q_SIZE
    dec r14
    jnz .Lread
    cmp r12,[answer_end]
    jne solver_error
.Lverified:
    ret
.Lwrong:
    test eax,eax
    jz .Lreport
    mov rax,[r13+Q_PREFIX]
    mov [script_end],rax
    write_smt test_model
    call solve
    mov rdi,r12
    cmp qword ptr [json_mode],0
    je 1f
    mov [countermodel],r12
    jmp .Lreport
1:
    call say
    jmp .Lreport
.Lunknown:
    mov qword ptr [r13],offset guard_msg
.Lreport:
    mov rax,[r13+Q_LINE]
    mov [here],rax
    mov rax,[r13+Q_FILE]
    mov [filename],rax
    mov rdi,[r13]
    jmp fail
