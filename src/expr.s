# A scalar has a logical term, a sort, and optionally a known i64 interval.
# Arrays use a length in the sort field (length + 1).
.equ TERM,0
.equ SORT,8
.equ KNOWN,16
.equ LO,24
.equ HI,32
.equ V_SIZE,40
.bss
depth: .quad 0
framesize: .quad 0
nesting: .quad 0
.text
integer:
    xor edx,edx
    jmp value
boolean:
    mov edx,1
value:
    mov rcx,[heap]
    add rcx,7
    and rcx,-8
    cmp rcx,offset script-V_SIZE-1
    jae large
    mov [rcx],rax
    mov [rcx+SORT],rdx
    mov qword ptr [rcx+KNOWN],0
    lea rax,[rcx+V_SIZE]
    mov [heap],rax
    mov rax,rcx
    ret
is_int:
    cmp qword ptr [rax+SORT],0
    jne need_int
    ret
need_int:
    error "E10 expected an integer"
is_bool:
    cmp qword ptr [rax+SORT],1
    je 1f
    error "E11 expected bool"
1:  ret
# Reject arrays in expression joins, equality and function returns.
scalar_sort:
    cmp rax,ENUM_BASE
    jae 1f
    cmp rax,1
    ja type_error
1:  ret
type_error:
    error "E12 incompatible types"
# Literals are canonicalized to prevent solver-specific numeral parsing.
number:
    save
    mov r12,rdi
    mov rbx,[lexeme]
    xor eax,eax
1:  movzx edx,byte ptr [rbx]
    sub edx,48
    imul rax,rax,10
    jo bad_num
    sub rax,rdx
    jo bad_num
    inc rbx
    cmp byte ptr [rbx],0
    jne 1b
    test r12,r12
    jnz 2f
    neg rax
    jo bad_num
2:  call literal_value
    mov r14,rax
    call next
    mov rax,r14
    done
literal_value:
    push r13
    mov r13,rax
    call literal
    mov rdi,r13
    test rdi,rdi
    jns 3f
    neg rdi
3:  call decimal
    mov r8,rdi
    test r13,r13
    js 4f
    cat rax,r8
    jmp 5f
4:  cat rax,s_neg,r8,shut
5:  call integer
    mov qword ptr [rax+KNOWN],1
    mov [rax+LO],r13
    mov [rax+HI],r13
    pop r13
    ret
bad_num:
    error "E13 literal outside i64"

# Operator table: token, precedence, SMT prefix, encoding length and bytes.
.macro op key, prec, form, bytes:vararg
    .pushsection .rodata
.Lform\@: .asciz "(\form "
    .popsection
    .long \key,\prec
    .quad .Lform\@
    .byte 2f-1f
1:  .byte \bytes
2:  .zero 15-(2b-1b)
.endm
.data
operators:
    op K_OR,1,"or",0x90
and_operator:
    op K_AND,2,"and",0x90
    op K_EQ,3,"=",0x48,0x39,0xc8,0x0f,0x94,0xc0,0x0f,0xb6,0xc0
    op K_NE,3,"distinct",0x48,0x39,0xc8,0x0f,0x95,0xc0,0x0f,0xb6,0xc0
    op 60,4,"<",0x48,0x39,0xc8,0x0f,0x9c,0xc0,0x0f,0xb6,0xc0
    op 62,4,">",0x48,0x39,0xc8,0x0f,0x9f,0xc0,0x0f,0xb6,0xc0
    op K_LE,4,"<=",0x48,0x39,0xc8,0x0f,0x9e,0xc0,0x0f,0xb6,0xc0
    op K_GE,4,">=",0x48,0x39,0xc8,0x0f,0x9d,0xc0,0x0f,0xb6,0xc0
plus_operator:
    op 43,5,"+",0x48,0x01,0xc8
minus_operator:
    op 45,5,"-",0x48,0x29,0xc8
multiply_operator:
    op 42,6,"*",0x48,0x0f,0xaf,0xc1
    op 47,6,"quot",0x48,0x99,0x48,0xf7,0xf9
    op 37,6,"k_rem",0x48,0x99,0x48,0xf7,0xf9,0x48,0x89,0xd0
    .long 0,0
.text
.equ GUARD_SIZE,8+32*32
expr:
    # Parentheses and recursive operands share the current record.
    # An ordinary outer expression can also contain a short circuit.
    cmp qword ptr [if_capture],0
    jne 1f
    sub rsp,GUARD_SIZE
    lea rcx,[rsp+8]
    mov [rsp],rcx
    mov [if_capture],rsp
    mov edi,1
    call parse_prec
    mov qword ptr [if_capture],0
    add rsp,GUARD_SIZE
    ret
1:  mov edi,1
parse_prec:
    save
    xor r12d,r12d
.Lbegin_prec:
    inc qword ptr [depth]
    cmp qword ptr [depth],128
    ja large
    mov ebp,edi
    test r12,r12
    jnz .Lmore
    call atom
    mov r12,rax
.Lmore:
    mov rax,[tok]
    # Frequent delimiters cannot introduce a binary operator.
    cmp eax,41
    je .Lexpr_done
    cmp eax,125
    je .Lexpr_done
    cmp eax,123
    je .Lexpr_done
    cmp eax,FN
    je .Lexpr_done
    mov r13,offset operators
1:  cmp dword ptr [r13],0
    je .Lexpr_done
    cmp [r13],eax
    je 2f
    add r13,32
    jmp 1b
2:  cmp [r13+4],ebp
    jb .Lexpr_done
    mov r15,[here]
    call next
    cmp dword ptr [r13+4],2
    jbe .Lshort
    call push_result
    mov edi,[r13+4]
    inc edi
    call parse_prec
    mov r14,rax
    mov rax,[r12+SORT]
    cmp rax,[r14+SORT]
    jne type_error
    call scalar_sort
    cmp dword ptr [r13+4],3
    je 3f
    test rax,rax
    jnz need_int
3:  web binary
    dual SWAP,0x48,0x89,0xc1,0x58
    cmp qword ptr [arm_target],0
    je 4f
    mov rsi,r13
    sub rsi,offset operators+64
    shr rsi,5
    add esi,arm_EQ
    call arm_emit
    jmp .Lcombine
4:
    lea rsi,[r13+17]
    movzx ecx,byte ptr [r13+16]
    call append_code
    jmp .Lcombine
.Lshort:
    xor r15d,r15d
.Lguard_rhs:
    mov rax,r12
    call is_bool
    web short
    dual TEST,0x48,0x85,0xc0
    mov r8,[r12]
    cmp dword ptr [r13],K_AND
    je 1f
    dual JNZ,0x0f,0x85
    cat r8,s_not,r8,shut
    jmp 2f
1:  dual JZ,0x0f,0x84
2:  push [code_end]
    xor eax,eax
    call imm32
    push [guard]
    mov r9,[guard]
    cat rax,s_and,r9,space,r8,shut
    mov [guard],rax
    inc qword ptr [nesting]
    # The right operand runs only on true for && and false for ||.
    # A missing root (including a full record) gives no facts.
    push rbx
    mov rbx,[if_capture]
    mov rcx,[rbx]
    lea rdx,[rbx+8]
    cmp rcx,rdx
    je .Lplain_rhs
    cmp [rcx-32],r12
    jne .Lplain_rhs
    xor edi,edi
    cmp dword ptr [r13],K_AND
    sete dil
    mov esi,offset .Lparse_rhs
    call guarded_parse
    jmp .Lend_rhs
.Lplain_rhs:
    call .Lparse_rhs
.Lend_rhs:
    pop rbx
    dec qword ptr [nesting]
    call is_bool
    mov r14,rax
    pop [guard]
    pop rdi
    call patch
    mov rax,rdi
    web short_end
.Lcombine:
    mov r8,[r13+8]
    mov r9,[r12]
    mov r10,[r14]
    cat rax,r8,r9,space,r10,shut
    cmp dword ptr [r13+4],4
    ja 1f
    call boolean
    call compare_ranges
    cmp dword ptr [r13+4],4
    jne 2f
    mov rcx,[tok]
    cmp ecx,60
    je .Lchain
    cmp ecx,62
    je .Lchain
    cmp ecx,K_LE
    je .Lchain
    cmp ecx,K_GE
    je .Lchain
    jmp 2f
1:  push [last_line]
    mov [last_line],r15
    call arithmetic
    pop [last_line]
2:  mov r12,rax
    jmp .Lmore
.Lexpr_done:
    mov rax,r12
    dec qword ptr [depth]
    done

.Lparse_rhs:
    test r15,r15
    jnz .Lreuse_middle
    mov edi,[r13+4]
    inc edi
    jmp parse_prec
.Lreuse_middle:
    # The comparison set the Boolean result but preserved its right
    # operand in rcx or x1. Reuse it only on the true path.
    web middle
    dual MIDDLE,0x48,0x89,0xc8
    jmp .Lchain_prec

# a < b <= c lowers to a < b && b <= c. Reenter at comparison
# precedence with b already evaluated. Equality stays outside the chain.
.Lchain:
    mov r12,rax
    mov r13d,offset and_operator
    mov r15,r14
    jmp .Lguard_rhs
.Lchain_prec:
    save
    mov r12,r15
    mov edi,4
    jmp .Lbegin_prec

# For a strict comparison the largest left endpoint must be smaller
# than the smallest right endpoint. Reverse operands for greater-than.
compare_ranges:
    call capture_predicate
    cmp qword ptr [r12+SORT],0
    jne .Lundecided
    cmp qword ptr [r12+KNOWN],0
    je .Lundecided
    cmp qword ptr [r14+KNOWN],0
    je .Lundecided
    mov r8,r12
    mov r9,r14
    mov ecx,[r13]
    cmp ecx,62
    je 1f
    cmp ecx,K_GE
    jne 2f
1:  xchg r8,r9
2:  mov r10,[r8+HI]
    mov r11,[r8+LO]
    cmp ecx,K_LE
    je .Lnon_strict
    cmp ecx,K_GE
    je .Lnon_strict
    cmp ecx,60
    je .Lstrict
    cmp ecx,62
    jne .Lundecided
.Lstrict:
    cmp r10,[r9+LO]
    jl .Lyes
    cmp r11,[r9+HI]
    jge .Lno
    ret
.Lnon_strict:
    cmp r10,[r9+LO]
    jle .Lyes
    cmp r11,[r9+HI]
    jle .Lundecided
.Lno:
    xor ecx,ecx
    jmp .Ldecided
.Lyes:
    mov ecx,1
.Ldecided:
    mov qword ptr [rax+KNOWN],1
    mov [rax+LO],rcx
    mov [rax+HI],rcx
.Lundecided:
    ret

# Only the outer function expression can leave a pending scan. Its
# next operator consumes the marked left operand. Nested expressions
# run at greater depth and cannot overwrite these inputs.
# The low bits distinguish an ordinary interval from a deferred scan.
# The high bits exclude zero and the two integer units.
.equ PENDING_REM,3
.equ NO_ZERO,4
.equ NO_MINUS_ONE,8
.equ NO_ONE,16
.equ NO_UNITS,NO_MINUS_ONE+NO_ONE

# Rows and columns are the excluded units of each factor, in order:
# neither, -1, +1, both. Only two units can multiply to a unit.
.pushsection .rodata
product_units:
    .byte 0,0,0,NO_UNITS
    .byte 0,NO_MINUS_ONE,NO_ONE,NO_UNITS
    .byte 0,NO_ONE,NO_MINUS_ONE,NO_UNITS
    .byte NO_UNITS,NO_UNITS,NO_UNITS,NO_UNITS
# Rows are shifts -2 through 2, columns the input mask divided by four.
# Keep an excluded value v only when v + shift is still in {-1,0,1}.
translated_bits:
    .byte 0,0,0,0,8,8,8,8
    .byte 0,8,0,8,4,12,4,12
    .byte 0,4,8,12,16,20,24,28
    .byte 0,16,4,20,0,16,4,20
    .byte 0,0,16,16,0,0,16,16
.popsection
.macro ordinary_range value, tmp
    mov \tmp,[\value+KNOWN]
    and \tmp,3
    cmp \tmp,1
.endm
.bss
rem_high: .quad 0
rem_width: .quad 0
rem_near: .quad 0
rem_far: .quad 0
rem_magnitude: .quad 0
rem_lower: .quad 0
rem_upper: .quad 0
.text

# ZF is set only at the end of the outer function expression.
final_result:
    cmp qword ptr [depth],1
    jne 1f
    cmp qword ptr [summarize],1
    jne 1f
    mov rax,[tok]
    test rax,rax
    jz 1f
    cmp eax,59
    je 1f
    sub eax,FN
    cmp eax,RAW-FN
    seta al
    test al,al
1:  ret

# A helper can have callers even when its result ends the expression.
# Only the entry function skips the final quotient and remainder bounds.
entry_result:
    mov rax,[current]
    cmp rax,[entry]
    jne 1f
    jmp final_result
1:  ret

# Only these operators can use a pending left operand.
rem_consumer:
    mov rax,[tok]
    cmp eax,43
    je 1f
    cmp eax,45
    je 1f
    cmp eax,42
1:  ret

str nonzero, "(distinct 0 "
str quot_, "(quot "
# Prove arithmetic from intervals first. Fall back to exact path formulas.
arithmetic:
    save
    call integer
    mov rbx,rax
    mov ebp,[r13]
    cmp ebp,47
    je .Ldiv
    cmp ebp,37
    je .Ldiv
    # Both operands were checked before this point. Only aliases of
    # the same value cancel, even if its endpoints are unknown.
    cmp ebp,45
    jne 1f
    cmp r12,r14
    je .Lsame_value
1:  # An unavailable operand interval cannot be recovered by
    # tightening the other one. Defer before reading its endpoints.
    cmp qword ptr [r12+KNOWN],0
    je .Lprove_bound
    cmp qword ptr [r14+KNOWN],0
    je .Lprove_bound
.Loperands:
    mov r8,[r12+LO]
    mov r9,[r12+HI]
    cmp ebp,43
    jne 1f
    add r8,[r14+LO]
    jno .Lsum_high
    # Positive overflow of the minimum cannot be repaired by a floor.
    test r8,r8
    js .Lbound
    xor edi,edi
    call sum_endpoint
    jc .Lbound
    mov r8,rax
.Lsum_high:
    add r9,[r14+HI]
    jno .Lsum_order
    test r9,r9
    jns .Lbound
    mov edi,8
    call sum_endpoint
    jc .Lbound
    mov r9,rax
.Lsum_order:
    cmp r8,r9
    jg .Lbound
    jmp .Lrange
1:  cmp ebp,45
    jne 2f
    call remember_difference
    cmp qword ptr [relation_bytes],0
    je .Lplain_difference
    ordinary_range r12,eax
    jne .Lplain_difference
    ordinary_range r14,eax
    jne .Lplain_difference
    call difference_signs
    xor edx,edx
    cmp qword ptr [relation_bytes],48
    jb .Lhave_signs
    call chain_gaps
.Lhave_signs:
    cmp ecx,2
    je .Lsame_value
    cmp ecx,7
    je .Lplain_difference
    test ecx,ecx
    jz .Lplain_difference
    # Intersect the proven gap with any tighter interval endpoint.
    # A missing sign can discharge overflow only on its own side.
    xor eax,eax
    test cl,2
    setz al
    cmp edx,eax
    cmovb edx,eax
    test cl,1
    jz 4f
    sub r8,[r14+HI]
    jo .Lbound
    jmp 5f
4:  sub r8,[r14+HI]
    jo 8f
    cmp r8,rdx
    jge 5f
8:  mov r8,rdx
5:  test cl,4
    jz 6f
    sub r9,[r14+LO]
    jo .Lbound
    jmp 7f
6:  neg rdx
    sub r9,[r14+LO]
    jo 9f
    cmp r9,rdx
    jle 7f
9:  mov r9,rdx
7:  cmp r8,r9
    jg .Lcontradiction
    mov [rbx+LO],r8
    mov [rbx+HI],r9
    lea eax,[rax*4+1]
    mov [rbx+KNOWN],rax
    jmp .Ltranslate
.Lcontradiction:
    # An unreachable arm can imply incompatible bounds. Do not store
    # an inverted interval or force a new obligation for a safe hull.
    mov r8,[r12+LO]
    mov r9,[r12+HI]
.Lplain_difference:
    sub r8,[r14+HI]
    jo .Lbound
    sub r9,[r14+LO]
    jo .Lbound
    jmp .Lrange
2:  # The identical value descriptor on both sides is a square. The
    # greatest endpoint magnitude bounds every intermediate value.
    cmp r12,r14
    jne 3f
    imul r8,r8
    jo .Lbound
    imul r9,r9
    jo .Lbound
    # On either side of zero the nearer endpoint is the minimum.
    cmp qword ptr [r12+LO],0
    jg .Lproduct_range
    cmp qword ptr [r12+HI],0
    jl .Lnegative_square
    cmp r9,r8
    cmovl r9,r8
    xor r8d,r8d
    test byte ptr [r12+KNOWN],NO_ZERO
    setnz r8b
    jmp .Lproduct_range
.Lnegative_square:
    xchg r8,r9
    jmp .Lproduct_range
3:  # The diagonal corners suffice for two nonnegative intervals.
    mov r10,r8
    or r10,[r14+LO]
    imul r8,[r14+LO]
    jo .Lbound
    imul r9,[r14+HI]
    jo .Lbound
    test r10,r10
    jns .Lproduct_range
    # With signed factors either cross product can be an extremum.
    # Keep every product in i64 or defer the whole expression to SMT.
    mov r10,r8
    cmp r8,r9
    cmovg r8,r9
    cmovg r9,r10
    mov r10,[r12+LO]
    imul r10,[r14+HI]
    jo .Lbound
    mov r11,[r12+HI]
    imul r11,[r14+LO]
    jo .Lbound
    .irp corner,r10,r11
        cmp r8,\corner
        cmovg r8,\corner
        cmp r9,\corner
        cmovl r9,\corner
    .endr
.Lproduct_range:
    # A product can need exclusions at either endpoint as well.
    # Leave deferred remainder coefficients to the usual refinement.
    cmp r8,1
    jg .Lrange
    cmp r9,-1
    jl .Lrange
    cmp qword ptr [r12+KNOWN],PENDING_REM
    je .Lrange
    # Zero must be excluded from both factors. For the units, account
    # for both sign combinations even when the factors are aliases.
    mov rdi,r12
    call divisor_facts
    mov r10,rcx
    mov rdi,r14
    call divisor_facts
    mov eax,ecx
    and ecx,r10d
    and ecx,1+NO_ZERO
    and eax,NO_UNITS
    and r10d,NO_UNITS
    shr eax,3
    shr r10d,3
    or cl,[product_units+rax+r10*4]
    mov [rbx+KNOWN],rcx
    mov [rbx+LO],r8
    mov [rbx+HI],r9
    jmp .Lar_done
.Lrange:
    # Preserve tight intervals for later operators, even when this
    # operation is safe using just the sign and divisor bound.
    cmp qword ptr [r12+KNOWN],PENDING_REM
    jne .Lstore_range
    call final_result
    je .Lstore_range
    call rem_consumer
    jne .Lrefine
    # A translated interval supports further translations. Refine
    # before a product if precedence ever allows it after a shift.
    cmp ebp,42
    je .Lscale_factors
    cmp eax,42
    je .Lrefine
    jmp .Lkeep_pending
.Lscale_factors:
    # Before any shift both endpoints are multiples of the original
    # magnitude. Multiply the coefficient interval by this factor.
    # It contains zero, so both extremes may start at zero. Keep the
    # old coefficients intact until every corner has passed.
    xor esi,esi
    xor edi,edi
    .irp scale,rem_lower,rem_upper
        .irp end,LO,HI
            mov rax,[\scale]
            imul rax,[r14+\end]
            jo .Lrefine
            cmp rsi,rax
            cmovg rsi,rax
            cmp rdi,rax
            cmovl rdi,rax
        .endr
    .endr
    cmp rsi,rdi
    je .Lstore_range
    mov [rem_lower],rsi
    mov [rem_upper],rdi
    jmp .Lkeep_pending
.Lstore_range:
    mov [rbx+LO],r8
    mov [rbx+HI],r9
    mov qword ptr [rbx+KNOWN],1
    cmp ebp,43
    je .Ltranslate
    cmp ebp,45
    jne .Lar_done
.Ltranslate:
    # Translate exclusions only after checking both arithmetic endpoints.
    # For c-x, reflect the unit bits before adding c.
    cmp r8,1
    jg .Lar_done
    cmp r9,-1
    jl .Lar_done
    mov rdi,r12
    mov rdx,[r14+LO]
    cmp rdx,[r14+HI]
    jne .Lleft_constant
    cmp ebp,45
    jne .Lshift
    neg rdx
    jmp .Lshift
.Lleft_constant:
    mov rdi,r14
    mov rdx,[r12+LO]
    cmp rdx,[r12+HI]
    jne .Lar_done
.Lshift:
    add rdx,2
    cmp rdx,4
    ja .Lar_done
    mov eax,[rdi+KNOWN]
    and eax,NO_ZERO+NO_UNITS
    jz .Lar_done
    cmp ebp,45
    jne 1f
    cmp rdi,r14
    jne 1f
    mov ecx,eax
    and ecx,NO_UNITS
    jz 1f
    cmp ecx,NO_UNITS
    je 1f
    xor eax,NO_UNITS
1:  shr eax,2
    mov al,[translated_bits+rdx*8+rax]
    or [rbx+KNOWN],al
    jmp .Lar_done
.Ldiv:
    # Proof-only expressions use mathematical integers. Never apply
    # machine-word bounds to them.
    cmp qword ptr [ghost],0
    jne .Ldiv_proof
    cmp qword ptr [r14+KNOWN],0
    je .Ldiv_proof
    mov rcx,[r14+LO]
    mov r11,[r14+HI]
    cmp r12,r14
    jne .Ldistinct_divisor
    # Equal operands cannot be MIN and -1. Zero still needs proof.
    test rcx,rcx
    jg .Lsame_value
    test r11,r11
    js .Lsame_value
    test byte ptr [r14+KNOWN],NO_ZERO
    jz .Ldiv_proof
.Lsame_value:
    xor r8d,r8d
    cmp ebp,47
    sete r8b
    mov r9,r8
    jmp .Lstore_range
.Ldistinct_divisor:
    test rcx,rcx
    jg .Ldiv_safe
    test r11,r11
    js .Lnegative_only
    test byte ptr [r14+KNOWN],NO_ZERO
    jz .Ldiv_proof
    # An enclosing comparison can put a previously excluded zero at
    # an endpoint. Remove it before selecting a signed range.
    test rcx,rcx
    jnz 1f
    test r11,r11
    jz .Ldiv_proof
    mov ecx,1
    jmp .Ldiv_safe
1:  test r11,r11
    jnz .Lsplit_divisor
    mov r11,-1
.Lnegative_only:
    # The entire divisor range is negative. Both / and % require a
    # representable quotient, even when only the remainder is used.
    cmp r11,-1
    jne .Ldiv_negative
    test byte ptr [r14+KNOWN],NO_MINUS_ONE
    jz 1f
    cmp rcx,-1
    je .Ldiv_proof
    dec r11
    jmp .Ldiv_negative
1:  cmp qword ptr [r12+KNOWN],0
    je .Ldiv_proof
    mov rax,[r12+LO]
    neg rax
    jo .Ldiv_proof
.Ldiv_negative:
    xchg rcx,r11
.Ldiv_safe:
    # Both division traps are already excluded.
    call entry_result
    je .Lar_done
.Ldiv_used:
    # RCX is closest to zero, R11 furthest. Keep their original signs
    # so even the minimum i64 divisor is directly usable by IDIV.
    cmp qword ptr [r12+KNOWN],0
    je .Lar_done
    # For positive divisors the lowest dividend gives the minimum.
    # A negative dividend needs the nearer divisor to minimize it.
    mov rax,[r12+LO]
    mov rsi,r11
    test rax,rax
    cmovs rsi,rcx
    cqo
    idiv rsi
    mov r8,rax
    mov r10,rdx
    mov rax,[r12+HI]
    mov rsi,rcx
    test rax,rax
    cmovs rsi,r11
    cqo
    idiv rsi
    mov r9,rax
    cmp ebp,37
    je .Lcheck_remainders
    test rcx,rcx
    jns .Lrange
    # Negative divisors reverse the two quotient bounds.
    xchg r8,r9
    jmp .Lrange
# Both signs occur in the enclosing range, with zero excluded.
# The possible negative divisors end at -1 or -2. Only -1 can trap.
.Lsplit_divisor:
    mov rsi,-1
    test byte ptr [r14+KNOWN],NO_MINUS_ONE
    jz 1f
    dec rsi
    jmp 2f
1:  cmp qword ptr [r12+KNOWN],0
    je .Ldiv_proof
    mov rax,[r12+LO]
    neg rax
    jo .Ldiv_proof
2:  call entry_result
    je .Lar_done
    cmp qword ptr [r12+KNOWN],0
    je .Lar_done
    cmp ebp,37
    je .Lsplit_remainder
    # Division by 1 and the nearest negative divisor gives the
    # outer hull. Further divisors move each result toward zero.
    mov rax,[r12+HI]
    cqo
    idiv rsi
    mov r8,[r12+LO]
    cmp r8,rax
    cmovg r8,rax
    mov rax,[r12+LO]
    cqo
    idiv rsi
    mov r9,[r12+HI]
    cmp r9,rax
    cmovl r9,rax
    jmp .Lrange
.Lsplit_remainder:
    # Absolute divisor magnitudes cover 1 through the larger extreme.
    # Compare |lo|-1 to hi-1 so the minimum signed word also fits.
    mov rax,rcx
    not rax
    lea rdx,[r11-1]
    cmp rax,rdx
    cmovg r11,rcx
    mov ecx,1
    jmp .Lremainder_bounds

.Lcheck_remainders:
    # If the quotient is constant, these same two corners bound
    # x - d*q even when the divisor varies.
    cmp r8,r9
    jne .Lremainder_bounds
    mov r8,r10
    mov r9,rdx
    jmp .Lrange
.Lremainder_bounds:
    # The remainder lies between zero and the dividend. Its magnitude
    # is at most |furthest|-1. For negative d this is exactly ~d.
    mov r9,r11
    not r9
    lea rax,[r11-1]
    test r11,r11
    cmovns r9,rax
    # Tighten one-sided ranges unless the dividend already spans a
    # full cycle of the largest divisor.
    cmp rcx,r11
    je .Lclip_remainder
    mov rsi,[r12+HI]
    mov r10,rsi
    sub r10,[r12+LO]
    cmp r10,r9
    jae .Lclip_remainder
    cmp qword ptr [r12+LO],0
    jge .Lresidue_span
    test rsi,rsi
    jg .Lclip_remainder
    mov rsi,[r12+LO]
    neg rsi
.Lresidue_span:
    # A final helper result gets the constant-cost hull. No caller can
    # consume this declaration's deferred scan state.
    call final_result
    je .Lclip_remainder
    # RSI and RCX are unsigned magnitudes, including 2^63.
    test rcx,rcx
    jns 1f
    neg rcx
1:  lea rdi,[r9+1]
    cmp qword ptr [depth],1
    jne .Lscan_now
    cmp qword ptr [summarize],1
    jne .Lscan_now
    call rem_consumer
    jne .Lscan_now
    mov [rem_high],rsi
    mov [rem_width],r10
    mov [rem_near],rcx
    mov [rem_far],rdi
    call clip_remainder
    # A one-sided remainder is M times either [-1,0] or [0,1].
    # M is at most the largest divisor magnitude minus one.
    mov rax,r9
    sub rax,r8
    jz .Lstore_range
    mov [rem_magnitude],rax
    mov rax,r8
    sar rax,63
    mov [rem_lower],rax
    inc rax
    mov [rem_upper],rax
.Lkeep_pending:
    mov [rbx+LO],r8
    mov [rbx+HI],r9
    mov qword ptr [rbx+KNOWN],PENDING_REM
    jmp .Lar_done
.Lscan_now:
    call scan_remainder
.Lclip_remainder:
    call clip_remainder
    jmp .Lstore_range
.Lrefine:
    mov rsi,[rem_high]
    mov r10,[rem_width]
    mov rcx,[rem_near]
    mov rdi,[rem_far]
    call scan_remainder
    # The reduction is between zero and M. Each correction fits
    # because the corresponding product with M was checked earlier.
    mov rax,[rem_magnitude]
    sub rax,r9
    jbe 1f
    mov rdx,rax
    imul rax,[rem_lower]
    imul rdx,[rem_upper]
    sub [r12+LO],rax
    sub [r12+HI],rdx
1:
    mov qword ptr [r12+KNOWN],1
    jmp .Loperands

scan_remainder:
    # Charge each unsigned division, including jumps over groups of
    # divisors. A jump always removes at least two candidates.
    mov r9d,256
    xor r8d,r8d
.Lresidue_scan:
    mov rax,rsi
    xor edx,edx
    div rdi
    dec r9d
    # H % d < width means the dividend span reaches the preceding
    # d-1. No smaller divisor or earlier best can exceed it.
    cmp rdx,r10
    jb .Lresidue_limit
    # H = q*d + r. If q+r+1 >= d, divisor d-1 changes the quotient.
    # In that case, or on the last divisor or division, use r directly.
    lea r11,[rax+rdx+1]
    cmp r11,rdi
    jae .Lresidue_take
    cmp rdi,rcx
    je .Lresidue_take
    test r9d,r9d
    jz .Lresidue_take
    # The same q holds down to floor(H/(q+1))+1. Throughout this
    # group the maximum residue H - q*d grows as d decreases.
    mov r11,rax
    lea rdi,[rax+1]
    mov rax,rsi
    xor edx,edx
    div rdi
    dec r9d
    lea rdi,[rax+1]
    cmp rdi,rcx
    cmovb rdi,rcx
    imul r11,rdi
    mov rdx,rsi
    sub rdx,r11
.Lresidue_take:
    cmp r8,rdx
    cmovb r8,rdx
    dec rdi
    cmp rdi,r8
    jbe .Lresidue_done
    cmp rdi,rcx
    jb .Lresidue_done
    test r9d,r9d
    jnz .Lresidue_scan
    # Budget exhausted with d > best. Cover every unvisited divisor.
.Lresidue_limit:
    lea r9,[rdi-1]
    ret
.Lresidue_done:
    mov r9,r8
    ret
clip_remainder:
    xor edx,edx
    mov r8,r9
    neg r8
    cmp r8,[r12+LO]
    cmovl r8,[r12+LO]
    cmp r8,rdx
    cmovg r8,rdx
    cmp r9,[r12+HI]
    cmovg r9,[r12+HI]
    cmp r9,rdx
    cmovl r9,rdx
    ret
.Ldiv_proof:
    mov r8,[r14]
    cat rax,nonzero,r8,shut
    mov edi,offset div_msg
    call prove
    cmp qword ptr [ghost],0
    jne .Lar_done
    cmp r12,r14
    je .Lsame_value
    mov r8,[r12]
    mov r9,[r14]
    cat rax,s_fits,quot_,r8,space,r9,close2
    jmp 1f
.Lbound:
    cmp qword ptr [r12+KNOWN],PENDING_REM
    je .Lrefine
.Lprove_bound:
    cmp qword ptr [ghost],0
    jne .Lar_done
    mov r8,[rbx]
    cat rax,s_fits,r8,shut
1:  mov edi,offset overflow_msg
    call prove
.Lar_done:
    mov rax,rbx
    done

atom:
    save
    mov r12,[tok]
    cmp r12,MATCH
    je .Lmatch
    cmp r12,LEN_FN
    jne .Lregular
    call length_of
    done
.Lregular:
    cmp r12,BOTH
    jne .Lscalar
    call parallel_pair
    done
.Lscalar:
    cmp r12,NUM
    jne 1f
    xor edi,edi
    call number
    done
1:  cmp r12,ID
    jne 2f
    call name
    mov rdi,rax
    cmp qword ptr [tok],40
    je .Lcall
    cmp qword ptr [tok],46
    je .Lconstructor
    call variable
    done
.Lconstructor:
    call constructor
    done
.Lmatch:
    call match_expr
    done
.Lcall:
    call invoke_fn
    done
2:  cmp r12,40
    jne 3f
    call next
    call expr
    mov r13,rax
    want 41
    mov rax,r13
    done
3:  cmp r12,TRUE
    je .Lbool
    cmp r12,FALSE
    je .Lbool
    cmp r12,IF
    je .Lif
    cmp r12,123
    je .Lblock
    cmp r12,45
    je .Lneg
    cmp r12,33
    je .Lnot
    cmp r12,ASM
    je .Lraw
    cmp r12,BYTES
    je .Lraw
    cmp r12,91
    je .Larray
    error "E14 expected an expression"
.Lbool:
    call next
    xor eax,eax
    cmp r12,TRUE
    sete al
    call literal
    mov eax,offset s_true
    cmp r12,TRUE
    je 1f
    mov eax,offset s_false
1:  call boolean
    done
.Lneg:
    call next
    cmp qword ptr [tok],NUM
    jne 1f
    mov edi,1
    call number
    done
1:  mov edi,7
    call parse_prec
    call is_int
    mov r14,rax
    mov r8,[rax]
    cat r13,s_neg,r8,shut
    web negate
    dual NEG,0x48,0xf7,0xd8
    cmp qword ptr [ghost],0
    jne 2f
    ordinary_range r14,eax
    jne .Lneg_proof
    mov r15,[r14+LO]
    neg r15
    jo .Lneg_proof
    mov rax,r13
    call integer
    mov [rax+HI],r15
    mov rcx,[r14+HI]
    neg rcx
    mov [rax+LO],rcx
    mov ecx,[r14+KNOWN]
    # Negation exchanges the two unit exclusions.
    mov edx,ecx
    and edx,NO_UNITS
    jz 1f
    cmp edx,NO_UNITS
    je 1f
    xor ecx,NO_UNITS
1:  mov [rax+KNOWN],rcx
    done
.Lneg_proof:
    cat rax,s_fits,r13,shut
    mov edi,offset overflow_msg
    call prove
2:  mov rax,r13
    call integer
    done
.Lnot:
    call next
    mov edi,7
    call parse_prec
    call is_bool
    web not
    dual NOT,0x48,0x83,0xf0,1
    mov r12,rax
    mov r8,[rax]
    cat rax,s_not,r8,shut
    call boolean
    xor r14d,r14d
    mov ecx,33
    call capture_operator
    done
.Lblock:
    call block
    done
.Larray:
    call array_literal
    done
.Lraw:
    cmp qword ptr [wasm_target],0
    jne wasm_native_only
    cmp qword ptr [ghost],0
    jne raw_error
    mov r15,[here]
    call next
    cmp qword ptr [tok],46
    je .Lchecked
    cmp qword ptr [raw_fn],0
    je raw_error
    jmp .Linstruction
.Lchecked:
    cmp qword ptr [raw_fn],0
    jne checked_error
    call next
    call name
    mov rdi,rax
    mov esi,offset checked_name
    call streq
    jne checked_error
.Linstruction:
    want 40
    call expr
    call is_int
    mov r14,rax
    cmp qword ptr [raw_fn],0
    jne .Lone_native_arg
    call word_rhs
.Lone_native_arg:
    want 41
    cmp qword ptr [tok],STRING
    jne bad_hex
    mov rbx,[code_end]
    cmp r12,ASM
    jne 1f
    call assemble
    jmp 2f
1:  call hex_bytes
2:  cmp qword ptr [raw_fn],0
    je checked_word
    call next
    call opaque
    done
.Lif:
    call next
    # Each condition owns a comparison record until both arms finish.
    sub rsp,GUARD_SIZE
    mov rbx,rsp
    push [code_end]
    call capture_condition
    push [code_end]
    mov r12,[rax]
    mov r15,[guard]
    inc qword ptr [nesting]
    cat rax,s_and,r15,space,r12,shut
    mov [guard],rax
    web if
    dual IF_FALSE,0x48,0x85,0xc0,0x0f,0x84
    push [code_end]
    xor eax,eax
    call imm32
    mov edi,1
    call guarded_block
    mov r13,rax
    want ELSE
    web else
    dual JMP,0xe9
    mov rbp,[code_end]
    xor eax,eax
    call imm32
    pop rdi
    call patch
    cat rax,s_and,r15,space,s_not,r12,close2
    mov [guard],rax
    xor edi,edi
    call guarded_block
    mov r14,rax
    mov rdi,rbp
    call patch
    pop rsi
    pop rdi
    add rsp,GUARD_SIZE
    web join
    call select_word
    dec qword ptr [nesting]
    mov [guard],r15
    mov rbx,[r13+SORT]
    cmp rbx,[r14+SORT]
    jne type_error
    mov rax,rbx
    call scalar_sort
    mov r8,[r13]
    mov r9,[r14]
    cat rax,s_ite,r12,space,r8,space,r9,shut
    mov rdx,rbx
    call value
    # A join may only carry bounds that cover both possible results.
    test rbx,rbx
    jnz 1f
    ordinary_range r13,ecx
    jne 1f
    ordinary_range r14,ecx
    jne 1f
    mov rcx,[r13+LO]
    cmp rcx,[r14+LO]
    cmovg rcx,[r14+LO]
    mov [rax+LO],rcx
    mov rcx,[r13+HI]
    cmp rcx,[r14+HI]
    cmovl rcx,[r14+HI]
    mov [rax+HI],rcx
    # Only exclusions shared by both arms survive a join.
    mov rdi,r13
    call divisor_facts
    mov r8,rcx
    mov rdi,r14
    call divisor_facts
    and rcx,r8
    mov [rax+KNOWN],rcx
1:  done

# Include facts implied by the endpoints themselves. RDI is an
# ordinary interval. RCX returns its tag plus its exclusions.
divisor_facts:
    mov rcx,[rdi+KNOWN]
    cmp qword ptr [rdi+LO],1
    jg 4f
    cmp qword ptr [rdi+HI],1
    jge 5f
4:  or ecx,NO_ONE
5:
    cmp qword ptr [rdi+LO],0
    jg 1f
    je 2f
    cmp qword ptr [rdi+HI],-1
    jl 1f
    jg 3f
    or ecx,NO_ZERO
    ret
1:  or ecx,NO_ZERO
2:  or ecx,NO_MINUS_ONE
3:  ret

.bss
if_capture: .quad 0
.text
# RBX owns a bounded record for an if condition or a function requirement.
# A missing root leaves no assumptions for the guarded parser.
capture_condition:
    lea rcx,[rbx+8]
    mov [rbx],rcx
    push [if_capture]
    mov [if_capture],rbx
    call expr
    pop [if_capture]
    call is_bool
    mov rcx,[rbx]
    lea rdx,[rbx+8]
    cmp rcx,rdx
    je 1f
    cmp rax,[rcx-32]
    je 1f
    mov [rbx],rdx
1:  ret

# Collect comparisons and Boolean connectives in evaluation order.
# Each entry holds its exact result, operands, operator and arm mark.
# A full buffer cannot contain a later root, so that condition falls
# back to the usual proof path. No names or source spans are matched.
capture_predicate:
    mov ecx,[r13]
capture_operator:
    mov rdx,[if_capture]
    mov rsi,[rdx]
    lea rdi,[rdx+GUARD_SIZE]
    cmp rsi,rdi
    jae 1f
    mov [rsi],rax
    mov [rsi+8],r12
    mov [rsi+16],r14
    mov [rsi+24],ecx
    mov dword ptr [rsi+28],-1
    add qword ptr [rdx],32
1:  ret

# A true conjunction or a false disjunction implies both operands.
# Find only previously recorded descriptors of these exact operands.
mark_operand:
    mov rdx,r14
1:  cmp rdx,r15
    jbe 2f
    sub rdx,32
    cmp [rdx],rax
    jne 1b
    mov [rdx+28],ebp
2:  ret

# EDI selects the arm. Save both operand intervals for each comparison
# and restore in reverse order, including repeated uses and aliases.
guarded_block:
    mov esi,offset block
guarded_parse:
    # RSI holds the parser through mark_operand and refine_guard.
    # The right operand also needs R13 and the saved chain middle.
    lea rdx,[rbx+8]
    cmp [rbx],rdx
    je .Lplain_parse
    mov rax,[ghost]
    or rax,[raw_fn]
    jnz .Lplain_parse
    save
    mov r12,r15
    mov rbp,rdi
    mov r15,rdx
    mov r14,[rbx]
    push [relation_bytes]
    mov rbx,rsp
    mov [r14-4],ebp
.Lguard_walk:
    cmp r14,r15
    jbe .Lguard_body
    sub r14,32
    mov ebp,[r14+28]
    cmp ebp,-1
    je .Lguard_walk
    mov dword ptr [r14+28],-1
    mov ecx,[r14+24]
    mov r8,[r14+8]
    mov r9,[r14+16]
    cmp ecx,33
    je .Lguard_not
    cmp ecx,K_AND
    je .Lguard_and
    cmp ecx,K_OR
    je .Lguard_or
    cmp r8,r9
    je .Lguard_walk
    cmp qword ptr [r8+SORT],0
    jne .Lguard_walk
    ordinary_range r8,eax
    jne .Lguard_walk
    ordinary_range r9,eax
    jne .Lguard_walk
    .irp operand,r8,r9
        push [\operand+KNOWN]
        push [\operand+LO]
        push [\operand+HI]
        push \operand
    .endr
    mov edi,ebp
    call refine_guard
    jmp .Lguard_walk
.Lguard_not:
    xor ebp,1
    mov rax,r8
    call mark_operand
    jmp .Lguard_walk
.Lguard_or:
    test ebp,ebp
    jnz .Lguard_walk
    jmp .Lguard_both
.Lguard_and:
    test ebp,ebp
    jz .Lguard_walk
.Lguard_both:
    mov rax,r8
    call mark_operand
    mov rax,r9
    call mark_operand
    jmp .Lguard_walk
.Lplain_parse:
    jmp rsi
.Lguard_body:
    mov r15,r12
    call rsi
.Lrestore_guard:
    cmp rsp,rbx
    je 2f
    pop r12
    # If an arm returns an operand, keep the local range in a new
    # result before restoring the descriptor shared by outer bindings.
    cmp rax,r12
    jne 1f
    mov rax,[rax]
    call integer
    mov rcx,[r12+LO]
    mov [rax+LO],rcx
    mov rcx,[r12+HI]
    mov [rax+HI],rcx
    mov rcx,[r12+KNOWN]
    mov [rax+KNOWN],rcx
1:  pop [r12+HI]
    pop [r12+LO]
    pop [r12+KNOWN]
    jmp .Lrestore_guard
2:  pop [relation_bytes]
    done

# Each live comparison restricts the sign of left minus right.
# Mask bits 1, 2 and 4 mean negative, zero and positive respectively.
# A full table drops new facts and leaves the interval/SMT path intact.
.equ REL_LIMIT,32*24
.bss
relation_bytes: .quad 0
relations: .skip REL_LIMIT
.text
remember_relation:
    mov r11,[relation_bytes]
    cmp r11,REL_LIMIT
    jae 1f
    mov [relations+r11],r8
    mov [relations+r11+8],r9
    mov [relations+r11+16],r10
    add qword ptr [relation_bytes],24
1:  ret

# Keep up to eight subtraction identities. Flush when the table fills.
# Eviction loses a proof opportunity only. No descriptor survives arena reuse.
.equ DIFF_LIMIT,8*24
.bss
difference_bytes: .quad 0
differences: .skip DIFF_LIMIT
.text
remember_difference:
    mov rax,[difference_bytes]
    cmp rax,DIFF_LIMIT
    jb 1f
    xor eax,eax
1:  mov [differences+rax],rbx
    mov [differences+rax+8],r12
    mov [differences+rax+16],r14
    add rax,24
    mov [difference_bytes],rax
    ret

# On endpoint overflow, seek a live bound on x+y. With edi=8,
# y <= cap-x supplies the upper bound. With edi=0, cap-x <= y
# supplies the lower bound. Equality works in either orientation.
# Return CF on a miss, otherwise rax holds the recovered endpoint.
sum_endpoint:
    ordinary_range r12,eax
    jne .Lsum_miss
    ordinary_range r14,eax
    jne .Lsum_miss
    mov r11,[relation_bytes]
.Lsum_next:
    sub r11,24
    jb .Lsum_miss
    lea rcx,[relations+r11]
    cmp qword ptr [rcx+16],5
    je .Lsum_next
    mov esi,edi
.Lsum_orientation:
    mov rdx,[rcx+rsi]
    xor esi,8
    mov r10,[rcx+rsi]
    mov rax,[difference_bytes]
.Lsum_find:
    sub rax,24
    jb .Lsum_swap
    cmp [differences+rax],rdx
    jne .Lsum_find
    mov rdx,[differences+rax+16]
    cmp r10,r12
    jne 1f
    cmp rdx,r14
    je .Lsum_match
1:  cmp r10,r14
    jne .Lsum_swap
    cmp rdx,r12
    je .Lsum_match
.Lsum_swap:
    cmp esi,edi
    je .Lsum_next
    cmp qword ptr [rcx+16],2
    je .Lsum_orientation
    jmp .Lsum_next
.Lsum_match:
    mov rdx,[differences+rax+8]
    ordinary_range rdx,eax
    jne .Lsum_next
    mov rax,[rdx+LO+rdi]
    cmp qword ptr [rcx+16],1
    jne .Lsum_hit
    test edi,edi
    jz 1f
    dec rax
    jo .Lsum_next
    jmp .Lsum_hit
1:  inc rax
    jo .Lsum_next
.Lsum_hit:
    clc
    ret
.Lsum_miss:
    stc
    ret

# Descriptor identity also covers aliases. Distinct descriptors may
# match only when both have the same singleton interval.
same_operand:
    cmp rdi,rsi
    je 1f
    mov rax,[rdi+LO]
    cmp rax,[rdi+HI]
    jne 1f
    cmp rax,[rsi+LO]
    jne 1f
    cmp rax,[rsi+HI]
1:  ret

# Intersect applicable facts, reversing the sign for swapped operands.
difference_signs:
    mov ecx,7
    mov r11,[relation_bytes]
.Lnext_relation:
    sub r11,24
    jb .Lsigns_done
    mov rdi,r12
    mov rsi,[relations+r11]
    call same_operand
    jne .Lreverse_relation
    mov rdi,r14
    mov rsi,[relations+r11+8]
    call same_operand
    jne .Lreverse_relation
    and ecx,[relations+r11+16]
    jmp .Lnext_relation
.Lreverse_relation:
    mov rdi,r14
    mov rsi,[relations+r11]
    call same_operand
    jne .Lnext_relation
    mov rdi,r12
    mov rsi,[relations+r11+8]
    call same_operand
    jne .Lnext_relation
    mov eax,[relations+r11+16]
    # Only < and <= are directional after normalization.
    cmp al,2
    je 1f
    cmp al,5
    je 1f
    xor al,5
1:  and ecx,eax
    jmp .Lnext_relation
.Lsigns_done:
    ret

# Unused bytes of an ordinary interval tag are reserved for this
# nonrecursive walk. Each direction stores one plus a proven gap, or
# zero if unseen. No parser calls occur until every mark is cleared.
.equ DISTINCT_FROM_ORIGIN,KNOWN+3
.equ ABOVE,KNOWN+4
.equ BELOW,KNOWN+6
.macro extend_gap from,to,field
    movzx eax,word ptr [\from+\field]
    test eax,eax
    jz .Lskip_gap\@
    add eax,edx
    cmp [\to+\field],ax
    jae .Lskip_gap\@
    mov [\to+\field],ax
    mov r10d,1
.Lskip_gap\@:
.endm

# A disequality transfers only from an operand equal to the origin
# (both bounds reached). Equality copies an existing exclusion.
.macro mark_distinct from,to,equal
    cmp byte ptr [\to+DISTINCT_FROM_ORIGIN],0
    jne .Lskip_distinct\@
.if \equal
    cmp byte ptr [\from+DISTINCT_FROM_ORIGIN],0
    je .Lskip_distinct\@
.else
    cmp word ptr [\from+ABOVE],0
    je .Lskip_distinct\@
    cmp word ptr [\from+BELOW],0
    je .Lskip_distinct\@
.endif
    mov byte ptr [\to+DISTINCT_FROM_ORIGIN],1
    mov r10d,1
.Lskip_distinct\@:
.endm

# R12 is the origin. Propagate lower bounds on node-origin (ABOVE)
# and origin-node (BELOW). Even a contradictory cycle can add at most
# 32 strict edges per pass for 32 passes, well within a 16-bit mark.
chain_gaps:
    push rbx
    push rbp
    mov ebp,REL_LIMIT/24
    mov dword ptr [r12+ABOVE],0x10001
.Lgap_pass:
    xor r10d,r10d
    mov r11,[relation_bytes]
.Lgap_edge:
    sub r11,24
    mov ebx,[relations+r11+16]
    mov rdi,[relations+r11]
    mov rsi,[relations+r11+8]
    cmp ebx,5
    jne .Lordered_edge
    mark_distinct rdi,rsi,0
    mark_distinct rsi,rdi,0
    jmp .Lgap_next
.Lordered_edge:
    xor edx,edx
    cmp ebx,1
    sete dl
    extend_gap rdi,rsi,ABOVE
    extend_gap rsi,rdi,BELOW
    cmp ebx,2                     # equality also holds in reverse
    jne .Lgap_next
    extend_gap rsi,rdi,ABOVE
    extend_gap rdi,rsi,BELOW
    mark_distinct rdi,rsi,1
    mark_distinct rsi,rdi,1
.Lgap_next:
    test r11,r11
    jnz .Lgap_edge
    test r10d,r10d
    jz .Lgap_read
    dec ebp
    jnz .Lgap_pass
.Lgap_read:
    movzx eax,word ptr [r14+ABOVE]
    movzx edx,word ptr [r14+BELOW]
    cmp byte ptr [r14+DISTINCT_FROM_ORIGIN],0
    je 3f
    and ecx,5
3:  mov dword ptr [r12+ABOVE],0
    mov r11,[relation_bytes]
.Lgap_clear:
    sub r11,24
    mov rdi,[relations+r11]
    mov rsi,[relations+r11+8]
    mov byte ptr [rdi+DISTINCT_FROM_ORIGIN],0
    mov byte ptr [rsi+DISTINCT_FROM_ORIGIN],0
    mov dword ptr [rdi+ABOVE],0
    mov dword ptr [rsi+ABOVE],0
    test r11,r11
    jnz .Lgap_clear
    pop rbp
    pop rbx
    test eax,eax
    jz 1f
    and ecx,3
    dec eax
    jz 1f
    and ecx,1
1:  test edx,edx
    jz 2f
    and ecx,6
    dec edx
    jz 2f
    and ecx,4
2:  cmp edx,eax
    cmovb edx,eax
    ret

refine_guard:
    cmp ecx,K_EQ
    je .Lequal_guard
    cmp ecx,K_NE
    je .Lunequal_guard
    # Normalize to left < right or left <= right. The false arm
    # swaps the operands and flips strictness.
    mov eax,1
    cmp ecx,60
    je 2f
    cmp ecx,62
    je 1f
    xor eax,eax
    cmp ecx,K_LE
    je 2f
    cmp ecx,K_GE
    jne .Lguard_done
1:  xchg r8,r9
2:  test edi,edi
    jnz 3f
    xchg r8,r9
    xor eax,1
3:  mov r10d,3
    sub r10d,eax
    sub r10d,eax
    call remember_relation
    mov rdx,[r9+HI]
    sub rdx,rax
    jo .Lguard_done
    cmp rdx,[r8+LO]
    jl .Lguard_done
    mov rcx,[r8+LO]
    add rcx,rax
    jo .Lguard_done
    cmp rdx,[r8+HI]
    cmovg rdx,[r8+HI]
    mov [r8+HI],rdx
    cmp rcx,[r9+LO]
    cmovl rcx,[r9+LO]
    mov [r9+LO],rcx
.Lguard_done:
    ret
.Lunequal_guard:
    xor edi,1
.Lequal_guard:
    test edi,edi
    jz .Lexclude_guard
    mov r10d,2
    call remember_relation
    mov rcx,[r8+LO]
    cmp rcx,[r9+LO]
    cmovl rcx,[r9+LO]
    mov rdx,[r8+HI]
    cmp rdx,[r9+HI]
    cmovg rdx,[r9+HI]
    cmp rcx,rdx
    jg .Lguard_done
    mov [r8+LO],rcx
    mov [r9+LO],rcx
    mov [r8+HI],rdx
    mov [r9+HI],rdx
    mov rcx,[r8+KNOWN]
    or rcx,[r9+KNOWN]
    mov [r8+KNOWN],rcx
    mov [r9+KNOWN],rcx
    ret
.Lexclude_guard:
    mov r10d,5
    call remember_relation
    # Preserve exclusions for zero and both units even in the interior.
    # Other singletons can narrow only an endpoint.
    mov rax,[r9+LO]
    cmp rax,[r9+HI]
    je 1f
    xchg r8,r9
    mov rax,[r9+LO]
    cmp rax,[r9+HI]
    jne .Lguard_done
1:  test rax,rax
    jnz 3f
    or byte ptr [r8+KNOWN],NO_ZERO
3:  cmp rax,-1
    jne 4f
    or byte ptr [r8+KNOWN],NO_MINUS_ONE
4:  cmp rax,1
    jne 5f
    or byte ptr [r8+KNOWN],NO_ONE
5:  mov rcx,[r8+LO]
    cmp rcx,[r8+HI]
    jge .Lguard_done
    cmp rcx,rax
    jne 2f
    inc qword ptr [r8+LO]
    ret
2:  cmp rax,[r8+HI]
    jne .Lguard_done
    dec qword ptr [r8+HI]
    ret

# Replace a complete x86-64 scalar comparison and two simple arms with
# loads, CMP and CMOVcc. Only literals and slots already read by the
# comparison are eligible. Never speculate a call, a vote or arithmetic.
# rdi = first condition byte, rsi = end of condition, rbp = JMP operand.
select_word:
    mov rax,[arm_target]
    or rax,[wasm_target]
    or rax,[ghost]
    or rax,[raw_fn]
    jnz .Lkeep_scalar_if
    lea rax,[rdi+28]
    cmp rax,rsi
    jne .Lkeep_scalar_if
    lea rax,[rdi+45]
    cmp rax,rbp
    jne .Lkeep_scalar_if
    lea rax,[rdi+56]
    cmp rax,[code_end]
    jne .Lkeep_scalar_if

    # MOV lhs, PUSH, MOV rhs, SWAP, CMP, SETcc, MOVZX.
    cmp byte ptr [rdi+7],0x50
    jne .Lkeep_scalar_if
    mov rax,0x0fc8394858c18948
    cmp [rdi+15],rax
    jne .Lkeep_scalar_if
    cmp dword ptr [rdi+24],0xc0b60fc0
    jne .Lkeep_scalar_if
    movzx edx,byte ptr [rdi+23]
    mov eax,edx
    and al,0xfe
    cmp al,0x94                    # EQ, NE
    je .Lselect_args
    and al,0xfc
    cmp al,0x9c                    # LT, GE, LE, GT
    jne .Lkeep_scalar_if
.Lselect_args:
    # Each field holds exactly one seven-byte MOV to rax.
    mov r8,[rdi]
    shl r8,8
    shr r8,8
    mov r9,[rdi+7]
    shr r9,8
    mov r10,[rdi+36]
    shr r10,8
    mov r11,[rdi+48]
    shr r11,8
    .irp reg,r8,r9,r10,r11
        mov rax,\reg
        and eax,0xffffff
        cmp eax,0xc0c748           # sign-extended imm32
        je 1f
        cmp eax,0x858b48           # [rbp+disp32]
        jne .Lkeep_scalar_if
        .ifnc \reg,r8
          .ifnc \reg,r9
            cmp \reg,r8
            je 1f
            cmp \reg,r9
            jne .Lkeep_scalar_if
          .endif
        .endif
1:
    .endr

    # Keep the comparison operands in rax and rcx where possible.
    # Swapping arms complements the condition (the low bit of cc).
    cmp r10,r8
    je .Lflip_select
    cmp r11,r9
    jne .Lemit_select
.Lflip_select:
    xchg r10,r11
    xor dl,1
.Lemit_select:
    # Only MOV instructions follow CMP, preserving its signed flags.
    # With four seven-byte loads, CMP and CMOV the span is at most 35
    # bytes. Every store stays inside the original 56-byte window.
    mov rax,r8
    call .Lselect_rax
    mov rax,r9
    cmp ah,0xc7
    je .Lcompare_constant
    call .Lselect_rcx
    mov dword ptr [rdi],0xc83948      # cmp rax,rcx
    add rdi,3
    jmp .Lselect_arms
.Lcompare_constant:
    mov word ptr [rdi],0x3d48         # cmp rax,imm32
    shr rax,24
    mov [rdi+2],eax
    add rdi,6
    xor r9d,r9d                       # no cached value in rcx
.Lselect_arms:
    cmp r11,r8
    je 1f
    mov rax,r11
    call .Lselect_rax
1:  cmp r10,r9
    je 2f
    mov rax,r10
    call .Lselect_rcx
2:  sub dl,0x50                        # SETcc to CMOVcc
    mov dword ptr [rdi],0xc1000f48
    mov [rdi+2],dl
    add rdi,4
    mov [code_end],rdi
.Lkeep_scalar_if:
    ret

.Lselect_rcx:
    cmp ah,0xc7
    jne 1f
    or rax,0x10000                    # C7 /0, register operand
    jmp .Lselect_rax
1:  or rax,0x80000                    # 8B /r, destination field
.Lselect_rax:
    mov [rdi],rax
    cmp ah,0xc7
    je .Lselect_full
    shr rax,24
    movsx ecx,al
    cmp ecx,eax
    jne .Lselect_full
    sub byte ptr [rdi+2],0x40         # disp32 to signed disp8
    add rdi,4
    ret
.Lselect_full:
    add rdi,7
    ret

str checked_name, "v_checked"
str s_one, "1"
checked_error:
    error "E59 expected one supported checked instruction for this target"

# Decode the entire emitted span, after both the mnemonic and literal
# paths. No other instruction, prefix or suffix may inherit a model.
# r14 and optional r13 represent the evaluated inputs.
checked_word:
    mov rcx,[code_end]
    sub rcx,rbx
    cmp qword ptr [arm_target],0
    jne .Lchecked_arm
    cmp rcx,4
    je word_decode
    cmp rcx,3
    jne checked_error
    cmp byte ptr [rbx],0x48
    jne checked_error
    test r13,r13
    jnz word_decode
    movzx eax,word ptr [rbx+1]
    cmp eax,0xc0ff
    je .Lchecked_inc
    cmp eax,0xc8ff
    je .Lchecked_dec
    cmp eax,0xd8f7
    je .Lchecked_neg
    cmp eax,0xc001
    je .Lchecked_double
    jmp word_decode
.Lchecked_arm:
    cmp rcx,4
    jne checked_error
    test r13,r13
    jnz word_decode
    mov eax,[rbx]
    cmp eax,0x91000400
    je .Lchecked_inc
    cmp eax,0xd1000400
    je .Lchecked_dec
    cmp eax,0xcb0003e0
    je .Lchecked_neg
    cmp eax,0x8b000000
    jne word_decode
.Lchecked_double:
    mov r12,r14
    mov r13d,offset plus_operator
    jmp .Lchecked_prove
.Lchecked_neg:
    mov eax,offset s_zero
    call integer
    mov qword ptr [rax+KNOWN],1
    mov qword ptr [rax+LO],0
    mov qword ptr [rax+HI],0
    mov r12,rax
    mov r13d,offset minus_operator
    jmp .Lchecked_prove
.Lchecked_inc:
    mov r13d,offset plus_operator
    jmp .Lchecked_one
.Lchecked_dec:
    mov r13d,offset minus_operator
.Lchecked_one:
    mov r12,r14
    mov eax,offset s_one
    call integer
    mov qword ptr [rax+KNOWN],1
    mov qword ptr [rax+LO],1
    mov qword ptr [rax+HI],1
    mov r14,rax
.Lchecked_prove:
    mov r8,[r13+8]
    mov r9,[r12]
    mov r10,[r14]
    cat rax,r8,r9,space,r10,shut
    mov [last_line],r15
    call arithmetic
    mov r12,rax
    call next
    mov rax,r12
    done
