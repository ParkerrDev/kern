# A query only sees published integer columns. Discard the filter mask,
# group state and sort permutation before parsing the next declaration.
str query_name, "v_query"
str sym_query, "query"
str q_count, "v_count"
str q_sum, "v_sum"
str q_min, "v_min"
str q_max, "v_max"
.equ Q_COUNT,1
.equ Q_SUM,2
.equ Q_MIN,3
.equ Q_MAX,4
.section .rodata
q_operators: .quad q_count,q_sum,q_min,q_max
.bss
.balign 8
q_source: .quad 0
q_start: .quad 0
q_groups: .quad 0
q_keys: .quad 0
q_sorts: .quad 0
q_fields: .skip TABLE_COLS*8
q_operations: .skip TABLE_COLS*8
q_sort_cols: .skip TABLE_COLS*8
q_desc: .skip TABLE_COLS*8
q_keep: .skip TABLE_ROWS
q_order: .skip TABLE_ROWS*8
.text
query_declaration:
    save
    call table_start
    mov qword ptr [table_symbol],offset sym_query
    mov rax,[cursor]
    mov [q_start],rax
    want 123
    call q_separator
    call table_identifier
    mov rdi,rax
    call find_function
    test rax,rax
    jz missing
    cmp qword ptr [rax+F_KIND],TABLE_KIND
    jne missing
    mov [q_source],rax
    mov rcx,[rax+F_COUNT]
    mov edi,offset q_keep
    mov al,1
    rep stosb
    xor ebp,ebp
.Lq_filter:
    cmp qword ptr [tok],'?'
    jne .Lq_fields
    inc rbp
    cmp rbp,16
    ja large
    call q_filter
    jmp .Lq_filter
.Lq_fields:
    mov qword ptr [q_groups],0
    mov qword ptr [q_keys],0
    xor r14d,r14d
    cmp qword ptr [tok],'*'
    jne .Lq_named
    call q_separator
    call next
    mov rbp,[q_source]
1:  mov rax,r14
    shl rax,4
    add rax,rbp
    mov rdx,[rax+F_TYPES+8]
    mov rax,[rax+F_TYPES]
    mov [q_fields+r14*8],rdx
    mov qword ptr [q_operations+r14*8],0
    call table_label
    inc r14
    cmp r14,[rbp+TABLE_WIDTH]
    jb 1b
    jmp .Lq_order
.Lq_named:
    cmp qword ptr [tok],'}'
    je .Lq_order
    cmp qword ptr [tok],'+'
    je .Lq_order
    cmp qword ptr [tok],'-'
    je .Lq_order
    cmp r14,TABLE_COLS
    jae large
    call q_field
    call table_label
    inc r14
    jmp .Lq_named
.Lq_order:
    test r14,r14
    jz q_syntax
    mov [table_width],r14
    call q_ordering
    mov rax,[cursor]
    sub rax,[q_start]
    cmp rax,8193
    ja large
    mov rax,[heap]
    mov [decl_heap],rax
    want 125
    call q_project
    call q_sort
    call q_materialize
    jmp table_publish

# Check token boundaries before consuming a word. A filter, an
# aggregate or a signed sort key is one word in the forms reader.
q_separator:
    mov rax,[cursor]
    cmp byte ptr [rax],32
    jbe 1f
    cmp byte ptr [rax],'}'
    jne q_syntax
1:  ret
q_join:
    mov rax,[cursor]
    cmp byte ptr [rax],32
    jbe q_syntax
    cmp byte ptr [rax],'#'
    je q_syntax
    cmp byte ptr [rax],'/'
    je q_syntax
    ret

# Resolve a validated label in rax to a list descriptor.
q_column:
    mov r10,rax
    mov rdx,[q_source]
    mov rcx,[rdx+TABLE_WIDTH]
    add rdx,F_TYPES
1:  mov rdi,r10
    mov rsi,[rdx]
    call streq
    je 2f
    add rdx,16
    dec rcx
    jnz 1b
    jmp missing
2:  mov rax,[rdx+8]
    ret

.macro q_test op,cond
    cmp rbp,\op
    jne 1f
    cmp rax,rdx
    set\cond al
    jmp .Lq_keep
1:
.endm
q_filter:
    save
    call q_join
    call next
    call q_join
    call table_identifier
    call q_column
    mov rbx,rax
    mov rbp,[tok]
    .irp op,61,K_NE,60,K_LE,62,K_GE
        cmp rbp,\op
        je 1f
    .endr
    jmp q_syntax
1:  call q_join
    call next
    call list_number
    mov rdx,[rax+LO]
    xor ecx,ecx
.Lq_compare:
    cmp rcx,[rbx+F_COUNT]
    jae .Lq_filtered
    mov rax,[rbx+F_TYPES+rcx*8]
    q_test 61,e
    q_test K_NE,ne
    q_test 60,l
    q_test K_LE,le
    q_test 62,g
    cmp rax,rdx
    setge al
.Lq_keep:
    and [q_keep+rcx],al
    inc rcx
    jmp .Lq_compare
.Lq_filtered:
    done

q_field:
    save
    mov rax,[cursor]
    cmp byte ptr [rax],'('
    je .Lq_aggregate
    call q_separator
    call table_identifier
    mov rbp,rax
    call q_column
    mov [q_fields+r14*8],rax
    mov qword ptr [q_operations+r14*8],0
    inc qword ptr [q_keys]
    mov rax,rbp
    done
.Lq_aggregate:
    call table_identifier
    mov rbp,rax
    xor ebx,ebx
1:  mov rdi,rbp
    mov rsi,[q_operators+rbx*8]
    inc rbx
    call streq
    je 2f
    cmp ebx,Q_MAX
    jb 1b
    jmp q_syntax
2:  mov [q_operations+r14*8],rbx
    inc qword ptr [q_groups]
    call q_join
    want 40
    cmp qword ptr [tok],')'
    jne 3f
    cmp ebx,Q_COUNT
    jne q_syntax
    mov qword ptr [q_fields+r14*8],0
    jmp 4f
3:  call q_join
    call table_identifier
    mov r12,rax
    call q_column
    mov [q_fields+r14*8],rax
    add r12,2
    cat rbp,rbp,table_sep,r12
    mov r9,rbp
    call name_length
    cmp edx,66
    ja table_bad_name
4:  call q_separator
    want 41
    mov rax,rbp
    done

q_ordering:
    xor ebp,ebp
.Lq_key:
    cmp qword ptr [tok],'}'
    je .Lq_sorted
    cmp rbp,[table_width]
    jae q_syntax
    xor ebx,ebx
    cmp qword ptr [tok],'-'
    sete bl
    je 1f
    cmp qword ptr [tok],'+'
    jne q_syntax
1:  mov [q_desc+rbp*8],rbx
    call q_join
    call next
    call q_separator
    call table_identifier
    mov r10,rax
    xor ecx,ecx
2:  mov rdi,r10
    mov rsi,[table_labels+rcx*8]
    call streq
    je 3f
    inc rcx
    cmp rcx,[table_width]
    jb 2b
    jmp missing
3:  imul rcx,rcx,TABLE_ROWS
    xor edx,edx
4:  cmp rdx,rbp
    je 5f
    cmp [q_sort_cols+rdx*8],rcx
    je q_syntax
    inc rdx
    jmp 4b
5:  mov [q_sort_cols+rbp*8],rcx
    inc rbp
    jmp .Lq_key
.Lq_sorted:
    mov [q_sorts],rbp
    ret

# r12 counts output rows, r13 indexes the source, r14 the group.
# Only an aggregate coalesces equal keys. Retain first appearance order.
q_project:
    xor r12d,r12d
    xor r13d,r13d
    mov rbx,[q_source]
.Lq_row:
    cmp r13,[rbx+F_COUNT]
    jae .Lq_empty
    cmp byte ptr [q_keep+r13],0
    je .Lq_next
    mov r14,r12
    cmp qword ptr [q_groups],0
    je .Lq_update
    xor r14d,r14d
.Lq_find:
    cmp r14,r12
    je .Lq_update
    xor ecx,ecx
    mov rdi,r14
1:  cmp qword ptr [q_operations+rcx*8],0
    jne 2f
    mov rax,[q_fields+rcx*8]
    mov rax,[rax+F_TYPES+r13*8]
    cmp rax,[table_cells+rdi*8]
    jne 3f
2:  add rdi,TABLE_ROWS
    inc rcx
    cmp rcx,[table_width]
    jb 1b
    jmp .Lq_update
3:  inc r14
    jmp .Lq_find
.Lq_update:
    xor ecx,ecx
    mov rdi,r14
.Lq_apply:
    mov rdx,[q_operations+rcx*8]
    mov eax,1
    cmp edx,Q_COUNT
    je 1f
    mov rax,[q_fields+rcx*8]
    mov rax,[rax+F_TYPES+r13*8]
1:  cmp r14,r12
    je .Lq_write
    test edx,edx
    jz .Lq_write
    mov rsi,[table_cells+rdi*8]
    cmp edx,Q_MIN
    jae 2f
    add rax,rsi
    jo q_overflow
    jmp .Lq_write
2:  jne 3f
    cmp rax,rsi
    cmovg rax,rsi
    jmp .Lq_write
3:  cmp rax,rsi
    cmovl rax,rsi
.Lq_write:
    mov [table_cells+rdi*8],rax
    add rdi,TABLE_ROWS
    inc rcx
    cmp rcx,[table_width]
    jb .Lq_apply
    cmp r14,r12
    jne .Lq_next
    inc r12
.Lq_next:
    inc r13
    jmp .Lq_row
.Lq_empty:
    test r12,r12
    jnz 2f
    cmp qword ptr [q_keys],0
    jne 2f
    cmp qword ptr [q_groups],0
    je 2f
    xor ecx,ecx
    xor edi,edi
1:  cmp qword ptr [q_operations+rcx*8],Q_COUNT
    jne q_null
    mov qword ptr [table_cells+rdi*8],0
    add rdi,TABLE_ROWS
    inc rcx
    cmp rcx,[table_width]
    jb 1b
    inc r12
2:  ret

# Stable insertion sort of row indices. Equal keys stay in input order.
q_sort:
    xor r8d,r8d
.Lq_insert:
    cmp r8,r12
    jae .Lq_done
    mov r9,r8
.Lq_before:
    test r9,r9
    jz .Lq_place
    mov r10,[q_order+r9*8-8]
    xor ecx,ecx
1:  cmp rcx,[q_sorts]
    jae .Lq_place
    mov rdi,[q_sort_cols+rcx*8]
    lea rdi,[table_cells+rdi*8]
    mov rax,[rdi+r8*8]
    cmp rax,[rdi+r10*8]
    jne 2f
    inc rcx
    jmp 1b
2:  setl al
    cmp al,[q_desc+rcx*8]
    je .Lq_place
    mov [q_order+r9*8],r10
    dec r9
    jmp .Lq_before
.Lq_place:
    mov [q_order+r9*8],r8
    inc r8
    jmp .Lq_insert
.Lq_done:
    ret

# Copy one column through the list scratch space so sorting never
# overwrites an unread word. Publish the same terms used for literals.
q_materialize:
    test r12,r12
    jz 3f
    mov ebp,offset table_cells
    xor r14d,r14d
1:  xor r13d,r13d
2:  mov rax,[q_order+r13*8]
    mov rax,[rbp+rax*8]
    call literal_value
    mov [list_terms+r13*8],rax
    inc r13
    cmp r13,r12
    jb 2b
    mov rdi,rbp
    mov esi,offset list_terms
    mov rcx,r12
    rep movsq
    add rbp,TABLE_ROWS*8
    inc r14
    cmp r14,[table_width]
    jb 1b
3:  ret

q_syntax:
    error "E02 expected a table, filters, fields and optional unique sort keys"
q_overflow:
    error "E30 query sum exceeds i64"
q_null:
    error "E02 empty sum, min or max needs a nullable column"
