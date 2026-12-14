.include "src/crc.inc"

str audit_verb, "audit"
str intact, "CRC-32C matches\n"
.text
# Inspect an on-disk file without executing or mapping its instructions.
audit_image:
    mov eax,2
    mov rdi,[filename]
    xor esi,esi
    xor edx,edx
    syscall
    test rax,rax
    js io_error
    mov rdi,rax
    mov esi,offset image
1:  mov edx,offset image_end+1
    sub rdx,rsi
    xor eax,eax
    syscall
    test rax,rax
    js io_error
    jz 2f
    add rsi,rax
    cmp rsi,offset image_end
    ja bad_image
    jmp 1b
2:  mov eax,3
    syscall
    mov rcx,rsi
    sub rcx,offset image
    cmp rcx,184
    jb bad_image
    cmp dword ptr [image],0x464c457f
    jne bad_image
    cmp rcx,[image+96]
    jne bad_image
    cmp rcx,[image+104]
    jne bad_image
    lea rdi,[rsi-4]
    cmp dword ptr [rdi-4],0x314e524b
    jne bad_image
    mov esi,offset image
    call host_checksum
    cmp eax,[rdi]
    jne bad_image
    mov edi,offset intact
    cmp qword ptr [json_mode],0
    je 1f
    mov edi,offset json_audit
1:
    call say
    jmp success
bad_image:
    error "E48 malformed or damaged Kern executable"
