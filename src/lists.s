# Both names share the function namespace. Their descriptors store the
# element count. A read descriptor also owns the words and fixup chain.
str list_name, "v_list"
str list_suffix, "_count"
str list_smt, "A"
str list_signature, " () (Array Int Int) "
str list_parameter, " ((v_index Int)) Int "
str list_choice, "(ite (= v_index "
str list_apply, "(A"
str sym_list, "list"
.bss
.balign 8
# The largest mesh has 4*128-4 triangles. Ordinary lists and
# queryable tables retain their 256 row limit.
list_terms: .skip 508*8
used_lists: .quad 0
.equ LIST_LINK,F_NAMES
.equ LIST_FIXUP,F_CODE
.text
list_declaration:
    save
    cmp qword ptr [laws_only],0
    jne bad_decl
    call next
    call name
    mov r13,rax
    mov rdi,rax
    mov esi,offset main_name
    call streq
    je bad_main
    mov r9,r13
    call name_length
    cmp edx,1020                 # v_ + name + _count must fit a token
    ja large
    cat r15,r13,list_suffix
    mov rax,[heap]
    mov [decl_heap],rax
    call begin_list
    want 123
    mov qword ptr [ghost],1
    xor r12d,r12d
.Llist_element:
    cmp r12d,256
    jae large
    cmp qword ptr [tok],STRING
    je .Llist_text
    call list_number
    call list_store
    inc r12
    jmp .Llist_more
.Llist_text:
    # Quote a run of byte values. The literal reader is also used by
    # decimal elements so proofs and both CPUs see the same list.
    call list_separator
    mov r14,[lexeme]
    cmp byte ptr [r14],0
    je list_syntax
1:  cmp r12d,256
    jae large
    movzx eax,byte ptr [r14]
    call literal_value
    call list_store
    inc r12
    inc r14
    cmp byte ptr [r14],0
    jne 1b
    call next
.Llist_more:
    cmp qword ptr [tok],125
    jne .Llist_element
    call next
    mov [rbx+F_COUNT],r12
    call list_definition
    cmp qword ptr [symbols_base],0
    je 3f
    call symbol_begin
    mov qword ptr [r12+S_KIND],offset sym_list
    mov rax,[rbx+F_COUNT]
    mov [r12+S_COUNT],rax
    mov r12,rax
3:  lea rax,[rbx+F_TYPES+r12*8]
    call publish_function
    call publish_count
finish_data:
    call release_terms
    cmp qword ptr [tok],59
    jne 4f
    call next
4:  done
# r13 names a list, r15 names its count and r12 is the current index.
begin_list:
    mov rbx,[current]
    call declaration_room
    mov [rbx],r13
    mov qword ptr [rbx+F_KIND],LIST_READ
    mov rdi,r13
    prepare_name f_root,rbx,F_INDEX
    ret
list_number:
    xor edi,edi
    cmp qword ptr [tok],45
    jne 1f
    mov rax,[cursor]
    movzx ecx,byte ptr [rax]
    sub ecx,49
    cmp ecx,8
    ja list_syntax
    call next
    mov edi,1
1:  cmp qword ptr [tok],NUM
    jne list_syntax
    mov rax,[lexeme]
    cmp byte ptr [rax],48
    jne 2f
    cmp byte ptr [rax+1],0
    jne list_syntax
2:  call list_separator
    jmp number
list_separator:
    mov rax,[cursor]
    cmp byte ptr [rax],32
    jbe 1f
    cmp byte ptr [rax],'}'
    je 1f
    cmp byte ptr [rax],'#'
    je 1f
    cmp word ptr [rax],0x2f2f
    je 1f
    jmp list_syntax
1:  ret
list_store:
    mov rdx,[rax]
    mov [list_terms+r12*8],rdx
    lea rdi,[rbx+F_TYPES+r12*8]
    cmp rdi,offset funcs+F_STORAGE-8
    ja large
    mov rdx,[rax+LO]
    mov [rdi],rdx
    ret
publish_count:
    mov rbx,[current]
    call declaration_room
    mov [rbx],r15
    mov qword ptr [rbx+F_KIND],LIST_COUNT
    mov [rbx+F_COUNT],r12
    mov rdi,r15
    prepare_name f_root,rbx,F_INDEX
    lea rax,[rbx+F_TYPES]
    jmp publish_function

list_syntax:
    error "E02 expected a space-separated signed integer"

# Stream nested stores once. Building a new string for every prefix
# would make transcript generation quadratic in the number of elements.
list_definition:
    # Small tables fit the native order checker's literal budget. Use the
    # same equality chain for local checking, SMT export and solver replay.
    cmp r12,O_LITS-2
    ja .Llist_array
    smt define_,list_smt,r13,list_parameter
    test r12,r12
    jnz 1f
    # An empty projection has no valid index, including in ghost code.
    smt s_zero,end1
    ret
1:  xor r14d,r14d
1:  mov rdi,r14
    call decimal
    mov r8,rdi
    mov r9,[list_terms+r14*8]
    smt list_choice,r8,end_space,r9,space
    inc r14
    cmp r14,r12
    jb 1b
    smt s_zero
2:  smt shut
    dec r14
    jnz 2b
    smt end1
    ret
.Llist_array:
    smt define_,list_smt,r13,list_signature
    mov r14,r12
1:  smt store_
    dec r14
    jnz 1b
    smt const_array
2:  mov rdi,r14
    call decimal
    mov r8,rdi
    mov r9,[list_terms+r14*8]
    smt space,r8,space,r9,shut
    inc r14
    cmp r14,r12
    jb 2b
    smt end1
    ret

# Locals retain precedence in len(a) and a[i]. The function forms
# a_count() and a(i) always resolve in the declaration namespace.
find_collection:
    mov rdi,r9
    call find_function
    test rax,rax
    jz missing
    mov rbx,rax
    ret
list_length:
    call find_collection
    cmp qword ptr [rbx+F_KIND],TABLE_KIND
    je 1f
    cmp qword ptr [rbx+F_KIND],LIST_READ
    jne missing
1:
    want 41
    mov r12,[rbx+F_COUNT]
    jmp known_length
list_subscript:
    cmp qword ptr [tok],91
    jne missing
    call find_collection
    cmp qword ptr [rbx+F_KIND],LIST_READ
    jne missing
    mov ebp,93
    jmp .Llist_index
list_count:
    call next
    cmp qword ptr [tok],41
    jne arity
    call next
    mov r12,[rbx+F_COUNT]
    jmp known_length
list_read:
    mov ebp,41
.Llist_index:
    mov r13,[rbx]
    mov r15,rbx
    mov rbx,[rbx+F_COUNT]
    call next
    cmp qword ptr [tok],41
    je arity
    inc qword ptr [nesting]
    call expr
    dec qword ptr [nesting]
    call is_int
    mov r14,rax
    cmp qword ptr [tok],44
    je arity
    mov edi,ebp
    call expect
    call check_index
    xor ebp,ebp
    cmp qword ptr [ghost],0
    jne .Llist_value
    cmp qword ptr [r14+KNOWN],0
    je .Llist_dynamic
    mov rax,[r14+LO]
    cmp rax,[r14+HI]
    jne .Llist_dynamic
    cmp rax,rbx
    jae .Llist_dynamic
    # Keep evaluation of the index, including any monitored reads.
    mov rax,[r15+F_TYPES+rax*8]
    mov r12,rax
    mov ebp,1
    web drop
    call literal
    jmp .Llist_value
.Llist_dynamic:
    cmp qword ptr [wasm_target],0
    je .Lnative_read
    web list
    jmp .Llist_value
.Lnative_read:
    call list_load
    jmp .Llist_value

# r15 is the list descriptor. Pure callers have proved the index
# bounds. Task callers emit a runtime guard before entering this path.
list_load:
    cmp qword ptr [r15+LIST_FIXUP],0
    jne 1f
    mov rax,[used_lists]
    mov [r15+LIST_LINK],rax
    mov [used_lists],r15
1:  cmp qword ptr [arm_target],0
    jne 2f
    emit 0x48,0x8d,0x0d          # lea rcx,[rip+disp32]
2:  mov rax,[r15+LIST_FIXUP]
    mov rdi,[code_end]
    mov [r15+LIST_FIXUP],rdi
    call imm32
    cmp qword ptr [arm_target],0
    jne 3f
    emit 0x48,0x8b,0x04,0xc1     # mov rax,[rcx+rax*8]
    ret
3:  xor eax,eax
    call imm32
    arm INDEX
    ret
.Llist_value:
    mov r9,[r14]
    cmp rbx,O_LITS-2
    ja 1f
    cat rax,list_apply,r13,space,r9,shut
    jmp 2f
1:  cat rax,select_,list_smt,r13,space,r9,shut
2:  call integer
    test ebp,ebp
    jz 1f
    mov [rax+KNOWN],rbp
    mov [rax+LO],r12
    mov [rax+HI],r12
1:
    done

# Append each dynamically indexed table once, after executable bodies
# and before sealing the image. Ghost and literal reads need no table.
finish_lists:
    save
    mov rbx,[used_lists]
.Lnext_table:
    test rbx,rbx
    jz .Ltables_done
    mov r12,[code_end]
    add r12,7
    and r12,-8
    mov [code_end],r12
    lea rsi,[rbx+F_TYPES]
    mov rcx,[rbx+F_COUNT]
    shl rcx,3
    call append_code
    mov rdi,[rbx+LIST_FIXUP]
.Lfix_table:
    mov edx,[rdi]
    mov rax,r12
    sub rax,rdi
    cmp qword ptr [arm_target],0
    jne 1f
    sub eax,4
    mov [rdi],eax
    jmp 2f
1:  # Both positions are word aligned. Split the byte distance into
    # ADR's low 12 bits and ADD's shifted 12 bits, independent of load base.
    mov ecx,eax
    and ecx,4095
    shl ecx,3
    or ecx,0x10000002           # adr x2,.+lo
    mov [rdi],ecx
    shr eax,12
    shl eax,10
    or eax,0x91400042           # add x2,x2,#hi,lsl #12
    mov [rdi+4],eax
2:  mov edi,edx
    test edi,edi
    jnz .Lfix_table
    mov rbx,[rbx+LIST_LINK]
    jmp .Lnext_table
.Ltables_done:
    done
