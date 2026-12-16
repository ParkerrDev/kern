.intel_syntax noprefix
.include "src/crc.inc"

.equ SOURCE_LIMIT, 8388608
.equ IMAGE_LIMIT, 16777216
.equ ROW_LIMIT, 1048576
.equ MAP_LIMIT, 56 + 16 * ROW_LIMIT

.section .rodata
usage:     .asciz "usage: metallang-locate SOURCE MAP ARTIFACT OFFSET\n"
invalid:   .asciz "metallang-locate: expected a decimal or hexadecimal file offset\n"
unmapped:  .asciz "metallang-locate: offset has no source line\n"
io_error:  .asciz "metallang-locate: cannot read a bounded regular file\n"
bad_map:   .asciz "metallang-locate: invalid or damaged source map\n"
bad_input: .asciz "metallang-locate: source or artifact is invalid or stale\n"
.balign 8
ignore_pipe: .quad 1,0,0,0

.bss
.balign 8
stat_buf: .skip 144
label:    .skip 24
source:   .skip SOURCE_LIMIT+1
.balign 8
image:    .skip IMAGE_LIMIT+1
.balign 8
mapping:  .skip MAP_LIMIT+1

.text
.global _start
_start:
    cld
    mov rbp,rsp
    cmp qword ptr [rbp],5
    jne .Lusage
    mov eax,13                    # rt_sigaction(SIGPIPE, SIG_IGN)
    mov edi,13
    mov esi,offset ignore_pipe
    xor edx,edx
    mov r10d,8
    syscall
    test rax,rax
    js .Lio

    mov rdi,[rbp+40]
    call parse_offset
    mov r15,rax
    mov rdi,[rbp+24]
    mov esi,offset mapping
    mov edx,MAP_LIMIT
    call load_file
    mov r14,rax
    cmp r14,72                    # 48-byte header, one row, u64 CRC
    jb .Lmap
    mov rax,0x3130303050414d4b   # KMAP0001
    cmp [mapping],rax
    jne .Lmap
    mov rax,[mapping+40]
    test rax,rax
    jz .Lmap
    cmp rax,ROW_LIMIT
    ja .Lmap
    shl rax,4
    add rax,56
    cmp rax,r14
    jne .Lmap
    mov esi,offset mapping
    lea rdi,[rsi+r14-8]
    crc32c
    cmp rax,[rdi]                 # also rejects nonzero upper words
    jne .Lmap

    mov rdi,[rbp+16]
    mov esi,offset source
    mov edx,SOURCE_LIMIT
    call load_file
    mov r12,rax
    cmp r12,[mapping+8]
    jne .Lstale
    mov esi,offset source
    lea rdi,[rsi+r12]
    crc32c
    cmp rax,[mapping+16]
    jne .Lstale
    # Source records follow the compiler's LF numbering. A final LF is
    # part of the preceding line and does not create a phantom empty one.
    mov ebx,1
    mov esi,offset source
.Lcount:
    mov al,[rsi]
    test al,al
    jz .Lstale
    inc rsi
    cmp rsi,rdi
    je .Lcounted
    cmp al,10
    jne .Lcount
    inc ebx
    jmp .Lcount
.Lcounted:
    mov byte ptr [rdi],10         # sentinel for an unterminated final line

    mov rdi,[rbp+32]
    mov esi,offset image
    mov edx,IMAGE_LIMIT
    call load_file
    mov r13,rax
    cmp r13,[mapping+24]
    jne .Lstale
    cmp r13,184                   # Kern header plus marker and checksum
    jbe .Lstale
    cmp dword ptr [image],0x464c457f
    je .Lkern_image
    cmp dword ptr [image],0x314d544b
    jne .Lstale
.Lkern_image:
    cmp dword ptr [image+4],0x00010102
    jne .Lstale
    cmp word ptr [image+18],62
    je .Lmachine
    cmp word ptr [image+18],183
    jne .Lstale
.Lmachine:
    cmp [image+96],r13
    jne .Lstale
    cmp [image+104],r13
    jne .Lstale
    mov esi,offset image
    sub r13,4
    lea rdi,[rsi+r13]
    cmp dword ptr [rdi-4],0x314e524b    # KRN1
    jne .Lstale
    # Hashing a sealed file including its own CRC would always give
    # 0x48674bc7. Check the payload against both independent fields.
    crc32c
    cmp eax,[rdi]
    jne .Lstale
    cmp rax,[mapping+32]
    jne .Lstale
    cmp r15,r13
    jae .Lunmapped

    # Scan once, even after a hit. Reject invalid later rows instead of
    # making validation depend on the requested offset.
    mov esi,offset mapping+48
    mov rcx,[mapping+40]
    xor r8d,r8d                  # previous offset plus one
    xor r9d,r9d                  # last line at or before the query
.Lrow:
    mov rax,[rsi]
    mov rdx,[rsi+8]
    cmp rax,r8
    jb .Lmap
    cmp rax,r13
    ja .Lmap
    test rdx,rdx
    jnz .Lline
    cmp rcx,1                    # line zero ends the final user interval
    jne .Lmap
    test r8,r8
    jz .Lmap
    jmp .Lselect
.Lline:
    cmp rax,r13
    jae .Lmap
    cmp rdx,rbx
    ja .Lmap
.Lselect:
    cmp rax,r15
    cmovbe r9,rdx
    lea r8,[rax+1]
    add rsi,16
    dec rcx
    jnz .Lrow
    test r9,r9
    jz .Lunmapped

    mov rsi,[rbp+16]
    call string_length
    mov edi,1
    call write_all
    mov rax,r9
    mov esi,offset label+23
    mov byte ptr [rsi],10
    mov ecx,10
.Ldigit:
    xor edx,edx
    div rcx
    add dl,48
    dec rsi
    mov [rsi],dl
    test rax,rax
    jnz .Ldigit
    dec rsi
    mov byte ptr [rsi],58
    mov edx,offset label+24
    sub rdx,rsi
    call write_all

    mov esi,offset source
.Lline_start:
    dec r9
    jz .Lfound
.Lnext:
    inc rsi
    cmp byte ptr [rsi-1],10
    jne .Lnext
    jmp .Lline_start
.Lfound:
    xor edx,edx
.Lline_end:
    inc rdx
    cmp byte ptr [rsi+rdx-1],10
    jne .Lline_end
    call write_all
    xor edi,edi
    jmp .Lexit

# Parse into eax. Bounding every prefix by IMAGE_LIMIT prevents overflow
# even with an arbitrarily long decimal or hexadecimal argument.
parse_offset:
    mov esi,10
    cmp byte ptr [rdi],48
    jne .Ldecimal
    mov al,[rdi+1]
    or al,32
    cmp al,120
    jne .Ldecimal
    add rdi,2
    mov esi,16
.Ldecimal:
    cmp byte ptr [rdi],0
    je .Linvalid
    xor eax,eax
.Lparse:
    movzx ecx,byte ptr [rdi]
    sub ecx,48
    cmp ecx,9
    jbe .Ladd
    movzx ecx,byte ptr [rdi]
    or ecx,32
    sub ecx,97
    cmp ecx,5
    ja .Linvalid
    add ecx,10
.Ladd:
    cmp ecx,esi
    jae .Linvalid
    imul eax,esi
    add eax,ecx
    cmp eax,IMAGE_LIMIT
    jae .Lunmapped
    inc rdi
    cmp byte ptr [rdi],0
    jne .Lparse
    ret

# Read a regular file into a bounded private snapshot, never executable.
# Arguments are path, destination and capacity. The extra byte detects
# concurrent growth. fstat supplies an independent expected length.
load_file:
    mov r8,rsi
    mov r9,rdx
.Lopen:
    mov eax,2
    mov esi,0x80900               # O_RDONLY | O_NONBLOCK | O_NOCTTY | O_CLOEXEC
    xor edx,edx
    syscall
    cmp rax,-4
    je .Lopen
    test rax,rax
    js .Lio
    mov rdi,rax
.Lstat:
    mov eax,5
    mov esi,offset stat_buf
    syscall
    cmp rax,-4
    je .Lstat
    test rax,rax
    js .Lio
    mov eax,[stat_buf+24]
    and eax,0xf000
    cmp eax,0x8000
    jne .Lio
    mov r10,[stat_buf+48]
    test r10,r10
    jz .Lio
    cmp r10,r9
    ja .Lio
    mov rsi,r8
.Lread:
    lea rdx,[r8+r10+1]
    sub rdx,rsi
    xor eax,eax
    syscall
    cmp rax,-4
    je .Lread
    test rax,rax
    js .Lio
    jz .Leof
    add rsi,rax
    lea rax,[r8+r10]
    cmp rsi,rax
    ja .Lio
    jmp .Lread
.Leof:
    sub rsi,r8
    cmp rsi,r10
    jne .Lio
    mov eax,3
    syscall
    test rax,rax
    js .Lio
    mov rax,r10
    ret

string_length:
    xor edx,edx
.Llen:
    cmp byte ptr [rsi+rdx],0
    je .Llength
    inc rdx
    jmp .Llen
.Llength:
    ret

write_all:
    mov eax,1
    syscall
    cmp rax,-4
    je write_all
    test rax,rax
    jle .Lfailed
    add rsi,rax
    sub rdx,rax
    jnz write_all
    ret

.Lusage:
    mov esi,offset usage
    jmp .Lerror
.Linvalid:
    mov esi,offset invalid
    jmp .Lerror
.Lunmapped:
    mov esi,offset unmapped
    jmp .Lerror
.Lio:
    mov esi,offset io_error
    jmp .Lerror
.Lmap:
    mov esi,offset bad_map
    jmp .Lerror
.Lstale:
    mov esi,offset bad_input
.Lerror:
    call string_length
    mov edi,2
    call write_all
.Lfailed:
    mov edi,2
.Lexit:
    mov eax,60
    syscall
    ud2
.section .note.GNU-stack,"",@progbits
