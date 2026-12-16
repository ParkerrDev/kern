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
# Two-way cache of immutable 16-word blocks. Each compiler
# process owns its declarations. Session requests fork fresh children.
# Like the name index, keys use static addresses in the low 32 bits.
.equ LIST_WAY,32*24
list_blocks: .skip 2*LIST_WAY
.equ LIST_LINK,F_NAMES
.equ LIST_FIXUP,F_CODE
# LIST_READ owns two triples of otherwise unused function fields.
# Each stores a 32-bit slice key, a 32-bit tag and two signed words.
.equ LIST_RECENT,F_ARGS           # F_ARGS, F_SIG, F_ENS
.equ LIST_PRIOR,F_NAT            # F_NAT, F_LEFT, F_RIGHT
.text
.pushsection .rodata
list_keep: .byte 255-NO_MINUS_ONE,255-NO_ZERO,255-NO_ONE
.popsection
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
    mov dword ptr [rbx+LIST_RECENT],0
    mov dword ptr [rbx+LIST_PRIOR],0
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
    jnz .Llist_constant
    # check_index has already proved the read. Never use a value
    # bound to justify its own index, or inspect an empty projection.
    cmp qword ptr [ghost],0
    jne .Llist_done
    test rbx,rbx
    jz .Llist_done
    xor ecx,ecx
    lea rdx,[rbx-1]
    ordinary_range r14,esi
    jne .Llist_span
    mov r8,[r14+LO]
    mov r9,[r14+HI]
    cmp r8,r9
    ja .Llist_span
    cmp r9,rbx
    jae .Llist_span
    mov rcx,r8
    mov rdx,r9
.Llist_span:
    # The high endpoint plus one is nonzero and fits in 16 bits.
    # Keep the two most recently scanned ranges. Hits do not rotate.
    lea r10d,[rdx+1]
    shl r10d,16
    or r10d,ecx
    lea r11,[r15+LIST_RECENT]
    cmp [r11],r10d
    je .Llist_hit
    lea r11,[r15+LIST_PRIOR]
    cmp [r11],r10d
    jne .Llist_scan
.Llist_hit:
    mov esi,[r11+4]
    mov r8,[r11+8]
    mov r9,[r11+16]
    jmp .Llist_bounds
.Llist_scan:
    # Scan the closed interval of possible rows. A solver-only index
    # uses the full column. Each immutable list holds at most 508 words.
    mov r8,[r15+F_TYPES+rcx*8]
    mov r9,r8
    mov esi,1+NO_ZERO+NO_UNITS
    # Keep the common first two scans and short reads on the linear path.
    cmp dword ptr [r11],0
    je .Llist_linear
    lea rdi,[rcx+31]
    cmp rdi,rdx
    ja .Llist_linear
    mov rbp,rdx
    test cl,15
    jz .Llist_block
    mov rdx,rcx
    or edx,15
    call list_scan_words
.Llist_block:
    # RCX is aligned in rows. Reuse a block only if all 16 values are
    # in this slice and the immutable first word has the same address.
    lea rdx,[rcx+15]
    cmp rdx,rbp
    ja .Llist_tail
    lea r13,[r15+F_TYPES+rcx*8]
    mov ebx,r13d
    shr ebx,7
    and ebx,31
    lea ebx,[rbx+rbx*2]
    lea rbx,[list_blocks+rbx*8]
    cmp [rbx],r13d
    je .Llist_block_hit
    cmp [rbx+LIST_WAY],r13d
    jne .Llist_block_miss
    add rbx,LIST_WAY
    jmp .Llist_block_hit
.Llist_block_miss:
    # Retain the last two fills in each set. Each key and both signed
    # bounds move together. A hit never changes the replacement order.
    .irp field,0,8,16
        mov rdi,[rbx+\field]
        mov [rbx+LIST_WAY+\field],rdi
    .endr
    # Fill a missing block independently of the running result.
    push r8
    push r9
    push rsi
    mov r8,[r13]
    mov r9,r8
    mov esi,1+NO_ZERO+NO_UNITS
    call list_scan_words
    mov [rbx],r13d
    mov [rbx+4],esi
    mov [rbx+8],r8
    mov [rbx+16],r9
    pop rsi
    pop r9
    pop r8
    jmp .Llist_merge
.Llist_block_hit:
    add ecx,16
.Llist_merge:
    and esi,[rbx+4]
    cmp r8,[rbx+8]
    cmovg r8,[rbx+8]
    cmp r9,[rbx+16]
    cmovl r9,[rbx+16]
    jmp .Llist_block
.Llist_tail:
    mov rdx,rbp
    cmp rcx,rdx
    ja .Llist_scanned
.Llist_linear:
    call list_scan_words
    jmp .Llist_scanned

# Extend R8, R9 and ESI over RCX through RDX. RCX exits one past RDX.
list_scan_words:
.Llist_word:
    mov rdi,[r15+F_TYPES+rcx*8]
    cmp rdi,r8
    cmovl r8,rdi
    cmp rdi,r9
    cmovg r9,rdi
    # Unsigned v+1 is in 0..2 exactly for -1, 0 and 1.
    inc rdi
    cmp rdi,2
    ja .Llist_next
    and sil,[list_keep+rdi]
.Llist_next:
    inc rcx
    cmp rcx,rdx
    jbe .Llist_word
    ret
.Llist_scanned:
    # A miss leaves R11 pointing at the older entry. An unused entry
    # has a zero key and cannot match a nonempty range.
    lea rdi,[r15+LIST_RECENT]
    mov rdx,[rdi]
    mov [r11],rdx
    mov rdx,[rdi+8]
    mov [r11+8],rdx
    mov rdx,[rdi+16]
    mov [r11+16],rdx
    mov r11,rdi
    mov [r11],r10d
    mov [r11+4],esi
    mov [r11+8],r8
    mov [r11+16],r9
.Llist_bounds:
    mov [rax+KNOWN],rsi
    mov [rax+LO],r8
    mov [rax+HI],r9
    jmp .Llist_done
.Llist_constant:
    mov [rax+KNOWN],rbp
    mov [rax+LO],r12
    mov [rax+HI],r12
.Llist_done:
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
