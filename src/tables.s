# Numeric rows are parsed in source order. Store pointers to their
# literal descriptors by column, so a caret shares both value and term.
str table_name, "v_table"
str table_sep, "_"
str rows_suffix, "_rows"
str sym_table, "table"
str sym_column, "column"
.equ TABLE_COLS,64
.equ TABLE_ROWS,256
.bss
.balign 8
table_owner: .quad 0
table_parent: .quad 0
table_symbol: .quad 0
table_width: .quad 0
table_rows_name: .quad 0
table_labels: .skip TABLE_COLS*8
table_lists: .skip TABLE_COLS*8
table_counts: .skip TABLE_COLS*8
table_cells: .skip TABLE_COLS*TABLE_ROWS*8
.text
# Keep column names and list descriptors in pairs after the table header.
# A later query uses these offsets even after local terms are released.
.equ TABLE_WIDTH,F_CODE
table_start:
    cmp qword ptr [laws_only],0
    jne bad_decl
    mov qword ptr [ghost],1
    call next
    call table_identifier
    mov r13,rax
    mov [table_owner],rax
    mov rdi,rax
    mov esi,offset main_name
    call streq
    je bad_main
    cat r15,r13,rows_suffix
    mov [table_rows_name],r15
    ret
table_declaration:
    save
    call table_start
    mov qword ptr [table_symbol],offset sym_table
    want 123
    mov rbp,[here]
    xor r14d,r14d
.Ltable_header:
    cmp r14,TABLE_COLS
    jae large
    call table_identifier
    call table_label
    inc r14
    cmp [here],rbp
    je .Ltable_header
    mov [table_width],r14
    mov rax,[heap]
    mov [decl_heap],rax
    xor r12d,r12d
.Ltable_row:
    cmp r12,TABLE_ROWS
    jae large
    inc rbp
    xor r14d,r14d
.Ltable_cell:
    cmp [here],rbp
    jne table_shape
    imul r15,r14,TABLE_ROWS
    add r15,r12
    cmp qword ptr [tok],94
    jne .Ltable_literal
    test r12,r12
    jz table_caret
    mov rax,[cursor]
    cmp byte ptr [rax],32
    jbe 1f
    cmp byte ptr [rax],125
    jne table_shape
1:  call next
    mov rax,[table_cells+r15*8-8]
    jmp .Ltable_save
.Ltable_literal:
    cmp qword ptr [tok],NUM
    je 1f
    cmp qword ptr [tok],45
    jne table_shape
1:  call list_number
.Ltable_save:
    mov [table_cells+r15*8],rax
    inc r14
    cmp r14,[table_width]
    jb .Ltable_cell
    inc r12
    cmp qword ptr [tok],125
    jne .Ltable_row
    call next
table_publish:
    mov rbx,[current]
    mov [table_parent],rbx
    call declaration_room
    mov rdi,[table_owner]
    mov [rbx],rdi
    mov [rbx+F_COUNT],r12
    mov qword ptr [rbx+F_KIND],TABLE_KIND
    mov rax,[table_symbol]
    mov [rbx+F_NAMES],rax
    prepare_name f_root,rbx,F_INDEX
    mov rcx,[table_width]
    mov [rbx+TABLE_WIDTH],rcx
    shl rcx,4
    lea rax,[rbx+F_TYPES+rcx]
    cmp rax,offset funcs+F_STORAGE
    ja large
    call publish_function
    call table_symbols
    mov r15,[table_rows_name]
    call publish_count
    mov rbp,r12
    xor r14d,r14d
.Ltable_column:
    mov r13,[table_lists+r14*8]
    mov r15,[table_counts+r14*8]
    call begin_list
    mov rax,r14
    shl rax,4
    add rax,[table_parent]
    mov rcx,[table_labels+r14*8]
    mov [rax+F_TYPES],rcx
    mov [rax+F_TYPES+8],rbx
    imul r8,r14,TABLE_ROWS
    lea r8,[table_cells+r8*8]
    xor r12d,r12d
    test rbp,rbp
    jz 2f
1:  mov rax,[r8+r12*8]
    call list_store
    inc r12
    cmp r12,rbp
    jb 1b
2:  mov [rbx+F_COUNT],r12
    push r14
    call list_definition
    pop r14
    lea rax,[rbx+F_TYPES+r12*8]
    call publish_function
    call publish_count
    inc r14
    cmp r14,[table_width]
    jb .Ltable_column
    jmp finish_data

table_label:
    mov [table_labels+r14*8],rax
    lea r8,[rax+2]
    cat r15,r13,table_sep,r8
    mov [table_lists+r14*8],r15
    cat rax,r15,list_suffix
    mov [table_counts+r14*8],rax
    ret

# Names have the forms reader's 64-byte limit. The lexer already
# restricts subsequent bytes to letters, underscores and digits.
table_identifier:
    cmp qword ptr [tok],ID
    je 3f
    # A keyword in the header is data. Its qualified name is an ID.
    cmp qword ptr [tok],FN
    jb table_bad_name
    cmp qword ptr [tok],MATCH
    ja table_bad_name
3:  mov rdi,[lexeme]
    movzx eax,byte ptr [rdi+2]
    sub eax,97
    cmp eax,25
    ja table_bad_name
    mov ecx,3
1:  cmp byte ptr [rdi+rcx],0
    je 3f
    cmp ecx,66
    jae table_bad_name
    cmp byte ptr [rdi+rcx],65
    jb 2f
    cmp byte ptr [rdi+rcx],90
    jbe table_bad_name
2:  inc ecx
    jmp 1b
3:  push rdi
    call next
    pop rax
    ret
table_bad_name:
    error "E03 expected a lowercase table or column name of up to 64 bytes"
table_caret:
    error "E02 caret needs a previous table row"
table_shape:
    error "E02 expected one complete row of signed integers per line"

# Only publish names with actual source coordinates, keeping the table
# as owner of every column, even when several tables have a field in common.
table_symbols:
    cmp qword ptr [symbols_base],0
    je 2f
    save
    mov rbp,r12
    call symbol_begin
    mov rax,[table_symbol]
    mov [r12+S_KIND],rax
    mov [r12+S_COUNT],rbp
    cmp rax,offset sym_table
    jne 3f
    xor r14d,r14d
1:  lea rbx,[table_labels+r14*8]
    call symbol_begin
    mov qword ptr [r12+S_KIND],offset sym_column
    mov rax,[table_owner]
    mov [r12+S_OWNER],rax
    mov [r12+S_COUNT],rbp
    inc r14
    cmp r14,[table_width]
    jb 1b
3:  done
2:  ret
