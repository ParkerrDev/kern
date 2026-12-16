# Reflected Castagnoli CRC over [rsi, rdi). Same implementation at
# publication, on audit and at program startup. No CPU extension required.
.macro crc32c
    mov eax,-1
    crc32c_seeded
.endm

# checked_crc initializes EAX before selecting the CPU path.
.macro crc32c_seeded
91:
    cmp rsi,rdi
    jae 93f
    xor al,[rsi]
    inc rsi
    mov ecx,8
92:
    shr eax,1
    sbb edx,edx
    and edx,0x82f63b78
    xor eax,edx
    dec ecx
    jnz 92b
    jmp 91b
93:
    not eax
.endm
