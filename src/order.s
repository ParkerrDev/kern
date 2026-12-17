# Finite word equations by default, integer ranks only with --order.
# Read the original script monotonically, expanding first-order definitions
# into typed straight-line code. On any mismatch, abandon the entire attempt.
# No solver answers, query records, session state or script bytes are changed.
str order_flag, "--order"
.equ O_ARGS,8
.equ O_LITS,24
.equ O_CODES,2048
# The word checker can project a different arm on each search path.
# Its temporary evaluator must never replace a conditional's third
# operand, needed again by whole-word replay and subsequent queries.
.equ O_PROJECT,48
.equ O_SIZE,56
.equ O_FRAME,8+16*O_ARGS
.bss
.balign 8
order_enabled: .quad 0
o_stack: .quad 0
o_query: .quad 0
o_work: .quad 0
o_parse: .quad 0
o_scopes: .quad 0
o_saved: .skip 16*8
o_names: .quad 0
o_intern: .skip 32*256
o_global: .skip O_FRAME
o_inputs: .skip 16*O_ARGS
o_nlit: .quad 0
o_literals: .skip 24*O_LITS
o_domain: .skip 8*(3*O_LITS+3)
o_choices: .skip 8*O_ARGS
o_gap_room: .skip 8*(O_LITS+1)
o_gap_owner: .skip 8*O_ARGS
o_models: .quad 0
o_witness: .quad 0
o_arity: .quad 0
o_declared: .quad 0
o_calls: .quad 0
o_pivot: .skip 8*O_ARGS
o_first_word: .quad 0
o_first_branch: .quad 0
word_used: .byte 0
o_proved_word: .byte 0
.balign 8
.equ O_REPLAY,2
.equ O_REQUIRE,3
.equ O_DIFFERENT,4
o_code: .skip O_SIZE*O_CODES
.data
o_false: .quad 0,1
o_true: .quad 1,1
.text

# r15 is the script cursor, r14 the instruction tail, r13 the recursion
# budget and r12 the environment. Only run from fresh process state.
order_check:
    save
    mov [o_stack],rsp
    mov rax,[session_page]
    or rax,[policy_path]
    or rax,[show_assumptions]
    or rax,[symbols_base]
    or rax,[task_mode]
    or rax,[has_raw]
    jnz o_fallback
    cmp qword ptr [nqueries],0
    je o_fallback
    cmp qword ptr [script_end],offset script+65536
    ja o_fallback
    mov qword ptr [o_work],4000000
    mov qword ptr [o_parse],16384
    mov r15d,offset script+(preamble_end-preamble-1)
    mov r14d,offset o_code
    mov r13d,64
    mov r12d,offset o_global
    mov rax,0x8000000000000000
    call o_literal
    mov rax,0x7fffffffffffffff
    call o_literal
    jmp o_command
o_fallback:
    mov rsp,[o_stack]
    xor eax,eax
    done

# Exact prefixes only. The script is NUL-terminated by copy.
o_take:
    mov rdi,r15
1:  mov al,[rsi]
    test al,al
    jz 2f
    cmp al,[rdi]
    jne 3f
    inc rdi
    inc rsi
    jmp 1b
2:  mov r15,rdi
3:  ret
.macro o_try name,to
    mov esi,offset \name
    call o_take
    je \to
.endm
.macro o_need name
    mov esi,offset \name
    call o_take
    jne o_fallback
.endm

# Intern complete names, with no truncated keys or hash collisions.
# The third word holds a definition pointer. No recursive definitions.
o_name:
    mov r8,r15
1:  movzx eax,byte ptr [r15]
    cmp al,95
    je 2f
    lea ecx,[rax-48]
    cmp ecx,9
    jbe 2f
    or al,32
    sub al,97
    cmp al,25
    ja 3f
2:  inc r15
    jmp 1b
3:  mov r9,r15
    sub r9,r8
    jz o_fallback
    cmp r9,128
    ja o_fallback
    mov edx,offset o_intern
    mov r10,[o_names]
4:  test r10,r10
    jz 6f
    cmp [rdx+8],r9
    jne 5f
    mov rcx,r9
    mov rdi,r8
    mov rsi,[rdx]
    repe cmpsb
    je 7f
5:  add rdx,32
    dec r10
    jmp 4b
6:  cmp qword ptr [o_names],256
    jae o_fallback
    inc qword ptr [o_names]
    mov [rdx],r8
    mov [rdx+8],r9
7:  mov rax,rdx
    ret

str o_int, " Int"
str o_u_decl, "Uv_main ("
str o_end_sig, ") Int"
str o_end_pred, ") Bool"
o_command:
    cmp r15,[script_end]
    je .Lo_end
    ja o_fallback
    o_try topush,.Lo_push
    o_try topop,.Lo_pop
    o_try declare_,.Lo_declare
    o_try define_,.Lo_define
    o_try declare_fn,.Lo_alternative
    o_try assert_,.Lo_assert
    o_try test_sat,.Lo_query
    jmp o_fallback
.Lo_end:
    cmp qword ptr [o_scopes],0
    jne o_fallback
    mov rax,[o_query]
    cmp rax,[nqueries]
    jne o_fallback
    # An unused definition must not change the default proof path.
    cmp qword ptr [order_enabled],0
    jne 1f
    cmp byte ptr [o_proved_word],0
    je o_fallback
1:  mov eax,1
    done
.Lo_push:
    mov rax,[o_scopes]
    cmp eax,8
    jae o_fallback
    inc qword ptr [o_scopes]
    shl eax,4
    mov [o_saved+rax],r14
    mov rcx,[r12]
    mov [o_saved+rax+8],rcx
    jmp o_command
.Lo_pop:
    sub qword ptr [o_scopes],1
    jc o_fallback
    mov rax,[o_scopes]
    shl eax,4
    mov r14,[o_saved+rax]
    cmp r14,[o_first_word]
    ja 1f
    mov qword ptr [o_first_word],0
1:  cmp r14,[o_first_branch]
    ja 2f
    mov qword ptr [o_first_branch],0
2:  mov rcx,[o_saved+rax+8]
    mov [r12],rcx
    jmp o_command
.Lo_declare:
    cmp qword ptr [o_scopes],0
    je o_fallback
    call o_var_name
    mov rcx,[r12]
    cmp rcx,O_ARGS
    jae o_fallback
    inc qword ptr [r12]
    shl ecx,4
    mov [r12+rcx+8],rax
    lea rdx,[o_inputs+rcx]
    mov [r12+rcx+16],rdx
    o_need o_int
    o_need end1
    jmp o_command
.Lo_define:
    cmp qword ptr [o_scopes],0
    jne o_fallback
    call o_name
    cmp qword ptr [rax+16],0
    jne o_fallback
    mov [rax+16],r15
    # The emitter writes one definition per line. Parse its signature
    # and body at each use with the caller's actual arguments.
1:  cmp r15,[script_end]
    jae o_fallback
    inc r15
    cmp byte ptr [r15-1],10
    jne 1b
    jmp o_command
.Lo_alternative:
    cmp qword ptr [o_declared],0
    jne o_fallback
    cmp qword ptr [o_scopes],0
    jne o_fallback
    o_need o_u_decl
1:  mov esi,offset o_int
    call o_take
    jne 2f
    inc qword ptr [o_arity]
    cmp qword ptr [o_arity],O_ARGS
    ja o_fallback
    jmp 1b
2:  mov qword ptr [o_declared],1
    o_need o_end_sig
    o_need end1
    jmp o_command
.Lo_assert:
    call o_term
    cmp qword ptr [rax+8],1
    jne o_fallback
    mov rbx,rax
    o_need end1
    xor esi,esi
    mov edi,offset o_assert
    call o_emit
    jmp o_command
.Lo_query:
    mov rax,[o_query]
    cmp rax,[nqueries]
    jae o_fallback
    inc qword ptr [o_query]
    imul rax,rax,Q_SIZE
    cmp r15,[queries+rax+Q_PREFIX]
    jne o_fallback
    mov rsi,[queries+rax]
    mov rdi,[queries+rax+Q_POLARITY]
    cmp rdi,1
    ja o_fallback
    call o_check
    mov qword ptr [o_calls],0
    jmp o_command

o_var_name:
    cmp word ptr [r15],0x5f76
    jne o_fallback
    jmp o_name

# Literals are kept in insertion order. The first two entries are the
# fixed endpoints used by fits. Re-rank all entries before each refutation.
o_literal:
    mov edx,offset o_literals
    mov rcx,[o_nlit]
1:  test rcx,rcx
    jz 2f
    cmp [rdx+16],rax
    je 3f
    add rdx,24
    dec rcx
    jmp 1b
2:  cmp qword ptr [o_nlit],O_LITS
    jae o_fallback
    inc qword ptr [o_nlit]
    mov [rdx+16],rax
3:  mov rax,rdx
    ret

# Each instruction contains value, sort, evaluator and three slot pointers.
# Only pointer fields used by the selected evaluator are read.
o_emit:
    cmp r14,offset o_code+O_CODES*O_SIZE
    jae o_fallback
    mov rax,r14
    add r14,O_SIZE
    mov [rax+8],rsi
    mov [rax+16],rdi
    mov [rax+24],rbx
    mov [rax+32],rbp
    mov [rax+40],rdx
    ret

# Binary operators have equal operand sorts. Sort 2 allows either sort.
.macro o_binary name,token,operand,result=1
    .pushsection .rodata
.Ltok\name: .asciz "(\token "
.Ldesc\name: .quad o_\name,\operand,\result
    .popsection
    mov ebx,offset .Ldesc\name
    o_try .Ltok\name,.Lo_binary
.endm
str o_sum, "(+ "
str o_product, "(* "
str o_choice, "(Uv_main "
str o_bound, ")) (ite (fits result) result 0))"
o_term:
    sub qword ptr [o_parse],1
    jc o_fallback
    dec r13
    jz o_fallback
    push rbx
    push rbp
    o_try s_true,.Lo_true
    o_try s_false,.Lo_false
    cmp byte ptr [r15],40
    jne .Lo_atom
    o_try s_ite,.Lo_select
    o_try median_term,.Lo_median
    o_try s_fits,.Lo_fits
    o_try s_not,.Lo_not
    o_try bind_result,.Lo_let
    o_try s_neg,.Lo_negative
    o_try o_sum,.Lo_add_constants
    o_try o_product,.Lo_mul_constants
    o_binary eq,"=",2
    o_binary ne,distinct,2
    o_binary lt,"<",0
    o_binary le,"<=",0
    o_binary gt,">",0
    o_binary ge,">=",0
    o_binary min,k_min,0,0
    o_binary max,k_max,0,0
    o_binary and,and,1
    o_binary or,or,1
    o_binary implies,"=>",1
    mov ebx,offset o_band
    o_try word_bit_prefix,.Lo_word
    mov ebx,offset o_bor
    o_try word_bor_prefix,.Lo_word
    mov ebx,offset o_bxor
    o_try word_bxor_prefix,.Lo_word
    mov ebx,offset o_bnot
    o_try word_bnot_prefix,.Lo_word
    inc r15
    xor ebp,ebp
    call o_apply
    jmp .Lo_return
# Parse only the complete int_to_bv, operation and signed conversion.
.Lo_word:
    call o_term
    cmp qword ptr [rax+8],0
    jne o_fallback
    mov rbp,rax
    cmp ebx,offset o_bnot
    je 1f
    o_need word_second
    call o_term
    cmp qword ptr [rax+8],0
    jne o_fallback
1:  mov rdx,rbx
    mov rbx,rbp
    mov rbp,rax

    cmp qword ptr [o_first_word],0
    jne 2f
    mov [o_first_word],r14
2:  o_need word_close
    mov rdi,rdx
    xor esi,esi
    call o_emit
    jmp .Lo_return

.Lo_true:
    mov eax,offset o_true
    jmp .Lo_return
.Lo_false:
    mov eax,offset o_false
    jmp .Lo_return
.Lo_atom:
    cmp byte ptr [r15],'W'
    je .Lo_constant
    cmp byte ptr [r15],'F'
    je .Lo_constant
    cmp byte ptr [r15],'P'
    je .Lo_constant
    cmp byte ptr [r15],118
    jne .Lo_positive
    call o_var_name
    mov rcx,[r12]
1:  test rcx,rcx
    jz o_fallback
    dec rcx
    mov edx,ecx
    shl edx,4
    cmp [r12+rdx+8],rax
    jne 1b
    mov rax,[r12+rdx+16]
    jmp .Lo_return
# A zero-argument definition is a bare SMT atom. Still parse its
# complete empty signature, result sort and body in a fresh environment.
.Lo_constant:
    mov ebp,1
    call o_apply
    jmp .Lo_return
.Lo_positive:
    xor ebx,ebx
    jmp .Lo_number
.Lo_negative:
    # (- 9223372036854775808) is one literal. A binary difference
    # must validate both operands separately, including the first.
    mov rdi,r15
1:  movzx eax,byte ptr [rdi]
    sub eax,48
    cmp eax,9
    ja 2f
    inc rdi
    jmp 1b
2:  cmp byte ptr [rdi],41
    jne .Lo_sub_constants
    mov ebx,1
.Lo_number:
    xor eax,eax
    mov rbp,r15
    mov r8d,10
1:  movzx ecx,byte ptr [r15]
    sub ecx,48
    cmp ecx,9
    ja 2f
    mul r8
    test rdx,rdx
    jnz o_fallback
    add rax,rcx
    jc o_fallback
    inc r15
    jmp 1b
2:  cmp r15,rbp
    je o_fallback
    test ebx,ebx
    jz 3f
    cmp byte ptr [r15],41
    jne o_fallback
    inc r15
    neg rax
    test rax,rax
    jg o_fallback
    jmp 4f
3:  test rax,rax
    js o_fallback
4:  call o_literal
    jmp .Lo_return
# Fold only concrete literals. A model slot or instruction result may
# hold a rank that bears no arithmetic relation to the original value.
.Lo_mul_constants:
    mov ebx,42
    jmp .Lo_constants
.Lo_add_constants:
    mov ebx,43
    jmp .Lo_constants
.Lo_sub_constants:
    mov ebx,45
.Lo_constants:
    call o_term
    mov rbp,rax
    o_need space
    call o_term
    cmp byte ptr [r15],41
    jne o_fallback
    inc r15
    .irp slot,rbp,rax
        cmp \slot,offset o_literals
        jb .Lo_fields
        cmp \slot,offset o_literals+24*O_LITS
        jae .Lo_fields
    .endr
    mov rbp,[rbp+16]
    mov rax,[rax+16]
    cmp ebx,42
    je 1f
    cmp ebx,43
    je 2f
    sub rbp,rax
    jo o_fallback
    mov rax,rbp
    jmp 3f
1:  imul rax,rbp
    jo o_fallback
    jmp 3f
2:  add rax,rbp
    jo o_fallback
3:  call o_literal
    jmp .Lo_return

# Only an already live word operation excludes the rank evaluator.
# Keep arithmetic as a distinct instruction until every row is checked.
.Lo_fields:
    cmp qword ptr [o_first_word],0
    je o_fallback
    cmp ebx,42
    je o_fallback
    mov rsi,[rbp+8]
    or rsi,[rax+8]
    jnz o_fallback
    mov edi,offset o_field_add
    cmp ebx,43
    je 1f
    mov edi,offset o_field_sub
1:  mov rbx,rbp
    mov rbp,rax
    call o_emit
    jmp .Lo_return

.Lo_binary:
    call o_term
    mov rbp,rax
    o_need space
    call o_term
    mov rcx,[rbp+8]
    cmp rcx,[rax+8]
    jne o_fallback
    cmp qword ptr [rbx+8],2
    je 1f
    cmp [rbx+8],rcx
    jne o_fallback
1:  mov rdi,[rbx]
    mov rsi,[rbx+16]
    mov rbx,rbp
    mov rbp,rax
    test ecx,ecx
    jz .Lo_close
    cmp edi,offset o_or
    je .Lo_branch
    cmp edi,offset o_eq
    je .Lo_branch
    cmp edi,offset o_ne
    je .Lo_branch
    jmp .Lo_close
.Lo_median:
    call o_term
    cmp qword ptr [rax+8],0
    jne o_fallback
    mov rbx,rax
    o_need space
    call o_term
    cmp qword ptr [rax+8],0
    jne o_fallback
    mov rbp,rax
    o_need space
    call o_term
    cmp qword ptr [rax+8],0
    jne o_fallback
    mov rdx,rax
    xor esi,esi
    mov edi,offset o_median
    jmp .Lo_close
.Lo_select:
    call o_term
    cmp qword ptr [rax+8],1
    jne o_fallback
    mov rbx,rax
    o_need space
    call o_term
    mov rbp,rax
    o_need space
    call o_term
    mov rdx,rax
    mov rsi,[rbp+8]
    cmp rsi,[rdx+8]
    jne o_fallback
    mov edi,offset o_select
.Lo_branch:
    # Route the entire live word query through the path search, even
    # when a compound premise precedes the first choice in the script.
    cmp qword ptr [o_first_branch],0
    jne .Lo_close
    mov [o_first_branch],r14
    jmp .Lo_close
.Lo_not:
    call o_term
    cmp qword ptr [rax+8],1
    jne o_fallback
    mov edi,offset o_not
    jmp 1f
.Lo_fits:
    call o_term
    cmp qword ptr [rax+8],0
    jne o_fallback
    mov edi,offset o_fits
1:  mov rbx,rax
    mov esi,1
.Lo_close:
    cmp byte ptr [r15],41
    jne o_fallback
    inc r15
    call o_emit
.Lo_return:
    pop rbp
    pop rbx
    inc r13
    ret

# The only supported let is the exact wrapper from declare_alternative.
# Witness interpretations always return i64, so this wrapper is identity.
.Lo_let:
    cmp qword ptr [o_declared],0
    je o_fallback
    mov rax,[o_arity]
    cmp [r12],rax
    jne o_fallback
    test rax,rax
    jnz 1f
    o_need arbitrary
    mov ebx,offset o_false
    jmp 4f
1:  o_need o_choice
    xor ebp,ebp
    # Match the wrapper's formal names in order. The caller evaluated
    # every actual argument before entering this frame, even nested calls.
2:  sub qword ptr [o_parse],1
    jc o_fallback
    call o_var_name
    mov edx,ebp
    shl edx,4
    cmp [r12+rdx+8],rax
    jne o_fallback
    mov rbx,[r12+rdx+16]
    mov edi,offset o_coordinate
    xor esi,esi
    call o_emit
    inc ebp
    cmp rbp,[o_arity]
    je 3f
    o_need space
    jmp 2b
3:  o_need shut
    mov rbx,[r12+16]
4:
    o_need o_bound
    inc qword ptr [o_calls]
    mov edi,offset o_alternative
    xor esi,esi
    call o_emit
    jmp .Lo_return

# Parse arguments in the caller's scope. Inside a definition there are
# only its formal names. Earlier definitions may be called recursively
# through this parser, with independent depth, work and instruction caps.
o_apply:
    call o_name
    mov rbx,[rax+16]
    test rbx,rbx
    jz o_fallback
    push r12
    sub rsp,O_FRAME
    mov qword ptr [rsp],0
    test ebp,ebp
    jz 1f
    xor ebp,ebp
    jmp .Lo_signature
1:  cmp byte ptr [r15],41
    je 2f
    cmp ebp,16*O_ARGS
    jae o_fallback
    o_need space
    call o_term
    cmp qword ptr [rax+8],0
    jne o_fallback
    mov [rsp+rbp+16],rax
    inc qword ptr [rsp]
    add ebp,16
    jmp 1b
2:  inc r15
.Lo_signature:
    mov r12,rsp
    push r15
    mov r15,rbx
    o_need op_space
    xor ebx,ebx
3:  cmp ebx,ebp
    je 4f
    o_need sopen
    call o_var_name
    mov [r12+rbx+8],rax
    o_need o_int
    o_need shut
    add ebx,16
    jmp 3b
4:  xor ebx,ebx
    o_try o_end_sig,5f
    o_need o_end_pred
    inc ebx
5:  o_need space
    call o_term
    cmp rbx,[rax+8]
    jne o_fallback
    mov rbx,rax
    o_need end1
    mov rax,rbx
    pop r15
    add rsp,O_FRAME
    pop r12
    ret

# Before enumerating ranks, propagate required comparisons between atoms.
# Clear the instruction result slots before marking them on every
# query, since a pop can leave a shared prefix with different obligations.
# A mark of +1 requires true, -1 requires false. An unmarked node is free.
o_bounds:
    save
    xor ebp,ebp
    xor r10d,r10d
    lea rax,[r11+r11]
    sub [o_work],rax
    jc o_fallback
    mov r13d,offset o_code
1:  cmp r13,r14
    je .Lo_back
    mov qword ptr [r13],0
    add r13,O_SIZE
    jmp 1b
.Lo_back:
    cmp r13,offset o_code
    je .Lo_selection
    sub r13,O_SIZE
    mov rax,[r13+16]
    mov rdi,[r13+24]
    mov rsi,[r13+32]
    mov ecx,1
    cmp rax,offset o_assert
    je .Lo_mark
    # Bit 8 is outside the input mask. Skip the extra pass when
    # neither a computed integer nor a required input range occurs.
    cmp qword ptr [r13+8],0
    jne 1f
    or r10d,256
1:  mov rcx,[r13]
    test rcx,rcx
    jz .Lo_back
    cmp rax,offset o_not
    je .Lo_flip
    test rcx,rcx
    js .Lo_negative_mark
    cmp rax,offset o_ne
    je .Lo_different
    cmp rax,offset o_fits
    jne 1f
    # Only a required positive fits on a direct input supplies a fact.
    sub rdi,offset o_inputs
    cmp rdi,16*O_ARGS
    jae .Lo_back
    shr edi,4
    bts r10d,edi
    jmp .Lo_back
1:  cmp rax,offset o_and
    jne .Lo_back
    jmp .Lo_both
.Lo_different:
    # Equality on Booleans does not imply integer equality.
    cmp qword ptr [rdi+8],0
    jne .Lo_back
    mov rbp,r13
    jmp .Lo_back
.Lo_negative_mark:
    cmp rax,offset o_eq
    je .Lo_different
    cmp rax,offset o_or
    je .Lo_both
    cmp rax,offset o_implies
    jne .Lo_back
    call .Lo_right
.Lo_flip:
    neg rcx
    jmp .Lo_mark
.Lo_both:
    call .Lo_right
.Lo_mark:
    cmp rdi,offset o_code
    jb .Lo_back
    cmp rdi,r13
    jae .Lo_back
    mov [rdi],rcx
    jmp .Lo_back
.Lo_right:
    cmp rsi,offset o_code
    jb 1f
    cmp rsi,r13
    jae 1f
    mov [rsi],rcx
1:  ret

# A wide selection can exhaust the rank budget even on a direct bound.
# Each integer result carries two input masks. Bit i in the low byte
# means input i <= result. In the next byte it means result <= input i.
# Bit 16 records a proven signed range. Unknown expressions start at zero.
.Lo_selection:
    test r10d,r10d
    jz .Lo_relax
    cmp rbx,4
    jb .Lo_relax
    sub [o_work],r11
    jc o_fallback
    mov edi,offset o_inputs
    mov eax,0x101
    mov ecx,ebx
1:  mov [rdi],rax
    test r10b,1
    jz 2f
    or dword ptr [rdi],65536
2:  shr r10d,1
    add eax,eax
    add rdi,16
    dec ecx
    jnz 1b
    mov edi,offset o_literals
    mov rcx,[o_nlit]
1:  mov qword ptr [rdi],65536
    add rdi,24
    dec ecx
    jnz 1b
    mov r13d,offset o_code
.Lo_fact:
    cmp r13,r14
    je .Lo_relax
    mov rax,[r13+16]
    mov rdi,[r13+24]
    mov rsi,[r13+32]
    mov rcx,[r13]
    add r13,O_SIZE
    cmp rax,offset o_fits
    je .Lo_fact_fits
    cmp rax,offset o_and
    je .Lo_fact_and
    cmp rax,offset o_select
    je .Lo_fact_select
    cmp rax,offset o_median
    je .Lo_fact_median
    mov edx,255
    cmp rax,offset o_max
    je .Lo_join
    mov edx,65280
    cmp rax,offset o_min
    je .Lo_join
    # A required strict comparison fails if the left side is at
    # least some input and the right side is at most that same input.
    test rcx,rcx
    jz .Lo_fact
    js .Lo_false_relation
    cmp rax,offset o_lt
    je .Lo_strict
    cmp rax,offset o_gt
    jne .Lo_fact
    jmp .Lo_swap
.Lo_false_relation:
    cmp rax,offset o_ge
    je .Lo_strict
    cmp rax,offset o_le
    jne .Lo_fact
.Lo_swap:
    xchg rdi,rsi
.Lo_strict:
    mov al,[rdi]
    test al,[rsi+1]
    jz .Lo_fact
    jmp .Lo_contradiction
.Lo_fact_select:
    # Only integer conditionals carry masks. Both branches must agree.
    cmp qword ptr [r13-O_SIZE+8],0
    jne .Lo_fact
    mov rdi,[r13-O_SIZE+40]
    mov eax,[rdi]
    and eax,[rsi]
    jmp .Lo_fact_store
.Lo_fact_median:
    # Any two operands establish the corresponding median guarantee.
    mov rdx,[r13-O_SIZE+40]
    mov edx,[rdx]
    jmp .Lo_merge
.Lo_join:
    # Both operands contribute common guarantees, including fits.
    # Max also inherits either lower bound, min either upper bound.
.Lo_merge:
    mov eax,[rdi]
    mov ecx,[rsi]
    mov esi,eax
    and esi,ecx
    or eax,ecx
    and eax,edx
    or eax,esi
.Lo_fact_store:
    mov [r13-O_SIZE],rax
    jmp .Lo_fact
.Lo_fact_fits:
    test dword ptr [rdi],65536
    jz .Lo_fact
    jmp .Lo_fact_true
.Lo_fact_and:
    cmp qword ptr [rdi],1
    jne .Lo_fact
    cmp qword ptr [rsi],1
    jne .Lo_fact
.Lo_fact_true:
    test rcx,rcx
    js .Lo_contradiction
    mov qword ptr [r13-O_SIZE],1
    jmp .Lo_fact

# The known mask starts empty. Mathematical inputs have no implicit
# minimum. A simple path from a literal crosses at most n inputs.
.Lo_relax:
    xor r10d,r10d
    lea r12,[rbx+1]
.Lo_pass:
    sub [o_work],r11
    jc o_fallback
    xor r9d,r9d
    mov r13d,offset o_code
.Lo_edge:
    cmp r13,r14
    je .Lo_pass_end
    mov rcx,[r13]
    mov rax,[r13+16]
    mov rdi,[r13+24]
    mov rsi,[r13+32]
    add r13,O_SIZE
    test rcx,rcx
    jz .Lo_edge
    # Normalize to left + strict <= right. Negating a comparison
    # reverses its direction and exchanges strict and weak.
    xor edx,edx
    cmp rax,offset o_le
    je .Lo_direction
    cmp rax,offset o_ge
    je .Lo_reverse
    inc edx
    cmp rax,offset o_lt
    je .Lo_direction
    cmp rax,offset o_gt
    jne .Lo_edge
.Lo_reverse:
    xchg rdi,rsi
.Lo_direction:
    test rcx,rcx
    jns 1f
    xchg rdi,rsi
    xor edx,1
1:  cmp rdi,offset o_literals
    jae .Lo_from_literal
    mov rax,rdi
    sub rax,offset o_inputs
    cmp rax,16*O_ARGS
    jae .Lo_edge
    shr eax,4
    bt r10d,eax
    jnc .Lo_edge
    mov rax,[rdi]
    jmp .Lo_raise
.Lo_from_literal:
    cmp rdi,offset o_literals+24*O_LITS
    jae .Lo_edge
    mov rax,[rdi+16]
.Lo_raise:
    add rax,rdx
    jo .Lo_edge                     # no wrapped bound for unbounded Int
    cmp rsi,offset o_literals
    jae .Lo_to_literal
    mov rcx,rsi
    sub rcx,offset o_inputs
    cmp rcx,16*O_ARGS
    jae .Lo_edge
    shr ecx,4
    bts r10d,ecx
    jnc 1f
    cmp rax,[rsi]
    jle .Lo_edge
1:  mov [rsi],rax
    mov r9d,1
    jmp .Lo_edge
.Lo_to_literal:
    cmp rsi,offset o_literals+24*O_LITS
    jae .Lo_edge
    cmp rax,[rsi+16]
    jle .Lo_edge
.Lo_contradiction:
    mov eax,1
    done
.Lo_pass_end:
    test r9d,r9d
    jz .Lo_cuts
    dec r12
    jnz .Lo_pass

# An integer disequality needs a threshold where the two results
# disagree. For each cut, bit j represents input assignment r12+j.
# The first six inputs vary within a word, the last two between words.
.pushsection .rodata
.balign 8
.Lo_columns:
    .quad 0xaaaaaaaaaaaaaaaa,0xcccccccccccccccc,0xf0f0f0f0f0f0f0f0
    .quad 0xff00ff00ff00ff00,0xffff0000ffff0000,0xffffffff00000000
.popsection
.Lo_cuts:
    test rbp,rbp
    jz .Lo_unknown
    mov ecx,ebx
    mov r10d,1
    shl r10d,cl
    xor ecx,ecx
1:  mov rax,[.Lo_columns+rcx*8]
    mov edx,ecx
    shl edx,4
    mov [o_inputs+rdx],rax
    inc ecx
    cmp ecx,6
    jb 1b
    mov r8d,offset o_literals
    imul r9,[o_nlit],24
    add r9,r8
.Lo_cut:
    # For an arbitrary threshold t, the least literal >= t yields the
    # same literal bits. One more cut puts every literal below t.
    mov edi,offset o_literals
1:  xor eax,eax
    cmp r8,r9
    je 2f
    mov rdx,[r8+16]
    cmp [rdi+16],rdx
    setge al
    neg rax
2:  mov [rdi],rax
    add rdi,24
    cmp rdi,r9
    jb 1b
    xor r12d,r12d
.Lo_block:
    sub [o_work],r11
    jc o_fallback
    bt r12d,6
    sbb rax,rax
    mov [o_inputs+6*16],rax
    bt r12d,7
    sbb rax,rax
    mov [o_inputs+7*16],rax
    mov r13d,offset o_code
.Lo_cut_eval:
    cmp r13,rbp
    je .Lo_cut_compare
    cmp qword ptr [r13+8],0
    jne .Lo_cut_next
    mov rcx,[r13+16]
    cmp rcx,offset o_assert
    je .Lo_cut_next
    cmp rcx,offset o_select
    je .Lo_cut_choice
    cmp rcx,offset o_min
    je 1f
    cmp rcx,offset o_max
    je 1f
    cmp rcx,offset o_median
    jne .Lo_unknown
1:  mov rdi,[r13+24]
    mov rsi,[r13+32]
    mov rax,[rdi]
    mov rdx,[rsi]
    cmp rcx,offset o_min
    je .Lo_cut_min
    cmp rcx,offset o_max
    je .Lo_cut_max
    mov rdi,[r13+40]
    mov rcx,rax
    and rcx,rdx
    or rax,rdx
    and rax,[rdi]
    or rax,rcx
    jmp .Lo_cut_store
.Lo_cut_min:
    and rax,rdx
    jmp .Lo_cut_store
.Lo_cut_max:
    or rax,rdx
.Lo_cut_store:
    mov [r13],rax
.Lo_cut_next:
    add r13,O_SIZE
    jmp .Lo_cut_eval
.Lo_cut_choice:
    # A guard matters only where the two branches differ at this cut.
    mov rsi,[r13+32]
    mov rdi,[r13+40]
    mov rax,[rdi]
    mov rdx,[rsi]
    xor rdx,rax
    jz .Lo_cut_store
    mov rdi,[r13+24]
    cmp rdi,offset o_code
    jb .Lo_match
    cmp rdi,r13
    jae .Lo_match
    mov r15,[rdi+16]
    cmp r15,offset o_lt
    je .Lo_cut_guard
    cmp r15,offset o_le
    je .Lo_cut_guard
    cmp r15,offset o_gt
    je .Lo_cut_guard
    cmp r15,offset o_ge
    je .Lo_cut_guard
    cmp r15,offset o_eq
    je .Lo_cut_guard
    cmp r15,offset o_ne
    jne .Lo_match
.Lo_cut_guard:
    mov rsi,[rdi+24]
    mov rcx,[rdi+32]
    cmp qword ptr [rsi+8],0          # equality also accepts Booleans
    jne .Lo_match
    mov rsi,[rsi]
    mov rcx,[rcx]
    mov rdi,rsi
    xor rdi,rcx
    not rdi
    test rdi,rdx
    jnz .Lo_match                 # same side need not mean equal
    # On every differing lane the guard operands straddle the cut.
    # Less and less-or-equal select yes where the right operand is high.
    cmp r15,offset o_eq
    je .Lo_cut_store
    cmp r15,offset o_ne
    je .Lo_cut_yes
    cmp r15,offset o_lt
    je 1f
    cmp r15,offset o_le
    cmovne rcx,rsi
1:  and rdx,rcx
.Lo_cut_yes:
    xor rax,rdx
    jmp .Lo_cut_store
.Lo_cut_compare:
    mov rdi,[rbp+24]
    mov rsi,[rbp+32]
    mov rax,[rdi]
    cmp rax,[rsi]
    jne .Lo_unknown
    add r12d,64
    cmp r12d,r10d
    jb .Lo_block
    add r8,24
    cmp r8,r9
    jbe .Lo_cut
    jmp .Lo_contradiction
.Lo_unknown:
    xor eax,eax
    done


# A cut may not decide a guard. Compare both expressions using exact
# value numbers before falling back to rank search. Atoms use their
# own addresses. Every earlier instruction has a fresh or reused number.
.macro o_number reg
    cmp \reg,offset o_code
    jb 1f
    cmp \reg,r13
    jae 1f
    mov \reg,[\reg]
1:
.endm
.Lo_match:
    sub [o_work],r11
    jc o_fallback
    mov r12,rsp
    mov r13d,offset o_code
.Lo_match_node:
    cmp r13,rbp
    je .Lo_match_result
    mov [r13],r13
    mov rax,[r13+16]
    cmp rax,offset o_assert
    je .Lo_match_next
    mov rdi,[r13+24]
    o_number rdi
    cmp rax,offset o_not
    je .Lo_match_not
    cmp rax,offset o_fits
    je .Lo_match_next
    xor r15d,r15d
    xor edx,edx
    # Read only the operands defined for each supported operation.
    cmp rax,offset o_select
    je .Lo_match_three
    cmp rax,offset o_median
    je .Lo_match_three
    .irp op,lt,le,gt,ge,eq,ne,min,max,and,or
        cmp rax,offset o_\op
        je .Lo_match_two
    .endr
    jmp .Lo_match_next
.Lo_match_two:
    mov rsi,[r13+32]
    o_number rsi
    # Encode Boolean negation by the sign of a number. Normalize
    # x >= y to !(x < y), and x <= y to !(y < x).
    cmp rax,offset o_lt
    je .Lo_lookup
    cmp rax,offset o_gt
    je .Lo_match_reverse
    cmp rax,offset o_ge
    je .Lo_match_ge
    cmp rax,offset o_le
    je .Lo_match_le
    cmp rax,offset o_ne
    je .Lo_match_ne
    cmp rax,offset o_eq
    je .Lo_match_commute
    # Only min, max, and, or remain. Equality is not idempotent.
    cmp rdi,rsi
    je .Lo_match_first
    cmp rax,offset o_min
    je .Lo_match_extrema
    cmp rax,offset o_max
    jne .Lo_match_commute
.Lo_match_extrema:
    # For an operand of a nested min or max, matching extrema keep
    # the inner result. Opposite extrema keep the shared operand.
    .macro o_contains inner,other,keep,shared
        cmp \inner,offset o_code
        jb 2f
        cmp \inner,r13
        jae 2f
        mov rcx,[\inner+16]
        cmp rcx,offset o_min
        je 3f
        cmp rcx,offset o_max
        jne 2f
3:      .irp field,24,32
            mov rcx,[\inner+\field]
            o_number rcx
            cmp rcx,\other
            je 4f
        .endr
        jmp 2f
4:      cmp [\inner+16],rax
        je \keep
        jmp \shared
2:
    .endm
    o_contains rdi,rsi,.Lo_match_first,.Lo_match_second
    o_contains rsi,rdi,.Lo_match_second,.Lo_match_first
    jmp .Lo_match_commute
.Lo_match_ne:
    mov eax,offset o_eq
    inc r15d
.Lo_match_commute:
    cmp rdi,rsi
    jbe .Lo_lookup
    xchg rdi,rsi
    jmp .Lo_lookup
.Lo_match_le:
    inc r15d
.Lo_match_reverse:
    xchg rdi,rsi
    jmp .Lo_match_lt
.Lo_match_ge:
    inc r15d
.Lo_match_lt:
    mov eax,offset o_lt
    jmp .Lo_lookup
.Lo_match_three:
    mov rsi,[r13+32]
    o_number rsi
    mov rdx,[r13+40]
    o_number rdx
    # Matching last operands determine either a selection or a median.
    cmp rsi,rdx
    je .Lo_match_second
    cmp rax,offset o_select
    je .Lo_match_select
    cmp rdi,rsi
    je .Lo_match_first
    cmp rdi,rdx
    jne .Lo_lookup
.Lo_match_first:
    mov [r13],rdi
    jmp .Lo_match_next
.Lo_match_second:
    mov [r13],rsi
    jmp .Lo_match_next
.Lo_match_select:
    test rdi,rdi
    jns .Lo_lookup
    neg rdi
    xchg rsi,rdx
.Lo_lookup:
    # Each entry is (operator, first, second, third, representative).
    # Compare every field. The cap bounds stack use to 2,560 bytes.
    mov rcx,rsp
.Lo_lookup_next:
    cmp rcx,r12
    je .Lo_insert
    sub qword ptr [o_work],1
    jc o_fallback
    cmp rax,[rcx]
    jne 2f
    cmp rdi,[rcx+8]
    jne 2f
    cmp rsi,[rcx+16]
    jne 2f
    cmp rdx,[rcx+24]
    jne 2f
    mov rax,[rcx+32]
    jmp .Lo_match_store
2:  add rcx,40
    jmp .Lo_lookup_next
.Lo_insert:
    sub rcx,rsp
    cmp rcx,64*40
    jae .Lo_match_full
    push r13
    push rdx
    push rsi
    push rdi
    push rax
    mov rax,r13
.Lo_match_store:
    test r15d,r15d
    jz 2f
    neg rax
2:  mov [r13],rax
.Lo_match_next:
    add r13,O_SIZE
    jmp .Lo_match_node
.Lo_match_not:
    neg rdi
    mov [r13],rdi
    jmp .Lo_match_next
.Lo_match_result:
    mov rdi,[rbp+24]
    o_number rdi
    mov rsi,[rbp+32]
    o_number rsi
    cmp rdi,rsi
    mov rsp,r12
    je .Lo_contradiction
    jmp .Lo_unknown
.Lo_match_full:
    mov rsp,r12
    jmp .Lo_unknown

# Start literals at positive multiples of 2^n. Insert inputs from n-1
# down to 0. At digit i all earlier ranks are multiples of 2^(i+1).
# Try 2^i below all ranks, then each existing rank and that rank + 2^i.
# Ties need no space. A new rank in a bounded gap must reserve
# one of the distinct integers available between those literals.
o_check:
    save
    mov rbp,rdi
    mov rbx,[o_global]
    mov qword ptr [o_models],0
    mov rax,r14
    sub rax,offset o_code
    xor edx,edx
    mov ecx,O_SIZE
    div rcx
    lea r11,[rax+1]
    test rbp,rbp
    jz 1f
    # A strict challenge needs one actual interpretation of Uv_main.
    # Only a consistency query can take the word-premise shortcut.
    cmp rsi,offset vacuous_msg
    jne .Lo_concrete
    cmp qword ptr [o_first_word],0
    je .Lo_concrete
    mov ebp,O_REQUIRE
    jmp o_word_check
1:  # Bitwise operations do not preserve rank. Never try the order
    # enumeration with these instructions in the current query.
    cmp qword ptr [o_first_word],0
    jne o_word_check
    # A word script also contains preconditions such as fits(x).
    # Apply the same bounded rule to those, never an implicit rank proof.
    cmp qword ptr [order_enabled],0
    je o_word_check
    cmp rbx,2
    jb 1f
    call o_bounds
    test eax,eax
    jnz .Lo_checked
1:
    mov ecx,ebx
    mov r8d,1
    shl r8,cl
    mov r12,[o_nlit]
    mov edi,offset o_literals
    mov rcx,[o_nlit]
1:  mov r9,[rdi+16]
    mov r10d,1
    mov esi,offset o_literals
    mov rdx,[o_nlit]
2:  cmp r9,[rsi+16]
    jle 3f
    inc r10
3:  add rsi,24
    dec rdx
    jnz 2b
    mov [o_gap_room+r10*8],r9
    imul r10,r8
    mov [rdi],r10
    add rdi,24
    dec rcx
    jnz 1b
    # Literals are unique, in signed order here. Unsigned subtraction
    # gives the exact distance even from INT64_MIN to INT64_MAX.
    mov ecx,1
1:  mov rax,[o_gap_room+rcx*8+8]
    sub rax,[o_gap_room+rcx*8]
    dec rax
    mov [o_gap_room+rcx*8],rax
    inc rcx
    cmp rcx,r12
    jb 1b
    jmp .Lo_reset

# Existence requires an actual integer model. Try 0, 1, -1 and every
# concrete literal plus its in-range neighbors. An incomplete search
# never counts as a proof. Use one total function for all calls of Uv_main.
.Lo_concrete:
    mov qword ptr [o_domain],0
    mov qword ptr [o_domain+8],1
    mov qword ptr [o_domain+16],-1
    mov r12d,3
    mov edi,offset o_literals
    mov rcx,[o_nlit]
1:  mov rax,[rdi+16]
    mov [rdi],rax
    mov [o_domain+r12*8],rax
    inc r12
    mov rdx,rax
    sub rdx,1
    jo 2f
    mov [o_domain+r12*8],rdx
    inc r12
2:  add rax,1
    jo 3f
    mov [o_domain+r12*8],rax
    inc r12
3:  add rdi,24
    dec rcx
    jnz 1b
    # Literal neighborhoods overlap. Compact the bounded domain in
    # first-occurrence order before taking its Cartesian product.
    mov rdx,r12
    mov r12d,3
    mov esi,3
1:  mov rax,[o_domain+rsi*8]
    mov edi,offset o_domain
    mov rcx,r12
    repne scasq
    je 2f
    mov [o_domain+r12*8],rax
    inc r12
2:  inc rsi
    cmp rsi,rdx
    jb 1b
.Lo_reset:
    xor ecx,ecx
    test rbx,rbx
    jz .Lo_trial
1:  mov qword ptr [o_choices+rcx*8],0
    mov qword ptr [o_gap_owner+rcx*8],0
    mov edi,ecx
    shl edi,4
    xor eax,eax
    test rbp,rbp
    setz al
    shl rax,cl
    mov [o_inputs+rdi],rax
    inc ecx
    cmp rcx,rbx
    jb 1b
.Lo_trial:
    sub [o_work],r11
    jc o_fallback
    xor r15d,r15d                   # first tuple of this concrete trial
    mov r13d,offset o_code
    jmp .Lo_eval
.Lo_store:
    mov [r13],rax
.Lo_next:
    add r13,O_SIZE
.Lo_eval:
    cmp r13,r14
    je .Lo_model
    mov rdi,[r13+24]
    mov rsi,[r13+32]
    mov rax,[rdi]
    jmp [r13+16]
o_assert:
    test rax,rax
    jnz .Lo_next
    cmp ebp,O_REPLAY
    jae o_fallback
    xor ecx,ecx
.Lo_advance:
    cmp rcx,rbx
    je .Lo_exhausted
    mov rdx,[o_choices+rcx*8]
    inc rdx
    test rbp,rbp
    jz .Lo_rank_digit
    xor eax,eax
    cmp rdx,r12
    cmove rdx,rax
    mov rax,[o_domain+rdx*8]
    jmp .Lo_digit_store

# Input zero changes fastest. Its reset value is independent of all
# slower digits. There are k literals and n-1-i slower inputs at digit i.
.Lo_rank_digit:
    # Faster digits have already reset below all literals. Release
    # this digit's previous insertion before trying its next choice.
    mov r8,[o_gap_owner+rcx*8]
    test r8,r8
    jz .Lo_rank_choice
    inc qword ptr [o_gap_room+r8*8]
    mov qword ptr [o_gap_owner+rcx*8],0
.Lo_rank_choice:
    lea rax,[r12+rbx-1]
    sub rax,rcx
    add rax,rax
    cmp rdx,rax
    ja .Lo_carry_rank
    lea r8,[rdx-1]
    shr r8,1
    cmp r8,r12
    jae .Lo_slower
    lea r8,[r8+r8*2]
    mov rax,[o_literals+r8*8]
    jmp .Lo_tie
.Lo_slower:
    sub r8,r12
    lea r8,[r8+rcx+1]
    shl r8,4
    mov rax,[o_inputs+r8]
.Lo_tie:
    test dl,1
    jnz .Lo_digit_store
    mov r8d,1
    shl r8,cl
    add rax,r8
    # Insertion after an existing rank is strictly new: the step
    # is half the spacing of all slower digits. Divide by 2^n to
    # locate the preceding literal. The two exterior gaps are open.
    mov r8,rax
    mov esi,ecx
    mov ecx,ebx
    shr r8,cl
    mov ecx,esi
    test r8,r8
    jz .Lo_digit_store
    cmp r8,r12
    jae .Lo_digit_store
    cmp qword ptr [o_gap_room+r8*8],0
    je .Lo_full_gap
    dec qword ptr [o_gap_room+r8*8]
    mov [o_gap_owner+rcx*8],r8
    jmp .Lo_digit_store
.Lo_full_gap:
    # An even insertion is followed by a tie or a carry.
    inc rdx
    jmp .Lo_rank_choice
.Lo_carry_rank:
    xor edx,edx
    mov eax,1
    shl rax,cl
.Lo_digit_store:
    mov [o_choices+rcx*8],rdx
    mov edi,ecx
    shl edi,4
    mov [o_inputs+rdi],rax
    test rdx,rdx
    jnz .Lo_trial
    inc ecx
    jmp .Lo_advance
.Lo_exhausted:
    test rbp,rbp
    jz .Lo_checked
    # A single application or an empty tuple only needs constants
    # after the zero test. No replacement can affect a call-free query.
    cmp qword ptr [o_calls],0
    je o_fallback
    mov rax,[o_models]
    test rax,rax
    jnz 2f
    cmp qword ptr [o_calls],1
    je 3f
    cmp qword ptr [o_arity],0
    jne 2f
3:  mov eax,2
    mov [o_models],rax
2:  sub rax,2
    jb 1f
    cmp rax,r12
    jae o_fallback
    mov rax,[o_domain+rax*8]
    mov [o_witness],rax
1:  inc qword ptr [o_models]
    jmp .Lo_reset
.Lo_model:
    cmp ebp,O_REPLAY
    jb .Lo_rank_model
    test r15,r15
    jnz .Lo_audit
.Lo_replayed:
    cmp ebp,O_REPLAY
    je o_word_model
.Lo_rank_model:
    test rbp,rbp
    jnz .Lo_checked
    # Every surviving rank assignment can represent distinct integers.
    jmp o_fallback
.Lo_checked:
    done

# RSI is the zero-based coordinate. R15 is zero while recording the
# first tuple, one on a match and two after any mismatch in this call.
o_coordinate:
    test r15d,r15d
    jnz 1f
    mov [o_pivot+rsi*8],rax
    jmp .Lo_next
1:  cmp rax,[o_pivot+rsi*8]
    je .Lo_next
    mov r15d,2
    jmp .Lo_next

o_alternative:
    cmp ebp,1
    jne o_fallback
    # Try the original zero test, both polarities of tuple equality,
    # then signed constants. The first tuple always matches itself.
    mov rcx,[o_models]
    test rcx,rcx
    jnz 1f
    test rax,rax
    sete al
    movzx eax,al
    jmp .Lo_store
1:  mov rax,[o_witness]
    cmp rcx,2
    ja .Lo_store
    cmp r15d,2
    sete al
    movzx eax,al
    dec ecx
    xor eax,ecx
    mov r15d,1
    jmp .Lo_store
o_select:
    test rax,rax
    cmovz rsi,[r13+40]
    mov rax,[rsi]
    jmp .Lo_store
o_fits:
    cmp rax,[o_literals]
    setge cl
    cmp rax,[o_literals+24]
    setle al
    and al,cl
    movzx eax,al
    jmp .Lo_store
o_not:
    xor eax,1
    jmp .Lo_store
o_implies:
    xor eax,1
o_or:
    or rax,[rsi]
    jmp .Lo_store
o_and:
    and rax,[rsi]
    jmp .Lo_store
o_min:
    cmp rax,[rsi]
    cmovg rax,[rsi]
    jmp .Lo_store
o_max:
    cmp rax,[rsi]
    cmovl rax,[rsi]
    jmp .Lo_store
o_median:
    mov rcx,[rsi]
    mov rdx,[r13+40]
    mov rdx,[rdx]
    call median_word
    jmp .Lo_store
.macro o_comparison op,cc
o_\op:
    cmp rax,[rsi]
    set\cc al
    movzx eax,al
    jmp .Lo_store
.endm
o_comparison eq,e
o_comparison ne,ne
o_comparison lt,l
o_comparison le,le
o_comparison gt,g
o_comparison ge,ge

# Existence queries use concrete i64 witnesses, including for strict
# challenges. These operators are never evaluated on order ranks.
# Concrete witnesses and replay use the original signed arithmetic.
o_field_add:
    add rax,[rsi]
    jo .Lo_overflow
    jmp .Lo_store
o_field_sub:
    sub rax,[rsi]
    jno .Lo_store
.Lo_overflow:
    # Only word replay can defer a range failure. The low bits are
    # provisional until every assertion has passed the audit below.
    cmp ebp,O_REPLAY
    jb o_fallback
    test r15,r15
    cmovz r15,r13
    jmp .Lo_store
o_bnot:
    not rax
    jmp .Lo_store
o_band:
    and rax,[rsi]
    jmp .Lo_store
o_bor:
    or rax,[rsi]
    jmp .Lo_store
o_bxor:
    xor rax,[rsi]
    jmp .Lo_store

# Replay uses original operands and concrete guards, independent of
# the projected path. From the first overflow, reuse the projection
# field for an invalid bit. Earlier slots, inputs and literals are
# exact. Every computed operand precedes its use in this scan.
.Lo_audit:
    sub [o_work],r11
    jc o_fallback
    mov r13,r15
.Lo_dependency:
    mov rdx,[r13+16]
    mov rdi,[r13+24]
    cmp rdi,r15
    jb 1f
    cmp byte ptr [rdi+O_PROJECT],0
    jne .Lo_invalid
1:  .irp op,assert,fits,not,bnot
        cmp edx,offset o_\op
        je .Lo_valid
    .endr
    # The word checker admits only unary and binary operations plus
    # select. A Boolean shortcut needs a defined left operand.
    mov rsi,[r13+32]
    cmp edx,offset o_select
    jne 1f
    cmp qword ptr [rdi],0
    cmove rsi,[r13+40]
    jmp .Lo_operand
1:  cmp edx,offset o_or
    jne 1f
    cmp qword ptr [rdi],0
    jne .Lo_valid
    jmp .Lo_operand
1:  cmp edx,offset o_and
    je 1f
    cmp edx,offset o_implies
    jne .Lo_operand
1:  cmp qword ptr [rdi],0
    je .Lo_valid
.Lo_operand:
    cmp rsi,r15
    jb 1f
    cmp byte ptr [rsi+O_PROJECT],0
    jne .Lo_invalid
1:  mov rax,[rdi]
    cmp edx,offset o_field_add
    jne 1f
    add rax,[rsi]
    jo .Lo_invalid
    jmp .Lo_valid
1:  cmp edx,offset o_field_sub
    jne .Lo_valid
    sub rax,[rsi]
    jno .Lo_valid
.Lo_invalid:
    cmp edx,offset o_assert
    je o_fallback
    mov byte ptr [r13+O_PROJECT],1
    jmp .Lo_audited
.Lo_valid:
    mov byte ptr [r13+O_PROJECT],0
.Lo_audited:
    add r13,O_SIZE
    cmp r13,r14
    jb .Lo_dependency
    jmp .Lo_replayed
