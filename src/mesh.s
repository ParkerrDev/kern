# Inputs are translated points within +/-1,000,000. At most 128 edges
# contribute to the signed area. Each turn fits in 8,000,000,000,000.
.bss
.balign 8
mesh_ring: .skip 128*8
mesh_tmp: .skip 128*8
.text
mesh_build:
    save
    mov rbx,[geo_count]
    cmp rbx,128
    ja geo_invalid
    cmp rbx,3
    jb geo_invalid
    mov rax,[geo_x+rbx*8-8]
    cmp rax,[geo_x]
    jne 1f
    mov rax,[geo_y+rbx*8-8]
    cmp rax,[geo_y]
    jne 1f
    dec rbx
    cmp rbx,3
    jb geo_invalid
1:  call mesh_edges
    call mesh_corners
    mov [geo_count],rbx
    mov qword ptr [geo_faces],0
    call mesh_caps
    call mesh_sides
    done

# Sign of (b-a) cross (c-a), with zero for points on the same line.
mesh_turn:
    mov rax,[geo_x+rsi*8]
    sub rax,[geo_x+rdi*8]
    mov rcx,[geo_y+rdx*8]
    sub rcx,[geo_y+rdi*8]
    imul rax,rcx
    mov r8,[geo_y+rsi*8]
    sub r8,[geo_y+rdi*8]
    mov r9,[geo_x+rdx*8]
    sub r9,[geo_x+rdi*8]
    imul r8,r9
    sub rax,r8
    ret
.macro mesh_orient a,b,c
    mov rdi,\a
    mov rsi,\b
    mov rdx,\c
    call mesh_turn
.endm

# If either projection is disjoint, even collinear segments cannot touch.
.macro mesh_separate axis
    mov rax,[\axis+r12*8]
    mov rcx,[\axis+r13*8]
    cmp rax,rcx
    jle 1f
    xchg rax,rcx
1:  mov r8,[\axis+r14*8]
    mov r9,[\axis+r15*8]
    cmp r8,r9
    jle 2f
    xchg r8,r9
2:  cmp rcx,r8
    jl .Lmesh_disjoint
    cmp r9,rax
    jl .Lmesh_disjoint
.endm

# Multiplying turns could overflow. Compare their signs only when
# both are nonzero, so a touch at an endpoint still counts.
.macro mesh_same_side a,b,c,d
    mesh_orient \a,\b,\c
    test rax,rax
    jz 1f
    mov r10,rax
    mov rdx,\d
    call mesh_turn
    test rax,rax
    jz 1f
    xor rax,r10
    jns .Lmesh_disjoint
1:
.endm

# Each pair of starts must differ. Only consecutive edges may meet.
mesh_edges:
    xor r12d,r12d
.Lmesh_edge:
    lea r13,[r12+1]
    cmp r13,rbx
    je .Lmesh_edges_done
    mov r14,r13
.Lmesh_pair:
    mov rax,[geo_x+r12*8]
    cmp rax,[geo_x+r14*8]
    jne 1f
    mov rax,[geo_y+r12*8]
    cmp rax,[geo_y+r14*8]
    je geo_invalid
1:  cmp r13,r14
    je .Lmesh_disjoint
    lea r15,[r14+1]
    cmp r15,rbx
    jb 2f
    xor r15d,r15d
    test r12,r12
    jz .Lmesh_disjoint
2:  mesh_separate geo_x
    mesh_separate geo_y
    mesh_same_side r12,r13,r14,r15
    mesh_same_side r14,r15,r12,r13
    jmp geo_invalid
.Lmesh_disjoint:
    inc r14
    cmp r14,rbx
    jb .Lmesh_pair
    inc r12
    jmp .Lmesh_edge
.Lmesh_edges_done:
    ret

# Retain corners in mesh_ring and record the slot of the smallest
# (x,y). A straight run may lose a point only if it keeps going forward.
mesh_corners:
    xor r12d,r12d
    xor r13d,r13d
    xor esi,esi
    lea rdi,[rbx-1]
.Lmesh_corner:
    lea rdx,[rsi+1]
    cmp rdx,rbx
    jb 1f
    xor edx,edx
1:  mov rax,[geo_x+rsi*8]
    imul rax,[geo_y+rdx*8]
    add r13,rax
    mov rax,[geo_y+rsi*8]
    imul rax,[geo_x+rdx*8]
    sub r13,rax
    call mesh_turn
    test rax,rax
    jnz .Lmesh_keep
    mov rax,[geo_x+rsi*8]
    sub rax,[geo_x+rdi*8]
    mov rcx,[geo_x+rdx*8]
    sub rcx,[geo_x+rsi*8]
    imul rax,rcx
    mov r8,[geo_y+rsi*8]
    sub r8,[geo_y+rdi*8]
    mov r9,[geo_y+rdx*8]
    sub r9,[geo_y+rsi*8]
    imul r8,r9
    add rax,r8
    jle geo_invalid
    jmp .Lmesh_advance
.Lmesh_keep:
    test r12,r12
    jz .Lmesh_first
    mov rcx,[mesh_ring+r14*8]
    mov rax,[geo_x+rsi*8]
    cmp rax,[geo_x+rcx*8]
    jl .Lmesh_first
    jg .Lmesh_append
    mov rax,[geo_y+rsi*8]
    cmp rax,[geo_y+rcx*8]
    jg .Lmesh_append
.Lmesh_first:
    mov r14,r12
.Lmesh_append:
    mov [mesh_ring+r12*8],rsi
    inc r12
.Lmesh_advance:
    mov rdi,rsi
    inc rsi
    cmp rsi,rbx
    jb .Lmesh_corner
    cmp r12,3
    jb geo_invalid
    mov rbx,r12
    test r13,r13
    jz geo_invalid
    mov r13,1
    jns 1f
    neg r13
1:  mov edi,offset geo_x
    call mesh_reorder
    mov edi,offset geo_y
mesh_reorder:
    mov rdx,r14
    xor ecx,ecx
1:  mov rax,[mesh_ring+rdx*8]
    mov rax,[rdi+rax*8]
    mov [mesh_tmp+rcx*8],rax
    add rdx,r13
    jns 2f
    mov rdx,rbx
    dec rdx
2:  cmp rdx,rbx
    jb 3f
    xor edx,edx
3:  inc rcx
    cmp rcx,rbx
    jb 1b
    mov esi,offset mesh_tmp
    rep movsq
    ret

# Each of n-2 cap triangles and n edges emits two faces. The largest
# profile has 508 faces and indices from 0 through 255.
mesh_face:
    mov rax,[geo_faces]
    mov [geo_a+rax*8],rdi
    mov [geo_b+rax*8],rsi
    mov [geo_c+rax*8],rdx
    inc qword ptr [geo_faces]
    ret
mesh_pair_caps:
    mov rdi,rbp
    mov rsi,r15
    mov rdx,r14
    call mesh_face
    lea rdi,[r14+rbx]
    add rsi,rbx
    lea rdx,[rbp+rbx]
    jmp mesh_face

# Clip the first convex ear with no other active vertex inside or on
# its boundary. An occupied diagonal would leave an unsplit mesh edge.
mesh_caps:
    mov r12,rbx
    xor ecx,ecx
1:  mov [mesh_ring+rcx*8],rcx
    inc rcx
    cmp rcx,r12
    jb 1b
.Lmesh_clip:
    cmp r12,3
    je .Lmesh_final_cap
    xor r13d,r13d
    mov r14,[mesh_ring+r12*8-8]
.Lmesh_ear:
    mov r15,[mesh_ring+r13*8]
    lea rax,[r13+1]
    cmp rax,r12
    jb 1f
    xor eax,eax
1:  mov rbp,[mesh_ring+rax*8]
    mesh_orient r14,r15,rbp
    test rax,rax
    jle .Lmesh_skip_ear
    xor r10d,r10d
.Lmesh_test_point:
    mov r11,[mesh_ring+r10*8]
    cmp r11,r14
    je .Lmesh_outside
    cmp r11,r15
    je .Lmesh_outside
    cmp r11,rbp
    je .Lmesh_outside
    mesh_orient r14,r15,r11
    test rax,rax
    js .Lmesh_outside
    mesh_orient r15,rbp,r11
    test rax,rax
    js .Lmesh_outside
    mesh_orient rbp,r14,r11
    test rax,rax
    jns .Lmesh_skip_ear
.Lmesh_outside:
    inc r10
    cmp r10,r12
    jb .Lmesh_test_point
    call mesh_pair_caps
    dec r12
    mov rcx,r12
    sub rcx,r13
    lea rdi,[mesh_ring+r13*8]
    lea rsi,[rdi+8]
    rep movsq
    jmp .Lmesh_clip
.Lmesh_skip_ear:
    mov r14,r15
    inc r13
    cmp r13,r12
    jb .Lmesh_ear
    jmp geo_invalid
.Lmesh_final_cap:
    mov r14,[mesh_ring]
    mov r15,[mesh_ring+8]
    mov rbp,[mesh_ring+16]
    jmp mesh_pair_caps

mesh_sides:
    xor r12d,r12d
1:  mov rdi,r12
    lea rsi,[r12+1]
    cmp rsi,rbx
    jb 2f
    xor esi,esi
2:  lea rdx,[rsi+rbx]
    call mesh_face
    mov rsi,rdx
    lea rdx,[r12+rbx]
    call mesh_face
    inc r12
    cmp r12,rbx
    jb 1b
    ret
