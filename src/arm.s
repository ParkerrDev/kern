# Native AArch64 emission from the x86-64 compiler. Each instruction block
# is preassembled once, then copied directly into the output ELF.
.set arm_index,0
.macro op_id name
    .equ arm_\name,arm_index
    .set arm_index,arm_index+1
.endm
.include "native/aarch64/ops.inc"
.bss
arm_target: .quad 0
target_seen: .quad 0
.section .rodata
.balign 4
arm_pack:
.ifdef ENABLE_ARM
    .incbin "build/arm-templates.bin"
.endif
.text
.macro arm name
    mov esi,arm_\name
    call arm_emit
.endm
# Keep the Arm selector immediately before the x86 bytes. Only the cross
# compiler needs it. Both targets still copy through append_code.
.macro dual name, bytes:vararg
.ifdef ENABLE_ARM
    .pushsection .rodata
    .long arm_\name
.Lhost\@: .byte \bytes
    .set .Lsize\@,.-.Lhost\@
    .popsection
    mov esi,offset .Lhost\@
    mov ecx,.Lsize\@
    call .Ldual_emit
.else
    emit \bytes
.endif
.endm
.ifdef ENABLE_ARM
.Ldual_emit:
    cmp qword ptr [arm_target],0
    je append_code
    mov esi,[rsi-4]
.endif
arm_emit:
    mov ecx,[arm_pack+4+rsi*4]
    mov esi,[arm_pack+rsi*4]
    sub ecx,esi
    add esi,offset arm_pack
    jmp append_code

# Encode MOVZ followed by as many MOVKs as needed. imm32 preserves rdx.
arm_literal:
    mov ecx,0xd2800000
arm_immediate:
    push rax
    mov rdx,rax
1:  movzx eax,dx
    shl eax,5
    or eax,ecx
    call imm32
    or ecx,0x20000000
    add ecx,0x200000
    shr rdx,16
    jnz 1b
    pop rax
    ret

# Eight-byte slots, absolute byte displacement <= 65536. Encode
# MOVZ x2, #(|displacement|/8) then choose the direction from the sign.
arm_address:
    push rax
    test rax,rax
    jns 1f
    neg rax
1:  shl eax,2
    or eax,0xd2800002
    call imm32
    pop rax
    test rax,rax
    jns 2f
    arm LOCAL
    ret
2:  arm ARG
    ret
arm_load:
    call arm_address
    arm LOAD
    ret
arm_store:
    call arm_address
    arm STORE
    ret

# B/BL use signed word offsets from the instruction itself. The image
# capacity (16 MiB) fits inside the 128 MiB branch range.
arm_branch:
    sub rax,[code_end]
    sar eax,2
    and eax,0x03ffffff
    or eax,0x14000000
    ret
arm_call:
    mov rax,[rbx+F_CODE]
    call arm_branch
    bts eax,31
    call imm32
    test r13,r13
    jz 1f
    mov eax,r13d
    shl eax,13
    or eax,0x9100039c               # add x28,x28,#(8*arity)
    call imm32
1:  ret

# r9 is the prefix. The CRC covers both metadata words preceding the
# entry point. ADRP at entry+4 addresses the page-aligned base of the ELF.
arm_finish:
    arm START
    mov word ptr [image+18],183
    mov qword ptr [image+112],65536
    mov eax,[r8+F_COUNT]
    mov [r9],eax
    mov rax,[r8+F_CODE]
    sub rax,offset image
    mov [r9+4],eax
    lea rax,[r9+8]
    sub rax,offset image
    mov [image+24],rax
    add eax,4
    call arm_image_page
    mov [r9+12],eax
    jmp seal_image
arm_image_page:
    shr eax,12
    neg eax
    mov edx,eax
    shl edx,29
    shr eax,2
    and eax,0x7ffff
    shl eax,5
    or eax,edx
    or eax,0x90000010
    ret
