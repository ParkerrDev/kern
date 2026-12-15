# Native byte decoding for Linux. Copy each position-independent routine
# only when called. All extents are compiler-provided byte counts.
.text

# Read bits backwards from a padded buffer. The header check accounts
# for a full unaligned load even for the empty field at the upper bound.
# R13D is a bit offset, ECX the field width. RAX receives the value.
.macro zread limit
    cmp ecx,\limit
    ja .Lz_error
    sub r13d,ecx
    jb .Lz_error
    cmp r13d,[rdx+16]
    jb .Lz_error
    mov eax,1
    shl eax,cl
    dec eax
    mov esi,r13d
    shr esi,3
    mov rsi,[r8+rsi]
    mov ecx,r13d
    and ecx,7
    shr rsi,cl
    and eax,esi
.endm

.macro znext state,reg,max
    movzx ecx,byte ptr [rdx+64+8*\state+6]
    zread \max
    movzx \reg,word ptr [rdx+64+8*\state+4]
    add \reg,eax
.endm

# zstdseq(history, plan, input, literals). Plan has a 64-byte header
# and 1536 eight-byte states. State indices are checked before use.
tx_zstdseq:
    push rbp
    push rbx
    push r12
    push r13
    push r14
    push r15
    cmp rcx,12352
    jb .Lz_error
    mov r12d,[rdx]
    mov eax,[rdx+4]
    cmp r12d,eax
    ja .Lz_error
    cmp rax,rsi
    ja .Lz_error
    mov r15d,[rdx+12]
    lea rax,[r15+4]
    cmp rax,r11
    ja .Lz_error
    mov r13d,[rdx+20]
    cmp r13d,[rdx+16]
    jb .Lz_error
    mov eax,r13d
    shr eax,3
    add eax,8
    cmp rax,r9
    ja .Lz_error
    mov r14d,[rdx+24]
    lea eax,[r14-1]
    cmp eax,98046
    ja .Lz_error
    mov ebx,[rdx+40]
    mov ebp,[rdx+44]
    mov r11d,[rdx+48]
    jmp .Lz_loop

.Lz_step:
    znext rbx,ebx,9
    znext rbp,ebp,9
    znext r11,r11d,8
.Lz_loop:
    cmp ebx,512
    jae .Lz_error
    lea eax,[rbp-1024]
    cmp eax,512
    jae .Lz_error
    lea eax,[r11-512]
    cmp eax,256
    jae .Lz_error
    movzx ecx,byte ptr [rdx+64+8*r11+7]
    movzx eax,byte ptr [rdx+64+8*rbp+7]
    or eax,ecx
    or al,[rdx+64+8*rbx+7]
    jnz .Lz_extra
    mov eax,[rdx+64+8*r11]
    mov r9d,[rdx+64+8*rbp]
    mov esi,[rdx+64+8*rbx]
.Lz_length:
    # RSI literal bytes, R9 match bytes, RAX offset code.
    # All sums use widened values. A short literal may fill at most
    # three bytes of the immediately following match.
    cmp r9,3
    jb .Lz_error
    cmp rsi,r15
    ja .Lz_error
    sub r15,rsi
    add r12,rsi
    lea rcx,[r12+r9]
    cmp ecx,[rdx+4]
    ja .Lz_error
    shr rcx,32
    jnz .Lz_error
    cmp rax,1
    jne .Lz_offset
    test rsi,rsi
    jz .Lz_older
    mov eax,[rdx+28]
.Lz_distance:
    test eax,eax
    jz .Lz_error
    cmp eax,[rdx+8]
    ja .Lz_error
    cmp rax,r12
    ja .Lz_error
    test rsi,rsi
    jz .Lz_match
    cmp rsi,4
    ja .Lz_literals
    sub r12,rsi
    mov ecx,[r10]
    mov [rdi+r12],ecx
    add r12,rsi
    add r10,rsi
.Lz_match:
    # Two eight-byte stores cover a short match. Check the distance
    # first so the second load can only use bytes already written.
    lea rsi,[rdi+r12]
    sub rsi,rax
    cmp eax,8
    jb .Lz_forward
    cmp r9,8
    jb .Lz_small
    cmp r9,16
    ja .Lz_wide
.Lz_tail:
    lea rcx,[r9-8]
    mov rax,[rsi]
    mov [rdi+r12],rax
    mov rax,[rsi+rcx]
    add r12,r9
    mov [rdi+r12-8],rax
.Lz_more:
    dec r14d
    jnz .Lz_step
    cmp r13d,[rdx+16]
    jne .Lz_error
    mov [rdx],r12d
    mov eax,[rdx+12]
    sub eax,r15d
    mov [rdx+52],eax
    xor eax,eax
.Lz_done:
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    pop rbp
    ret
.Lz_error:
    mov eax,1
    jmp .Lz_done

.Lz_extra:
    # At most 31, 16, 16 bits in offset, match and literal order.
    xor eax,eax
    test ecx,ecx
    jz 1f
    zread 31
1:  mov r9d,[rdx+64+8*r11]
    add r9,rax
    mov rax,r9
    shr rax,32
    jnz .Lz_error
    mov [rdx+56],r9d
    movzx ecx,byte ptr [rdx+64+8*rbp+7]
    xor eax,eax
    test ecx,ecx
    jz 1f
    zread 16
1:  mov r9d,[rdx+64+8*rbp]
    add r9,rax
    movzx ecx,byte ptr [rdx+64+8*rbx+7]
    xor eax,eax
    test ecx,ecx
    jz 1f
    zread 16
1:  mov esi,[rdx+64+8*rbx]
    add rsi,rax
    mov eax,[rdx+56]
    jmp .Lz_length

.Lz_offset:
    cmp eax,3
    ja .Lz_new
    test eax,eax
    jz .Lz_error
    cmp rsi,1
    adc eax,0
    cmp eax,2
    je .Lz_older
    cmp eax,3
    jne .Lz_minus
    mov eax,[rdx+36]
    jmp .Lz_rotate
.Lz_minus:
    mov eax,[rdx+28]
    sub eax,1
    jb .Lz_error
    jmp .Lz_rotate
.Lz_new:
    sub eax,3
.Lz_rotate:
    mov ecx,[rdx+32]
    mov [rdx+36],ecx
    jmp .Lz_swap
.Lz_older:
    mov eax,[rdx+32]
.Lz_swap:
    mov ecx,[rdx+28]
    mov [rdx+32],ecx
    mov [rdx+28],eax
    jmp .Lz_distance

.Lz_literals:
    push rdi
    mov rcx,rsi
    add rdi,r12
    sub rdi,rsi
    mov rsi,r10
    rep movsb
    mov r10,rsi
    pop rdi
    jmp .Lz_match
.Lz_small:
    cmp r9,4
    jb .Lz_three
    mov eax,[rsi]
    mov [rdi+r12],eax
    mov eax,[rsi+r9-4]
    add r12,r9
    mov [rdi+r12-4],eax
    jmp .Lz_more
.Lz_three:
    movzx eax,word ptr [rsi]
    mov [rdi+r12],ax
    movzx eax,byte ptr [rsi+2]
    mov [rdi+r12+2],al
    add r12,3
    jmp .Lz_more
.Lz_wide:
    cmp r9,96
    ja .Lz_forward
.Lz_word:
    mov rax,[rsi]
    mov [rdi+r12],rax
    add rsi,8
    add r12,8
    sub r9,8
    cmp r9,16
    ja .Lz_word
    jmp .Lz_tail
.Lz_forward:
    # Forward copying is intentional when the source overlaps the
    # destination. Every iteration can read its predecessor's output.
    push rdi
    add rdi,r12
    mov rcx,r9
    rep movsb
    add r12,r9
    pop rdi
    jmp .Lz_more
tx_zstdseq_end:

# xxhstripes(state, input, start, n). Only complete 32-byte groups.
.macro stripe reg,offset
    mov rax,[rdx+\offset]
    imul rax,rbx
    add \reg,rax
    rol \reg,31
    imul \reg,r12
.endm

tx_xxhstripes:
    cmp rsi,32
    jb .Lxx_bad
    sub rcx,r8
    jb .Lxx_bad
    cmp r9,rcx
    ja .Lxx_bad
    test r9,31
    jnz .Lxx_bad
    test r9,r9
    jz .Lxx_ok
    push rbx
    push r12
    add rdx,r8
    lea rsi,[rdx+r9]
    mov r8,[rdi]
    mov r9,[rdi+8]
    mov r10,[rdi+16]
    mov r11,[rdi+24]
    mov rbx,14029467366897019727
    mov r12,11400714785074694791
.Lxx_loop:
    stripe r8,0
    stripe r9,8
    stripe r10,16
    stripe r11,24
    add rdx,32
    cmp rdx,rsi
    jb .Lxx_loop
    mov [rdi],r8
    mov [rdi+8],r9
    mov [rdi+16],r10
    mov [rdi+24],r11
    pop r12
    pop rbx
.Lxx_ok:
    xor eax,eax
    ret
.Lxx_bad:
    mov eax,1
    ret
tx_xxhstripes_end:

# huffread(out, input, book). One or four independent backwards bit
# streams share a table of (symbol, width) pairs. Validate the complete
# table first, then the actual bit count of each lane on every step.
.macro hinit reg,slot
    mov \reg,[r8+20+8*\slot]
    cmp [r8+16+8*\slot],ebp
    jb .Lhu_bad
    cmp \reg,[r8+16+8*\slot]
    jb .Lhu_bad
    mov eax,\reg
    shr eax,3
    add eax,4
    cmp rax,rcx
    ja .Lhu_bad
.endm
.macro hsymbol reg,word,slot,output
    lea ecx,[\reg+rbp]
    mov eax,ecx
    shr eax,3
    mov eax,[rdx+rax]
    and ecx,7
    shr eax,cl
    and eax,r13d
    movzx eax,word ptr [r8+64+2*rax]
    mov byte ptr [\output],al
    shr eax,8
    sub \word,eax
    cmp \word,[r8+16+8*\slot]
    jb .Lhu_bad
.endm
tx_huffread:
    push rbp
    push rbx
    push r12
    push r13
    push r14
    push r15
    cmp r9,64
    jb .Lhu_bad
    mov ebp,[r8+8]
    lea eax,[rbp-1]
    cmp eax,10
    ja .Lhu_bad
    mov r10,rcx
    mov ecx,ebp
    mov r13d,1
    shl r13d,cl
    mov rcx,r10
    lea rax,[64+2*r13]
    cmp rax,r9
    ja .Lhu_bad
    mov eax,[r8]
    mov r14d,[r8+4]
    lea rbx,[rax+r14]
    cmp rbx,rsi
    ja .Lhu_bad
    add rdi,rax
    xor eax,eax
.Lhu_validate:
    movzx ebx,byte ptr [r8+65+2*rax]
    test ebx,ebx
    jz .Lhu_bad
    cmp ebx,ebp
    ja .Lhu_bad
    inc eax
    cmp eax,r13d
    jb .Lhu_validate
    dec r13d
    hinit r9d,0
    cmp dword ptr [r8+12],1
    je .Lhu_single
    cmp dword ptr [r8+12],4
    jne .Lhu_bad
    hinit r10d,1
    hinit r11d,2
    hinit r12d,3
    neg ebp
    lea rsi,[r14+3]
    shr rsi,2
    lea rax,[rsi+rsi*2]
    lea rbx,[rdi+rax]
    sub r14,rax
    jb .Lhu_bad
    mov r15,rsi
    sub r15,r14
    test r14,r14
    je .Lhu_tail
.Lhu_four:
    hsymbol r9,r9d,0,rdi
    hsymbol r10,r10d,1,rdi+rsi
    hsymbol r11,r11d,2,rdi+2*rsi
    hsymbol r12,r12d,3,rbx
    inc rdi
    inc rbx
    dec r14
    jnz .Lhu_four
.Lhu_tail:
    test r15,r15
    jz .Lhu_lanes
.Lhu_three:
    hsymbol r9,r9d,0,rdi
    hsymbol r10,r10d,1,rdi+rsi
    hsymbol r11,r11d,2,rdi+2*rsi
    inc rdi
    dec r15
    jnz .Lhu_three
.Lhu_lanes:
    cmp r10d,[r8+24]
    jne .Lhu_bad
    cmp r11d,[r8+32]
    jne .Lhu_bad
    cmp r12d,[r8+40]
    jne .Lhu_bad
    jmp .Lhu_end
.Lhu_single:
    neg ebp
    test r14,r14
    je .Lhu_end
.Lhu_loop:
    hsymbol r9,r9d,0,rdi
    inc rdi
    dec r14
    jne .Lhu_loop
.Lhu_end:
    cmp r9d,[r8+16]
    jne .Lhu_bad
    xor eax,eax
.Lhu_done:
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    pop rbp
    ret
.Lhu_bad:
    mov eax,1
    jmp .Lhu_done
tx_huffread_end:

# Validate one Linux dirent64 inside the returned byte count. Return
# width + 65536 * name length. Dot entries use a zero name length.
tx_dirrecord:
    xor eax,eax
    cmp rcx,rsi
    ja .Ldr_done
    sub rcx,rdx
    jb .Ldr_done
    cmp rcx,20
    jb .Ldr_done
    add rdi,rdx
    movzx edx,word ptr [rdi+16]
    inc eax
    cmp edx,20
    jb .Ldr_done
    cmp rdx,rcx
    ja .Ldr_done
    mov ecx,19
.Ldr_scan:
    movzx eax,byte ptr [rdi+rcx]
    test al,al
    jz .Ldr_nul
    cmp al,47
    je .Ldr_slash
    inc ecx
    cmp ecx,edx
    jb .Ldr_scan
.Ldr_missing:
    mov eax,3
    ret
.Ldr_slash:
    mov eax,2
    ret
.Ldr_nul:
    sub ecx,19
    jz .Ldr_missing
    mov eax,edx
    cmp byte ptr [rdi+19],46
    jne .Ldr_name
    cmp ecx,1
    je .Ldr_done
    cmp ecx,2
    jne .Ldr_name
    cmp byte ptr [rdi+20],46
    je .Ldr_done
.Ldr_name:
    shl ecx,16
    or eax,ecx
.Ldr_done:
    ret
tx_dirrecord_end:
