# Short procedures. A block that opens with a line `short {` and closes
# with a line `}` holds one procedure per line in register form:
#
#     zeros(a) b=a c=0 while b>0{b/=5 c+=b} c
#
# Locals are the registers a to z. Parameters take the first letters, and
# the first assignment to the lowest free register binds it until its body
# ends. Statements need no separator, a body of one statement needs no
# braces, x++ and x-- step by one, and the last expression is the result.
# A procedure never continues on the next line, so a missing brace is
# reported on its own line.
#
# This pass rewrites each line into an ordinary procedure on the same line
# before map_input, session_capture and lexing, so every later check reads
# the expanded text and reports the line the author wrote. `metal expand`
# prints that text.
str expand_cmd, "expand"
.bss
.balign 8
short_show: .quad 0
short_pool: .skip SOURCE_LIMIT+4
.text
.macro sp_fail msg
    mov [here],r13
    error "\msg"
.endm
.macro sp_lit text
    .pushsection .rodata
.Lsp_text\@: .asciz "\text"
    .popsection
    mov edx,offset .Lsp_text\@
    call sp_puts
.endm

# Append AL.
sp_put:
    cmp rdi,offset short_pool+SOURCE_LIMIT
    jae large
    mov [rdi],al
    inc rdi
    ret
# Append the zero-terminated text at RDX.
sp_puts:
1:  mov al,[rdx]
    test al,al
    jz 2f
    call sp_put
    inc rdx
    jmp 1b
2:  ret
# Append the input from RSI up to RCX and continue there.
sp_copy:
1:  cmp rsi,rcx
    jae 2f
    mov al,[rsi]
    call sp_put
    inc rsi
    jmp 1b
2:  ret
# Skip blanks on this line. AL is the next byte.
sp_blank:
1:  mov al,[rsi]
    cmp al,32
    je 2f
    cmp al,9
    je 2f
    cmp al,13
    jne 3f
2:  inc rsi
    jmp 1b
3:  ret
# ZF is set where a line of code ends: a newline, a comment or the text end.
sp_eol:
    mov al,[rsi]
    test al,al
    jz 1f
    cmp al,10
    je 1f
    cmp al,35
    je 1f
    cmp word ptr [rsi],0x2f2f
1:  ret

# RAX is at ( or [. Return after its partner, passing nested pairs and strings.
sp_match:
    xor ecx,ecx
1:  mov dl,[rax]
    test dl,dl
    jz .Lsp_open
    cmp dl,10
    je .Lsp_open
    cmp dl,34
    jne 3f
2:  inc rax
    mov dl,[rax]
    test dl,dl
    jz .Lsp_open
    cmp dl,10
    je .Lsp_open
    cmp dl,34
    jne 2b
    jmp 6f
3:  cmp dl,40
    je 4f
    cmp dl,91
    jne 5f
4:  inc ecx
    jmp 6f
5:  cmp dl,41
    je 7f
    cmp dl,93
    jne 6f
7:  dec ecx
    jnz 6f
    inc rax
    ret
6:  inc rax
    jmp 1b
.Lsp_open:
    sp_fail "E02 short procedure has an unclosed bracket or string"

# RAX is at a name. Return after it and its calls, indexes and fields.
sp_place:
1:  movzx edx,byte ptr [rax]
    cmp byte ptr [lex_class+rdx],128
    jb 2f
    inc rax
    jmp 1b
2:  cmp dl,40
    je 3f
    cmp dl,91
    je 3f
    cmp dl,46
    jne 4f
    movzx edx,byte ptr [rax+1]
    cmp byte ptr [lex_class+rdx],128
    jne 4f
    inc rax
    jmp 1b
3:  call sp_match
    movzx edx,byte ptr [rax]
    jmp 2b
4:  ret

# RSI is at an expression. Return its end in RAX and keep RSI. An
# expression continues while a binary operator follows a value, so the next
# statement starts at the first value that no operator introduces.
sp_expr:
    mov rax,rsi
.Lsp_operand:
    movzx edx,byte ptr [rax]
    cmp dl,32
    je 1f
    cmp dl,9
    jne 2f
1:  inc rax
    jmp .Lsp_operand
2:  cmp dl,45
    jne 3f
    cmp byte ptr [rax+1],45
    je .Lsp_value
    inc rax
    jmp .Lsp_operand
3:  cmp dl,33
    jne 4f
    cmp byte ptr [rax+1],61
    je .Lsp_value
    inc rax
    jmp .Lsp_operand
4:  cmp dl,40
    jne 5f
    call sp_match
    jmp .Lsp_after
5:  cmp dl,34
    jne 7f
6:  inc rax
    mov dl,[rax]
    test dl,dl
    jz .Lsp_open
    cmp dl,10
    je .Lsp_open
    cmp dl,34
    jne 6b
    inc rax
    jmp .Lsp_after
7:  movzx ecx,byte ptr [lex_class+rdx]
    cmp ecx,128
    je 9f
    cmp ecx,129
    jne .Lsp_value
8:  inc rax                         # digits, a suffix and one fraction
    movzx edx,byte ptr [rax]
    cmp byte ptr [lex_class+rdx],128
    jae 8b
    cmp dl,46
    jne .Lsp_after
    movzx edx,byte ptr [rax+1]
    cmp byte ptr [lex_class+rdx],129
    jne .Lsp_after
    jmp 8b
9:  call sp_place
.Lsp_after:
    mov r8,rax
1:  mov dl,[rax]
    cmp dl,32
    je 2f
    cmp dl,9
    jne 3f
2:  inc rax
    jmp 1b
3:  mov dh,[rax+1]
    cmp dl,61
    je .Lsp_pair
    cmp dl,33
    je .Lsp_pair
    cmp dl,60
    je .Lsp_wide
    cmp dl,62
    je .Lsp_wide
    cmp dl,38
    je .Lsp_twin
    cmp dl,124
    je .Lsp_twin
    cmp dl,43
    je .Lsp_step
    cmp dl,45
    je .Lsp_step
    cmp dl,47
    je .Lsp_step
    cmp dl,42
    je .Lsp_plain
    cmp dl,37
    je .Lsp_plain
.Lsp_done:
    mov rax,r8
    ret
.Lsp_pair:                          # == and !=
    cmp dh,61
    jne .Lsp_done
    add rax,2
    jmp .Lsp_operand
.Lsp_wide:                          # < <= > >=
    inc rax
    cmp dh,61
    jne .Lsp_operand
    inc rax
    jmp .Lsp_operand
.Lsp_twin:                          # & && | ||
    inc rax
    cmp dh,dl
    jne .Lsp_operand
    inc rax
    jmp .Lsp_operand
.Lsp_step:                          # + - / but never ++ -- //
    cmp dh,dl
    je .Lsp_done
.Lsp_plain:                         # an operator with = starts no value
    cmp dh,61
    je .Lsp_done
    inc rax
    jmp .Lsp_operand
.Lsp_value:
    sp_fail "E02 short procedure expected a value"

# Finish `target =` or `return`: the expression at RSI and a semicolon.
sp_value:
    call sp_blank
    call sp_expr
    mov rcx,rax
    call sp_copy
    mov al,59
    jmp sp_put

# One body: a braced list or a single statement. Registers bound inside
# end with it.
sp_body:
    push r14
    push rbp
    mov ebp,1
    sp_lit " {"
    call sp_blank
    cmp al,123
    jne 3f
    inc rsi
1:  call sp_blank
    cmp al,125
    je 2f
    call sp_eol
    je .Lsp_brace
    call sp_stmt
    jmp 1b
2:  inc rsi
    jmp 4f
3:  call sp_eol
    je .Lsp_brace
    call sp_stmt
4:  mov al,125
    call sp_put
    pop rbp
    pop r14
    ret
.Lsp_brace:
    sp_fail "E02 short procedure has a missing body or closing brace"

# One statement at RSI. RBP is 1 inside a body.
sp_stmt:
    movzx eax,byte ptr [rsi]
    cmp word ptr [rsi],0x6669           # if
    jne 1f
    movzx edx,byte ptr [rsi+2]
    cmp byte ptr [lex_class+rdx],128
    jb .Lsp_if
1:  cmp dword ptr [rsi],0x6c696877      # while
    jne 2f
    cmp byte ptr [rsi+4],101
    jne 2f
    movzx edx,byte ptr [rsi+5]
    cmp byte ptr [lex_class+rdx],128
    jb .Lsp_while
2:  cmp dword ptr [rsi],0x75746572      # return
    jne 3f
    cmp word ptr [rsi+4],0x6e72
    jne 3f
    movzx edx,byte ptr [rsi+6]
    cmp byte ptr [lex_class+rdx],128
    jb .Lsp_return
3:  lea edx,[rax-97]
    cmp edx,25
    ja .Lsp_named
    movzx ecx,byte ptr [rsi+1]
    cmp byte ptr [lex_class+rcx],128
    jae .Lsp_named
    cmp cl,40
    je .Lsp_named
    cmp cl,91
    je .Lsp_named
    cmp cl,46
    je .Lsp_named
    mov ebx,edx                         # a register
    lea rax,[rsi+1]
4:  mov dl,[rax]
    cmp dl,32
    je 5f
    cmp dl,9
    jne 6f
5:  inc rax
    jmp 4b
6:  mov dh,[rax+1]
    cmp dl,61
    jne 8f
    cmp dh,61
    je .Lsp_tail
    bt r14d,ebx
    jc 7f
    mov ecx,ebx                         # every lower register must be live
    mov edx,1
    shl edx,cl
    dec edx
    mov ecx,r14d
    and ecx,edx
    cmp ecx,edx
    jne .Lsp_order
    push rax
    sp_lit "var "
    pop rax
    bts r14d,ebx
7:  lea rsi,[rax+1]
    lea eax,[rbx+97]
    call sp_put
    mov al,61
    call sp_put
    jmp sp_value
8:  cmp dh,61
    jne 10f
    cmp dl,43
    je 9f
    cmp dl,45
    je 9f
    cmp dl,42
    je 9f
    cmp dl,47
    je 9f
    cmp dl,37
    jne .Lsp_tail
9:  mov rsi,rax                         # compound assignment
    lea eax,[rbx+97]
    call sp_put
    mov al,[rsi]
    call sp_put
    mov al,61
    call sp_put
    add rsi,2
    jmp sp_value
10: cmp dl,dh
    jne .Lsp_tail
    cmp dl,43
    je 11f
    cmp dl,45
    jne .Lsp_tail
11: mov rsi,rax                         # x++ and x--
    lea eax,[rbx+97]
    call sp_put
    mov al,[rsi]
    call sp_put
    add rsi,2
    sp_lit "=1;"
    ret
.Lsp_named:
    cmp byte ptr [lex_class+rax],128
    jne .Lsp_tail
    mov rax,rsi
    call sp_place
    mov r9,rax
1:  mov dl,[rax]
    cmp dl,32
    je 2f
    cmp dl,9
    jne 3f
2:  inc rax
    jmp 1b
3:  mov dh,[rax+1]
    cmp dl,61
    jne 4f
    cmp dh,61
    je .Lsp_call
    mov rbx,rax                         # a store to task storage
    mov rcx,r9
    call sp_copy
    mov al,61
    call sp_put
    lea rsi,[rbx+1]
    jmp sp_value
4:  cmp dh,61
    jne 6f
    cmp dl,43
    je 5f
    cmp dl,45
    je 5f
    cmp dl,42
    je 5f
    cmp dl,47
    je 5f
    cmp dl,37
    jne .Lsp_call
5:  mov rbx,rax
    mov rcx,r9
    call sp_copy
    mov rsi,rbx
    mov al,[rsi]
    call sp_put
    mov al,61
    call sp_put
    add rsi,2
    jmp sp_value
6:  cmp dl,dh
    jne .Lsp_call
    cmp dl,43
    je 7f
    cmp dl,45
    jne .Lsp_call
7:  mov rbx,rax
    mov rcx,r9
    call sp_copy
    mov rsi,rbx
    mov al,[rsi]
    call sp_put
    add rsi,2
    sp_lit "=1;"
    ret
.Lsp_call:
    cmp byte ptr [r9-1],41
    jne .Lsp_tail
    push r9
    call sp_expr
    pop r9
    cmp rax,r9
    jne .Lsp_tail
    test rbp,rbp
    jnz 4f
1:  mov dl,[rax]                        # a call that ends the procedure is its value
    cmp dl,32
    je 2f
    cmp dl,9
    je 2f
    cmp dl,13
    jne 3f
2:  inc rax
    jmp 1b
3:  test dl,dl
    jz .Lsp_tail
    cmp dl,10
    je .Lsp_tail
    cmp dl,35
    je .Lsp_tail
    cmp word ptr [rax],0x2f2f
    je .Lsp_tail
4:  mov rcx,r9
    call sp_copy
    mov al,59
    jmp sp_put
.Lsp_tail:
    test rbp,rbp
    jnz .Lsp_unused
    sp_lit "return "
    call sp_expr
    mov rcx,rax
    call sp_copy
    mov al,59
    call sp_put
    call sp_blank
    call sp_eol
    jne .Lsp_unused
    ret
.Lsp_if:
    add rsi,2
    sp_lit "if "
    call sp_blank
    call sp_expr
    mov rcx,rax
    call sp_copy
    call sp_body
    call sp_blank
    cmp dword ptr [rsi],0x65736c65      # else
    jne 1f
    movzx edx,byte ptr [rsi+4]
    cmp byte ptr [lex_class+rdx],128
    jae 1f
    add rsi,4
    sp_lit " else"
    call sp_body
1:  ret
.Lsp_while:
    add rsi,5
    sp_lit "while "
    call sp_blank
    call sp_expr
    mov rcx,rax
    call sp_copy
    jmp sp_body
.Lsp_return:
    add rsi,6
    sp_lit "return "
    jmp sp_value
.Lsp_unused:
    sp_fail "E02 short procedure: only the last expression is its result"
.Lsp_order:
    sp_fail "E02 short procedure must bind the lowest free register"

# One procedure line at RSI: name(a,b) then statements to the line end.
sp_proc:
    movzx edx,byte ptr [rsi]
    cmp byte ptr [lex_class+rdx],128
    jne .Lsp_head
    sp_lit "proc "
    mov rax,rsi
1:  inc rax
    movzx edx,byte ptr [rax]
    cmp byte ptr [lex_class+rdx],128
    jae 1b
    cmp dl,40
    jne .Lsp_stray
    lea rcx,[rax+1]
    call sp_copy
    xor r14d,r14d
    xor ebx,ebx
    call sp_blank
    cmp al,41
    je 3f
2:  cmp ebx,26
    jae .Lsp_head
    lea edx,[rbx+97]
    cmp al,dl
    jne .Lsp_head
    movzx edx,byte ptr [rsi+1]
    cmp byte ptr [lex_class+rdx],128
    jae .Lsp_head
    call sp_put
    bts r14d,ebx
    inc ebx
    inc rsi
    call sp_blank
    cmp al,41
    je 3f
    cmp al,44
    jne .Lsp_head
    call sp_put
    inc rsi
    call sp_blank
    jmp 2b
3:  call sp_put
    inc rsi
    sp_lit " {"
    xor ebp,ebp
4:  call sp_blank
    call sp_eol
    je 5f
    call sp_stmt
    jmp 4b
5:  mov al,125
    jmp sp_put
.Lsp_head:
    sp_fail "E02 short procedure starts with name(a,b) and takes registers in order"
# A word then a blank reads like ordinary code: the block was never closed.
.Lsp_stray:
    cmp dl,32
    je .Lsp_unclosed
    cmp dl,9
    je .Lsp_unclosed
    jmp .Lsp_head

# ZF is set when the line at RSI is `short {`. RAX is then its end.
sp_opener:
    mov rax,rsi
1:  mov dl,[rax]
    cmp dl,32
    je 2f
    cmp dl,9
    jne 3f
2:  inc rax
    jmp 1b
3:  cmp dword ptr [rax],0x726f6873      # short
    jne 9f
    cmp byte ptr [rax+4],116
    jne 9f
    add rax,5
4:  mov dl,[rax]
    cmp dl,32
    je 5f
    cmp dl,9
    jne 6f
5:  inc rax
    jmp 4b
6:  cmp dl,123
    jne 9f
    inc rax
7:  mov dl,[rax]
    cmp dl,32
    je 8f
    cmp dl,9
    je 8f
    cmp dl,13
    jne 10f
8:  inc rax
    jmp 7b
10: cmp dl,10
    je 9f
    test dl,dl
9:  ret

# RSI is the end of the source text. Return the end after expansion.
short_expand:
    save
    mov r12,rsi
    mov word ptr [r12],0
    mov rsi,offset source
1:  cmp rsi,r12
    jae .Lsp_none
    call sp_opener
    je .Lsp_some
2:  cmp rsi,r12
    jae .Lsp_none
    mov al,[rsi]
    inc rsi
    cmp al,10
    jne 2b
    jmp 1b
.Lsp_none:
    mov rsi,r12
    done
.Lsp_some:
    mov rsi,offset source
    mov rdi,offset short_pool
    mov r13d,1
.Lsp_text:
    cmp rsi,r12
    jae .Lsp_finish
    call sp_opener
    je .Lsp_block
.Lsp_rest:
    cmp rsi,r12
    jae .Lsp_finish
    mov al,[rsi]
    inc rsi
    call sp_put
    cmp al,10
    jne .Lsp_rest
    inc r13
    jmp .Lsp_text
.Lsp_block:
    mov rsi,rax
.Lsp_lines:
    call sp_blank
    cmp al,10
    jne 1f
    call sp_put
    inc rsi
    inc r13
    jmp .Lsp_lines
1:  test al,al
    jz .Lsp_unclosed
    cmp al,35
    je 3f
    cmp word ptr [rsi],0x2f2f
    je 3f
    cmp al,125
    jne 2f
    inc rsi
    call sp_blank
    call sp_eol
    jne .Lsp_unclosed
    call sp_note
    jmp .Lsp_text
2:  call sp_proc
    jmp .Lsp_lines
3:  call sp_note
    jmp .Lsp_lines
.Lsp_unclosed:
    sp_fail "E02 short block needs one procedure per line and a closing brace line"
.Lsp_finish:
    mov rcx,rdi
    mov rsi,offset short_pool
    sub rcx,rsi
    mov rdi,offset source
    rep movsb
    mov rsi,rdi
    done
# Drop a comment up to its newline.
sp_note:
1:  mov al,[rsi]
    test al,al
    jz 2f
    cmp al,10
    je 2f
    inc rsi
    jmp 1b
2:  ret
