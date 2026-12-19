.intel_syntax noprefix
.global _start
# Internal ABI: rbx, rbp and r12 to r15 are callee saved.
.macro save
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
.endm
.macro done
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
.endm
.macro str name, value
    .pushsection .rodata
\name: .asciz "\value"
    .popsection
.endm
.macro error msg
    .pushsection .rodata
.Lerr\@: .asciz "\msg"
    .popsection
    mov edi, offset .Lerr\@
    jmp fail
.endm
# Append immutable strings. Inputs may use any register except rdi, rsi, rdx.
.macro parts list:vararg
    .irp item,\list
        lea rsi,[\item]
        call copy
    .endr
.endm
.macro cat dest, list:vararg
    mov rdi,[heap]
    cmp rdi,offset script-1
    jae large
    parts \list
    mov \dest,[heap]
    inc rdi
    mov [heap],rdi
.endm
.macro write_smt list:vararg
    mov rdi,[script_end]
    parts \list
    mov [script_end],rdi
.endm
# A standalone solver-free build can never submit or expose this
# transcript. Keep all proof rules and record every unresolved query.
.macro smt list:vararg
    cmp qword ptr [omit_transcript],0
    jne .Lnosmt\@
    write_smt \list
.Lnosmt\@:
.endm
.macro emit bytes:vararg
    .pushsection .rodata
.Lop\@: .byte \bytes
    .set .Llen\@,.-.Lop\@
    .popsection
    mov esi,offset .Lop\@
    # The assembler selects one call. Common lengths share the ECX load.
    .if .Llen\@ >= 1 && .Llen\@ <= 4
        .irp n,1,2,3,4
            .if .Llen\@ == \n
                call .Lappend_\n
            .endif
        .endr
    .else
        mov ecx,.Llen\@
        call append_code
    .endif
.endm
.macro want k
    mov edi,\k
    call expect
.endm
.bss
.balign 8
heap: .quad 0
script_end: .quad 0
omit_transcript: .quad 0
code_end: .quad 0
filename: .quad 0
output: .quad 0
lawsfile: .quad 0
mode: .quad 0
allow_raw: .quad 0
has_raw: .quad 0
line: .quad 0
here: .quad 0
ghost: .quad 0
.equ SOURCE_LIMIT,8*1024*1024
.equ SCRIPT_LIMIT,32*1024*1024
.equ IMAGE_LIMIT,16*1024*1024
source: .skip SOURCE_LIMIT+4
.balign 8
arena: .skip 33554432
script: .skip SCRIPT_LIMIT
arena_end:
image: .skip IMAGE_LIMIT
image_end:
    .skip 1
.text
copy:
    cmp rdi,offset arena_end-1
    jae large
    cmp rdi,offset script
    jae 1f
    cmp rdi,offset script-1
    jae large
1:  mov dl,[rsi]
    mov [rdi],dl
    test dl,dl
    jz 2f
    inc rdi
    inc rsi
    jmp copy
2:  ret
large:
    error "E01 capacity exceeded"
# rdi and rsi, equality returned in ZF
streq:
    mov al,[rdi]
    cmp al,[rsi]
    jne 1f
    inc rsi
    inc rdi
    test al,al
    jnz streq
1:  ret
# Print a zero-terminated diagnostic
say:
    mov rsi,rdi
    xor edx,edx
1:  cmp byte ptr [rsi+rdx],0
    je 2f
    inc rdx
    jmp 1b
2:  mov edi,2
write_all:
    test rdx,rdx
    jz 1f
    mov eax,1
    syscall
    test rax,rax
    jle bad_exit
    add rsi,rax
    sub rdx,rax
    jmp write_all
1:  ret
.bss
digits: .skip 24
.text
decimal:
    mov rax,rdi
    mov rdi,offset digits+23
    mov ecx,10
1:  xor edx,edx
    div rcx
    add dl,48
    dec rdi
    mov [rdi],dl
    test rax,rax
    jnz 1b
    ret
str colon, ":"
str nl, "\n"
str space, " "
str empty, ""
fail:
    call include_locate
    cmp qword ptr [json_mode],0
    jne json_fail
    push rdi
    cmp qword ptr [filename],0
    je 1f
    mov rdi,[filename]
    call say
    mov edi,offset colon
    call say
    mov rdi,[here]
    call decimal
    call say
    mov edi,offset colon
    call say
    mov edi,offset space
    call say
1:  pop rdi
    call say
    mov edi,offset nl
    call say
bad_exit:
    mov edi,1
    jmp finish
success:
    xor edi,edi
finish:
    mov eax,60
    syscall

.include "src/diagnostics.s"
.include "src/lex.s"
.include "src/verify.s"
.include "src/order.s"
.include "src/integrity.s"
.include "src/redundancy.s"
# WebAssembly lowering consumes checked expression events. It never
# runs inside a proof term or outside a runtime function.
.macro web event
    cmp qword ptr [w_active],0
    je .Lno_web\@
    cmp qword ptr [ghost],0
    jne .Lno_web\@
    push rax
    push rcx
    push rdx
    push rdi
    push rsi
    push r8
    push r9
    push r10
    push r11
    mov rdi,[code_end]
    call w_\event
    mov [code_end],rdi
    pop r11
    pop r10
    pop r9
    pop r8
    pop rsi
    pop rdi
    pop rdx
    pop rcx
    pop rax
.Lno_web\@:
.endm
.include "src/arm.s"
.include "src/native.s"
.equ ENUM_BASE,512
.include "src/expr.s"
.include "src/bindings.s"
.include "src/function.s"
.include "src/bitwise.s"
.include "src/lists.s"
.include "src/tables.s"
.include "src/queries.s"
.include "src/geometry.s"
.include "src/icons.s"
.include "src/mesh.s"
.include "src/paths.s"
.include "src/challenge.s"
.include "src/fold.s"
.include "src/parallel.s"
.include "native/task/codecs-x86_64.s"
.include "native/task/runtime.s"
.include "src/task.s"
.include "src/task_native.s"
.include "src/task_registers.s"
.include "src/task_repeat.s"
.include "src/task_power.s"
.include "src/task_opt.s"
.include "src/task_shift.s"
.include "src/task_stream.s"
.include "src/task_vector.s"
.include "src/task_index.s"
.include "src/task_word.s"
.include "src/task_float.s"
.include "src/task_workers.s"
.include "src/match.s"
.include "src/layout.s"
.include "src/layout_native.s"
.include "src/task_json.s"
.include "src/map.s"
.include "src/symbols.s"
.include "src/assumptions.s"
.include "src/session.s"
.include "src/induction.s"
.include "src/sequences.s"
.include "src/naturals.s"
.include "src/wasm.s"
.include "src/wasm_simd.s"
.include "src/short.s"
.include "src/driver.s"
.section .note.GNU-stack,"",@progbits
