# Reflected Castagnoli CRC over [rsi, rdi). Same implementation at
# publication, on audit and at program startup. No CPU extension required.
.macro crc32c
    mov eax,-1
.Lbyte\@:
    cmp rsi,rdi
    jae .Lend\@
    xor al,[rsi]
    inc rsi
    mov ecx,8
.Lbit\@:
    shr eax,1
    sbb edx,edx
    and edx,0x82f63b78
    xor eax,edx
    dec ecx
    jnz .Lbit\@
    jmp .Lbyte\@
.Lend\@:
    not eax
.endm
