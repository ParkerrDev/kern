.intel_syntax noprefix
.include "src/redundancy.s"
.global _start
.text
_start:
    mov r11,[rsp]
    sub rsp,24
    mov rdx,rsp
    cmp r11,2
    je no_quorum
    cmp r11,3
    je bad_watch
    xor r9d,r9d
    mov r10,0xabaabbccddee0123
test_bit:
    mov [rdx],r10
    mov [rdx+8],r10
    mov [rdx+16],r10
    # BTC on memory treats the three copies as one 192-bit bit string.
    btc qword ptr [rdx],r9
    recover_word
    cmp rax,r10
    jne failed
    cmp [rdx],r10
    jne failed
    cmp [rdx+8],r10
    jne failed
    cmp [rdx+16],r10
    jne failed
    inc r9d
    cmp r9d,192
    jb test_bit
    xor edi,edi
    jmp finish
no_quorum:
    mov qword ptr [rdx],1
    mov qword ptr [rdx+8],2
    mov qword ptr [rdx+16],3
    recover_word
    jmp failed
bad_watch:
    mov eax,3
    watch_bool
failed:
    mov edi,1
finish:
    mov eax,60
    syscall
.section .note.GNU-stack,"",@progbits
