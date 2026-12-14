.macro monitor_failure code,module
    .if \module
    mov eax,\code
    jmp r15
    .else
    mov edi,\code
    mov eax,60
    syscall
    ud2
    .endif
.endm

# rdx addresses the three adjacent copies of a kept local.
# Full-word voting corrects one arbitrary bad word. No pair means no result.
.macro recover_word module=0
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
    monitor_failure 66,\module
.Ldone\@:
.endm

# If the first pair disagrees, the last two must agree with each other
# and one of the first two. Refuse any split without three equal words.
.macro recover_four module=0
    mov rax,[rdx]
    mov rcx,[rdx+8]
    mov r8,[rdx+16]
    cmp rax,rcx
    jne .Lsplit\@
    cmp rax,r8
    je .Lrepair\@
    cmp rax,[rdx+24]
    je .Lrepair\@
    jmp .Lrefuse\@
.Lsplit\@:
    cmp r8,[rdx+24]
    jne .Lrefuse\@
    cmp rax,r8
    je .Lrepair\@
    cmp rcx,r8
    jne .Lrefuse\@
    mov rax,r8
.Lrepair\@:
    mov [rdx],rax
    mov [rdx+8],rax
    mov [rdx+16],rax
    mov [rdx+24],rax
    jmp .Ldone\@
.Lrefuse\@:
    monitor_failure 66,\module
.Ldone\@:
.endm

.macro watch_bool module=0
    cmp rax,1
    je .Lpass\@
    monitor_failure 67,\module
.Lpass\@:
.endm
