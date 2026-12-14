# Alternate startup dependency for the x86-64 transfer build study.
# Each table entry applies four reflected CRC-32C steps to a nibble.
.pushsection .rodata
.balign 4
.Lcastagnoli:
    .long 0x00000000, 0x105ec76f, 0x20bd8ede, 0x30e349b1
    .long 0x417b1dbc, 0x5125dad3, 0x61c69362, 0x7198540d
    .long 0x82f63b78, 0x92a8fc17, 0xa24bb5a6, 0xb21572c9
    .long 0xc38d26c4, 0xd3d3e1ab, 0xe330a81a, 0xf36e6f75
.popsection

.macro crc32c
    mov eax,-1
    lea rcx,[rip+.Lcastagnoli]
.Lbyte\@:
    cmp rsi,rdi
    jae .Lend\@
    xor al,[rsi]
    inc rsi
    .rept 2
        mov edx,eax
        and edx,15
        shr eax,4
        xor eax,[rcx+rdx*4]
    .endr
    jmp .Lbyte\@
.Lend\@:
    not eax
.endm
