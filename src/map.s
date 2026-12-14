# Optional KMAP0001 sidecar. Only the main source contributes code.
str map_flag, "--map"
str map_suffix, ".kmap"
.bss
mapping: .quad 0
map_name: .quad 0
map_base: .quad 0
map_decl: .quad 0
.text
map_input:
    cmp qword ptr [mapping],0
    je 1f
    cmp qword ptr [laws_only],0
    jne 1f
    push rsi
    mov eax,9
    xor edi,edi
    mov esi,56+16*1048576
    mov edx,3
    mov r10d,34
    mov r8,-1
    xor r9d,r9d
    syscall
    cmp rax,-4095
    jae io_error
    mov [map_base],rax
    mov r8,rax
    mov rdx,0x3130303050414d4b
    mov [r8],rdx
    pop rdi
    mov esi,offset source
    mov rax,rdi
    sub rax,rsi
    mov [r8+8],rax
    call host_checksum
    mov [r8+16],eax
    mov rsi,rdi
1:  ret

map_end:
    xor edx,edx
    jmp map_line
map_here:
    mov rdx,[here]
map_line:
    mov r8,[map_base]
    test r8,r8
    jz 3f
    mov rax,[code_end]
    sub rax,offset image
    mov rcx,[r8+40]
    shl rcx,4
    lea r9,[r8+rcx+48]
    test rcx,rcx
    jz 2f
    cmp rax,[r9-16]
    jne 1f
    mov [r9-8],rdx
    ret
1:  cmp rdx,[r9-8]
    je 3f
2:  cmp rcx,16*1048576
    jae large
    mov [r9],rax
    mov [r9+8],rdx
    inc qword ptr [r8+40]
3:  ret

# Publish before the executable. A stale sidecar fails the locator's
# checks after interruption. The two renames are not a transaction.
map_publish:
    cmp qword ptr [mapping],0
    je 1f
    save
    mov r12,[map_name]
    cat r13,r12,tmp_suffix
    mov r14,[map_base]
    mov rax,[code_end]
    mov edx,[rax-4]
    mov [r14+32],rdx
    sub rax,offset image
    mov [r14+24],rax
    mov r15,[r14+40]
    shl r15,4
    add r15,56
    mov rsi,r14
    lea rdi,[r14+r15-8]
    call host_checksum
    mov [rdi],eax
    mov eax,2
    mov rdi,r13
    mov esi,193
    mov edx,420
    syscall
    test rax,rax
    js io_error
    mov rdi,rax
    mov rsi,r14
    mov rdx,r15
    call write_all
    mov eax,3
    syscall
    test rax,rax
    js io_error
    mov eax,82
    mov rdi,r13
    mov rsi,r12
    syscall
    test rax,rax
    js io_error
    done
1:  ret
