# Keep compact drawing tokens out of the ordinary expression lexer.
# The body is a bounded slice of the source, without its braces.
str geo_icon_name, "v_icon"
str geo_path_name, "v_path"
str geo_solid_name, "v_solid"
str sym_icon, "icon"
str sym_path, "path"
str sym_solid, "solid"
str geo_width_suffix, "_width"
str geo_height_suffix, "_height"
str geo_shapes_suffix, "_shapes"
str geo_points_suffix, "_points"
str geo_vertices_suffix, "_vertices"
str geo_faces_suffix, "_faces"
str geo_area2_suffix, "_area2"
str geo_whole_suffix, "_volume_whole"
str geo_half_suffix, "_volume_half"
str geo_follow, "follow"
str geo_extrude, "extrude"
str geo_box, "box"
str geo_cube, "cube"
str geo_wedge, "wedge"
str geo_prism, "prism"
str geo_at, "at"
str geo_tilt, "tilt"
str geo_x_name, "v_x"
str geo_y_name, "v_y"
str geo_z_name, "v_z"
str geo_feed_name, "v_feed"
str geo_mode_name, "v_mode"
str geo_a_name, "v_a"
str geo_b_name, "v_b"
str geo_c_name, "v_c"
.section .rodata
geo_axes: .quad geo_x_name,geo_y_name,geo_z_name,geo_feed_name,geo_mode_name
geo_values: .quad geo_x,geo_y,geo_z,geo_feed,geo_mode
geo_indices: .quad geo_a_name,geo_b_name,geo_c_name
geo_triangles: .quad geo_a,geo_b,geo_c
.bss
.balign 8
geo_begin: .quad 0
geo_end: .quad 0
geo_pos: .quad 0
geo_width: .quad 0
geo_height: .quad 0
geo_shapes: .quad 0
geo_count: .quad 0
geo_faces: .quad 0
geo_x: .skip 256*8
geo_y: .skip 256*8
geo_z: .skip 256*8
geo_feed: .skip 256*8
geo_mode: .skip 256*8
geo_a: .skip 512*8
geo_b: .skip 512*8
geo_c: .skip 512*8
geo_location: .skip 3*8
geo_shift: .skip 2*8
geo_depth: .quad 0
geo_prefixed: .skip 2
geo_word: .skip 65
.text
geo_invalid:
    error "E02 invalid geometry, coordinate or drawing path"
geo_profile:
    error "E17 expected an earlier icon with one closed straight outline"

# r13 retains the declaration name. rax returns the body length.
geo_start:
    call table_start
    cmp qword ptr [tok],'{'
    jne geo_invalid
    mov rax,[cursor]
    mov rdx,rax
    mov qword ptr [geo_count],0
1:  movzx ecx,byte ptr [rax]
    cmp cl,'}'
    je 4f
    cmp cl,'{'
    je geo_invalid
    cmp cl,126
    ja geo_invalid
    cmp cl,32
    jae 3f
    cmp cl,9
    je 3f
    cmp cl,13
    je 3f
    cmp cl,10
    jne geo_invalid
    inc qword ptr [line]
3:  inc rax
    jmp 1b
4:  lea rcx,[rax+1]
    mov [cursor],rcx
    # Indentation around the body is outside its format's byte limit.
5:  cmp rdx,rax
    jae geo_invalid
    cmp byte ptr [rdx],32
    ja 6f
    inc rdx
    jmp 5b
6:  cmp byte ptr [rax-1],32
    ja 7f
    dec rax
    jmp 6b
7:  mov [geo_begin],rdx
    mov [geo_pos],rdx
    mov [geo_end],rax
    sub rax,[geo_begin]
    ret

# Read one space-separated word. The empty word marks the end.
geo_next:
    mov rsi,[geo_pos]
    mov rdi,offset geo_word
1:  cmp rsi,[geo_end]
    jae 3f
    cmp byte ptr [rsi],32
    ja 2f
    inc rsi
    jmp 1b
2:  cmp rdi,offset geo_word+64
    jae geo_invalid
    movsb
    cmp rsi,[geo_end]
    jae 3f
    cmp byte ptr [rsi],32
    ja 2b
3:  mov byte ptr [rdi],0
    mov [geo_pos],rsi
    ret

.macro geo_match label
    mov edi,offset geo_word
    mov esi,offset \label
    call streq
.endm

geo_number:
    mov esi,offset geo_word
    xor edx,edx
    cmp byte ptr [rsi],'-'
    jne 1f
    inc rsi
    inc edx
1:  xor eax,eax
    cmp byte ptr [rsi],'0'
    jne 2f
    test edx,edx
    jnz geo_invalid
    cmp byte ptr [rsi+1],0
    jne geo_invalid
    jmp 4f
2:  movzx ecx,byte ptr [rsi]
    sub ecx,'0'
    cmp ecx,9
    ja geo_invalid
    imul eax,eax,10
    add eax,ecx
    cmp eax,2000000
    ja geo_invalid
    inc rsi
    cmp byte ptr [rsi],0
    jne 2b
    test edx,edx
    jz 4f
    neg rax
4:  call geo_next
    ret

geo_positive:
    call geo_number
    test rax,rax
    jle geo_invalid
    ret
geo_last:
    cmp byte ptr [geo_word],0
    jne geo_invalid
    ret

# Only icon descriptors carry the original point order. In particular
# an arbitrary table named x,y cannot masquerade as a closed contour.
geo_outline:
    call geo_next
    mov word ptr [geo_prefixed],0x5f76
    mov edi,offset geo_prefixed
    call find_function
    test rax,rax
    jz geo_profile
    cmp qword ptr [rax+F_KIND],TABLE_KIND
    jne geo_profile
    cmp qword ptr [rax+F_NAMES],offset sym_icon
    jne geo_profile
    mov rcx,[rax+F_COUNT]
    mov [geo_count],rcx
    mov rsi,[rax+F_TYPES+8]
    add rsi,F_TYPES
    mov edi,offset geo_x
    rep movsq
    mov rcx,[rax+F_COUNT]
    mov rsi,[rax+F_TYPES+24]
    add rsi,F_TYPES
    mov edi,offset geo_y
    rep movsq
    call geo_next
    # A follow or extrude parameter accepts one to seven decimal digits.
    mov esi,offset geo_word
    xor eax,eax
1:  cmp esi,offset geo_word+7
    jae geo_invalid
    movzx ecx,byte ptr [rsi]
    sub ecx,'0'
    cmp ecx,9
    ja geo_invalid
    imul eax,eax,10
    add eax,ecx
    inc rsi
    cmp byte ptr [rsi],0
    jne 1b
    test eax,eax
    jz geo_invalid
    cmp eax,1000000
    ja geo_invalid
    call geo_next
    call geo_last
    ret

.macro geo_scalar suffix,value
    cat r15,r13,\suffix
    mov r12,\value
    call publish_count
.endm

geo_icon:
    save
    call geo_start
    cmp rax,65536
    ja large
    mov qword ptr [table_symbol],offset sym_icon
    call icon_parse
    geo_scalar geo_width_suffix,[geo_width]
    geo_scalar geo_height_suffix,[geo_height]
    geo_scalar geo_shapes_suffix,[geo_shapes]
    cmp qword ptr [geo_count],0
    je .Lgeo_drawing
    geo_scalar geo_points_suffix,[geo_count]
    mov qword ptr [table_width],2
    jmp geo_publish
.Lgeo_drawing:
    # Drawings without one polygon have metadata but no coordinate table.
    mov rbx,[current]
    call declaration_room
    mov [rbx],r13
    mov qword ptr [rbx+F_KIND],DRAWING_KIND
    mov rdi,r13
    prepare_name f_root,rbx,F_INDEX
    lea rax,[rbx+F_TYPES]
    call publish_function
    call table_symbols
    mov rax,[heap]
    mov [decl_heap],rax
    call next
    jmp finish_data

geo_path:
    save
    call geo_start
    cmp rax,262144
    ja large
    mov qword ptr [table_symbol],offset sym_path
    call geo_next
    geo_match geo_follow
    je .Lgeo_follow
    call path_parse
    jmp .Lgeo_trace
.Lgeo_follow:
    call geo_outline
    mov rdx,[geo_count]
    cmp rdx,256
    jae large
    mov rcx,[geo_x]
    mov [geo_x+rdx*8],rcx
    mov rcx,[geo_y]
    mov [geo_y+rdx*8],rcx
    inc rdx
    mov [geo_count],rdx
    xor ecx,ecx
1:  mov qword ptr [geo_z+rcx*8],0
    mov [geo_feed+rcx*8],rax
    mov qword ptr [geo_mode+rcx*8],1
    inc rcx
    cmp rcx,rdx
    jb 1b
    mov qword ptr [geo_mode],0
.Lgeo_trace:
    geo_scalar list_suffix,[geo_count]
    mov qword ptr [table_width],5
    jmp geo_publish

geo_solid:
    save
    call geo_start
    cmp rax,8192
    ja large
    mov qword ptr [table_symbol],offset sym_solid
    mov edi,offset geo_location
    mov ecx,5
    xor eax,eax
    rep stosq
    call geo_next
    geo_match geo_extrude
    jne 1f
    call geo_outline
    mov [geo_depth],rax
    jmp .Lgeo_mesh
1:  geo_match geo_prism
    je .Lgeo_prism
    mov ebp,4
    geo_match geo_cube
    je .Lgeo_cube
    geo_match geo_box
    je .Lgeo_dimensions
    geo_match geo_wedge
    jne geo_invalid
    dec ebp
.Lgeo_dimensions:
    call geo_next
    call geo_positive
    mov r14,rax
    call geo_positive
    mov r15,rax
    call geo_positive
    jmp .Lgeo_base
.Lgeo_cube:
    call geo_next
    call geo_positive
    mov r14,rax
    mov r15,rax
.Lgeo_base:
    mov [geo_depth],rax
    mov [geo_count],rbp
    mov qword ptr [geo_x],0
    mov qword ptr [geo_y],0
    mov [geo_x+8],r14
    mov qword ptr [geo_y+8],0
    mov [geo_x+16],r14
    mov [geo_y+16],r15
    mov qword ptr [geo_x+rbp*8-8],0
    mov [geo_y+rbp*8-8],r15
    jmp .Lgeo_location
.Lgeo_prism:
    call geo_next
    call geo_positive
    mov [geo_depth],rax
    xor ebp,ebp
1:  cmp byte ptr [geo_word],0
    je 2f
    geo_match geo_at
    je 2f
    geo_match geo_tilt
    je 2f
    cmp rbp,128
    jae large
    call geo_number
    mov [geo_x+rbp*8],rax
    call geo_number
    mov [geo_y+rbp*8],rax
    inc rbp
    jmp 1b
2:  cmp rbp,3
    jb geo_invalid
    mov [geo_count],rbp
.Lgeo_location:
    geo_match geo_at
    jne 1f
    call geo_next
    .irp axis,0,8,16
        call geo_number
        mov [geo_location+\axis],rax
    .endr
1:  geo_match geo_tilt
    jne 2f
    call geo_next
    call geo_number
    mov [geo_shift],rax
    call geo_number
    mov [geo_shift+8],rax
2:  call geo_last
.Lgeo_mesh:
    # Bound coordinates before any cross product. Source integers have
    # magnitude at most two million, so translation cannot wrap a word.
    cmp qword ptr [geo_count],128
    ja large
    xor ecx,ecx
1:  mov rax,[geo_x+rcx*8]
    add rax,[geo_location]
    call geo_bound
    mov [geo_x+rcx*8],rax
    mov rax,[geo_y+rcx*8]
    add rax,[geo_location+8]
    call geo_bound
    mov [geo_y+rcx*8],rax
    inc rcx
    cmp rcx,[geo_count]
    jb 1b
    call mesh_build
    mov rax,[geo_location+16]
    call geo_bound
    mov r8,rax
    add rax,[geo_depth]
    call geo_bound
    mov r9,rax
    xor ecx,ecx
    mov rdx,[geo_count]
1:  mov [geo_z+rcx*8],r8
    mov [geo_z+rdx*8],r9
    mov rax,[geo_x+rcx*8]
    add rax,[geo_shift]
    call geo_bound
    mov [geo_x+rdx*8],rax
    mov rax,[geo_y+rcx*8]
    add rax,[geo_shift+8]
    call geo_bound
    mov [geo_y+rdx*8],rax
    inc rdx
    inc rcx
    cmp rcx,[geo_count]
    jb 1b
    call mesh_verify
    shl qword ptr [geo_count],1
    geo_scalar geo_area2_suffix,[mesh_area2]
    geo_scalar geo_height_suffix,[geo_depth]
    geo_scalar geo_whole_suffix,[mesh_whole]
    geo_scalar geo_half_suffix,[mesh_half]
    geo_scalar geo_vertices_suffix,[geo_count]
    geo_scalar geo_faces_suffix,[geo_faces]
    mov qword ptr [table_width],3
    mov r14d,3
1:  mov rax,[geo_indices+r14*8-24]
    call table_label
    inc r14
    cmp r14,6
    jb 1b
    jmp geo_publish

geo_bound:
    cmp rax,-1000000
    jl geo_invalid
    cmp rax,1000000
    jg geo_invalid
    ret

# Triangles have a different cardinality from vertices. Keep their three
# index lists separate from the queryable vertex columns.
geo_face_lists:
    save
    mov r14d,3
1:  mov r13,[table_lists+r14*8]
    mov r15,[table_counts+r14*8]
    call begin_list
    mov rbp,[geo_triangles+r14*8-24]
    xor r12d,r12d
2:  mov rax,[rbp+r12*8]
    cmp rax,[geo_count]
    jae geo_invalid
    call literal_value
    call list_store
    inc r12
    cmp r12,[geo_faces]
    jb 2b
    mov [rbx+F_COUNT],r12
    push r14
    call list_definition
    pop r14
    lea rax,[rbx+F_TYPES+r12*8]
    call publish_function
    call publish_count
    inc r14
    cmp r14,6
    jb 1b
    done

# Bind coordinate and motion fields to the same list descriptors used
# by integer tables. Keep names but release local terms after emission.
geo_publish:
    mov r12,[geo_count]
    test r12,r12
    jz geo_invalid
    cmp r12,256
    ja large
    xor r14d,r14d
1:  mov rax,[geo_axes+r14*8]
    call table_label
    inc r14
    cmp r14,[table_width]
    jb 1b
    mov rax,[heap]
    mov [decl_heap],rax
    cmp qword ptr [table_symbol],offset sym_solid
    jne 1f
    mov rax,[geo_faces]
    cmp rax,4
    jb geo_invalid
    cmp rax,508
    ja large
    call geo_face_lists
1:  xor r14d,r14d
    mov ebp,offset table_cells
2:  mov rbx,[geo_values+r14*8]
    xor r15d,r15d
3:  mov rax,[rbx+r15*8]
    call literal_value
    mov [rbp+r15*8],rax
    inc r15
    cmp r15,r12
    jb 3b
    add rbp,TABLE_ROWS*8
    inc r14
    cmp r14,[table_width]
    jb 2b
    call next
    jmp table_publish
