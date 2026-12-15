# One read-only executable load segment, no interpreter, non-executable stack.
.section .rodata
header:
    .byte 127,69,76,70,2,1,1,0
    .quad 0
    .short 3,62
    .long 1
    .quad 0,64,0
    .long 0
    .short 64,56,2,0,0,0
    .long 1,5
    .quad 0,0,0,0,0,4096
    .long 0x6474e551,6
    .zero 40
    .quad 16
header_end:
.bss
stack_budget: .quad 0
module_mode: .quad 0
str module_flag, "--module"
.section .rodata
module_header:
    .ascii "KPM1"
    .zero 28
module_header_end:
.text
# Charge each temporary push once. Each loop iteration balances its
# pushes. Pure functions combine these bounds along actual call paths.
push_result:
    cmp qword ptr [ghost],0
    jne 1f
    add qword ptr [stack_budget],8
    dual PUSH,0x50
1:  ret
module_usage:
    error "E51 --module requires a standalone pure build with --spec and no --map"
# Short emit sites share one length load per size. All lengths still
# pass through the same mode, ghost and capacity checks in append_code.
.irp n,1,2,3,4
.Lappend_\n:
    mov ecx,\n
    jmp append_code
.endr
init_native:
    mov qword ptr [stack_budget],320
    cmp qword ptr [wasm_target],0
    jne wasm_init
    mov qword ptr [code_end],offset image
    mov esi,offset header
    mov ecx,header_end-header
    mov rax,[module_mode]
    or rax,[stream_mode]
    jz append_code
    mov esi,offset module_header
    mov ecx,module_header_end-module_header
append_code:
    cmp qword ptr [wasm_target],0
    jne 1f
    cmp qword ptr [ghost],0
    jne 1f
    mov rdi,[code_end]
    lea rdx,[rdi+rcx]
    cmp rdx,offset image_end
    ja large
    rep movsb
    mov [code_end],rdi
1:  ret
# Patch an earlier rel32 operand to branch to the current position.
patch:
    cmp qword ptr [wasm_target],0
    jne 1f
    cmp qword ptr [ghost],0
    jne 1f
    mov rax,[code_end]
    sub rax,rdi
    cmp qword ptr [arm_target],0
    je 2f
    shr eax,2
    or eax,0x14000000
    mov [rdi],eax
    ret
2:
    sub eax,4
    mov [rdi],eax
1:  ret
imm32:
    cmp qword ptr [wasm_target],0
    jne 1f
    cmp qword ptr [ghost],0
    jne 1f
    mov rdi,[code_end]
    cmp rdi,offset image_end-4
    ja large
    mov [rdi],eax
    add qword ptr [code_end],4
1:  ret
literal:
    cmp qword ptr [wasm_target],0
    je .Lnative_literal
    web number
    ret
.Lnative_literal:
    cmp qword ptr [ghost],0
    jne 1f
    cmp qword ptr [arm_target],0
    jne arm_literal
    movsxd rcx,eax
    cmp rcx,rax
    jne 2f
    emit 0x48,0xc7,0xc0
    jmp imm32
2:  emit 0x48,0xb8
    mov rdi,[code_end]
    cmp rdi,offset image_end-8
    ja large
    mov [rdi],rax
    add qword ptr [code_end],8
1:  ret
# Share the same position-independent verifier between the compiler and
# pure x86-64 images. Select on the executing CPU, never the build CPU.
# Consume only complete words, then 0 to 7 bytes up to the fixed end.
.macro checked_crc
    push rbx
    mov eax,1
    cpuid
    pop rbx
    bt ecx,20                     # SSE4.2
    jnc .Lportable\@
    mov eax,-1
    # Before each add, rsi = -1 - remaining. Carry means fewer
    # than eight bytes remain. Otherwise rsi - 7 points at the
    # next complete word relative to the fixed end in rdi.
    sub rsi,rdi
    dec rsi
    jmp .Lcheck\@
.Lword\@:
    crc32 rax,qword ptr [rdi+rsi-7]
.Lcheck\@:
    add rsi,8
    jnc .Lword\@
    # Convert 7 - remaining to the signed byte offset.
    sub rsi,7
    jz .Linvert\@
.Ltail\@:
    crc32 eax,byte ptr [rdi+rsi]
    inc rsi
    jnz .Ltail\@
.Linvert\@:
    mov rsi,rdi
    not eax
    jmp .Lverified\@
.Lportable\@:
    crc32c
.Lverified\@:
.endm

# Fixed displacements include the checker itself. A damaged length field
# in the ELF header never controls the checksum loop.
entry_check:
    .byte 0x48,0x8d,0x35
base_fixup: .long 0
    lea rdi,[rip+stub_end]
    checked_crc
    cmp eax,[rdi]
    je parse_args
    mov edi,65
    mov eax,60
    syscall
parse_args:
    .byte 0x41,0xba
argc_fixup: .long 0
    mov r11,[rsp]
    dec r11
    cmp r11,r10
    jne invalid
    test r10,r10
    jz invoke
    lea r9,[rsp+16]
entry_arg:
    mov rsi,[r9]
    xor r8d,r8d
    xor eax,eax
    cmp byte ptr [rsi],45
    jne 1f
    inc rsi
    inc r8d
1:  movzx edx,byte ptr [rsi]
    sub edx,48
    cmp edx,9
    ja invalid
    imul rax,rax,10
    jo invalid
    sub rax,rdx
    jo invalid
    inc rsi
    cmp byte ptr [rsi],0
    jne 1b
    test r8d,r8d
    jnz 2f
    neg rax
    jo invalid
2:  push rax
    add r9,8
    dec r10
    jnz entry_arg
    jmp invoke
invalid:
    mov edi,64
    mov eax,60
    syscall
invoke:
    .byte 0xe8
main_fixup: .long 0
    mov r8,rax
    test rax,rax
    jns 1f
    neg rax
1:  mov rsi,rsp
    mov byte ptr [rsi],10
    mov ecx,10
2:  xor edx,edx
    div rcx
    dec rsi
    add dl,48
    mov [rsi],dl
    test rax,rax
    jnz 2b
    test r8,r8
    jns 3f
    dec rsi
    mov byte ptr [rsi],45
3:  mov rdx,rsp
    sub rdx,rsi
    inc rdx
    mov edi,1
    mov eax,1
    syscall
    cmp rax,rdx
    setne dil
    mov eax,60
    syscall
    .ascii "KRN1"
stub_end:
# A pure module has no OS entry stub. Internal calls remain PC-relative.
# The host supplies an argument stack and a fault continuation.
finish_module:
    mov eax,62
    cmp qword ptr [arm_target],0
    je 1f
    mov eax,183
1:  mov [image+4],eax
    mov eax,[r8+F_COUNT]
    mov [image+8],eax
    mov rax,[r8+F_CODE]
seal_module:
    sub rax,offset image
    mov [image+12],eax
    mov rax,[stack_budget]
    mov [image+24],rax
    mov eax,0x314e524b
    call imm32
    mov rax,[code_end]
    sub rax,offset image
    add rax,4
    mov [image+16],rax
    jmp checksum_image
finish_native:
    mov r8,[entry]
    test r8,r8
    jnz 1f
    error "E05 build requires fn main"
1:  cmp qword ptr [module_mode],0
    jne finish_module
    mov r9,[code_end]
    cmp qword ptr [arm_target],0
    jne arm_finish
    mov rax,r9
    sub rax,offset image
    mov [image+24],rax
    mov esi,offset entry_check
    mov ecx,stub_end-entry_check
    call append_code
    mov eax,offset image
    sub eax,r9d
    sub eax,base_fixup+4-entry_check
    # Keep label differences out of indexed displacements. GAS 2.42 can
    # relax the first fixup to a stale offset after shortening branches.
    mov edx,base_fixup-entry_check
    mov [r9+rdx],eax
    mov eax,[r8+F_COUNT]
    mov edx,argc_fixup-entry_check
    mov [r9+rdx],eax
    mov rdi,[code_end]
    sub rdi,stub_end-main_fixup
    mov rax,[r8+F_CODE]
    sub rax,rdi
    sub eax,4
    mov [rdi],eax
seal_image:
    mov rax,[code_end]
    sub rax,offset image
    add rax,4
    mov [image+96],rax
    mov [image+104],rax
checksum_image:
    mov esi,offset image
    mov rdi,[code_end]
    call host_checksum
    jmp imm32

host_checksum:
.ifdef SCALAR_CRC
    crc32c
.else
    checked_crc
.endif
    ret

# Embedded instruction vocabulary, one instruction per asm expression.
# Literal bytes cover instructions outside the vocabulary.
.macro ins text, bytes:vararg
    .asciz "\text"
    .byte 2f-1f
1:  .byte \bytes
2:
.endm
.section .rodata
instructions:
    ins "inc rax",0x48,0xff,0xc0
    ins "dec rax",0x48,0xff,0xc8
    ins "neg rax",0x48,0xf7,0xd8
    ins "not rax",0x48,0xf7,0xd0
    ins "bswap rax",0x48,0x0f,0xc8
    ins "popcnt rax, rax",0xf3,0x48,0x0f,0xb8,0xc0
    ins "imul rax, rax",0x48,0x0f,0xaf,0xc0
    ins "add rax, rax",0x48,0x01,0xc0
    ins "xor eax, eax",0x31,0xc0
    ins "shl rax, 1",0x48,0xd1,0xe0
    ins "shr rax, 1",0x48,0xd1,0xe8
    ins "sar rax, 1",0x48,0xd1,0xf8
    ins "rol rax, 1",0x48,0xd1,0xc0
    ins "ror rax, 1",0x48,0xd1,0xc8
    ins "nop",0x90
    .byte 0
arm_instructions:
    ins "add x0, x0, #1",0x00,0x04,0x00,0x91
    ins "sub x0, x0, #1",0x00,0x04,0x00,0xd1
    ins "add x0, x0, x0",0x00,0x00,0x00,0x8b
    ins "neg x0, x0",0xe0,0x03,0x00,0xcb
    ins "rev x0, x0",0x00,0x0c,0xc0,0xda
    ins "nop",0x1f,0x20,0x03,0xd5
    .byte 0
.text
assemble:
    mov r8,offset instructions
    cmp qword ptr [arm_target],0
    je 1f
    mov r8,offset arm_instructions
1:  mov rdi,[lexeme]
    mov rsi,r8
    call streq
    je 3f
2:  inc r8
    cmp byte ptr [r8-1],0
    jne 2b
    movzx eax,byte ptr [r8]
    lea r8,[r8+rax+1]
    cmp byte ptr [r8],0
    jne 1b
    cmp qword ptr [raw_fn],0
    je word_assemble
    error "E60 unsupported mnemonic, use bytes for arbitrary instructions"
3:  movzx ecx,byte ptr [rsi]
    inc rsi
    jmp append_code
hex_digit:
    movzx eax,byte ptr [r8]
    inc r8
    sub eax,48
    cmp eax,9
    jbe 1f
    add eax,48
    or al,32
    sub eax,97
    cmp eax,5
    ja bad_hex
    add eax,10
1:  ret
bad_hex:
    error "E61 expected pairs of hex digits"
hex_bytes:
    mov r8,[lexeme]
    mov r9,[code_end]
1:  cmp byte ptr [r8],0
    je 3f
    cmp byte ptr [r8],32
    jne 2f
    inc r8
    jmp 1b
2:  call hex_digit
    shl eax,4
    mov ecx,eax
    call hex_digit
    or eax,ecx
    mov rdi,[code_end]
    cmp rdi,offset image_end
    jae large
    mov [rdi],al
    inc qword ptr [code_end]
    jmp 1b
3:  cmp r9,[code_end]
    je bad_hex
    cmp qword ptr [arm_target],0
    je 4f
    mov rax,[code_end]
    sub rax,r9
    test al,3
    jz 4f
    error "E64 aarch64 instructions require four-byte words"
4:
    ret
