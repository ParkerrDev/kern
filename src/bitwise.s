# Checked mnemonics and the full-span literal decoder share one table.
# Arithmetic rows point at ordinary operators. Only the bitwise rows
# below word_ops participate in portable named function lookup.
.section .rodata
.macro checked_op id, model, host, arm_text, x, a, xsize=3
    .pushsection .rodata.word
.Lhost_name\@: .asciz "\host"
.Larm_name\@: .asciz "\arm_text"
    .popsection
    .quad \id,\model,.Lhost_name\@,.Larm_name\@
    .long \x,\a,\xsize,4
.endm
.macro word_op name, smt_op, host, arm_text, x, a
    .pushsection .rodata.word
.Lid\@: .asciz "v_\name"
word_\name\()_prefix: .asciz "(sbv_to_int (\smt_op ((_ int_to_bv 64) "
    .popsection
    checked_op .Lid\@,word_\name\()_prefix,"\host","\arm_text",\x,\a
.endm
.equ WORD_SIZE,48
checked_ops:
    checked_op 0,plus_operator,"add rax, rcx","add x0, x0, x1",0xc80148,0x8b010000
    checked_op 0,minus_operator,"sub rax, rcx","sub x0, x0, x1",0xc82948,0xcb010000
    checked_op 0,multiply_operator,"imul rax, rcx","mul x0, x0, x1",0xc1af0f48,0x9b017c00,4
word_ops:
    word_op bit,bvand,"and rax, rcx","and x0, x0, x1",0xc82148,0x8a010000
    word_op bor,bvor,"or rax, rcx","orr x0, x0, x1",0xc80948,0xaa010000
    word_op bxor,bvxor,"xor rax, rcx","eor x0, x0, x1",0xc83148,0xca010000
word_unary:
    word_op bnot,bvnot,"not rax","mvn x0, x0",0xd0f748,0xaa2003e0
word_end:
str word_second, ") ((_ int_to_bv 64) "
str word_close, ")))"
.text

# Called after the ordinary instruction vocabulary misses, checked only.
word_assemble:
    mov r8d,offset checked_ops
    mov rdx,[arm_target]
1:  mov rdi,[lexeme]
    mov rsi,[r8+16+rdx*8]
    call streq
    je word_emit
    add r8,WORD_SIZE
    cmp r8,offset word_end
    jb 1b
    jmp checked_error

word_emit:
    call word_encoding
    jmp append_code

word_encoding:
    mov rdx,[arm_target]
    lea rsi,[r8+32+rdx*4]
    mov ecx,[r8+40+rdx*4]
    ret

# invoke_fn has already checked user declarations. The first operand is
# saved in r14 and the optional second operand in r13.
word_lookup:
    mov ebx,offset word_ops
1:  mov rdi,r9
    mov rsi,[rbx]
    call streq
    je 2f
    add rbx,WORD_SIZE
    cmp rbx,offset word_end
    jb 1b
    jmp missing
2:  want 40
    push [code_end]
    call expr
    call word_argument
    mov r14,rax
    call word_rhs
    want 41
    call word_arity
    pop r11
    mov r8,rbx
    web bitwise
    call word_emit
    jmp word_result

# Math expressions may be wider than a machine word. Do not let the SMT
# conversion silently reduce such an operand modulo 2^64.
word_argument:
    call is_int
    cmp qword ptr [ghost],0
    je 1f
    cmp qword ptr [rax+KNOWN],0
    jne 1f
    push rax
    mov r8,[rax]
    cat rax,s_fits,r8,shut
    mov edi,offset range_msg
    call prove
    pop rax
1:  ret

word_rhs:
    xor r13d,r13d
    cmp qword ptr [tok],44
    jne 1f
    call push_result
    call next
    call expr
    call word_argument
    mov r13,rax
    dual SWAP,0x48,0x89,0xc1,0x58
1:  ret

word_arity:
    cmp rbx,offset word_unary
    je 1f
    test r13,r13
    jz arity
    ret
1:  test r13,r13
    jnz arity
    ret

# Match the entire instruction, including the fourth byte of x86 IMUL.
# Reuse the ordinary signed range proof for the arithmetic rows.
word_decode:
    mov r10,rcx
    mov r8d,offset checked_ops
1:  call word_encoding
    cmp rcx,r10
    jne 2f
    mov rdi,rbx
    repe cmpsb
    je 3f
2:  add r8,WORD_SIZE
    cmp r8,offset word_end
    jb 1b
    jmp checked_error
3:  mov rbx,r8
    call word_arity
    cmp rbx,offset word_ops
    jae 4f
    mov r12,r14
    mov r14,r13
    mov r13,[rbx+8]
    jmp .Lchecked_prove
4:  call next
word_result:
    mov byte ptr [word_used],1
    mov r8,[rbx+8]
    mov r9,[r14]
    test r13,r13
    jz 1f
    mov r10,[r13]
    cat rax,r8,r9,word_second,r10,word_close
    jmp 2f
1:  cat rax,r8,r9,word_close
2:  call integer
    # Only use machine bounds for checked runtime expressions.
    mov rcx,[ghost]
    or rcx,[raw_fn]
    jnz .Lword_range_done
    cmp rbx,offset word_ops
    je .Lword_and
    ordinary_range r14,ecx
    jne .Lword_range_done
    test r13,r13
    jz .Lword_not
    ordinary_range r13,ecx
    jne .Lword_range_done
    # For nonnegative OR and XOR, no bit above the highest possible
    # operand bit can be set. OR of just the endpoints is not a bound.
    mov rdx,[r14+LO]
    or rdx,[r13+LO]
    js .Lword_range_done
    mov rdx,[r14+HI]
    or rdx,[r13+HI]
    bsr rcx,rdx
    jz .Lword_nonnegative
    inc ecx
    mov rdx,1
    shl rdx,cl
    dec rdx
    jmp .Lword_nonnegative
.Lword_and:
    # Either nonnegative operand limits the result, even when the
    # other operand is negative or its interval is unavailable.
    mov rdx,-1
    .irp arg,r14,r13
        ordinary_range \arg,ecx
        jne 1f
        cmp qword ptr [\arg+LO],0
        jl 1f
        cmp rdx,[\arg+HI]
        cmova rdx,[\arg+HI]
1:
    .endr
    test rdx,rdx
    js .Lword_range_done
.Lword_nonnegative:
    xor ecx,ecx
    jmp .Lword_bounds
.Lword_not:
    mov rcx,[r14+HI]
    mov rdx,[r14+LO]
    not rcx
    not rdx
.Lword_bounds:
    mov qword ptr [rax+KNOWN],1
    mov [rax+LO],rcx
    mov [rax+HI],rdx
.Lword_range_done:
    done

# Word equations. A bit of an expression depends only on that same bit
# of each input. Evaluate all 2^arity assignments to the input bits, with
# all 64 bit positions in parallel. Literals retain their exact patterns.
#
# Validate the expanded query before enumeration. A premise has to
# project to true at every bit whenever it holds on whole words. A
# goal must hold if all its projections are true. Each slot tracks
# guaranteed input bounds in bits 8..15. Bit 63 marks a formula that
# needs special handling as a premise. A 64-bit set can represent
# every subset of six required differences.
.pushsection .bss
.balign 8
.equ O_DIFFS,6
.equ O_STRIDE,8*(1<<O_ARGS)
o_pending: .skip 8*(O_DIFFS-1)
o_guard_count: .quad 0
o_guard_slots: .skip 8*O_DIFFS
o_guard_bits: .skip 8*O_DIFFS
o_guard_seen: .quad 0
o_guard_rows: .skip O_STRIDE*O_DIFFS
.equ o_guard_joint,o_guard_rows+O_STRIDE
o_links: .skip 4*(1<<O_DIFFS)
.equ O_EQUAL,5
.equ O_SIGNED,6
.popsection
o_word_check:
    sub [o_work],r11
    jc o_fallback
    # Choose between complete formulas or words, never separate bits.
    cmp qword ptr [o_first_branch],0
    jne .Ls_start
    mov r12,r14
    cmp ebp,O_REQUIRE
    je .Lw_start
    cmp r14,offset o_code+2*O_SIZE
    jb o_fallback
    lea r12,[r14-2*O_SIZE]
    cmp qword ptr [r12+16],offset o_not
    jne o_fallback
    cmp qword ptr [r12+O_SIZE+16],offset o_assert
    jne o_fallback
    cmp [r12+O_SIZE+24],r12
    jne o_fallback
.Lw_start:
    mov qword ptr [o_guard_bits],-1
    mov qword ptr [o_guard_count],0
    mov qword ptr [o_guard_seen],0
    xor r8d,r8d
    mov r13d,offset o_code
.Lw_scan:
    cmp r13,r12
    je .Lw_bounds
    mov rdx,[r13+16]
    mov rdi,[r13+24]
    mov rsi,[r13+32]
    xor eax,eax
    mov ecx,offset .Lw_and
    cmp edx,offset o_band
    je .Lw_slot
    mov ecx,offset .Lw_or
    cmp edx,offset o_bor
    je .Lw_slot
    mov ecx,offset .Lw_xor
    cmp edx,offset o_bxor
    je .Lw_slot
    mov ecx,offset .Lw_not
    cmp edx,offset o_bnot
    je .Lw_slot
    mov ecx,offset .Lw_add
    cmp edx,offset o_field_add
    je .Lw_slot
    mov ecx,offset .Lw_sub
    cmp edx,offset o_field_sub
    je .Lw_slot
    cmp edx,offset o_fits
    je .Lw_fits
    .irp op,lt,le,gt,ge,min,max
        cmp edx,offset o_\op
        je .Ls_start
    .endr
    cmp edx,offset o_eq
    je .Lw_eq
    cmp edx,offset o_ne
    je .Lw_ne
    cmp edx,offset o_not
    je .Lw_negated
    cmp edx,offset o_and
    je .Lw_both
    cmp edx,offset o_implies
    je .Lw_if
    cmp edx,offset o_assert
    jne o_fallback
    or r8b,[rdi+1]
    cmp qword ptr [rdi],0
    jge .Lw_assert
    # Each pending right branch needs at least one more difference.
    # Preserve the left-to-right order even for nested conjunctions.
    xor r9d,r9d
.Lw_seek:
    cmp rdi,offset o_code
    jb o_fallback
    cmp qword ptr [rdi+16],offset o_and
    jne .Lw_guard
    mov rsi,[rdi+32]
    mov rdi,[rdi+24]
    cmp qword ptr [rdi],0
    jge 1f
    cmp qword ptr [rsi],0
    jge .Lw_seek
    cmp r9d,O_DIFFS-1
    jae o_fallback
    mov [o_pending+r9*8],rsi
    inc r9d
    jmp .Lw_seek
1:  mov rdi,rsi
    jmp .Lw_seek
.Lw_guard:
    mov ecx,offset .Lw_guard_xor
    cmp qword ptr [rdi+16],offset o_ne
    je 1f
    cmp qword ptr [rdi+16],offset o_not
    jne o_fallback
    mov rsi,[rdi+24]
    cmp qword ptr [rsi+16],offset o_eq
    jne o_fallback
    mov ecx,offset .Lw_guard_not
1:  mov rdx,[o_guard_count]
    cmp edx,O_DIFFS
    jae o_fallback
    cmp [rdi+O_PROJECT],rcx
    je o_fallback
    mov [rdi+O_PROJECT],rcx
    mov [o_guard_slots+rdx*8],rdi
    inc qword ptr [o_guard_count]
    test r9d,r9d
    jz .Lw_assert
    dec r9d
    mov rdi,[o_pending+r9*8]
    jmp .Lw_seek
.Lw_assert:
    mov ecx,offset .Lw_premise
    jmp .Lw_slot
.Lw_fits:
    sub rdi,offset o_inputs
    cmp rdi,16*O_ARGS
    jae 1f
    shr edi,4
    add edi,8
    bts rax,rdi
1:  mov ecx,offset .Lw_all
    jmp .Lw_slot
.Lw_eq:
    cmp qword ptr [rdi+8],0
    jne o_fallback
    mov ecx,offset .Lw_equal
    jmp .Lw_slot
.Lw_ne:
    # Differing at every bit suffices for a goal. As a premise this
    # needs the separate single-position witness above.
    cmp qword ptr [rdi+8],0
    jne o_fallback
    bts rax,63
    mov ecx,offset .Lw_xor
    jmp .Lw_slot
.Lw_negated:
    # A negated compound premise can require a separate search
    # before the query containing its disjunctive conclusion.
    cmp rdi,offset o_code
    jb o_fallback
    cmp qword ptr [rdi+16],offset o_not
    je .Ls_start
    cmp qword ptr [rdi+16],offset o_and
    je .Ls_start
    # A never claim reverses equality or inequality.
    cmp qword ptr [rdi+16],offset o_ne
    je 1f
    cmp qword ptr [rdi+16],offset o_eq
    jne o_fallback
    bts rax,63
1:  mov ecx,offset .Lw_not
    jmp .Lw_slot
.Lw_both:
    mov rax,[rdi]
    or rax,[rsi]
    mov ecx,offset .Lw_and
    jmp .Lw_slot
.Lw_if:
    # A premise may need a different bit to witness each difference.
    # Search for one failed conjunct under all of those premises.
    cmp qword ptr [o_guard_count],0
    je 2f
    cmp rsi,offset o_code
    jb 2f
    cmp qword ptr [rsi+16],offset o_and
    je .Ls_start
2:
    cmp qword ptr [rdi],0
    jge 1f
    # A short-circuited operand may ask whether a nested word fits.
    # The signed bit-vector conversion always fits, regardless of the
    # guard. Do not project the guard as a fact or infer input bounds.
    cmp rsi,offset o_code
    jb o_fallback
    cmp qword ptr [rsi+16],offset o_fits
    jne o_fallback
    cmp qword ptr [rsi+24],offset o_code
    jb o_fallback
1:  bts rax,63
    mov ecx,offset .Lw_implies
.Lw_slot:
    mov [r13],rax
    mov [r13+O_PROJECT],rcx
    add r13,O_SIZE
    jmp .Lw_scan
.Lw_bounds:
    mov ecx,ebx
    mov r9d,1
    shl r9d,cl
    lea eax,[r9-1]
    cmp r8d,eax
    jne o_fallback
    mov ecx,[o_nlit]
    mov edi,offset o_literals
1:  mov rax,[rdi+16]
    mov [rdi],rax
    add rdi,24
    dec ecx
    jnz 1b
    xor r8d,r8d
    mov qword ptr [o_true],-1
.Lw_trial:
    sub [o_work],r11
    jc .Lw_refuse
    dec r9d
    xor ecx,ecx
    mov edi,offset o_inputs
1:  cmp ecx,ebx
    je 2f
    bt r9d,ecx
    sbb rax,rax
    mov [rdi],rax
    add rdi,16
    inc ecx
    jmp 1b
2:  mov r10,-1
    mov r13d,offset o_code
.Lw_eval:
    cmp r13,r12
    je .Lw_result
    mov rdi,[r13+24]
    mov rsi,[r13+32]
    mov rax,[rdi]
    jmp [r13+O_PROJECT]
.Lw_premise:
    and r10,rax
    jmp .Lw_advance
.Lw_equal:
    xor rax,[rsi]
.Lw_not:
    not rax
    jmp .Lw_store
.Lw_implies:
    not rax
.Lw_or:
    or rax,[rsi]
    jmp .Lw_store
.Lw_and:
    and rax,[rsi]
    jmp .Lw_store
# R10 admits positions consistent with the equalities already visited
# on this path. Every whole-word solution must use an admitted row at
# each position. Check the sign bit too. A later test cannot excuse a
# carry or borrow here. The original operands stay intact for replay.
.Lw_add:
    mov rdx,rax
    jmp .Lw_overlap
.Lw_sub:
    mov rdx,rax
    not rdx
.Lw_overlap:
    and rdx,[rsi]
    test rdx,r10
    jz .Lw_xor
    # The fast pass sees an implication only after its operands. Retry
    # a guarded goal once with the path search, which marks required
    # equalities before visiting the arithmetic. Never retry a replay,
    # a consistency check or the path search itself.
    test ebp,ebp
    jnz .Lw_refuse
    mov rdx,[r12+24]
    cmp rdx,offset o_code
    jb .Lw_refuse
    cmp qword ptr [rdx+16],offset o_implies
    jne .Lw_refuse
    cmp qword ptr [rdx+24],offset o_true
    je .Lw_refuse
    mov qword ptr [o_true],1
    jmp .Ls_start
.Lw_xor:
    xor rax,[rsi]
    jmp .Lw_store
.Lw_guard_xor:
    xor rax,[rsi]
    jmp .Lw_record
.Lw_guard_not:
    not rax
.Lw_record:
    mov ecx,[o_guard_count]
1:  sub ecx,1
    jc .Lw_refuse
    cmp [o_guard_slots+rcx*8],r13
    jne 1b
    mov [o_guard_bits+rcx*8],rax
.Lw_all:
    mov rax,-1
.Lw_store:
    mov [r13],rax
.Lw_advance:
    add r13,O_SIZE
    jmp .Lw_eval
.Lw_result:
    cmp ebp,O_SIGNED
    je .Ls_capture
    mov edi,offset o_true
    cmp ebp,O_REQUIRE
    je .Lw_pick
    mov rdi,[r12+24]
    test ebp,ebp
    jnz .Lw_collect
    not r10
    or r10,[rdi]
    cmp r10,-1
    jne .Lw_failed
    test r9d,r9d
    jnz .Lw_trial
.Lw_proved:
    mov qword ptr [o_true],1
    cmp qword ptr [o_first_word],0
    je 1f
    mov byte ptr [o_proved_word],1
1:  done
.Lw_refuse:
    mov qword ptr [o_true],1
    jmp o_fallback

# A failed projection alone proves nothing. Assemble a candidate by
# choosing one admissible row at each position. Replay the whole
# candidate before reporting a counterexample or accepting a requirement.
.Lw_failed:
    cmp qword ptr [o_first_word],0
    je .Lw_refuse
    mov ebp,O_REPLAY
    xor r8d,r8d
    mov ecx,ebx
    mov r9d,1
    shl r9d,cl
    jmp .Lw_trial
.Lw_collect:
    # Accumulate the path and spec antecedents as well as the premises.
    cmp rdi,offset o_code
    jb .Lw_pick
    cmp qword ptr [rdi+16],offset o_implies
    jne .Lw_leaf
    mov rsi,[rdi+24]
    and r10,[rsi]
    mov rdi,[rdi+32]
    jmp .Lw_collect
.Lw_leaf:
    # To disprove a whole-word inequality the operands must agree
    # everywhere. A position with no admissible equality proves it.
    cmp qword ptr [rdi+16],offset o_eq
    je .Lw_equality
    cmp qword ptr [rdi+16],offset o_ne
    je 1f
    cmp qword ptr [rdi+16],offset o_not
    jne .Lw_pick
    mov rsi,[rdi+24]
    cmp qword ptr [rsi+16],offset o_ne
    je .Lw_equality
    cmp qword ptr [rsi+16],offset o_eq
    jne .Lw_pick
1:  mov ebp,O_DIFFERENT
    mov rax,[rdi]
    not rax
    and r10,rax
.Lw_pick:
    mov rdx,[rdi]
    cmp ebp,O_REPLAY
    je .Lw_choose
    cmp qword ptr [o_guard_count],2
    ja .Lw_masks
    # Consistency and the opposite of a disequality both require a
    # complete equality assignment. Prefer a differing guard bit over
    # an arbitrary assignment wherever it is eligible.
    mov rdx,[o_guard_bits]
    mov rax,rdx
    and rax,r10
    or [o_guard_seen],rax
    cmp qword ptr [o_guard_count],2
    jb 6f
    mov rax,[o_guard_bits+8]
    and rax,r10
    mov [o_guard_rows+r9*8],rax
    and rax,rdx
    mov [o_guard_joint+r9*8],rax
6:  not rdx
.Lw_choose:
    and rdx,r8
    not rdx
    and rdx,r10
    or r8,r10
    # Fill unassigned positions. A failing bit takes priority over any
    # previous choice. Each input uses the same mask for this row.
    xor ecx,ecx
    mov edi,offset o_inputs
2:  cmp ecx,ebx
    je 3f
    mov rax,[o_choices+rcx*8]
    xor rax,[rdi]
    and rax,rdx
    xor [o_choices+rcx*8],rax
    add rdi,16
    inc ecx
    jmp 2b
3:  test r9d,r9d
    jnz .Lw_trial
    cmp r8,-1
    je .Lw_complete
    cmp ebp,O_DIFFERENT
    je .Lw_proved
    jmp .Lw_refuse
.Lw_complete:
    cmp ebp,O_EQUAL
    je .Lw_cover
    cmp ebp,O_REPLAY
    je .Lw_replay
    cmp qword ptr [o_guard_count],2
    ja .Lw_cover
    mov rax,[o_guard_seen]
    test rax,rax
    jz .Lw_impossible
    cmp qword ptr [o_guard_count],2
    jb .Lw_ready
    # The current assignment satisfies the first guard at every
    # possible position. If only one exists, replacing that position
    # must preserve both differences in the very same input row.
    lea rdx,[rax-1]
    test rdx,rax
    jz 1f
    xor eax,eax
1:  not rax
    mov ecx,ebx
    mov r9d,1
    shl r9d,cl
    sub [o_work],r9
    jc .Lw_refuse
2:  dec r9d
    mov rdx,[o_guard_rows+r9*8]
    and rdx,rax
    or rdx,[o_guard_joint+r9*8]
    jnz .Lw_replace
    test r9d,r9d
    jnz 2b
.Lw_impossible:
    cmp ebp,O_DIFFERENT
    je .Lw_proved
    jmp .Lw_refuse
.Lw_replace:
    # Select a single position from this row in every input word.
    bsf rdx,rdx
    call .Lw_write
    jmp .Lw_ready
.Lw_write:
    xor ecx,ecx
1:  cmp ecx,ebx
    je 3f
    btr [o_choices+rcx*8],rdx
    bt r9d,ecx
    jnc 2f
    bts [o_choices+rcx*8],rdx
2:  inc ecx
    jmp 1b
3:  ret
.Lw_ready:
    cmp ebp,O_DIFFERENT
    jne .Lw_replay
    mov ebp,O_REPLAY
.Lw_replay:
    sub [o_work],r11
    jc .Lw_refuse
    # Replay the entire original query on signed words. A failed
    # assertion abandons this attempt, including for disequality.
    mov qword ptr [o_true],1
    xor ecx,ecx
    mov edi,offset o_inputs
4:  cmp ecx,ebx
    je 5f
    mov rax,[o_choices+rcx*8]
    mov [rdi],rax
    add rdi,16
    inc ecx
    jmp 4b
5:  xor r15d,r15d                    # first overflowing concrete operation
    mov r13d,offset o_code
    jmp .Lo_eval

# Refuting an equality requires one extra difference. For a
# consistency check or the opposite of a disequality only the guards
# need witnesses. Mask out positions that violate the equalities.
.Lw_equality:
    cmp qword ptr [o_guard_count],0
    je .Lw_pick
    cmp qword ptr [o_guard_count],O_DIFFS
    jae .Lw_refuse
    mov ebp,O_EQUAL
    mov rdx,[rdi]
.Lw_masks:
    lea rsi,[o_guard_rows+r9*8]
    xor ecx,ecx
1:  mov rax,[o_guard_bits+rcx*8]
    and rax,r10
    mov [rsi],rax
    add rsi,O_STRIDE
    inc ecx
    cmp ecx,[o_guard_count]
    jb 1b
    cmp ebp,O_EQUAL
    jne .Lw_choose
    mov rax,rdx
    not rax
    and rax,r10
    mov [rsi],rax
    jmp .Lw_choose

# Bit s of RDX means some choice of rows covers the subset s.
# Extend only sets from the preceding position. Two incompatible
# rows at the same bit must never combine. Charge for every subset,
# position and row before starting, even if a witness appears early.
.Lw_cover:
    mov ecx,ebx
    mov r13d,1
    shl r13d,cl
    mov ecx,[o_guard_count]
    cmp ebp,O_EQUAL
    jne 1f
    inc ecx
1:  mov r12d,1
    shl r12d,cl
    mov eax,r13d
    shl eax,6
    shl eax,cl
    sub [o_work],rax
    jc .Lw_refuse
    dec r12d
    mov edx,1
    xor ecx,ecx
.Lw_position:
    mov r8,rdx
    mov r9d,r13d
.Lw_row:
    dec r9d
    lea rsi,[o_guard_rows+r9*8]
    mov eax,r12d
    xor r10d,r10d
1:  bt [rsi],rcx
    adc r10d,r10d
    add rsi,O_STRIDE
    shr eax,1
    jnz 1b
    test r10d,r10d
    jz .Lw_next_row
    mov rdi,r8
.Lw_extend:
    bsf rsi,rdi
    btr rdi,rsi
    mov eax,esi
    or eax,r10d
    bts rdx,rax
    jc .Lw_next_set
    # A new set strictly extends its parent. Its first witness is
    # enough, since future positions do not depend on earlier rows.
    mov [o_links+rax*4],sil
    mov [o_links+rax*4+1],cl
    mov [o_links+rax*4+2],r9b
    cmp eax,r12d
    je .Lw_recover
.Lw_next_set:
    test rdi,rdi
    jnz .Lw_extend
.Lw_next_row:
    test r9d,r9d
    jnz .Lw_row
    inc ecx
    cmp ecx,64
    jb .Lw_position
    # An impossible requirement must not prove a law by vacuity.
    cmp ebp,O_REQUIRE
    je .Lw_refuse
    jmp .Lw_proved
.Lw_recover:
    # At most six links, each at a distinct position. Leave the
    # original admissible choices in all other positions.
    movzx edx,byte ptr [o_links+rax*4+1]
    movzx r9d,byte ptr [o_links+rax*4+2]
    movzx eax,byte ptr [o_links+rax*4]
    call .Lw_write
    test eax,eax
    jnz .Lw_recover
    cmp ebp,O_REQUIRE
    je .Lw_replay
    mov ebp,O_REPLAY
    jmp .Lw_replay

# Comparisons on signed words. Normalize the asserted query, including
# the negated conclusion, to a conjunction of bitwise equalities and at
# most six relations. Each relation is a difference, > or >=. For order,
# only the first differing bit matters, with reversed order at bit 63.
# Each state records the relations already decided in our favor.
.equ O_LOSS,O_STRIDE
.equ O_PARENT,O_LOSS+O_STRIDE*O_DIFFS
.equ O_PARENT_STEP,2*(1<<O_DIFFS)
.equ O_SCRATCH,O_PARENT+64*O_PARENT_STEP
.pushsection .bss
.balign 8
o_left: .skip 8*O_DIFFS
o_right: .skip 8*O_DIFFS
o_strict: .quad 0
o_diff_only: .quad 0
o_consistency: .quad 0
o_conflict: .quad 0
o_path: .quad 0
o_shift: .quad 0
.popsection
.Ls_start:
    cmp qword ptr [o_first_word],0
    jne 1f
    # A call contract or clamp interval can precede the word result.
    # A successful check here cannot by itself certify a word script.
    imul rax,[o_query],Q_SIZE
    mov rax,[queries+rax-Q_SIZE]
    cmp rax,offset req_msg
    je 1f
    cmp rax,offset clamp_msg
    jne o_fallback
1:  mov [o_consistency],rbp
    mov qword ptr [o_path],0
.Ls_branch:
    sub [o_work],r11
    jc o_fallback
    mov qword ptr [o_shift],64
    mov qword ptr [o_strict],0
    mov qword ptr [o_diff_only],0
    mov qword ptr [o_guard_count],0
    mov qword ptr [o_conflict],0
    xor r8d,r8d
    mov r13d,offset o_code
    mov r12,r14
    mov r15,r14                    # earliest sum or difference on this path
.Ls_scan:
    cmp r13,r12
    je .Ls_ready
    mov byte ptr [r13],0             # temporary demand bit until row evaluation
    mov rdx,[r13+16]
    mov ecx,offset .Lw_and
    cmp edx,offset o_band
    je .Ls_slot
    mov ecx,offset .Lw_or
    cmp edx,offset o_bor
    je .Ls_slot
    mov ecx,offset .Lw_xor
    cmp edx,offset o_bxor
    je .Ls_slot
    mov ecx,offset .Lw_not
    cmp edx,offset o_bnot
    je .Ls_slot
    mov ecx,offset .Lw_add
    cmp edx,offset o_field_add
    je .Ls_field
    mov ecx,offset .Lw_sub
    cmp edx,offset o_field_sub
    je .Ls_field
    cmp edx,offset o_min
    je .Ls_extreme
    cmp edx,offset o_max
    je .Ls_extreme
    # Keep original typed evaluators for whole-word replay.
    mov ecx,offset .Lw_advance
    cmp edx,offset o_select
    je .Ls_select
    .irp op,eq,ne,lt,le,gt,ge,not,and,or,implies,fits
        cmp edx,offset o_\op
        je .Ls_slot
    .endr
    cmp edx,offset o_assert
    jne o_fallback
    mov rdi,[r13+24]
    xor esi,esi
    mov r10d,64
    call .Ls_need
    mov ecx,offset .Lw_advance
    jmp .Ls_slot
.Ls_field:
    cmp r15,r13
    cmova r15,r13
.Ls_slot:
    mov [r13+O_PROJECT],rcx
    add r13,O_SIZE
    jmp .Ls_scan

# Operands precede uses. Before a sum or difference, no operand can
# depend on arithmetic. This also excludes input and literal slots.
.Ls_use_pair:
    cmp rcx,r15
    jb .Ls_use
    mov byte ptr [rcx],1
.Ls_use:
    cmp rax,r15
    jb 1f
    mov byte ptr [rax],1
1:  ret

# Start from every required comparison and fits obligation. A shared
# slot stays live if any consumer needs it. Follow only the selected
# integer arm, whose guard was separately required by .Ls_select.
.Ls_ready:
    cmp r13,r15
    je .Ls_rows
    sub [o_work],r11
    jc o_fallback
.Ls_backward:
    sub r13,O_SIZE
    mov rdx,[r13+16]
    cmp byte ptr [r13],0
    jne .Ls_live
    cmp edx,offset o_field_add
    je 1f
    cmp edx,offset o_field_sub
    jne .Ls_previous
1:  mov qword ptr [r13+O_PROJECT],offset .Lw_advance
    jmp .Ls_previous
.Ls_live:
    mov rax,[r13+24]
    mov rcx,[r13+32]
    cmp edx,offset o_select
    je 1f
    # Word NOT has the same slot in both operand fields.
    call .Ls_use_pair
    jmp .Ls_previous
1:  mov rax,rcx
    cmp qword ptr [r13+O_PROJECT],offset .Ls_else
    cmove rax,[r13+40]
    call .Ls_use
.Ls_previous:
    cmp r13,r15
    ja .Ls_backward
.Ls_rows:
    # Stack areas hold the admissible rows, losing bits and back links.
    # Restore RSP before a normal return. Fallback restores o_stack.
    sub rsp,O_SCRATCH
    mov ebp,O_SIGNED
    jmp .Lw_bounds

# An integer conditional selects one complete operand. Require its
# condition on the first path and its negation on the second. The
# operands and the guard have already been scanned in expression order.
.Ls_select:
    # A Boolean result is required only when its enclosing formula
    # needs it. Defer both the guard and arm to that same path.
    cmp qword ptr [r13+8],1
    je .Ls_slot
    call .Ls_choice
    mov esi,0
    setc sil
    mov qword ptr [r13+O_PROJECT],offset .Ls_right
    jnc 1f
    mov qword ptr [r13+O_PROJECT],offset .Ls_else
1:  mov rdi,[r13+24]
    mov r10d,64
    call .Ls_need
    add r13,O_SIZE
    jmp .Ls_scan
.Ls_else:
    mov rsi,[r13+40]
    jmp .Ls_right

# Choose one whole operand, never a separate minimum or maximum per bit.
# On the left branch require b >= a for min, a >= b for max. The other
# branch uses the strict converse. Keep both original operands for replay.
.Ls_extreme:
    mov rax,[r13+24]
    mov rcx,[r13+32]
    call .Ls_use_pair
    cmp edx,offset o_max
    je 1f
    xchg rax,rcx
1:  xor esi,esi
    call .Ls_choice
    jnc 2f
    xchg rax,rcx
    inc esi
2:  call .Ls_relation
    mov ecx,offset .Lw_store
    test esi,esi
    jz .Ls_slot
    mov ecx,offset .Ls_right
    jmp .Ls_slot
.Ls_right:
    mov rax,[rsi]
    jmp .Lw_store

# Read one high bit per choice. A branch consuming d bits covers
# a whole aligned interval of 2^(64-d) paths with that prefix.
.Ls_choice:
    sub qword ptr [o_shift],1
    jc o_fallback
    mov rdx,[o_shift]
    bt [o_path],rdx
    ret

# Require the Boolean in RDI (negated when ESI=1). Charge each
# visit, including shared terms and branches with a common prefix.
.Ls_need:
    sub qword ptr [o_work],1
    jc o_fallback
    dec r10d
    jz o_fallback
    cmp edi,offset o_true
    je .Ls_constant
    cmp edi,offset o_false
    je .Ls_constant
    cmp edi,offset o_code
    jb o_fallback
    mov rdx,[rdi+16]
    mov rax,[rdi+24]
    cmp edx,offset o_fits
    je .Ls_fits
    cmp edx,offset o_not
    jne 1f
    xor esi,1
    mov rdi,rax
    jmp .Ls_need
1:  mov rcx,[rdi+32]
    cmp edx,offset o_or
    jne 1f
    test esi,esi
    jnz .Ls_pair                   # both children must be false
    jmp .Ls_alternative
1:  cmp edx,offset o_and
    jne 2f
    test esi,esi
    jz .Ls_pair                    # both children must be true
.Ls_alternative:
    # A true OR or a false AND needs one child at the current polarity.
    call .Ls_choice
    cmovc rax,rcx
    mov rdi,rax
    jmp .Ls_need
2:  cmp edx,offset o_select
    je .Ls_boolean
    cmp edx,offset o_implies
    jne .Ls_atom
    test esi,esi
    jz o_fallback
    xor edx,edx                    # a false implication needs a true premise
    jmp .Ls_both
.Ls_boolean:
    # The arm keeps the requested polarity. The guard must be true
    # for the first arm and false for the second, even under NOT.
    call .Ls_choice
    cmovc rcx,[rdi+40]
    setc dl
    movzx edx,dl
    jmp .Ls_both
.Ls_equivalent:
    # A == B means if A then B else !B. A disequality has already
    # reversed the requested polarity. Keep the right operand in RCX.
    call .Ls_choice
    setc dl
    movzx edx,dl
    xor esi,edx
    jmp .Ls_both
.Ls_pair:
    mov edx,esi
.Ls_both:
    push rcx
    push rsi
    push r10
    mov rdi,rax
    mov esi,edx
    call .Ls_need
    pop r10
    pop rsi
    pop rdi
    jmp .Ls_need
.Ls_constant:
    xor esi,[rdi]
    jz .Ls_conflict
    ret
.Ls_fits:
    call .Ls_use
    # Checked again by .Lw_bounds after collecting every asserted fact.
    test esi,esi
    jnz .Ls_conflict
    sub rax,offset o_inputs
    cmp rax,16*O_ARGS
    jae 1f
    shr eax,4
    bts r8d,eax
1:  ret
.Ls_conflict:
    mov qword ptr [o_conflict],1
    ret

.Ls_atom:
    cmp qword ptr [rax+8],0
    jne 1f
    call .Ls_use_pair
1:  cmp edx,offset o_eq
    je .Ls_equality
    cmp edx,offset o_ne
    jne .Ls_order
    xor esi,1
.Ls_equality:
    cmp qword ptr [rax+8],0
    jne .Ls_equivalent
    test esi,esi
    jnz .Ls_distinct
    mov qword ptr [rdi+O_PROJECT],offset .Ls_match
    ret
.Ls_distinct:
    mov rdi,[o_guard_count]
    # Repeated tests on this path need only one witness. Match the
    # same right operand and two identical operands of a word AND.
    # Each integer selection retains its own guard charge.
    cmp qword ptr [r13+16],offset o_assert
    jne 2f
    mov rdx,rdi
1:  test edx,edx
    jz 2f
    dec edx
    bt [o_diff_only],rdx
    jnc 1b
    cmp [o_right+rdx*8],rcx
    jne 1b
    mov rsi,[o_left+rdx*8]
    cmp rsi,rax
    je 3f
    cmp rsi,offset o_code
    jb 1b
    cmp rax,offset o_code
    jb 1b
    cmp qword ptr [rsi+16],offset o_band
    jne 1b
    cmp qword ptr [rax+16],offset o_band
    jne 1b
    mov r9,[rsi+24]
    cmp [rax+24],r9
    jne 1b
    mov r9,[rsi+32]
    cmp [rax+32],r9
    jne 1b
3:  ret
2:
    cmp edi,O_DIFFS
    jae o_fallback
    bts [o_diff_only],rdi
    mov esi,1
    jmp .Ls_strict
.Ls_order:
    # Negation swaps the operands and toggles strictness.
    cmp edx,offset o_lt
    je 1f
    cmp edx,offset o_le
    je 1f
    cmp edx,offset o_gt
    je 2f
    cmp edx,offset o_ge
    jne o_fallback
    jmp 2f
1:  xchg rax,rcx
2:  test esi,esi
    jz 3f
    xchg rax,rcx
3:  cmp edx,offset o_lt
    je 4f
    cmp edx,offset o_gt
    jne 5f
4:  xor esi,1
5:
.Ls_relation:
    mov rdi,[o_guard_count]
    cmp edi,O_DIFFS
    jae o_fallback
.Ls_strict:
    test esi,esi
    jz 1f
    bts [o_strict],rdi
1:  mov [o_left+rdi*8],rax
    mov [o_right+rdi*8],rcx
    inc qword ptr [o_guard_count]
    ret

.Ls_match:
    xor rax,[rsi]
    not rax
    and r10,rax
    jmp .Lw_advance
.Ls_capture:
    # A negated fits test is a conflict only after every projected
    # row has passed the carry and borrow checks for this branch.
    cmp qword ptr [o_conflict],0
    je 1f
    test r9d,r9d
    jnz .Lw_trial
    jmp .Ls_none
1:  mov [rsp+r9*8],r10
    lea rdi,[r9*8]
    xor ecx,ecx
.Ls_masks:
    cmp ecx,[o_guard_count]
    jae .Ls_next
    mov rax,[o_left+rcx*8]
    mov rdx,[o_right+rcx*8]
    mov rax,[rax]
    mov rdx,[rdx]
    xor rdx,rax
    btc rax,63
    bt [o_diff_only],rcx
    jnc 1f
    # R8 starts at zero in .Lw_bounds. Record every difference
    # attainable at any position on a row admitted by the equalities.
    test rdx,r10
    jz 2f
    bts r8,rcx
2:  mov rax,-1
1:  and rax,rdx
    xor rdx,rax
    mov [o_guard_rows+rdi],rax
    mov [rsp+O_LOSS+rdi],rdx
    add edi,O_STRIDE
    inc ecx
    jmp .Ls_masks
.Ls_next:
    test r9d,r9d
    jnz .Lw_trial
    # A missing difference rules out this path. Charge for the
    # word masks already formed, but skip the 64-position search.
    not r8
    test r8,[o_diff_only]
    jz 1f
    mov rax,[o_guard_count]
    mov ecx,ebx
    shl rax,cl
    sub [o_work],rax
    jc .Lw_refuse
    jmp .Ls_none
    # Charge for all rows, states and relation masks at all positions.
1:  mov ecx,[o_guard_count]
    mov eax,1
    shl eax,cl
    add eax,ecx
    shl eax,6
    mov ecx,ebx
    shl eax,cl
    sub [o_work],rax
    jc .Lw_refuse
    mov r13d,1
    shl r13d,cl
    mov edx,1
    mov ecx,63
.Ls_position:
    imul r12d,ecx,O_PARENT_STEP
    lea r12,[rsp+O_PARENT+r12]
    mov r8,rdx
    xor edx,edx
    mov r9d,r13d
.Ls_row:
    dec r9d
    bt [rsp+r9*8],rcx
    jnc .Ls_more
    xor r10d,r10d
    xor edi,edi
    mov esi,[o_guard_count]
    imul esi,esi,O_STRIDE
    lea esi,[rsi+r9*8]
    lea eax,[r9*8]
1:  cmp esi,eax
    je .Ls_sources
    sub esi,O_STRIDE
    bt [o_guard_rows+rsi],rcx
    adc r10d,r10d
    bt [rsp+O_LOSS+rsi],rcx
    adc edi,edi
    jmp 1b
.Ls_sources:
    mov rsi,r8
.Ls_extend:
    bsf rax,rsi
    btr rsi,rax
    # An adverse difference kills a tie, never a decided comparison.
    mov ebp,eax
    not ebp
    test ebp,edi
    jnz .Ls_again
    mov ebp,eax
    or ebp,r10d
    bts rdx,rbp
    jc .Ls_again
    mov [r12+rbp*2],al
    mov [r12+rbp*2+1],r9b
.Ls_again:
    test rsi,rsi
    jnz .Ls_extend
.Ls_more:
    test r9d,r9d
    jnz .Ls_row
    test rdx,rdx
    jz .Ls_none
    dec ecx
    jns .Ls_position
    # Non-strict comparisons may finish tied. Every strict relation
    # needs an actual differing bit, even when all signs agree.
.Ls_accept:
    bsf rax,rdx
    btr rdx,rax
    mov ecx,eax
    and ecx,[o_strict]
    cmp ecx,[o_strict]
    je .Ls_witness
    test rdx,rdx
    jnz .Ls_accept
.Ls_none:
    add rsp,O_SCRATCH
    mov qword ptr [o_true],1
    # Advance past this entire prefix. Carry means every alternative
    # has been exhausted. With no choice there was just one branch.
    mov ecx,[o_shift]
    cmp ecx,64
    je 1f
    mov eax,1
    shl rax,cl
    add [o_path],rax
    jnc .Ls_branch
1:  cmp qword ptr [o_consistency],O_REQUIRE
    je o_fallback
    jmp .Lw_proved
.Ls_witness:
    # Keep a failed ordinary call on the original diagnostic path.
    cmp qword ptr [o_first_word],0
    je .Lw_refuse
    xor edx,edx
    lea rsi,[rsp+O_PARENT]
1:  movzx r9d,byte ptr [rsi+rax*2+1]
    movzx eax,byte ptr [rsi+rax*2]
    call .Lw_write
    add rsi,O_PARENT_STEP
    inc edx
    cmp edx,64
    jb 1b
    add rsp,O_SCRATCH
    mov ebp,O_REPLAY
    cmp qword ptr [o_consistency],O_REQUIRE
    jne .Lw_replay
    mov ebp,O_REQUIRE
    jmp .Lw_replay

# Render the concrete inputs in the usual model syntax. The local
# script is at most 64 KiB. Use its unused tail for at most eight
# definitions, each with a name of at most 128 bytes and one i64.
str o_model_open, "(\n"
str o_model_line, "  (define-fun "
str o_model_sort, " () Int "
o_word_model:
    cmp qword ptr [no_solver],0
    jne o_fallback
    mov rdi,[script_end]
    inc rdi
    mov r12,rdi
    parts o_model_open
    xor ebp,ebp
1:  cmp rbp,rbx
    je 4f
    parts o_model_line
    mov eax,ebp
    shl eax,4
    mov rsi,[o_global+rax+8]
    mov rcx,[rsi+8]
    mov rsi,[rsi]
    rep movsb
    parts o_model_sort
    mov r13,[o_choices+rbp*8]
    mov rax,r13
    test rax,rax
    jns 2f
    parts s_neg
    neg rax
2:  mov r14,rdi
    mov rdi,rax
    call decimal
    mov rsi,rdi
    mov rdi,r14
    call copy
    test r13,r13
    jns 5f
    parts shut
5:  parts end1
    inc rbp
    jmp 1b
4:  parts end1
    cmp qword ptr [json_mode],0
    je 6f
    mov [countermodel],r12
    jmp 7f
6:  mov rdi,r12
    call say
7:  mov r13,[o_query]
    dec r13
    imul r13,r13,Q_SIZE
    add r13,offset queries
    jmp .Lreport
