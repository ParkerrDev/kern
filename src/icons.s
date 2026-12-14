# r12 walks the body up to the closing brace in r13. Each shape has
# its own style, packing mode and command budget. Only a single closed
# straight contour exposes coordinates for extrusion or tracing.
.equ ICON_PACKED,1
.equ ICON_POLYGON,2
.equ ICON_COMPLEX,4
.text
icon_parse:
    save
    mov r12,[geo_begin]
    mov r13,[geo_end]
    mov rax,r13
    sub rax,r12
    cmp rax,65536
    ja large
    mov qword ptr [geo_shapes],0
    mov qword ptr [geo_count],0
    mov qword ptr [geo_width],24
    mov qword ptr [geo_height],24
    call icon_space
    cmp byte ptr [r12],'@'
    jne icon_shape
    inc r12
    call icon_dimension
    mov [geo_width],rax
    mov rsi,r12
1:  cmp byte ptr [r12],32
    je 2f
    cmp byte ptr [r12],9
    jne 3f
2:  inc r12
    jmp 1b
3:  cmp rsi,r12
    je geo_invalid
    call icon_dimension
    mov [geo_height],rax
icon_shape:
    inc qword ptr [geo_shapes]
    cmp qword ptr [geo_shapes],64
    ja large
    call icon_space
    call icon_style
    call icon_space
    xor r14d,r14d
    cmp byte ptr [r12],'!'
    jne 1f
    inc r12
    mov r14d,ICON_PACKED
1:  movzx ebp,byte ptr [r12]
    cmp ebp,'R'
    je icon_box
    cmp ebp,'O'
    je icon_disc
    cmp ebp,'M'
    je icon_path
    cmp ebp,'P'
    jne geo_invalid
    or r14d,ICON_POLYGON
    jmp icon_path
icon_shape_end:
    cmp r12,r13
    je 1f
    cmp byte ptr [r12],'|'
    jne geo_invalid
    inc r12
    mov qword ptr [geo_count],0
    jmp icon_shape
1:  cmp qword ptr [geo_shapes],1
    je 2f
    mov qword ptr [geo_count],0
2:  done

icon_space:
    cmp r12,r13
    jae 2f
    cmp byte ptr [r12],32
    je 1f
    cmp byte ptr [r12],9
    je 1f
    cmp byte ptr [r12],10
    je 1f
    cmp byte ptr [r12],13
    jne 2f
1:  inc r12
    jmp icon_space
2:  ret

icon_style:
    cmp byte ptr [r12],'f'
    jne 1f
    inc r12
    call icon_color
1:  cmp byte ptr [r12],'s'
    je 2f
    cmp byte ptr [r12],'b'
    jne 3f
2:  inc r12
    call icon_dimension
    cmp byte ptr [r12],','
    jne 3f
    inc r12
    mov rsi,r12
    call icon_color
    cmp rsi,r12
    je geo_invalid
3:  ret

# Consume the longest complete RGB triplet prefix. A remaining 'b'
# can start a butt-cap stroke after a three-digit fill.
icon_color:
    xor ecx,ecx
1:  movzx eax,byte ptr [r12+rcx]
    lea edx,[rax-48]
    cmp edx,9
    jbe 2f
    sub eax,'a'
    cmp eax,5
    ja 3f
2:  inc ecx
    cmp ecx,6
    jb 1b
    add r12,6
    ret
3:  cmp ecx,3
    jb 4f
    add r12,3
4:  ret

icon_dimension:
    call icon_decimal
    test eax,eax
    jz geo_invalid
    cmp eax,4096
    ja geo_invalid
    ret
icon_decimal:
    xor eax,eax
    xor esi,esi
1:  movzx edx,byte ptr [r12]
    sub edx,48
    cmp edx,9
    ja 2f
    imul eax,eax,10
    add eax,edx
    inc r12
    inc esi
    cmp esi,4
    jbe 1b
    jmp geo_invalid
2:  test esi,esi
    jz geo_invalid
    ret

# Whitespace is legal outside a packed run, including immediately
# before the separator or closing brace. It cannot split a run.
icon_padding:
    mov rsi,r12
    call icon_space
    test r14d,ICON_PACKED
    jz 1f
    cmp rsi,r12
    je 1f
    cmp r12,r13
    je 1f
    cmp byte ptr [r12],'|'
    jne geo_invalid
1:  ret

# An unpacked comma always requires another number in this same group.
icon_arg:
    test r14d,ICON_PACKED
    jnz 2f
    call icon_decimal
    call icon_space
    cmp byte ptr [r12],','
    jne 1f
    inc r12
    call icon_space
    movzx edx,byte ptr [r12]
    sub edx,48
    cmp edx,9
    ja geo_invalid
1:  ret
2:  movzx eax,byte ptr [r12]
    sub eax,48
    cmp eax,9
    ja geo_invalid
    movzx edx,byte ptr [r12+1]
    sub edx,48
    cmp edx,9
    ja geo_invalid
    imul eax,eax,10
    add eax,edx
    add r12,2
    jmp icon_padding

icon_pair:
    call icon_arg
    mov r10,rax
    call icon_arg
    mov r11,rax
    cmp r10,[geo_width]
    ja geo_invalid
    cmp r11,[geo_height]
    ja geo_invalid
    ret

icon_disc:
    inc r12
    call icon_padding
    call icon_pair
    call icon_arg
    test eax,eax
    jz geo_invalid
    cmp r10,rax
    jb geo_invalid
    cmp r11,rax
    jb geo_invalid
    add r10,rax
    add r11,rax
    cmp r10,[geo_width]
    ja geo_invalid
    cmp r11,[geo_height]
    ja geo_invalid
    jmp icon_shape_end

icon_box:
    inc r12
    call icon_padding
    call icon_pair
    call icon_dimension_arg
    mov r8,rax
    call icon_dimension_arg
    mov r9,rax
    movzx eax,byte ptr [r12]
    sub eax,48
    cmp eax,9
    ja 1f
    call icon_arg
    add rax,rax
    cmp rax,r8
    ja geo_invalid
    cmp rax,r9
    ja geo_invalid
    test rax,rax
    jnz 2f
1:  mov qword ptr [geo_count],4
2:  add r8,r10
    add r9,r11
    cmp r8,[geo_width]
    ja geo_invalid
    cmp r9,[geo_height]
    ja geo_invalid
    mov [geo_x],r10
    mov [geo_y],r11
    mov [geo_x+8],r8
    mov [geo_y+8],r11
    mov [geo_x+16],r8
    mov [geo_y+16],r9
    mov [geo_x+24],r10
    mov [geo_y+24],r9
    jmp icon_shape_end

icon_dimension_arg:
    call icon_arg
    test eax,eax
    jz geo_invalid
    ret

# P is an initial M with implicit L commands and a final Z. In an
# ordinary path each new M or curve rules out a single polygon.
icon_path:
    inc r12
    call icon_padding
    xor ebx,ebx
    mov ebp,'M'
    mov r15d,'Z'
icon_step:
    cmp ebx,512
    jae large
    cmp ebp,'M'
    je icon_move
    cmp r15d,'Z'
    je geo_invalid
    cmp ebp,'Z'
    je icon_close
    cmp ebp,'H'
    je icon_horizontal
    cmp ebp,'V'
    je icon_vertical
    cmp ebp,'L'
    je icon_line
    or r14d,ICON_COMPLEX
    cmp ebp,'Q'
    je 1f
    cmp ebp,'C'
    jne geo_invalid
    call icon_pair
1:  call icon_pair
    jmp icon_line
icon_horizontal:
    call icon_arg
    mov r10,rax
    cmp r10,[geo_width]
    ja geo_invalid
    jmp icon_record
icon_vertical:
    call icon_arg
    mov r11,rax
    cmp r11,[geo_height]
    ja geo_invalid
    jmp icon_record
icon_move:
    cmp r15d,'M'
    je geo_invalid
    test ebx,ebx
    jz icon_line
    or r14d,ICON_COMPLEX
icon_line:
    call icon_pair
icon_record:
    # The 257th endpoint may just repeat the start. Defer the capacity
    # test until we know whether a polygon is actually exposed.
    cmp ebx,256
    jae 1f
    mov [geo_x+rbx*8],r10
    mov [geo_y+rbx*8],r11
1:  inc ebx
    mov r15d,ebp
    cmp ebp,'M'
    jne 2f
    mov ebp,'L'
2:  movzx eax,byte ptr [r12]
    sub eax,48
    cmp eax,9
    jbe icon_step
    test r14d,ICON_POLYGON
    jz icon_next_op
    cmp ebx,3
    jb geo_invalid
    cmp ebx,512
    jae large
    jmp icon_polygon_end
icon_close:
    cmp r15d,'M'
    je geo_invalid
    inc ebx
    mov r15d,'Z'
icon_next_op:
    cmp r12,r13
    je 1f
    cmp byte ptr [r12],'|'
    je 1f
    movzx ebp,byte ptr [r12]
    inc r12
    call icon_padding
    jmp icon_step
1:  cmp r15d,'M'
    je geo_invalid
    cmp r15d,'Z'
    jne icon_shape_end
    dec ebx
icon_polygon_end:
    test r14d,ICON_COMPLEX
    jnz icon_shape_end
    cmp qword ptr [geo_shapes],1
    jne icon_shape_end
    cmp r12,r13
    jne icon_shape_end
    cmp r10,[geo_x]
    jne 1f
    cmp r11,[geo_y]
    jne 1f
    dec ebx
1:  cmp ebx,3
    jb icon_shape_end
    cmp ebx,256
    ja large
    mov [geo_count],rbx
    jmp icon_shape_end
