# Read one bounded ASCII trace. Feed and z carry across comma-separated
# groups. Each group chooses its own mode, including all packed points.
.text
path_parse:
    save
    mov rsi,[geo_begin]
    mov rdi,[geo_end]
    mov rax,rdi
    sub rax,rsi
    cmp rax,262144
    ja large
    xor r14d,r14d
    xor r15d,r15d
    call path_space
    call path_rate
path_group:
    cmp rsi,rdi
    jae geo_invalid
    cmp byte ptr [rsi],'@'
    jne path_mode
    test r15,r15
    jz geo_invalid
    inc rsi
    call path_rate
path_mode:
    cmp rsi,rdi
    jae geo_invalid
    mov r13d,1
    cmp byte ptr [rsi],'!'
    jne 1f
    xor r13d,r13d
    inc rsi
    cmp rsi,rdi
    jae geo_invalid
1:  movzx r8d,byte ptr [rsi]
    cmp r8b,':'
    je path_packed
    cmp r8b,'^'
    je path_packed

    call path_number
    mov rbx,rax
    call path_separator
    call path_number
    mov rbp,rax
    call path_space
    je 1f
    cmp rsi,rdi
    jae 1f
    cmp byte ptr [rsi],','
    je 1f
    call path_number
    mov r14,rax
1:  call path_store
    jmp path_delimiter

path_packed:
    inc rsi
1:  call path_pair
    mov rbx,rax
    call path_pair
    mov rbp,rax
    cmp r8b,'^'
    jne 2f
    call path_pair
    mov r14,rax
2:  call path_store
    cmp rsi,rdi
    jae path_end
    movzx ecx,byte ptr [rsi]
    sub ecx,'0'
    cmp ecx,9
    jbe 1b

path_delimiter:
    call path_space
    cmp rsi,rdi
    jae path_end
    cmp byte ptr [rsi],','
    jne geo_invalid
    inc rsi
    call path_space
    jmp path_group
path_end:
    mov [geo_count],r15
    done

path_store:
    cmp r15,256
    jae large
    mov [geo_x+r15*8],rbx
    mov [geo_y+r15*8],rbp
    mov [geo_z+r15*8],r14
    mov [geo_feed+r15*8],r12
    mov [geo_mode+r15*8],r13
    inc r15
    ret

path_rate:
    call path_number
    test rax,rax
    jle geo_invalid
    mov r12,rax
path_separator:
    call path_space
    je geo_invalid
    ret

# ZF means no separator. Other ASCII controls are never whitespace.
path_space:
    mov rdx,rsi
1:  cmp rsi,rdi
    jae 3f
    movzx ecx,byte ptr [rsi]
    cmp cl,32
    je 2f
    cmp cl,9
    je 2f
    cmp cl,10
    je 2f
    cmp cl,13
    jne 3f
2:  inc rsi
    jmp 1b
3:  cmp rsi,rdx
    ret

# Only packed fields admit leading zeroes. All decimal prefixes fit in
# 32 bits because the previous prefix was at most one million.
path_number:
    cmp rsi,rdi
    jae geo_invalid
    xor edx,edx
    cmp byte ptr [rsi],'-'
    jne 1f
    inc edx
    inc rsi
    cmp rsi,rdi
    jae geo_invalid
1:  movzx eax,byte ptr [rsi]
    sub eax,'0'
    cmp eax,9
    ja geo_invalid
    inc rsi
    test eax,eax
    jnz 2f
    test edx,edx
    jnz geo_invalid
    ret
2:  cmp rsi,rdi
    jae 3f
    movzx ecx,byte ptr [rsi]
    sub ecx,'0'
    cmp ecx,9
    ja 3f
    imul eax,eax,10
    add eax,ecx
    cmp eax,1000000
    ja geo_invalid
    inc rsi
    jmp 2b
3:  test edx,edx
    jz 4f
    neg rax
4:  ret

path_pair:
    lea rax,[rsi+2]
    cmp rax,rdi
    ja geo_invalid
    movzx eax,byte ptr [rsi]
    movzx ecx,byte ptr [rsi+1]
    sub eax,'0'
    sub ecx,'0'
    cmp eax,9
    ja geo_invalid
    cmp ecx,9
    ja geo_invalid
    imul eax,eax,10
    add eax,ecx
    add rsi,2
    ret
