# Single lookahead token. Names carry a prefix for SMT identifier hygiene.
.equ ID,256
.equ NUM,257
.equ STRING,258
.equ FN,259
.equ LAW,260
.equ NEVER,261
.equ DEF,262
.equ RAW,263
.equ REQ,264
.equ ENS,265
.equ LET,266
.equ PROVE,267
.equ IF,268
.equ ELSE,269
.equ TRUE,270
.equ FALSE,271
.equ ASM,272
.equ BYTES,273
.equ FOLD,274
.equ K_IN,275
.equ INV,276
.equ LEN_FN,277
.equ KEEP,278
.equ WATCH,279
.equ BOTH,280
.equ K_EQ,281
.equ K_NE,282
.equ K_LE,283
.equ K_GE,284
.equ K_AND,285
.equ K_OR,286
.section .rodata
keywords: .asciz "fn","law","never","def","raw","req","ens","let","prove","if","else","true","false","asm","bytes","fold","in","inv","len","keep","watch","both",""
pairs: .ascii "==!=<=>=&&||"
.bss
cursor: .quad 0
tok: .quad 0
lexeme: .quad 0
last_line: .quad 0
.text
expect:
    cmp rdi,[tok]
    je next
    error "E02 unexpected token or missing delimiter"
name:
    cmp qword ptr [tok],ID
    jne 1f
    push [lexeme]
    call next
    pop rax
    ret
1:  error "E03 expected a name"
next:
    mov rax,[here]
    mov [last_line],rax
    mov r8,[cursor]
.Lskip:
    movzx eax,byte ptr [r8]
    test al,al
    jz .Leof
    cmp al,35
    je .Lcomment
    cmp word ptr [r8],0x2f2f
    je .Lcomment
    cmp al,32
    ja .Ltoken
    cmp al,10
    jne 1f
    inc qword ptr [line]
1:  inc r8
    jmp .Lskip
.Lcomment:
    cmp byte ptr [r8],0
    je .Leof
    cmp byte ptr [r8],10
    je .Lskip
    inc r8
    jmp .Lcomment
.Leof:
    mov qword ptr [tok],0
    ret
.Ltoken:
    mov rdx,[line]
    mov [here],rdx
    mov r9,r8
    cmp al,34
    je .Lstring
    mov dl,al
    or dl,32
    sub dl,97
    cmp dl,25
    jbe .Lident
    cmp al,95
    je .Lident
    sub al,48
    cmp al,9
    jbe .Lnumber
    mov ecx,0
1:  mov ax,[r8]
    cmp ax,[pairs+rcx*2]
    je 2f
    inc ecx
    cmp ecx,6
    jb 1b
    movzx eax,byte ptr [r8]
    inc r8
    jmp .Lsave
2:  lea eax,[rcx+K_EQ]
    add r8,2
    jmp .Lsave
.Lnumber:
    mov ecx,NUM
1:  inc r8
    mov al,[r8]
    sub al,48
    cmp al,9
    jbe 1b
    jmp .Lstore
.Lstring:
    inc r9
1:  inc r8
    cmp byte ptr [r8],34
    je 2f
    cmp byte ptr [r8],32
    jae 1b
    error "E04 unterminated instruction string"
2:  mov ecx,STRING
    jmp .Lstore
.Lident:
    mov ecx,ID
1:  inc r8
    mov al,[r8]
    cmp al,95
    je 1b
    mov dl,al
    or dl,32
    sub dl,97
    cmp dl,25
    jbe 1b
    sub al,48
    cmp al,9
    jbe 1b
.Lstore:
    mov rdi,[heap]
    cmp qword ptr [symbols_base],0
    je .Lno_index
    cmp ecx,ID
    jne .Lno_index
    cmp rdi,offset script-1044
    jae large
    mov rdx,[here]
    mov [rdi],rdx
    mov rdx,r9
    sub rdx,offset source
    mov [rdi+8],rdx
    add rdi,16
.Lno_index:
    cmp rdi,offset script-1028
    jae large
    mov [lexeme],rdi
    cmp ecx,ID
    jne 1f
    mov word ptr [rdi],0x5f76
    add rdi,2
1:  mov rax,r8
    sub rax,r9
    cmp rax,1024
    ja large
    mov r10d,ecx
    mov rcx,rax
    mov rsi,r9
    rep movsb
    mov byte ptr [rdi],0
    inc rdi
    mov [heap],rdi
    mov eax,r10d
    cmp eax,STRING
    jne 2f
    inc r8
2:  cmp eax,ID
    jne .Lsave
    mov r10d,FN
    mov r11d,offset keywords
3:  mov rdi,[lexeme]
    add rdi,2
    mov rsi,r11
    call streq
    je 5f
4:  inc r11
    cmp byte ptr [r11-1],0
    jne 4b
    inc r10d
    cmp byte ptr [r11],0
    jne 3b
    mov eax,ID
    jmp .Lsave
5:  mov eax,r10d
.Lsave:
    cmp eax,ID
    jne 1f
    cmp qword ptr [task_mode],0
    je 1f
    call task_keyword
1:
    mov [tok],rax
    mov [cursor],r8
    ret
