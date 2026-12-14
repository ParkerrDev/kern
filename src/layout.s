# Natural little-endian integer records. Only finished descriptors are
# visible, so nesting is acyclic. Field types are scalar selectors 0..7
# or pointers to earlier records. Neither crosses into executable code.
.equ L_SIZE,8
.equ L_ALIGN,16
.equ L_COUNT,24
.equ L_FIELDS,32
.equ LF_NAME,0
.equ LF_TYPE,8
.equ LF_OFF,16
.equ LF_KIND,24
.equ LF_SIZE,32
.equ L_LIMIT,64
.bss
.balign 8
layout_count: .quad 0
layouts: .skip 256*8
layout_temp: .skip L_FIELDS+L_LIMIT*LF_SIZE
.section .rodata
layout_name: .asciz "v_layout"
layout_size: .asciz "v_size"
layout_align: .asciz "v_align"
layout_offset: .asciz "v_offset"
layout_types: .asciz "v_u8","v_i8","v_u16","v_i16","v_u32","v_i32","v_u64","v_i64"
.text
# rdi name -> descriptor or zero
find_layout:
    mov r8,rdi
    xor ecx,ecx
1:  cmp rcx,[layout_count]
    jae 2f
    mov rdx,[layouts+rcx*8]
    mov rsi,[rdx]
    mov rdi,r8
    call streq
    je 3f
    inc ecx
    jmp 1b
2:  xor eax,eax
    ret
3:  mov rax,rdx
    ret

# rdi name -> selector or descriptor, -1 for unsupported types
layout_type:
    call find_layout
    test rax,rax
    jnz 4f
    mov edx,offset layout_types
    xor ecx,ecx
1:  mov rdi,r8
    mov rsi,rdx
    call streq
    je 3f
2:  inc rdx
    cmp byte ptr [rdx-1],0
    jne 2b
    inc ecx
    cmp ecx,8
    jb 1b
    mov rcx,-1
3:  mov rax,rcx
4:  ret

# rbx descriptor, rdi field name -> field or zero
layout_find_field:
    lea r8,[rbx+L_FIELDS]
    mov r9,rdi
    mov rcx,[rbx+L_COUNT]
1:  test rcx,rcx
    jz 2f
    mov rsi,[r8]
    mov rdi,r9
    call streq
    je 3f
    add r8,LF_SIZE
    dec rcx
    jmp 1b
2:  xor eax,eax
    ret
3:  mov rax,r8
    ret

# Round the current end up to the power-of-two alignment in rcx.
# Each operand is bounded by 512 MiB, including embedded records.
layout_pad:
    mov rax,[rbx+L_SIZE]
    lea rax,[rax+rcx-1]
    neg rcx
    and rax,rcx
    ret

# A field is unambiguous in a declaration or after a dot. Only word
# tokens have a name in lexeme, never punctuation or literals.
layout_member_name:
    mov rax,[tok]
    cmp rax,FN
    jb name
    cmp rax,MATCH
    jbe 1f
    cmp rax,T_BUF
    jb name
    cmp rax,T_WRITEBATCH
    ja name
1:  mov qword ptr [tok],ID
    jmp name

layout_field:
    save
    mov r12,[rbx+L_COUNT]
    cmp r12,L_LIMIT
    jae .Llayout_wide
    imul r12,r12,LF_SIZE
    lea r12,[rbx+L_FIELDS+r12]
    call layout_member_name
    mov [r12+LF_NAME],rax
    mov rdi,rax
    call layout_find_field
    test rax,rax
    jnz shadow
    want 58
    call name
    mov [r12+LF_TYPE],rax
    mov rdi,rax
    call layout_type
    test rax,rax
    js .Llayout_type
    mov [r12+LF_KIND],rax
    cmp rax,8
    jae 1f
    mov ecx,eax
    shr ecx,1
    mov edx,1
    shl edx,cl
    mov ecx,edx
    jmp 2f
1:  mov rcx,[rax+L_ALIGN]
    mov rdx,[rax+L_SIZE]
2:  cmp rcx,[rbx+L_ALIGN]
    jbe 3f
    mov [rbx+L_ALIGN],rcx
3:  call layout_pad
    mov [r12+LF_OFF],rax
    add rax,rdx
    cmp rax,536870912
    ja task_size
    mov [rbx+L_SIZE],rax
    inc qword ptr [rbx+L_COUNT]
    done
.Llayout_type:
    error "E26 expected a fixed-width integer or an earlier layout"
.Llayout_wide:
    error "E26 layout exceeds 64 fields"

layout_decl:
    save
    cmp qword ptr [laws_only],0
    jne bad_decl
    cmp qword ptr [layout_count],256
    jae large
    mov ebx,offset layout_temp
    mov qword ptr [rbx+L_COUNT],0
    mov qword ptr [rbx+L_SIZE],0
    mov qword ptr [rbx+L_ALIGN],1
    call next
    cmp qword ptr [tok],ID
    jne bad_decl
    call task_keyword
    cmp eax,ID
    jne shadow
    call name
    mov [rbx],rax
    mov r8,rax
    call primitive_type
    test rax,rax
    jns shadow
    mov rdi,[rbx]
    call find_enum
    test rax,rax
    jnz shadow
    mov rdi,[rbx]
    call layout_type
    test rax,rax
    jns shadow
    want 123
    cmp qword ptr [tok],125
    je .Llayout_empty
1:  call layout_field
    cmp qword ptr [tok],44
    jne 2f
    call next
    cmp qword ptr [tok],125
    jne 1b
2:  want 125
    mov rcx,[rbx+L_ALIGN]
    call layout_pad
    cmp rax,536870912
    ja task_size
    mov [rbx+L_SIZE],rax
    call symbol_layout
    # Retain only the declared fields in the normal source arena.
    mov rdi,[heap]
    add rdi,7
    and rdi,-8
    imul rcx,[rbx+L_COUNT],LF_SIZE
    add rcx,L_FIELDS
    lea rax,[rdi+rcx]
    cmp rax,offset script
    jae large
    mov [heap],rax
    mov rdx,[layout_count]
    mov [layouts+rdx*8],rdi
    inc qword ptr [layout_count]
    mov rsi,rbx
    rep movsb
    cmp qword ptr [tok],59
    jne 3f
    call next
3:  done
.Llayout_empty:
    error "E26 layout needs at least one field"

# rbx descriptor -> rax final field, rdx cumulative byte offset.
layout_path:
    save
    xor r12d,r12d
1:  call layout_member_name
    mov rdi,rax
    call layout_find_field
    test rax,rax
    jz .Llayout_unknown
    add r12,[rax+LF_OFF]
    cmp qword ptr [tok],46
    jne 3f
    mov rbx,[rax+LF_KIND]
    cmp rbx,8
    jb .Llayout_unknown
    call next
    jmp 1b
3:  mov rdx,r12
    done
.Llayout_unknown:
    error "E27 unknown field or invalid path for this layout"

# Layout properties are exact integer constants, including in laws.
layout_property:
    save
    mov rbx,rax
    want 46
    call name
    mov r12,rax
    mov rdi,rax
    mov esi,offset layout_size
    call streq
    mov r13,[rbx+L_SIZE]
    je 1f
    mov rdi,r12
    mov esi,offset layout_align
    call streq
    mov r13,[rbx+L_ALIGN]
    je 1f
    mov rdi,r12
    mov esi,offset layout_offset
    call streq
    jne .Llayout_property
    want 40
    call layout_path
    mov r13,rdx
    want 41
1:  mov rax,r13
    call literal
    mov rdi,r13
    call decimal
    mov r8,rdi
    cat rax,r8
    call integer
    mov qword ptr [rax+KNOWN],1
    mov [rax+LO],r13
    mov [rax+HI],r13
    done
.Llayout_property:
    error "E27 expected size, align or offset(field)"
