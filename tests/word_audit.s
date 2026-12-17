# Feed concrete candidates directly to replay. This exercises its
# rejection path even for inputs the projection should never suggest.
.include "src/kern.s"
.text
.global audit_test
.equ low,o_inputs
.equ zero_word,o_inputs+16
.equ sum_slot,o_code
.equ diff_slot,o_code+O_SIZE
.equ test_slot,o_code+2*O_SIZE
.equ result_slot,o_code+3*O_SIZE

.macro slot op,a,b=0,c=0
    mov qword ptr [r14+16],offset o_\op
    mov qword ptr [r14+24],offset \a
    mov qword ptr [r14+32],offset \b
    mov qword ptr [r14+40],offset \c
    add r14,O_SIZE
.endm

.macro pair
    mov r14d,offset o_code
    slot field_add,low,low             # wraps to zero
    slot field_sub,zero_word,low       # wraps to the signed minimum
.endm

.macro expect success,passes=2
    mov rax,r14
    sub rax,offset o_code
    xor edx,edx
    mov ecx,O_SIZE
    div rcx
    lea r11,[rax+1]
    imul rax,r11,\passes
    mov [o_work],rax
    call .Ltrial
    cmp eax,\success
    jne .Lfailed
.endm

.Ltrial:
    save
    mov [o_stack],rsp
    call .Lcandidate
    mov eax,1
    done
.Lcandidate:
    save
    mov ebx,2
    mov ebp,O_REQUIRE
    jmp .Lw_replay

audit_test:
    mov rax,0x8000000000000000
    mov [o_choices],rax
    mov [o_literals],rax
    not rax
    mov [o_literals+24],rax
    # Every assertion below is true under unchecked wrapping.
    pair
    slot eq,sum_slot,zero_word
    slot assert,test_slot
    expect 0
    pair
    slot eq,low,diff_slot
    slot assert,test_slot
    expect 0
    pair
    slot fits,sum_slot
    slot assert,test_slot
    expect 0
    pair
    slot eq,sum_slot,zero_word
    slot select,test_slot,o_true,o_true
    slot assert,result_slot
    expect 0
    pair
    slot select,o_true,sum_slot,zero_word
    slot eq,test_slot,zero_word
    slot assert,result_slot
    expect 0
    pair
    slot select,o_false,low,diff_slot
    slot eq,test_slot,low
    slot assert,result_slot
    expect 0
    pair
    slot select,o_true,low,diff_slot
    slot eq,test_slot,low
    slot assert,result_slot
    expect 1
    expect 0,1
    # A second use of a discarded operand still matters.
    slot eq,diff_slot,low
    slot assert,o_code+5*O_SIZE
    expect 0
    pair
    slot eq,sum_slot,zero_word
    slot or,o_true,test_slot
    slot assert,result_slot
    expect 1
    pair
    slot eq,sum_slot,zero_word
    slot implies,o_false,test_slot
    slot assert,result_slot
    expect 1
    pair
    slot eq,sum_slot,zero_word
    slot and,o_false,test_slot
    slot not,result_slot
    slot assert,o_code+4*O_SIZE
    expect 1
    pair
    slot eq,sum_slot,zero_word
    slot and,o_true,test_slot
    slot assert,result_slot
    expect 0
    pair
    slot bnot,sum_slot
    slot band,zero_word,test_slot
    slot eq,result_slot,zero_word
    slot assert,o_code+4*O_SIZE
    expect 0
    pair
    slot field_sub,low,low
    slot field_add,test_slot,low
    slot eq,result_slot,low
    slot assert,o_code+4*O_SIZE
    expect 1
    xor edi,edi
    jmp .Lexit_audit
.Lfailed:
    mov edi,1
.Lexit_audit:
    mov eax,60
    syscall
