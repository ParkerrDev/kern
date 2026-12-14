# Schedule a bounded, straight-line expression on the Wasm operand stack.
# A local denotes the value at its most recent write. Local reads capture
# that node, so overwriting a scratch local cannot change an older read.
# Calls, control flow, monitors and potentially trapping divisions keep
# their original order and bytes. Never modify the input on a failed pass.
.equ WG_LIMIT,4096
.equ WG_OP,0
.equ WG_USES,4
.equ WG_LOCAL,8
.equ WG_LEN,12
.equ WG_BYTES,16
.equ WG_LEFT,24
.equ WG_RIGHT,32
.equ WG_TEST,40
.equ WG_BITS,48
# The renderer annotates its private decode with per-node lane information.
.equ WR_MIN,56
.equ WR_MAX,64
.equ WR_STAGE,72
.equ WR_CODE,73
.equ WR_BIAS,74
.equ WR_INPUTS,75
.equ WR_SLOT,76
.equ WG_SIZE,80
.bss
.balign 8
wg_nodes: .skip WG_LIMIT*WG_SIZE
wg_stack: .skip (WG_LIMIT*3+1)*8
wg_names: .skip (8192+32+3)*8
wg_constants: .skip 64*8
.text

# Decode [r12,r13) using the arity and locals at rbp. Every input byte
# adds at most one node, in dependency order. Return the root in rdx,
# the first free node in r14, and carry clear for an unsupported body.
wg_parse:
    mov rax,r13
    sub rax,r12
    cmp rax,WG_LIMIT-32
    ja .Lwg_invalid
    mov ecx,[rbp+12]
    add ecx,[rbp+8]
    cmp ecx,8192+32+3
    ja .Lwg_invalid
    mov r11d,ecx
    xor eax,eax
    mov edi,offset wg_names
    rep stosq
    mov edi,offset wg_constants
    mov ecx,64
    rep stosq
    mov r14d,offset wg_nodes
    mov r15d,offset wg_stack
    xor r8d,r8d
.Lwg_arg:
    cmp r8d,[rbp+8]
    jae .Lwg_start
    call wg_new
    mov [wg_names+r8*8],rdx
    mov [rdx+WG_LOCAL],r8d
    inc r8
    jmp .Lwg_arg
.Lwg_start:
    mov rbx,r12
.Lwg_decode:
    cmp rbx,r13
    je .Lwg_root
    movzx eax,byte ptr [rbx]
    inc rbx
    cmp al,0x42
    je .Lwg_const
    cmp al,0x20
    jb .Lwg_select
    cmp al,0x22
    jbe .Lwg_local
    mov ecx,1
    cmp al,0x50
    je .Lwg_op
    cmp al,0xad
    je .Lwg_op
    mov ecx,2
    cmp al,0x51
    jb .Lwg_invalid
    cmp al,0x5a
    jbe .Lwg_op
    cmp al,0x71
    je .Lwg_op
    cmp al,0x72
    je .Lwg_op
    cmp al,0x7c
    jb .Lwg_invalid
    cmp al,0x7e
    jbe .Lwg_op
    cmp al,0x82
    jbe .Lwg_div
    cmp al,0x88
    jbe .Lwg_op
    jmp .Lwg_invalid
.Lwg_select:
    cmp al,0x1b
    jne .Lwg_invalid
    mov ecx,3
    jmp .Lwg_op
.Lwg_div:
    # Only constants excluding 0 and -1 are guaranteed trap free here.
    cmp r15,offset wg_stack+16
    jb .Lwg_invalid
    mov rdx,[r15-8]
    cmp byte ptr [rdx+WG_OP],0x42
    jne .Lwg_invalid
    mov rdx,[rdx+WG_BYTES]
    cmp byte ptr [rdx+1],0
    je .Lwg_invalid
    cmp byte ptr [rdx+1],127
    je .Lwg_invalid
.Lwg_op:
    mov r8d,ecx
    shl ecx,3
    sub r15,rcx
    cmp r15,offset wg_stack
    jb .Lwg_invalid
    call wg_new
    mov [rdx+WG_OP],eax
1:  dec r8d
    mov r9,[r15+r8*8]
    inc dword ptr [r9+WG_USES]
    mov [rdx+WG_LEFT+r8*8],r9
    test r8d,r8d
    jnz 1b
    # Keep a literal on the right to reduce live operands.
    cmp al,0x7c
    je 3f
    cmp al,0x7e
    jne .Lwg_push
3:  mov rcx,[rdx+WG_LEFT]
    cmp byte ptr [rcx+WG_OP],0x42
    jne .Lwg_push
    mov rax,[rdx+WG_RIGHT]
    mov [rdx+WG_LEFT],rax
    mov [rdx+WG_RIGHT],rcx
.Lwg_push:
    mov [r15],rdx
    add r15,8
    jmp .Lwg_decode

.Lwg_local:
    cmp rbx,r13
    jae .Lwg_invalid
    movzx ecx,byte ptr [rbx]
    inc rbx
    test cl,128
    jz 1f
    cmp rbx,r13
    jae .Lwg_invalid
    movzx edx,byte ptr [rbx]
    inc rbx
    and ecx,127
    shl edx,7
    or ecx,edx
1:  cmp ecx,r11d
    jae .Lwg_invalid
    cmp al,0x20
    je 2f
    cmp r15,offset wg_stack
    jbe .Lwg_invalid
    mov rdx,[r15-8]
    mov [wg_names+rcx*8],rdx
    cmp al,0x22
    je .Lwg_decode
    sub r15,8
    jmp .Lwg_decode
2:  mov rdx,[wg_names+rcx*8]
    test rdx,rdx
    jz .Lwg_invalid
    jmp .Lwg_push

.Lwg_const:
    # Intern constants only on an exact LEB match. Hash collisions
    # merely miss a sharing opportunity.
    lea r8,[rbx-1]
    xor r9d,r9d
1:  cmp rbx,r13
    jae .Lwg_invalid
    imul r9d,r9d,33
    xor r9b,[rbx]
    inc rbx
    test byte ptr [rbx-1],128
    jnz 1b
    and r9d,63
    mov rcx,rbx
    sub rcx,r8
    cmp rcx,11
    ja .Lwg_invalid
    mov rdx,[wg_constants+r9*8]
    test rdx,rdx
    jz 2f
    cmp [rdx+WG_LEN],ecx
    jne 2f
    mov rdi,[rdx+WG_BYTES]
    mov rsi,r8
    repe cmpsb
    je .Lwg_push
2:  call wg_new
    mov [wg_constants+r9*8],rdx
    mov dword ptr [rdx+WG_OP],0x42
    mov [rdx+WG_BYTES],r8
    mov rcx,rbx
    sub rcx,r8
    mov [rdx+WG_LEN],ecx
    # Decode signed LEB bits only after checking the length.
    mov rsi,r8
    xor ecx,ecx
    xor eax,eax
3:  inc rsi
    movzx edi,byte ptr [rsi]
    and edi,127
    shl rdi,cl
    or rax,rdi
    add ecx,7
    test byte ptr [rsi],128
    jnz 3b
    cmp ecx,64
    jae 4f
    test byte ptr [rsi],64
    jz 4f
    mov rdi,-1
    shl rdi,cl
    or rax,rdi
4:  mov [rdx+WG_BITS],rax
    jmp .Lwg_push

.Lwg_root:
    cmp r15,offset wg_stack+8
    jne .Lwg_invalid
    mov rdx,[r15-8]
    inc dword ptr [rdx+WG_USES]
    stc
    ret
.Lwg_invalid:
    clc
    ret

# r12..r13 bound the input. rbp points to function metadata. r14 is
# the first free node. r15 walks an explicit stack in both passes.
w_schedule:
    save
    mov r13,rdi
    mov rax,[w_count]
    shl rax,4
    lea rbp,[w_meta+rax]
    mov r12,[rbp]
    cmp dword ptr [rbp+12],0
    je .Lwg_fallback
    call wg_parse
    jnc .Lwg_fallback
    # Each interior node schedules its children only once. Low bit
    # marks a pending op.
    call wg_masks
    call wg_clamps
    mov ecx,[rbp+8]
    mov r10d,ecx
    mov r11,-1
    shl r11,cl                     # parameter slots start occupied
    mov edi,offset image           # unused until module serialization
.Lwg_visit:
    cmp rdi,offset image_end-11
    ja .Lwg_fallback
    cmp r15,offset wg_stack
    je .Lwg_commit
    sub r15,8
    mov rbx,[r15]
    btr rbx,0
    jc .Lwg_emit
    dec dword ptr [rbx+WG_USES]
    mov eax,[rbx+WG_LOCAL]
    test eax,eax
    jns .Lwg_get
    cmp byte ptr [rbx+WG_OP],0x42
    je .Lwg_literal
    cmp r15,offset wg_stack+(WG_LIMIT*3-3)*8
    ja .Lwg_fallback
    lea rax,[rbx+1]
    mov [r15],rax
    add r15,8
    mov ecx,3
1:  dec ecx
    mov rax,[rbx+WG_LEFT+rcx*8]
    test rax,rax
    jz 2f
    mov [r15],rax
    add r15,8
2:  test ecx,ecx
    jnz 1b
    jmp .Lwg_visit
.Lwg_get:
    cmp dword ptr [rbx+WG_USES],0
    jne 1f
    bts r11,rax
1:  wb 0x20
    call w_byte
    jmp .Lwg_visit
.Lwg_literal:
    mov rsi,[rbx+WG_BYTES]
    mov ecx,[rbx+WG_LEN]
    call w_copy
    # Reload short constants when materializing is at least as cheap
    # as a single constant plus tee and all subsequent local.gets.
    mov eax,[rbx+WG_LEN]
    sub eax,2
    imul eax,[rbx+WG_USES]
    cmp eax,2
    jle .Lwg_visit
    jmp .Lwg_save
.Lwg_emit:
    mov al,[rbx+WG_OP]
    call w_byte
    cmp dword ptr [rbx+WG_USES],0
    je .Lwg_visit
.Lwg_save:
    bsf rax,r11
    jz .Lwg_fallback
    btr r11,rax
    mov [rbx+WG_LOCAL],eax
    lea rcx,[rax+1]
    cmp ecx,r10d
    cmova r10d,ecx
    wb 0x22
    call w_byte
    jmp .Lwg_visit

.Lwg_commit:
    sub r10d,[rbp+8]
    mov rcx,rdi
    sub rcx,offset image
    mov rax,r13
    sub rax,r12
    cmp rcx,rax
    ja .Lwg_fallback
    cmp r10d,[rbp+12]
    ja .Lwg_fallback
    mov [rbp+12],r10d
    mov rdi,r12
    mov esi,offset image
    call w_copy
    done
.Lwg_fallback:
    mov rdi,r13
    done

wg_new:
    mov rdx,r14
    add r14,WG_SIZE
    mov qword ptr [rdx+WG_OP],0
    mov dword ptr [rdx+WG_LOCAL],-1
    mov qword ptr [rdx+WG_LEFT],0
    mov qword ptr [rdx+WG_RIGHT],0
    mov qword ptr [rdx+WG_TEST],0
    ret

# A mask only observes bits through its highest set bit. In a chain
# of additions and subtractions a constant with zeros in those bits
# contributes nothing. Do not rewrite a path shared with another use.
wg_masks:
    mov r8d,offset wg_nodes
.Lmask_next:
    cmp r8,r14
    jae .Lmask_done
    mov rdx,r8
    add r8,WG_SIZE
    cmp byte ptr [rdx+WG_OP],0x83
    jne .Lmask_next
    mov rax,[rdx+WG_RIGHT]
    cmp byte ptr [rax+WG_OP],0x42
    jne .Lmask_next
    bsr rcx,[rax+WG_BITS]
    jz .Lmask_next
    mov r9,-2
    shl r9,cl
    not r9
.Lmask_path:
    mov rax,[rdx+WG_LEFT]
    cmp dword ptr [rax+WG_USES],1
    jne .Lmask_next
    mov ecx,[rax+WG_OP]
    and ecx,-2
    cmp ecx,0x7c
    jne .Lmask_next
    mov rcx,[rax+WG_RIGHT]
    cmp byte ptr [rcx+WG_OP],0x42
    jne .Lmask_descend
    test [rcx+WG_BITS],r9
    jnz .Lmask_descend
    dec dword ptr [rcx+WG_USES]
    mov rcx,[rax+WG_LEFT]
    mov [rdx+WG_LEFT],rcx
    jmp .Lmask_path
.Lmask_descend:
    mov rdx,rax
    jmp .Lmask_path
.Lmask_done:
    ret

# min(max(x, 0), h) for a positive signed constant h. Both comparisons
# can read x directly. The unsigned test accepts [0,h), leaving the
# signed test to choose between h for positive x and zero for negatives.
wg_clamps:
    cmp qword ptr [w_simd],0      # i64x2 has no unsigned less-than
    jne .Lclamp_done
    mov r8d,offset wg_nodes
.Lclamp_next:
    cmp r8,r14
    jae .Lclamp_done
    mov rdx,r8
    add r8,WG_SIZE
    cmp byte ptr [rdx+WG_OP],0x1b
    jne .Lclamp_next
    mov rax,[rdx+WG_LEFT]         # inner select
    mov rcx,[rdx+WG_RIGHT]        # h
    mov r9,[rdx+WG_TEST]          # max(x, 0) < h
    cmp byte ptr [rcx+WG_OP],0x42
    jne .Lclamp_next
    cmp qword ptr [rcx+WG_BITS],0
    jle .Lclamp_next
    cmp byte ptr [r9+WG_OP],0x53
    jne .Lclamp_next
    cmp dword ptr [r9+WG_USES],1
    jne .Lclamp_next
    cmp [r9+WG_LEFT],rax
    jne .Lclamp_next
    cmp [r9+WG_RIGHT],rcx
    jne .Lclamp_next
    cmp byte ptr [rax+WG_OP],0x1b
    jne .Lclamp_next
    cmp dword ptr [rax+WG_USES],2
    jne .Lclamp_next
    mov r10,[rax+WG_LEFT]         # x
    mov r11,[rax+WG_RIGHT]        # zero
    mov rsi,[rax+WG_TEST]         # x > 0
    cmp byte ptr [r11+WG_OP],0x42
    jne .Lclamp_next
    cmp qword ptr [r11+WG_BITS],0
    jne .Lclamp_next
    cmp byte ptr [rsi+WG_OP],0x55
    jne .Lclamp_next
    cmp [rsi+WG_LEFT],r10
    jne .Lclamp_next
    cmp [rsi+WG_RIGHT],r11
    jne .Lclamp_next
    mov [rax+WG_LEFT],rcx         # select(h, 0, x > 0)
    mov [rdx+WG_LEFT],r10
    mov [rdx+WG_RIGHT],rax
    mov [r9+WG_LEFT],r10
    mov dword ptr [r9+WG_OP],0x54 # x <_u h
    dec dword ptr [rax+WG_USES]
    inc dword ptr [r10+WG_USES]
    jmp .Lclamp_next
.Lclamp_done:
    ret
