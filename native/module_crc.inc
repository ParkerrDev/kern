// Compare the CRC32C of the embedded bytes with their trailing word.
// Both bridges save RBX on x86 and the link register on Arm before
// probing. The next instruction branches on this comparison's flags.
#ifdef __x86_64__
    lea rsi,[rip+Lpayload]
    lea rdi,[rsi+KERN_BYTES-4]
#ifdef KERN_FAST_CRC
    // CPUID preserves the two cursors. RBX is already saved for the host.
    mov eax,1
    cpuid
    bt ecx,20
    jnc Lportable
    mov eax,-1
    lea r8,[rdi-((KERN_BYTES-4)%8)]
Lword:
    crc32 rax,qword ptr [rsi]
    add rsi,8
    cmp rsi,r8
    jb Lword
    .rept ((KERN_BYTES-4)%8)
    crc32 eax,byte ptr [rsi]
    inc rsi
    .endr
    not eax
    jmp Lcompare
Lportable:
#endif
    crc32c
Lcompare:
    cmp eax,[rdi]
#elif defined(__aarch64__)
#if defined(KERN_FAST_CRC) && !defined(__ARM_FEATURE_CRC32)
    // Probe before loading any caller-saved cursor or CRC registers.
#if defined(__ELF__)
    mov w0,#16                  // AT_HWCAP
    bl getauxval
    and w6,w0,#128              // HWCAP_CRC32
#elif defined(_WIN32)
    mov w0,#31                  // PF_ARM_V8_CRC32_INSTRUCTIONS_AVAILABLE
    bl IsProcessorFeaturePresent
    mov w6,w0
#else
#error No CRC32 capability probe for this target
#endif
#endif
    adr x1,Lpayload
    movz w5,#((KERN_BYTES-4) & 65535)
    movk w5,#((KERN_BYTES-4) >> 16),lsl #16
    add x5,x1,x5
    mov w0,#-1
#ifdef KERN_FAST_CRC
#ifndef __ARM_FEATURE_CRC32
    cbz w6,Lportable
    .arch_extension crc
#endif
    sub x4,x5,#((KERN_BYTES-4)%8)
Lword:
    ldr x2,[x1],#8
    crc32cx w0,w0,x2
    cmp x1,x4
    b.lo Lword
    .rept ((KERN_BYTES-4)%8)
    ldrb w2,[x1],#1
    crc32cb w0,w0,w2
    .endr
#ifndef __ARM_FEATURE_CRC32
    b Lcompare
#endif
#endif
#if !defined(KERN_FAST_CRC) || !defined(__ARM_FEATURE_CRC32)
Lportable:
    movz w4,#0x3b78
    movk w4,#0x82f6,lsl #16
Lbyte:
    ldrb w2,[x1],#1
    eor w0,w0,w2
    mov w3,#8
Lbit:
    and w2,w0,#1
    neg w2,w2
    and w2,w2,w4
    eor w0,w2,w0,lsr #1
    subs w3,w3,#1
    b.ne Lbit
    cmp x1,x5
    b.lo Lbyte
#endif
Lcompare:
    mvn w0,w0
    ldr w1,[x5]
    cmp w0,w1
#endif
