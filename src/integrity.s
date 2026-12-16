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
    cmp rcx,41
    jb bad_image
    cmp dword ptr [image],0x3143534b
    jne 1f
    # KSC1 adds a capacity word before the trailer, outside the code.
    mov eax,[image+12]
    lea rdx,[rcx-12]
    cmp rax,rdx
    jae bad_image
    mov eax,[image+rcx-12]
    add rax,80
    mov edx,[image+8]
    cmp rax,rdx
    ja bad_image
    jmp 2f
1:  cmp dword ptr [image],0x314d534b
    jne .Laudit_pure
2:  cmp dword ptr [image+8],80
    jb bad_image
    cmp dword ptr [image+8],536870912
    ja bad_image
    jmp .Laudit_module
.Laudit_pure:
    cmp dword ptr [image],0x314d504b
    jne .Laudit_elf
    cmp dword ptr [image+8],32
    ja bad_image
.Laudit_module:
    cmp rcx,[image+16]
    jne bad_image
    cmp qword ptr [image+24],1048576
    ja bad_image
    mov eax,[image+12]
    cmp eax,32
    jb bad_image
    lea rdx,[rcx-8]
    cmp rax,rdx
    jae bad_image
    cmp dword ptr [image+4],62
    je .Laudit_crc
    cmp dword ptr [image+4],183
    jne bad_image
    or eax,ecx
    test al,3
    jnz bad_image
    jmp .Laudit_crc
.Laudit_elf:
    cmp rcx,184
    jb bad_image
    cmp dword ptr [image],0x464c457f
    jne bad_image
    cmp rcx,[image+96]
    jne bad_image
    cmp rcx,[image+104]
    jne bad_image
.Laudit_crc:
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
    error "E48 malformed or damaged Metal executable"
