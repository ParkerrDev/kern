.intel_syntax noprefix
# Standalone Linux x86-64. Match the compiler's 8 MiB source limit in
# both directions. No bytes are published until the entire file fits.
.equ MAX_SOURCE,8388608
.equ WORD,256
.equ VALUE,257
.equ COMMENT,258
.equ BEFORE_EXPR,259
.equ DECL,260
.equ FUNCTION,261
.equ RAW,262
.equ PROC,263
.equ ELSE,264
.equ PREFIX,265
.equ INFIX,266
.equ LOGIC,267
.equ CLAUSE,268
.equ TASK_EXPR,269
.equ AXIOM,270
.equ ASSUMING,271
.equ PROOF_REC,272
.equ GEOMETRY,273
.equ TASK,274
# Token kinds inside a short block.
.equ S_WORD,1
.equ S_KEY,2
.equ S_TEXT,3
.equ S_END,4
.equ S_STEP,5
.equ S_OPEN,6
.equ S_CLOSE,7
.equ S_GROUP,8
.equ S_OP,9
.equ S_COMMA,10
.equ S_NOTE,11

.section .rodata
usage:      .asciz "Usage: metalfmt [--check] FILE\n"
read_error: .asciz "metalfmt: cannot read file\n"
out_error:  .asciz "metalfmt: write failed\n"
size_error: .asciz "metalfmt: input or formatted output exceeds 8 MiB\n"
lex_error:  .asciz "metalfmt: invalid byte, string or token length\n"
pair_error: .asciz "metalfmt: unbalanced delimiters\n"
check_flag: .asciz "--check"
.balign 8
ignore_pipe: .quad 1,0,0,0

# Only names that change whitespace decisions need special treatment.
.macro keyword kind, name
    .short \kind
    .byte 2f-1f
1:  .ascii "\name"
2:
.endm
names:
    keyword BEFORE_EXPR, if
    keyword BEFORE_EXPR, match
    keyword DECL, enum
    keyword TASK_EXPR, while
    keyword TASK_EXPR, return
    keyword BEFORE_EXPR, prove
    keyword BEFORE_EXPR, watch
    keyword BEFORE_EXPR, in
    keyword CLAUSE, req
    keyword CLAUSE, ens
    keyword CLAUSE, inv
    keyword FUNCTION, fn
    keyword RAW, raw
    keyword DECL, law
    keyword DECL, never
    keyword DECL, def
    keyword PROOF_REC, rec
    keyword PROOF_REC, zip
    keyword AXIOM, axiom
    keyword AXIOM, layout
    keyword AXIOM, task
    keyword AXIOM, list
    keyword AXIOM, table
    keyword AXIOM, query
    keyword GEOMETRY, icon
    keyword GEOMETRY, solid
    keyword GEOMETRY, path
    keyword ASSUMING, assuming
    keyword PROC, proc
    keyword ELSE, else
    .short 0
pairs: .ascii "==!=<=>=+=-=*=/=%=&&||"
pairs_end:

.bss
.balign 8
check_only:    .skip 4
input_length:  .skip 4
stack_size:    .skip 4
indent:        .skip 4
column_start:  .skip 8
after_comment: .skip 4
saw_lf:        .skip 4
in_task:       .skip 4
data_kind:       .skip 4
short_word:    .skip 4
short_block:   .skip 4
source:        .skip MAX_SOURCE+8
output:        .skip MAX_SOURCE
delimiters:    .skip MAX_SOURCE

.text
.global _start
_start:
    cld
    mov rax,[rsp]
    cmp rax,2
    je .Lsingle
    cmp rax,3
    jne bad_usage
    mov rdi,[rsp+16]
    mov esi,offset check_flag
    mov ecx,8
    repe cmpsb
    jne bad_usage
    mov dword ptr [check_only],1
    mov rbp,[rsp+24]
    jmp .Lread
.Lsingle:
    mov rbp,[rsp+16]
    mov rdi,rbp
    mov esi,offset check_flag
    mov ecx,8
    repe cmpsb
    je bad_usage
.Lread:
    mov eax,13                    # rt_sigaction(SIGPIPE, SIG_IGN)
    mov edi,13
    mov esi,offset ignore_pipe
    xor edx,edx
    mov r10d,8
    syscall
    test rax,rax
    js bad_output
.Lopen:
    mov eax,2
    mov rdi,rbp
    mov esi,0x80000               # O_RDONLY | O_CLOEXEC
    xor edx,edx
    syscall
    cmp rax,-4
    je .Lopen
    test rax,rax
    js bad_read
    mov rdi,rax
    mov esi,offset source
.Lmore:
    xor eax,eax
    mov edx,offset source+MAX_SOURCE+1
    sub rdx,rsi
    syscall
    cmp rax,-4
    je .Lmore
    test rax,rax
    js bad_read
    jz .Lloaded
    add rsi,rax
    cmp rsi,offset source+MAX_SOURCE
    ja too_large
    jmp .Lmore
.Lloaded:
    mov eax,3
    syscall
    test rax,rax
    js bad_read
    sub rsi,offset source
    mov [input_length],esi
    mov ecx,esi
    test ecx,ecx
    jz .Lempty
    mov edi,offset source
    xor eax,eax
    repne scasb
    je bad_lexeme
.Lempty:
    mov r12d,offset source
    mov r13d,offset output
    mov [column_start],r13
    xor r14d,r14d

# r12 is the next unconsumed byte. rbx is the current token's start.
# r13 is the output end. r14d and r15d are previous and current kinds.
.Lformat:
    call token
    test r15d,r15d
    jz .Lfinish
    cmp r15d,COMMENT
    je .Lcomment
    call delimit
    call spacing
    cmp r15d,'}'
    jne 1f
    mov dword ptr [data_kind],0
1:
    mov dword ptr [after_comment],0
    mov r14d,r15d
    mov eax,[short_word]
    mov dword ptr [short_word],0
    cmp r15d,'{'
    jne .Lnot_open
    inc dword ptr [indent]
    test eax,eax
    jz .Lcopy_full
    # `short {` opens a block only when the line ends there.
    mov rax,r12
1:  mov dl,[rax]
    inc rax
    cmp dl,32
    je 1b
    cmp dl,9
    je 1b
    cmp dl,13
    je 1b
    cmp dl,10
    jne .Lcopy_full
    mov dword ptr [short_block],1
    jmp .Lcopy_full
.Lnot_open:
    cmp r15d,WORD
    jne .Lcopy_full
    lea rax,[rbx+5]
    cmp rax,r12
    jne .Lcopy_full
    cmp dword ptr [rbx],0x726f6873
    jne .Lcopy_full
    cmp byte ptr [rbx+4],'t'
    jne .Lcopy_full
    mov dword ptr [short_word],1
.Lcopy_full:
    mov rcx,r12
    jmp .Lcopy
.Lcomment:
    call comment_space
    mov rcx,r12
.Ltrim:
    mov al,[rcx-1]
    cmp al,' '
    je .Lshorten
    cmp al,9
    je .Lshorten
    cmp al,13
    jne .Lcopy
.Lshorten:
    dec rcx
    jmp .Ltrim
.Lcopy:
    sub rcx,rbx
    mov rsi,rbx
    mov rdi,r13
    add r13,rcx
    cmp r13,offset output+MAX_SOURCE
    ja too_large
    rep movsb
    cmp dword ptr [short_block],0
    je .Lformat
    mov dword ptr [short_block],0
    call short_lines
    jmp .Lformat
.Lfinish:
    cmp dword ptr [stack_size],0
    jne bad_pair
    cmp r13,offset output
    je .Lready
    cmp r13,offset output+MAX_SOURCE
    jae too_large
    mov byte ptr [r13],10
    inc r13
.Lready:
    sub r13,offset output
    cmp dword ptr [check_only],0
    je .Lpublish
    cmp r13d,[input_length]
    jne changed
    mov esi,offset source
    mov edi,offset output
    mov rcx,r13
    repe cmpsb
    jne changed
    jmp success
.Lpublish:
    mov edi,1
    mov esi,offset output
    mov rdx,r13
    call write_all
    jc bad_output
success:
    xor edi,edi
    jmp exit
changed:
    mov edi,1
exit:
    mov eax,60
    syscall

bad_usage:
    mov esi,offset usage
    jmp error
bad_read:
    mov esi,offset read_error
    jmp error
bad_output:
    mov esi,offset out_error
    jmp error
too_large:
    mov esi,offset size_error
    jmp error
bad_pair:
    mov esi,offset pair_error
    jmp error
bad_lexeme:
    mov esi,offset lex_error
error:
    xor edx,edx
1:  cmp byte ptr [rsi+rdx],0
    je 2f
    inc edx
    jmp 1b
2:  mov edi,2
    call write_all
    mov edi,2
    jmp exit

# A short block holds one procedure per line. Keep each line and decide
# only the space between two tokens: one between statements, after a
# keyword and around a braced body, none inside an expression. A space
# before ( after a value starts a new statement, so it stays.
short_lines:
    movzx eax,byte ptr [r12]
    cmp al,32
    je 1f
    cmp al,9
    je 1f
    cmp al,13
    je 1f
    cmp al,10
    jne 2f
1:  inc r12
    jmp short_lines
2:  test al,al
    jz .Lshort_done
    cmp al,'}'
    je .Lshort_done
    call line
    xor r8d,r8d
.Lshort_token:
    xor r9d,r9d
1:  movzx eax,byte ptr [r12]
    cmp al,32
    je 2f
    cmp al,9
    je 2f
    cmp al,13
    jne 3f
2:  inc r12
    mov r9d,1
    jmp 1b
3:  test al,al
    jz short_lines
    cmp al,10
    je short_lines
    mov rbx,r12
    inc r12
    mov r10d,S_NOTE
    cmp al,35
    je .Lshort_note
    cmp word ptr [rbx],0x2f2f
    je .Lshort_note
    mov r10d,S_TEXT
    cmp al,34
    je .Lshort_text
    cmp al,126
    ja bad_lexeme
    cmp al,32
    jb bad_lexeme
    mov r10d,S_WORD
    cmp al,'_'
    je .Lshort_word
    lea ecx,[rax-48]
    cmp ecx,9
    jbe .Lshort_word
    mov ecx,eax
    or cl,32
    sub cl,'a'
    cmp cl,25
    jbe .Lshort_word
    mov r10d,S_OPEN
    cmp al,'{'
    je .Lshort_space
    mov r10d,S_CLOSE
    cmp al,'}'
    je .Lshort_space
    mov r10d,S_GROUP
    cmp al,'('
    je .Lshort_space
    cmp al,'['
    je .Lshort_space
    mov r10d,S_END
    cmp al,')'
    je .Lshort_space
    cmp al,']'
    je .Lshort_space
    mov r10d,S_COMMA
    cmp al,','
    je .Lshort_space
    mov r10d,S_OP
    cmp al,'+'
    je 4f
    cmp al,'-'
    jne .Lshort_space
4:  cmp al,[r12]
    jne .Lshort_space
    inc r12
    mov r10d,S_STEP
    jmp .Lshort_space
.Lshort_note:
    cmp byte ptr [r12],0
    je .Lshort_space
    cmp byte ptr [r12],10
    je .Lshort_space
    inc r12
    jmp .Lshort_note
.Lshort_text:
    mov cl,[r12]
    inc r12
    cmp cl,32
    jb bad_lexeme
    cmp cl,34
    jne .Lshort_text
    jmp .Lshort_space
.Lshort_word:
    movzx ecx,byte ptr [r12]
    cmp cl,'_'
    je 1f
    lea edx,[rcx-48]
    cmp edx,9
    jbe 1f
    or cl,32
    sub cl,'a'
    cmp cl,25
    ja 2f
1:  inc r12
    jmp .Lshort_word
2:  mov rcx,r12
    sub rcx,rbx
    cmp ecx,2
    jne 3f
    cmp word ptr [rbx],0x6669           # if
    je 6f
3:  cmp ecx,4
    jne 4f
    cmp dword ptr [rbx],0x65736c65      # else
    je 6f
4:  cmp ecx,5
    jne 5f
    cmp dword ptr [rbx],0x6c696877      # while
    jne 5f
    cmp byte ptr [rbx+4],'e'
    je 6f
5:  cmp ecx,6
    jne .Lshort_space
    cmp dword ptr [rbx],0x75746572      # return
    jne .Lshort_space
    cmp word ptr [rbx+4],0x6e72
    jne .Lshort_space
6:  mov r10d,S_KEY
.Lshort_space:
    xor ecx,ecx
    test r8d,r8d
    jz .Lshort_emit
    cmp r10d,S_NOTE
    je .Lshort_two
    cmp r10d,S_CLOSE
    je .Lshort_emit
    cmp r8d,S_OPEN
    je .Lshort_emit
    cmp r10d,S_OPEN
    je .Lshort_one
    cmp r8d,S_CLOSE
    je .Lshort_one
    cmp r8d,S_KEY
    je .Lshort_one
    cmp r8d,S_OP
    je .Lshort_signs
    cmp r8d,S_GROUP
    je .Lshort_emit
    cmp r8d,S_COMMA
    je .Lshort_emit
    cmp r10d,S_TEXT
    jbe .Lshort_one
    cmp r10d,S_GROUP
    jne .Lshort_emit
    mov ecx,r9d
    jmp .Lshort_emit
.Lshort_signs:
    # Two signs the author kept apart would join into a step.
    cmp r10d,S_OP
    jne .Lshort_emit
    test r9d,r9d
    jz .Lshort_emit
    cmp al,r11b
    jne .Lshort_emit
    cmp al,'-'
    je .Lshort_one
    cmp al,'+'
    jne .Lshort_emit
.Lshort_one:
    mov ecx,1
    jmp .Lshort_emit
.Lshort_two:
    mov ecx,2
.Lshort_emit:
    mov r11d,eax
    mov r8d,r10d
    call spaces
    mov rcx,r12
    cmp r10d,S_NOTE
    jne 2f
1:  mov al,[rcx-1]
    cmp al,32
    je 3f
    cmp al,9
    je 3f
    cmp al,13
    jne 2f
3:  dec rcx
    jmp 1b
2:  sub rcx,rbx
    mov rsi,rbx
    mov rdi,r13
    add r13,rcx
    cmp r13,offset output+MAX_SOURCE
    ja too_large
    rep movsb
    jmp .Lshort_token
.Lshort_done:
    mov r14d,';'
    ret

write_all:
    test rdx,rdx
    jz .Lsent
    mov eax,1
    syscall
    cmp rax,-4
    je write_all
    test rax,rax
    jle .Lfailed
    add rsi,rax
    sub rdx,rax
    jmp write_all
.Lsent:
    clc
    ret
.Lfailed:
    stc
    ret

# Match src/lex.s. Quotes have no escape syntax. The slash pair starts
# a comment only when it is already adjacent in the original source.
token:
    mov dword ptr [saw_lf],0
.Lskip:
    movzx r15d,byte ptr [r12]
    test r15d,r15d
    jz .Lreturn
    cmp r15d,32
    ja .Lbegin
    cmp r15d,10
    jne 1f
    mov dword ptr [saw_lf],1
1:  inc r12
    jmp .Lskip
.Lbegin:
    mov rbx,r12
    inc r12
    cmp dword ptr [data_kind],4
    jne 2f
    cmp dword ptr [stack_size],0
    je 2f
    cmp r15d,'}'
    je .Lreturn
    # Packed drawing words can exceed the identifier length limit.
    # Treat the whole word as one unit, preserving commas and signs.
    mov r15d,VALUE
1:  cmp byte ptr [r12-1],'{'
    je bad_pair
    cmp byte ptr [r12-1],126
    ja bad_lexeme
    cmp byte ptr [r12],32
    jbe .Lreturn
    cmp byte ptr [r12],'}'
    je .Lreturn
    inc r12
    jmp 1b
2:  cmp r15d,35
    je .Lscan_comment
    cmp word ptr [rbx],0x2f2f
    je .Lscan_comment
    cmp r15d,34
    je .Lscan_string
    cmp r15d,126
    ja bad_lexeme
    cmp r15d,'_'
    je .Lscan_name
    mov eax,r15d
    or al,32
    sub al,'a'
    cmp al,25
    jbe .Lscan_name
    lea eax,[r15-48]
    cmp eax,9
    jbe .Lscan_number
    mov ax,[rbx]
    xor ecx,ecx
.Lpair:
    cmp ax,[pairs+rcx*2]
    je .Lpair_found
    inc ecx
    cmp ecx,(pairs_end-pairs)/2
    jb .Lpair
    cmp r15d,'!'
    je .Lprefix
    cmp r15d,'-'
    jne .Lreturn
    cmp dword ptr [data_kind],0
    jne .Lprefix
    cmp r14d,WORD
    je .Lreturn
    cmp r14d,VALUE
    je .Lreturn
    cmp r14d,')'
    je .Lreturn
    cmp r14d,']'
    je .Lreturn
    cmp r14d,'}'
    je .Lreturn
.Lprefix:
    mov r15d,PREFIX
.Lreturn:
    ret
.Lpair_found:
    inc r12
    mov r15d,INFIX
    cmp ecx,(pairs_end-pairs)/2-2
    jb .Lreturn
    mov r15d,LOGIC
    ret

.Lscan_comment:
    mov r15d,COMMENT
1:  cmp byte ptr [r12],0
    je .Lreturn
    cmp byte ptr [r12],10
    je .Lreturn
    inc r12
    jmp 1b

.Lscan_string:
    mov r15d,VALUE
1:  mov al,[r12]
    inc r12
    cmp al,32
    jb bad_lexeme
    cmp al,34
    jne 1b
    mov rax,r12
    sub rax,rbx
    cmp rax,1026
    ja bad_lexeme
    ret

.Lscan_number:
    mov r15d,VALUE
1:  mov al,[r12]
    sub al,'0'
    cmp al,9
    ja 2f
    inc r12
    jmp 1b
2:  cmp byte ptr [r12],'u'
    jne 3f
    inc r12
3:  mov rax,r12
    sub rax,rbx
    cmp rax,1024
    ja bad_lexeme
    ret

.Lscan_name:
    mov r15d,WORD
1:  movzx eax,byte ptr [r12]
    cmp al,'_'
    je 2f
    lea ecx,[rax-48]
    cmp ecx,9
    jbe 2f
    or al,32
    sub al,'a'
    cmp al,25
    ja 3f
2:  inc r12
    jmp 1b
3:  mov rdx,r12
    sub rdx,rbx
    cmp rdx,1024
    ja bad_lexeme
    cmp edx,8
    ja .Lreturn
    mov r8d,offset names
.Lkeyword:
    movzx eax,word ptr [r8]
    test eax,eax
    jz .Lreturn
    movzx ecx,byte ptr [r8+2]
    lea rsi,[r8+3]
    lea r8,[rsi+rcx]
    cmp ecx,edx
    jne .Lkeyword
    mov rdi,rbx
    repe cmpsb
    jne .Lkeyword
    cmp eax,AXIOM
    jb .Lregular_keyword
    cmp eax,PROOF_REC
    jne 1f
    # Within a proof block these contextual declarations follow
    # a complete expression. Preserve ordinary names and calls.
    cmp dword ptr [stack_size],1
    jne .Lreturn
    cmp dword ptr [indent],1
    jne .Lreturn
    cmp dword ptr [in_task],0
    jne .Lreturn
    cmp r14d,WORD
    je .Laxiom_decl
    cmp r14d,VALUE
    je .Laxiom_decl
    cmp r14d,')'
    je .Laxiom_decl
    ret
1:
    # Keep contextual words available as ordinary callees and names.
    cmp dword ptr [stack_size],0
    jne .Lreturn
    cmp eax,ASSUMING
    jne .Laxiom_word
    cmp r14d,')'
    jne .Lreturn
    mov r15d,CLAUSE
    ret
.Laxiom_word:
    test r14d,r14d
    jz .Laxiom_decl
    .irp previous,WORD,VALUE,41,93,125,59
        cmp r14d,\previous
        je .Laxiom_decl
    .endr
    ret
.Laxiom_decl:
    cmp eax,GEOMETRY
    jne 4f
    mov dword ptr [data_kind],4
    jmp 1f
4:  cmp edx,5
    jne 2f
    cmp dword ptr [rbx],0x72657571
    jne 3f
    cmp byte ptr [rbx+4],'y'
    jne 1f
    mov dword ptr [data_kind],3
    jmp 1f
3:  cmp dword ptr [rbx],0x6c626174
    jne 1f
    cmp byte ptr [rbx+4],'e'
    jne 1f
    mov dword ptr [data_kind],2
    jmp 1f
2:  cmp edx,4
    jne 1f
    cmp dword ptr [rbx],0x6b736174  # task
    jne 3f
    mov dword ptr [in_task],1
    mov r15d,TASK
    ret
3:  cmp dword ptr [rbx],0x7473696c
    jne 1f
    mov dword ptr [data_kind],1
1:
    mov r15d,DECL
    ret
.Lregular_keyword:
    cmp eax,PROC
    je 1f
    cmp eax,TASK_EXPR
    jne 2f
    mov eax,BEFORE_EXPR
1:  cmp dword ptr [in_task],0
    je .Lreturn
2:
    mov r15d,eax
    ret

# Match nesting kinds separately from visual indentation. Each open
# delimiter consumes an input byte, so at most MAX_SOURCE are live.
delimit:
    mov ecx,[stack_size]
    lea eax,[r15+1]
    cmp r15d,'('
    je .Lpush
    inc eax
    cmp r15d,'['
    je .Lpush
    cmp r15d,'{'
    je .Lpush
    cmp r15d,')'
    je .Lpop
    cmp r15d,']'
    je .Lpop
    cmp r15d,'}'
    jne .Lreturn
    dec dword ptr [indent]
.Lpop:
    test ecx,ecx
    jz bad_pair
    dec ecx
    cmp r15b,[delimiters+rcx]
    jne bad_pair
    mov [stack_size],ecx
    ret
.Lpush:
    mov [delimiters+rcx],al
    inc dword ptr [stack_size]
    ret

# Preserve inline versus standalone comments, including a final comment
# on a statement. A comment always forces a break before the next token.
comment_space:
    mov eax,[after_comment]
    mov dword ptr [after_comment],1
    cmp r13,offset output
    je .Lreturn
    cmp dword ptr [saw_lf],0
    je .Linline
    test eax,eax
    jnz line
    cmp dword ptr [indent],0
    je blank_line
    cmp dword ptr [indent],1
    ja line
    cmp r14d,'}'
    je blank_line
    cmp r14d,';'
    je blank_line
    jmp line
.Linline:
    mov ecx,2
    jmp spaces

spacing:
    cmp r13,offset output
    je .Lreturn
    cmp dword ptr [after_comment],0
    jne line
    cmp r15d,'}'
    jne .Lnot_close
    cmp r14d,'{'
    je .Lreturn
    jmp line
.Lnot_close:
    cmp r14d,'{'
    je line

    # Preserve the interior of filter, aggregate and ordering words.
    cmp dword ptr [data_kind],3
    jne 1f
    cmp dword ptr [stack_size],0
    je 1f
    cmp r15d,'{'
    je 1f
    cmp byte ptr [rbx-1],32
    ja .Lreturn
    jmp .Lwrap
1:
    # A table row is a physical source line. Wrapping or joining
    # columns changes the data, including the meaning of each caret.
    cmp dword ptr [data_kind],2
    jne 2f
    cmp dword ptr [stack_size],0
    je 2f
    cmp dword ptr [saw_lf],0
    jne line
    cmp r14d,PREFIX
    je .Lunary
    jmp space
2:
    # A pure declaration need not be separated by a semicolon.
    cmp r15d,FUNCTION
    jne 1f
    cmp r14d,RAW
    je space
    jmp blank_line
1:  cmp r15d,RAW
    je blank_line
    cmp r15d,DECL
    je line
    cmp r15d,TASK
    je line
    cmp r15d,PROC
    jne 2f
    cmp r14d,';'
    je blank_line
    cmp r14d,'}'
    je blank_line
2:  cmp r14d,';'
    je line
    cmp r15d,')'
    je .Lreturn
    cmp r15d,']'
    je .Lreturn
    cmp r15d,','
    je .Lreturn
    cmp r15d,':'
    je .Lreturn
    cmp r15d,'.'
    je .Lreturn
    cmp r14d,'.'
    je .Lreturn
    cmp r15d,';'
    je .Lreturn
    cmp r14d,'}'
    jne .Linside
    cmp r15d,ELSE
    je space
    cmp r15d,WORD
    je line
    cmp r15d,BEFORE_EXPR
    je line
.Linside:
    cmp r14d,'('
    je .Lreturn
    cmp r14d,'['
    je .Lreturn
    cmp r15d,'('
    je .Lcall
    cmp r15d,'['
    jne .Lunary
.Lcall:
    cmp r14d,TASK
    je .Lreturn
    cmp r14d,WORD
    je .Lreturn
    cmp r14d,']'
    je .Lreturn
.Lunary:
    # Only glue unary operators to operands. In particular, keep a
    # separate '!' and '=' separate even in an unfinished expression.
    cmp r14d,PREFIX
    jne .Lwrap
    cmp r15d,WORD
    je .Lreturn
    cmp r15d,VALUE
    je .Lreturn
    cmp r15d,'('
    je .Lreturn
    cmp r15d,PREFIX
    jne space
    cmp byte ptr [rbx],'!'
    je .Lreturn
    jmp space
.Lwrap:
    # Wrap at boundaries that cannot split a token. Literal strings and
    # comments may exceed this soft width. Brace indentation is stable.
    mov rax,r13
    sub rax,[column_start]
    cmp rax,72
    jb space
    cmp dword ptr [data_kind],0
    jne line
    cmp r15d,LOGIC
    je continuation
    cmp r15d,CLAUSE
    je continuation
    cmp r14d,','
    je continuation
    cmp rax,92
    jb space
    cmp r14d,'='
    je continuation
    cmp r15d,INFIX
    je continuation
    cmp r15d,'+'
    je continuation
    cmp r15d,'-'
    je continuation
space:
    mov ecx,1
    jmp spaces
blank_line:
    mov ecx,2
    xor edx,edx
    jmp .Lnewline
continuation:
    mov ecx,1
    mov edx,1
    jmp .Lnewline
line:
    mov ecx,1
    xor edx,edx
.Lnewline:
    mov rdi,r13
    add r13,rcx
    cmp r13,offset output+MAX_SOURCE
    ja too_large
    mov al,10
    rep stosb
    mov [column_start],r13
    add edx,[indent]
    lea ecx,[rdx+rdx]
spaces:
    mov rdi,r13
    add r13,rcx
    cmp r13,offset output+MAX_SOURCE
    ja too_large
    mov al,' '
    rep stosb
    ret

.section .note.GNU-stack,"",@progbits
