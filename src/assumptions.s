# An axiom is a named, conditional hypothesis. Internally it is a Boolean
# definition. Only an axiom body or a law's "assuming" clause can invoke it.
# No assertion survives the declaring scope. No new global truth is added.
str assumptions_cmd, "assumptions"
str policy_flag, "--policy"
str axiom_word, "v_axiom"
str assuming_word, "v_assuming"
str sym_axiom, "axiom"
.bss
show_assumptions: .quad 0
policy_path: .quad 0
policy_begin: .quad 0
policy_end: .quad 0
policy_chunk: .skip 4096
premise_context: .quad 0
premise_count: .quad 0
premise_names: .skip 64*8
.text
premise_profile:
    mov rax,[allow_raw]
    or rax,[allow_io]
    or rax,[allow_parallel]
    or rax,[lawsfile]
    or rax,[strict_mode]
    jnz premise_mixed
    ret
premise_mixed:
    error "E99 assumption policy requires a single pure file without raw, parallel or strict mode"
premise_empty:
    error "E99 assuming must reference at least one named axiom"
premise_forbidden:
    error "E99 axiom use requires an axiom body or the assuming clause of a law or never"
premise_policy:
    error "E99 review with metallang assumptions and supply --policy FILE"

# Contextual words preserve identifiers in all ordinary expressions.
premise_declaration:
    mov rdi,[lexeme]
    mov esi,offset axiom_word
    call streq
    jne bad_decl
    call premise_profile
    mov rax,[show_assumptions]
    or rax,[policy_path]
    jz premise_policy
    mov rcx,[premise_count]
    cmp rcx,64
    jae large
    mov eax,1
    shl rax,cl
    mov [rbx+F_AXIOM],rax
    mov [premise_names+rcx*8],rbx
    inc qword ptr [premise_count]
    mov r12d,DEF
    ret

premise_clause:
    mov rdi,[lexeme]
    mov esi,offset assuming_word
    call streq
    jne 2f
    cmp r12,LAW
    je 1f
    cmp r12,NEVER
    jne premise_forbidden
1:  mov qword ptr [premise_context],1
    ret
2:  error "E02 unexpected token or missing delimiter"

# The callee is complete before it can be named. Union its identity and
# immutable closure even if the call lies on an unreachable syntactic path.
premise_use:
    cmp qword ptr [premise_context],1
    jne premise_forbidden
    mov rcx,[current]
    mov rax,[rbx+F_AXIOM]
    or [rcx+F_DIRECT],rax
    or rax,[rbx+F_CLOSURE]
    or [rcx+F_CLOSURE],rax
    ret

.section .rodata
policy_head: .asciz "{\"schema\":\"kern.assumptions.v1\",\"target\":\""
policy_source: .asciz "\",\"foreign\":[],\"source\":\""
policy_rows: .asciz "\",\"declarations\":["
policy_row: .asciz "{\"kind\":\""
policy_name: .asciz "\",\"name\":\""
policy_direct: .asciz "\",\"direct\":["
policy_closure: .asciz "],\"closure\":["
policy_finish: .asciz "]}"
policy_tail: .asciz "]}\n"
policy_comma: .asciz ","
policy_quote: .asciz "\""
.text

# Keep the exact source snapshot including helper definitions, comments
# and line endings. Encode each non-ASCII byte as its U+00xx scalar.
# rdi advances inside the arena. The lexer has rejected embedded NUL.
policy_encode:
    mov esi,offset source
1:  movzx eax,byte ptr [rsi]
    test al,al
    jz 4f
    inc rsi
    cmp rdi,offset script-7
    jae large
    cmp al,32
    jb 3f
    cmp al,126
    ja 3f
    cmp al,34
    je 2f
    cmp al,92
    jne 5f
2:  mov byte ptr [rdi],92
    inc rdi
5:  stosb
    jmp 1b
3:  mov dword ptr [rdi],0x3030755c
    mov edx,eax
    shr edx,4
    and eax,15
    mov dl,[json_hex+rdx]
    mov al,[json_hex+rax]
    mov [rdi+4],dl
    mov [rdi+5],al
    add rdi,6
    jmp 1b
4:  ret

# rax is a set of declaration ordinals. Bits are emitted in source order.
policy_list:
    mov r9d,offset empty
1:  test rax,rax
    jz 2f
    bsf rcx,rax
    btr rax,rcx
    mov r8,[premise_names+rcx*8]
    mov r8,[r8]
    parts r9,policy_quote,r8+2,policy_quote
    mov r9d,offset policy_comma
    jmp 1b
2:  ret

assumptions_manifest:
    save
    mov rdi,[heap]
    mov [policy_begin],rdi
    mov r8d,offset target_wasm
    cmp qword ptr [wasm_target],0
    jne 1f
    mov r8d,offset target_host
    cmp qword ptr [arm_target],0
    je 1f
    mov r8d,offset target_arm
1:  parts policy_head,r8,policy_source
    call policy_encode
    parts policy_rows
    mov r12d,offset empty
    mov ebx,offset funcs
.Lpolicy_next:
    cmp rbx,[current]
    jae .Lpolicy_end
    mov r8d,offset sym_axiom
    cmp qword ptr [rbx+F_AXIOM],0
    jne .Lpolicy_row
    mov r8d,offset sym_law
    cmp qword ptr [rbx+F_KIND],LAW
    je .Lpolicy_row
    mov r8d,offset sym_never
    cmp qword ptr [rbx+F_KIND],NEVER
    jne .Lpolicy_skip
.Lpolicy_row:
    mov r9,[rbx]
    parts r12,policy_row,r8,policy_name,r9+2,policy_direct
    mov rax,[rbx+F_DIRECT]
    call policy_list
    parts policy_closure
    mov rax,[rbx+F_CLOSURE]
    call policy_list
    parts policy_finish
    mov r12d,offset policy_comma
.Lpolicy_skip:
    mov rbx,[rbx+F_NEXT]
    jmp .Lpolicy_next
.Lpolicy_end:
    parts policy_tail
    mov [policy_end],rdi
    inc rdi
    mov [heap],rdi
    cmp qword ptr [policy_path],0
    je 1f
    call policy_compare
1:  done

# Compare against an independently protected file, including the final
# newline and EOF. Never reuse a verdict. All obligations still run.
policy_compare:
    mov eax,2
    mov rdi,[policy_path]
    xor esi,esi
    xor edx,edx
    syscall
    test rax,rax
    js .Lpolicy_io
    mov rdi,rax
    call protect_source
    mov r12,rdi
    mov r13,[policy_begin]
1:  xor eax,eax
    mov rdi,r12
    mov esi,offset policy_chunk
    mov edx,4096
    syscall
    test rax,rax
    js .Lpolicy_io
    jz 2f
    mov rcx,rax
    mov rdi,r13
    add r13,rax
    cmp r13,[policy_end]
    ja .Lpolicy_changed
    repe cmpsb
    jne .Lpolicy_changed
    jmp 1b
2:  mov eax,3
    syscall
    test rax,rax
    js .Lpolicy_io
    cmp r13,[policy_end]
    jne .Lpolicy_changed
    ret
.Lpolicy_io:
    error "E99 cannot read assumption policy"
.Lpolicy_changed:
    error "E99 source, target or assumption closure differs from policy"

assumptions_publish:
    mov edi,1
    mov rsi,[policy_begin]
    mov rdx,[policy_end]
    sub rdx,rsi
    call write_all
    jmp success
