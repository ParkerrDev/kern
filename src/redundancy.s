# rdx addresses the three adjacent copies of a kept local.
# Full-word voting corrects one arbitrary bad word. No pair means no result.
.macro recover_word
    mov rax,[rdx]
    mov rcx,[rdx+8]
    mov r8,[rdx+16]
    cmp rax,rcx
    jne .Ldifferent\@
    cmp rax,r8
    je .Ldone\@
    mov [rdx+16],rax
    jmp .Ldone\@
.Ldifferent\@:
    cmp rax,r8
    jne .Llast_pair\@
    mov [rdx+8],rax
    jmp .Ldone\@
.Llast_pair\@:
    cmp rcx,r8
    jne .Lno_pair\@
    mov rax,rcx
    mov [rdx],rax
    jmp .Ldone\@
.Lno_pair\@:
    mov edi,66
    mov eax,60
    syscall
    ud2
.Ldone\@:
.endm

.macro watch_bool
    cmp rax,1
    je .Lpass\@
    mov edi,67
    mov eax,60
    syscall
    ud2
.Lpass\@:
.endm
