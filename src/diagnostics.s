# Newline-delimited diagnostics on stderr. Escape each path byte as the
# corresponding U+00xx scalar, so even Linux paths with invalid UTF-8 round trip.
.data
json_fd: .quad 2
.bss
json_mode: .quad 0
countermodel: .quad 0
json_chunk: .skip 4096
.section .rodata
json_flag: .asciz "--json"
json_hex: .ascii "0123456789abcdef"
json_open: .asciz "{\"level\":\"error\",\"code\":\""
json_file: .asciz "\",\"path\":"
json_line: .asciz ",\"line\":"
json_text: .asciz ",\"message\":"
json_model: .asciz ",\"model\":"
json_end: .asciz "}\n"
json_null: .asciz "null"
json_raw: .asciz "{\"level\":\"warning\",\"code\":\"W01\",\"message\":\"raw code is outside verification\"}\n"
json_check: .asciz "{\"level\":\"info\",\"action\":\"check\",\"success\":true}\n"
json_audit: .asciz "{\"level\":\"info\",\"action\":\"audit\",\"crc32c\":true}\n"
.text
json_value:
    test rdi,rdi
    jnz 1f
    mov edi,offset json_null
    cmp qword ptr [json_fd],1
    je symbol_print
    jmp say
1:  save
    mov r12,rdi
    mov ebx,offset json_chunk
    mov byte ptr [rbx],34
    inc rbx
2:  cmp rbx,offset json_chunk+4088
    jb 3f
    call json_flush
3:  movzx eax,byte ptr [r12]
    test al,al
    jz 6f
    inc r12
    cmp al,32
    jb 5f
    cmp al,127
    jae 5f
    cmp al,34
    je 5f
    cmp al,92
    je 5f
    mov [rbx],al
    inc rbx
    jmp 2b
5:  mov dword ptr [rbx],0x3030755c
    mov edx,eax
    shr eax,4
    and edx,15
    mov al,[json_hex+rax]
    mov dl,[json_hex+rdx]
    mov [rbx+4],al
    mov [rbx+5],dl
    add rbx,6
    jmp 2b
6:  mov byte ptr [rbx],34
    inc rbx
    call json_flush
    done
json_flush:
    mov rdi,[json_fd]
    mov esi,offset json_chunk
    mov rdx,rbx
    sub rdx,rsi
    mov rbx,rsi
    jmp write_all

json_fail:
    mov r12,rdi
    mov edi,offset json_open
    call say
    mov edi,2
    mov rsi,r12
    mov edx,3
    call write_all
    mov edi,offset json_file
    call say
    mov rdi,[filename]
    call json_value
    mov edi,offset json_line
    call say
    mov rdi,[here]
    call decimal
    call say
    mov edi,offset json_text
    call say
    lea rdi,[r12+4]
    call json_value
    mov edi,offset json_model
    call say
    mov rdi,[countermodel]
    call json_value
    mov edi,offset json_end
    call say
    jmp bad_exit
