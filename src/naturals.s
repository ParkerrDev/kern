# Nat and seq share a namespace, proof kernel and resource budget.
# A seq block requires explicit parameter sorts. The declaration's
# result sort is inferred from its first expression.
str rec_word, "v_rec"
str succ_word, "v_succ"
str prev_word, "v_prev"
str by_word, "v_by"
str using_word, "v_using"
.bss
nat_params: .skip N_ARITY*8
nat_seen: .quad 0
nat_step: .quad 0
.text
nat_block:
    cmp qword ptr [laws_only],0
    jne bad_decl
    cmp qword ptr [mode],2
    je .Lnat_dump
    call next
    want 123
1:  call nat_declaration
    cmp qword ptr [tok],125
    jne 1b
    jmp next
.Lnat_dump:
    cmp qword ptr [seq_mode],0
    je 1f
    error "E29 sequence induction has no SMT export, use check"
1:  error "E29 natural induction has no SMT export, use check"

# Test a contextual keyword in RSI. A non-identifier always differs.
nat_word:
    cmp qword ptr [tok],ID
    jne 1f
    mov rdi,[lexeme]
    jmp streq
1:  ret
nat_reserved:
    cmp qword ptr [seq_mode],0
    je 1f
    call seq_reserved
    cmp qword ptr [seq_zip],0
    je 1f
    mov rdi,r12
    mov esi,offset seq_peer
    call streq
    je shadow
1:
    mov rdi,r12
    mov esi,offset succ_word
    call streq
    je shadow
    mov rdi,r12
    mov esi,offset prev_word
    call streq
    je shadow
    ret

# Return the zero-based slot of a parameter in RAX, or the arity.
nat_lookup:
    mov r8,[current]
    mov r9,rdi
    xor ecx,ecx
1:  cmp rcx,[r8+F_COUNT]
    jae 2f
    mov rdi,r9
    mov rsi,[nat_params+rcx*8]
    call streq
    je 2f
    inc rcx
    jmp 1b
2:  mov rax,rcx
    ret

nat_parameters:
    save
    mov rbx,[current]
    mov qword ptr [nat_seen],0
    want 40
    cmp qword ptr [tok],41
    je 2f
1:  call name
    mov r12,rax
    call nat_reserved
    mov rdi,r12
    mov rsi,[rbx]
    call streq
    je shadow
    mov rdi,r12
    call find_function
    test rax,rax
    jnz shadow
    mov rdi,r12
    call nat_lookup
    cmp rax,[rbx+F_COUNT]
    jne shadow
    cmp rax,N_ARITY
    jae nat_limit
    mov [nat_params+rax*8],r12
    mov r14,rax
    mov eax,5
    cmp qword ptr [seq_mode],0
    je 3f
    call seq_sort
3:  mov [rbx+F_TYPES+r14*8],rax
    inc qword ptr [rbx+F_COUNT]
    cmp qword ptr [tok],44
    jne 2f
    call next
    jmp 1b
2:  want 41
    done

# RDI is an earlier declaration or the unary successor constructor.
nat_arguments:
    save
    mov rbx,rdi
    mov r12d,1
    cmp rbx,N_SUCC
    je 1f
    mov r12,[rbx+F_COUNT]
1:  want 40
    sub rsp,N_ENV
    xor r13d,r13d
    cmp qword ptr [tok],41
    je 3f
2:  cmp r13,r12
    jae arity
    call nat_term
    mov ecx,5
    cmp rbx,N_SUCC
    je 4f
    mov rcx,[rbx+F_TYPES+r13*8]
4:  cmp rdx,rcx
    jne seq_mismatch
    mov [rsp+r13*8],rax
    inc r13
    cmp qword ptr [tok],44
    jne 3f
    call next
    jmp 2b
3:  cmp r13,r12
    jne arity
    want 41
    mov rdi,rbx
    mov rsi,rsp
    mov rdx,r13
    call nat_intern
    add rsp,N_ENV
    mov edx,5
    cmp rbx,N_SUCC
    je 4f
    mov rdx,[rbx+F_SORT]
4:  done

nat_term:
    cmp qword ptr [seq_mode],0
    jne seq_or
nat_atom:
    save
    call nat_enter
    cmp qword ptr [tok],NUM
    je .Lnat_literal
    cmp qword ptr [seq_mode],0
    je .Lnat_name
    cmp qword ptr [tok],40
    je .Lnat_group
    cmp qword ptr [tok],33
    je .Lnat_not
    cmp qword ptr [tok],TRUE
    je .Lnat_bool
    cmp qword ptr [tok],FALSE
    je .Lnat_bool
    cmp qword ptr [tok],LEN_FN
    jne 3f
    call seq_length_term
    jmp .Lnat_done
3:  mov esi,offset seq_nil
    call nat_word
    jne 3f
    call next
    call seq_empty
    jmp .Lnat_done
3:  mov esi,offset seq_cons
    call nat_word
    jne 3f
    call next
    call seq_prepend
    jmp .Lnat_done
3:  mov esi,offset seq_head
    call nat_word
    jne 3f
    cmp qword ptr [seq_head_sort],0
    je missing
    mov qword ptr [seq_head_used],1
    call next
    mov edi,N_HEAD
    mov rbp,[seq_head_sort]
    jmp .Lnat_atom
3:  cmp qword ptr [seq_zip],0
    je .Lnat_name
    mov esi,offset seq_peer
    call nat_word
    jne .Lnat_name
    cmp qword ptr [nat_step],1
    jne missing
    mov rbp,[current]
    mov rbp,[rbp+F_TYPES+8]
    cmp rbp,5
    je missing
    sub rbp,S_LIST-S_ITEM
    call next
    mov edi,N_PEER
    jmp .Lnat_atom
.Lnat_group:
    call next
    call nat_term
    push rax
    push rdx
    want 41
    pop rdx
    pop rax
    jmp .Lnat_done
.Lnat_not:
    call next
    call nat_atom
    cmp rdx,S_BOOL
    jne seq_mismatch
    push rax
    mov edi,N_NOT
    mov rsi,rsp
    mov edx,1
    call nat_intern
    pop rcx
    mov edx,S_BOOL
    jmp .Lnat_done
.Lnat_bool:
    mov ebp,N_FALSE
    cmp qword ptr [tok],TRUE
    sete al
    movzx eax,al
    add ebp,eax
    call next
    mov edi,ebp
    mov ebp,S_BOOL
    jmp .Lnat_atom
.Lnat_name:
    call name
    mov r12,rax
    mov rdi,rax
    mov esi,offset prev_word
    call streq
    jne 1f
    cmp qword ptr [nat_step],1
    jne missing
    mov edi,N_PREV
    mov rbp,[current]
    mov rbp,[rbp+F_SORT]
    jmp .Lnat_atom
1:  mov rdi,r12
    mov esi,offset succ_word
    call streq
    mov edi,N_SUCC
    je .Lnat_call
    mov rdi,r12
    call nat_lookup
    cmp rax,[r8+F_COUNT]
    jae 2f
    bts [nat_seen],rax
    mov rbp,[r8+F_TYPES+rax*8]
    lea rdi,[rax+1]
.Lnat_atom:
    call nat_leaf
    mov rdx,rbp
    cmp rbp,S_FUN
    jb .Lnat_done
    cmp qword ptr [tok],40
    jne .Lnat_done
    call seq_image
    jmp .Lnat_done
2:  mov rdi,r12
    call find_function
    test rax,rax
    jz missing
    cmp qword ptr [rax+F_NAT],N_DEF
    je 3f
    cmp qword ptr [rax+F_NAT],N_REC
    jne missing
3:  mov rcx,[seq_mode]
    cmp [rax+F_SEQ],rcx
    ja missing
    mov rdi,rax
.Lnat_call:
    call nat_arguments
    jmp .Lnat_done
.Lnat_literal:
    mov rdi,[lexeme]
    xor r12d,r12d
1:  movzx eax,byte ptr [rdi]
    imul r12d,r12d,10
    lea r12d,[r12+rax-48]
    cmp r12d,255
    ja nat_limit
    inc rdi
    cmp byte ptr [rdi],0
    jne 1b
    call next
    mov edi,N_ZERO
    call nat_leaf
2:  mov edx,5
    test r12d,r12d
    jz .Lnat_done
    dec r12d
    call nat_successor
    jmp 2b
.Lnat_done:
    dec qword ptr [nat_depth]
    done

nat_law:
    save
    mov rbx,[current]
    want K_EQ
    call nat_term
    cmp rdx,[rbx+F_SORT]
    jne seq_mismatch
    mov [rbx+F_RIGHT],rax
    mov qword ptr [seq_step_hints],0
    mov qword ptr [nat_count],0
    mov qword ptr [nat_axis],-1
    mov qword ptr [seq_splits],0
    mov esi,offset by_word
    call nat_word
    jne .Lnat_cases
    call next
    call name
    mov rdi,rax
    call nat_lookup
    cmp rax,[rbx+F_COUNT]
    jae missing
    bt [nat_seen],rax
    jnc .Lnat_unused
    mov [nat_axis],rax
    cmp qword ptr [seq_mode],0
    je 1f
    mov rax,[rbx+F_TYPES+rax*8]
    call seq_bind_head
    cmp qword ptr [tok],44
    jne 1f
    jmp .Lnat_split
.Lnat_cases:
    cmp qword ptr [seq_mode],0
    je 1f
    mov esi,offset seq_cases
    call nat_word
    jne 1f
.Lnat_split:
    call seq_split_axes
1:  mov esi,offset using_word
    call nat_word
    jne 3f
    push [nat_seen]               # Hints cannot hide an unused parameter.
    xor r13d,r13d
2:  call next
    cmp r13,N_HINTS
    jae nat_limit
    call name
    mov rdi,rax
    call find_function
    test rax,rax
    jz missing
    cmp qword ptr [rax+F_NAT],N_LAW
    jne missing
    mov rcx,[seq_mode]
    cmp [rax+F_SEQ],rcx
    ja missing
    mov qword ptr [seq_head_used],0
    mov rdi,rax
    call nat_arguments
    cmp qword ptr [seq_head_used],0
    je 4f
    # No element exists in the empty case. A head instance is step-only.
    bts [seq_step_hints],r13
4:  mov [nat_hints+r13*8],rax
    inc r13
    cmp qword ptr [tok],44
    je 2b
    mov [nat_count],r13
    pop [nat_seen]
3:  mov qword ptr [seq_head_sort],0
    push [here]
    mov rax,[nat_line]
    mov [here],rax
    xor edi,edi
    cmp qword ptr [nat_axis],-1
    je 4f
    mov edi,1
    call seq_cases_all
    mov edi,2
4:  call seq_cases_all
    pop [here]
    done

nat_declaration:
    save
    mov rbx,[current]
    call declaration_room
    mov rax,[here]
    mov [nat_line],rax
    mov qword ptr [rbx+F_KIND],DEF
    mov qword ptr [seq_zip],0
    mov r13d,N_DEF
    cmp qword ptr [tok],DEF
    je 1f
    mov r13d,N_REC
    mov esi,offset rec_word
    call nat_word
    je 1f
    cmp qword ptr [seq_mode],0
    je 2f
    mov esi,offset seq_zip_word
    call nat_word
    jne 2f
    mov qword ptr [seq_zip],1
    jmp 1f
2:
    cmp qword ptr [tok],LAW
    jne bad_decl
    mov r13d,N_LAW
    mov qword ptr [rbx+F_KIND],LAW
    mov qword ptr [rbx+F_RET],1
1:  mov [rbx+F_NAT],r13
    mov rax,[seq_mode]
    mov [rbx+F_SEQ],rax
    call next
    call name
    mov r12,rax
    call nat_reserved
    mov rdi,r12
    mov esi,offset main_name
    call streq
    je bad_main
    mov rdi,r12
    prepare_name f_root,rbx,F_INDEX
    mov [rbx],r12
    call nat_parameters
    want 61
    call nat_term
    mov [rbx+F_LEFT],rax
    mov [rbx+F_SORT],rdx
    cmp r13,N_DEF
    je .Lnat_ready
    cmp r13,N_LAW
    jne 2f
    call nat_law
    jmp .Lnat_ready
2:  cmp qword ptr [rbx+F_COUNT],0
    je arity
    or qword ptr [nat_seen],1
    cmp qword ptr [seq_mode],0
    je 3f
    mov rax,[rbx+F_TYPES]
    call seq_bind_head
    cmp qword ptr [seq_zip],0
    je 3f
    call seq_zip_stop
3:  want 124
    mov qword ptr [nat_step],1
    call nat_term
    mov qword ptr [nat_step],0
    mov qword ptr [seq_head_sort],0
    cmp rdx,[rbx+F_SORT]
    jne seq_mismatch
    mov [rbx+F_RIGHT],rax
.Lnat_ready:
    mov rcx,[rbx+F_COUNT]
    mov eax,1
    shl eax,cl
    dec eax
    cmp rax,[nat_seen]
    jne .Lnat_unused
    call symbol_function
    call nat_symbols
    # Proof descriptors include the sort and both recursion fields.
    lea rax,[rbx+F_STOP+8]
    call publish_function
    cmp qword ptr [tok],59
    jne 1f
    call next
1:  done
.Lnat_unused:
    mov rax,[nat_line]
    mov [here],rax
    error "E16 unused proof parameter"

nat_symbols:
    cmp qword ptr [symbols_base],0
    je 2f
    save
    mov r13,rbx
    xor r14d,r14d
1:  cmp r14,[r13+F_COUNT]
    jae 3f
    lea rbx,[nat_params+r14*8]
    call symbol_begin
    mov rax,[r13]
    mov [r12+S_OWNER],rax
    mov qword ptr [r12+S_KIND],offset sym_param
    mov rdi,[r13+F_TYPES+r14*8]
    call seq_spelling
    mov [r12+S_TYPE],rax
    inc r14
    jmp 1b
3:  done
2:  ret
