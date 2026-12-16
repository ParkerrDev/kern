# Position-independent task support. The first nine offsets target the
# syscall adapters. The compiler can only call a statically selected entry.
.include "native/task/io-x86_64.s"
tx_equal:
    cmp rdx,rsi
    ja tx_error
    cmp rdx,r8
    jne 1f
    mov rsi,rcx
    mov rcx,rdx
    xor eax,eax
    cmp rcx,rcx
    repe cmpsb
    sete al
    ret
1:  xor eax,eax
    ret
tx_error:
    mov eax,1
    mov edi,2
    lea rsi,[rip+.Ltask_message]
    mov edx,tx_end-.Ltask_message
    syscall
    mov eax,231
    .byte 0xbf
tx_status: .long 2
    syscall
    ud2
.Ltask_message:
    .ascii "kern: task failed (I/O, range or overflow)\n"
tx_end:

# Fixed runtime fields are storage size, main offset, signal setup and
# failure handler offsets. No field is consulted until the CRC agrees.
tx_start:
    .long 0,0,0,0
    .byte 0x48,0x8d,0x35
    .long 0
    mov r12,rsi
    lea rdi,[rip+tx_finish]
    checked_crc
    cmp eax,[rdi]
    je 1f
    mov edi,65
    jmp .Ltx_exit
1:  mov r14,rsp
    lea rbx,[rip+tx_start]
    mov eax,[rbx+8]
    add rax,r12
    call rax
    test rax,rax
    js .Ltx_error
    xor edi,edi
    mov esi,[rbx]
    mov edx,3
    mov r10d,0x22
    mov r8,-1
    xor r9d,r9d
    mov eax,9
    syscall
    cmp rax,-4095
    jae .Ltx_error
    mov r15,rax
    mov eax,[rbx+4]
    add rax,r12
    call rax
    cmp rax,255
    ja .Ltx_error
    mov edi,eax
.Ltx_exit:
    mov eax,60
    syscall
    ud2
.Ltx_error:
    mov eax,[rbx+12]
    add rax,r12
    jmp rax
    .ascii "KRN1"
tx_finish:

.include "native/task/fs-x86_64.s"
.include "native/task/proc-x86_64.s"
.include "native/task/files-x86_64.s"
tx_interrupt:
    sub rsp,32
    lea rax,[rip+.Ltx_cancel]
    mov [rsp],rax
    mov qword ptr [rsp+8],0x04000000
    mov [rsp+16],rax
    mov qword ptr [rsp+24],0
    mov edi,2
    mov rsi,rsp
    xor edx,edx
    mov r10d,8
    mov eax,13
    syscall
    add rsp,32
    jmp tx_int_end
.Ltx_cancel:
    mov eax,1
    mov edi,2
    lea rsi,[rip+.Ltx_int_message]
    mov edx,18
    syscall
    mov eax,60
    mov edi,1
    syscall
    ud2
.Ltx_int_message:
    .ascii "kern: interrupted\n"
tx_int_end:

tx_put:
    mov rax,-1
    cmp rdx,rsi
    ja tx_put_end
    sub rsi,rdx
    cmp r8,rsi
    ja tx_put_end
    lea rax,[rdx+r8]
    add rdi,rdx
    mov rsi,rcx
    mov rcx,r8
    rep movsb
tx_put_end:

# (dst, capacity, offset, src, capacity, offset, count). Unsigned
# comparisons exclude negatives. Check both slices before the first store.
.macro copy_spans
    sub rsi,rdx
    jb 4f
    cmp r10,rsi
    ja 4f
    sub r8,r9
    jb 4f
    cmp r10,r8
    ja 4f
    add rdi,rdx
    lea rsi,[rcx+r9]
.endm

# Record shuffles use the same validated byte spans. Avoid pulling in
# feature dispatch and page hints when moving only records.
tx_copyrows:
    copy_spans
    mov rcx,r10
    mov rax,rdi
    sub rax,rsi
    jz 3f
    cmp rax,rcx
    jb 1f
    rep movsb
    jmp 3f
1:  cmp rcx,16
    jb 2f
    sub rcx,16
    movdqu xmm0,[rsi+rcx]
    movdqu [rdi+rcx],xmm0
    jmp 1b
2:  test rcx,rcx
    jz 3f
    dec rcx
    mov al,[rsi+rcx]
    mov [rdi+rcx],al
    jmp 2b
3:  xor eax,eax
    ret
4:  mov rax,-1
    ret
tx_copyrows_end:

tx_copybytes:
    copy_spans
    mov rdx,rdi
    sub rdx,rsi
    jz .Lcopy_same
    # Keep the biased length in RAX for the second range test.
    # Short overlaps can bypass feature dispatch in either direction.
    lea rax,[r10-32]
    cmp rax,768-32
    jae .Lcopy_class
    # At least one full group apart, a 128-byte store group cannot
    # overlap its own source. Map differences -127 through 127 to
    # 0 through 254 with wrapping addition.
    lea r8,[rdx+127]
    cmp r8,254
    ja .Lcopy_class
    # A multiple of 32 makes both vector streams align. At 576 bytes
    # also consider unequal offsets at least one vector apart. Adding
    # 31 maps the signed differences from -31 through 31 to 0..62.
    test dl,31
    jz .Lcopy_check_length
    cmp eax,576-32
    jb .Lcopy_overlap
    lea r8,[rdx+31]
    cmp r8,62
    jbe .Lcopy_overlap
.Lcopy_check_length:
    cmp eax,192-32
    jae .Lcopy_class
.Lcopy_overlap:
    # A gap below length minus 32 means more than one vector overlaps.
    # Otherwise dispatch as usual. Both paths recheck the full length
    # when selecting the copy direction.
    mov rcx,r10
    cmp rdx,rax
    jb .Lcopy_right
    neg rdx
    cmp rdx,rax
    jae .Lcopy_class
    cmp ecx,128
    jae .Lcopy_forward
    jmp .Lcopy_class
.Lcopy_same:
    xor eax,eax
    ret
4:  mov rax,-1
    ret
.Lcopy_class:
    # Only repeated short and medium copies pay for feature detection.
    # The low four private bytes hold a task-relative destination.
    # The high half counts eligible bytes until 512 KiB. The final
    # signed values are -2 for SSE2 and -1 for AVX. No workers share it.
    cmp rax,8192-32
    jae .Lcopy_plain
    test r11,r11
    jz .Lcopy_plain
    mov eax,[r11+4]
    cmp eax,-1
    jne .Lcopy_probe
.Lcopy_wide:
    # Through 256 bytes the first and last groups cover the range.
    # Snapshot both groups before any store, including partial overlaps.
    cmp r10,256
    ja .Lcopy_middle
    mov ecx,r10d
    vmovdqu ymm0,[rsi]
    vmovdqu ymm4,[rsi+rcx-32]
    cmp rcx,64
    jbe .Lcopy_one
    vmovdqu ymm1,[rsi+32]
    vmovdqu ymm5,[rsi+rcx-64]
    cmp rcx,128
    jbe .Lcopy_two
    vmovdqu ymm2,[rsi+64]
    vmovdqu ymm3,[rsi+96]
    vmovdqu ymm6,[rsi+rcx-96]
    vmovdqu ymm7,[rsi+rcx-128]
    # Store the low group first, then the high group from the end.
    vmovdqu [rdi],ymm0
    vmovdqu [rdi+32],ymm1
    vmovdqu [rdi+64],ymm2
    vmovdqu [rdi+96],ymm3
    vmovdqu [rdi+rcx-32],ymm4
    vmovdqu [rdi+rcx-64],ymm5
    vmovdqu [rdi+rcx-96],ymm6
    vmovdqu [rdi+rcx-128],ymm7
    jmp .Lcopy_wide_done
.Lcopy_two:
    vmovdqu [rdi+32],ymm1
    vmovdqu [rdi+rcx-64],ymm5
.Lcopy_one:
    vmovdqu [rdi],ymm0
    vmovdqu [rdi+rcx-32],ymm4
.Lcopy_wide_done:
    vzeroupper
    xor eax,eax
    ret

.Lcopy_middle:
    mov rdx,rdi
    sub rdx,rsi
    cmp rdx,r10
    jb .Lcopy_from_end
    # Save the unaligned 32-byte front and the last 128 bytes.
    vmovdqu ymm8,[rsi]
    lea r9,[rdi+r10-128]
    lea r8,[rdi+31]
    and r8,-32
    jmp .Lcopy_saved
.Lcopy_from_end:
    vmovdqu ymm8,[rsi+r10-32]
    mov r9,rdi
    lea r8,[rdi+r10-128]
    and r8,-32
    lea rdi,[rdi+r10-32]
.Lcopy_saved:
    mov rax,r9
    sub rax,rdx
    vmovdqu ymm4,[rax]
    vmovdqu ymm5,[rax+32]
    vmovdqu ymm6,[rax+64]
    vmovdqu ymm7,[rax+96]
    mov rsi,r8
    sub rsi,rdx
    # The saved 128-byte window is above the first forward group
    # or below the first backward group. Their order selects the loop.
    cmp r9,r8
    jb .Lcopy_desc
.Lcopy_vectors:
    .irp lane,0,1,2,3
        vmovdqu ymm\lane,[rsi+32*\lane]
    .endr
    .irp lane,0,1,2,3
        vmovdqa [r8+32*\lane],ymm\lane
    .endr
    # Stop once the next destination reaches the saved suffix.
    sub rsi,-128
    sub r8,-128
    cmp r8,r9
    jb .Lcopy_vectors
.Lcopy_edges:
    vmovdqu [r9],ymm4
    vmovdqu [r9+32],ymm5
    vmovdqu [r9+64],ymm6
    vmovdqu [r9+96],ymm7
    vmovdqu [rdi],ymm8
    jmp .Lcopy_wide_done
.Lcopy_probe:
    test eax,eax
    js .Lcopy_plain
    add eax,r10d
    mov [r11+4],eax
    cmp eax,524288
    jb .Lcopy_plain
    mov dword ptr [r11+4],-2
    push rbx
    mov eax,1
    cpuid
    pop rbx
    and ecx,0x18000000
    cmp ecx,0x18000000
    jne .Lcopy_plain
    xor ecx,ecx
    xgetbv
    and eax,6
    cmp eax,6
    jne .Lcopy_plain
    mov dword ptr [r11+4],-1
    jmp .Lcopy_wide

.Lcopy_plain:
    mov rcx,r10
    cmp rcx,128
    jbe .Lcopy_small
    mov rdx,rdi
    sub rdx,rsi
    cmp rcx,256
    ja .Lcopy_directed
    lea r8,[rdx+127]
    cmp r8,254
    jbe .Lcopy_directed
    # For 129 to 256 bytes at least one group apart, save the suffix.
    # A zero stride runs the shared prefix block once and leaves the
    # destination in place. All 16 XMM registers hold original bytes.
    lea rax,[rsi+r10]
    .irp lane,8,9,10,11,12,13,14,15
        movups xmm\lane,[rax-16*(\lane-7)]
    .endr
    xor r8d,r8d
    mov ecx,128
    jmp .Lcopy_block

.Lcopy_block_end:
    # Only the zero stride has a saved suffix.
    test r8d,r8d
    jnz .Lcopy_done
    lea rax,[rdi+r10]
    .irp lane,8,9,10,11,12,13,14,15
        movups [rax-16*(\lane-7)],xmm\lane
    .endr
    xor eax,eax
    ret

.Lcopy_directed:
    cmp rdx,rcx
    jb .Lcopy_high
    cmp rcx,768
    jb .Lcopy_forward
    neg rdx
    cmp rdx,rcx
    jb .Lcopy_low
    cmp rcx,65536
    jb .Lcopy_rep
    # A previous copy to the same address usually already populated
    # its pages. The hint affects only the optional preparation loop.
    test r11,r11
    jz .Lcopy_rep
    mov rax,rdi
    sub rax,r11
    cmp [r11],eax
    je .Lcopy_rep
    mov [r11],eax
    # For a new destination, visit disjoint blocks from high to low.
    # Each block primes only its own pages and copies forward. Keep
    # the original bases, since REP advances both working pointers.
    mov r9,rcx
    mov r10,rdi
    mov rdx,rsi
.Lcopy_tile:
    mov ecx,16384
    cmp r9,rcx
    cmovb rcx,r9
    sub r9,rcx
    lea rdi,[r10+r9]
    lea rsi,[rdx+r9]
    mov r8,rcx
.Lcopy_pages:
    mov al,[rsi+r8-1]
    mov [rdi+r8-1],al
    sub r8,4096
    ja .Lcopy_pages
    rep movsb
    test r9,r9
    jnz .Lcopy_tile
    jmp .Lcopy_done
.Lcopy_rep:
    rep movsb
.Lcopy_done:
    xor eax,eax
    ret

    # Lower overlapping destination. Peel up to 15 bytes to align stores.
.Lcopy_low:
    mov r9,rcx
    mov ecx,edi
    neg ecx
    and ecx,15
    sub r9,rcx
    rep movsb
    mov rcx,r9
.Lcopy_forward:
    mov r8d,128
    jmp .Lcopy_block

    # Higher overlapping destination. Work down from the end with DF clear.
.Lcopy_high:
    cmp rcx,768
    jb .Lcopy_back
    lea r8,[rdi+rcx]
    and r8d,15
    jz .Lcopy_back
.Lcopy_peel:
    dec rcx
    mov al,[rsi+rcx]
    mov [rdi+rcx],al
    dec r8d
    jnz .Lcopy_peel
.Lcopy_back:
    lea rsi,[rsi+rcx-128]
    lea rdi,[rdi+rcx-128]
    mov r8,-128

    # At least 128 bytes remain on entry. Load the entire group
    # before storing it, even if the slices differ by a single byte.
.Lcopy_block:
    .irp lane,0,1,2,3,4,5,6,7
        movups xmm\lane,[rsi+16*\lane]
    .endr
    .irp lane,0,1,2,3,4,5,6,7
        movups [rdi+16*\lane],xmm\lane
    .endr
    add rsi,r8
    add rdi,r8
    sub rcx,128
    jz .Lcopy_block_end
    cmp rcx,127
    ja .Lcopy_block
    test r8d,r8d
    js .Lcopy_restore
    cmp ecx,16
    jb .Lcopy_bytes
    # Save the last vector before the forward stores can overwrite it.
    lea r9,[rdi+rcx-16]
    movups xmm1,[rsi+rcx-16]
.Lcopy_finish:
    movups xmm0,[rsi]
    movups [rdi],xmm0
    add rsi,16
    add rdi,16
    cmp rdi,r9
    jb .Lcopy_finish
    movups [r9],xmm1
    xor eax,eax
    ret

.Lcopy_restore:
    # Recover the low addresses after stepping one block below the tail.
    sub rsi,-128
    sub rdi,-128
    sub rsi,rcx
    sub rdi,rcx
    jmp .Lcopy_narrow

.Lcopy_right:
    cmp ecx,512
    jb .Lcopy_narrow
    # Keep 512 to 767 byte right shifts on the baseline path when
    # the descending 64-byte groups leave fewer than 32 bytes.
    test ecx,32
    jz .Lcopy_back
    jmp .Lcopy_class
.Lcopy_narrow:
    cmp ecx,64
    jb .Lcopy_small
.Lcopy_short_back:
    sub ecx,64
    .irp lane,3,2,1,0
        movups xmm\lane,[rsi+rcx+16*\lane]
    .endr
    .irp lane,3,2,1,0
        movups [rdi+rcx+16*\lane],xmm\lane
    .endr
    cmp ecx,64
    jae .Lcopy_short_back

    # For 16 through 128 bytes read both ends before storing either.
    # In the final partial group the two windows can overlap.
.Lcopy_small:
    cmp ecx,16
    jb .Lcopy_bytes
    movups xmm0,[rsi]
    movups xmm1,[rsi+rcx-16]
    cmp ecx,32
    jbe .Lcopy_pair16
    movups xmm2,[rsi+16]
    movups xmm3,[rsi+rcx-32]
    cmp ecx,64
    jbe .Lcopy_pair32
    movups xmm4,[rsi+32]
    movups xmm5,[rsi+48]
    movups xmm6,[rsi+rcx-48]
    movups xmm7,[rsi+rcx-64]
    movups [rdi+32],xmm4
    movups [rdi+48],xmm5
    movups [rdi+rcx-48],xmm6
    movups [rdi+rcx-64],xmm7
.Lcopy_pair32:
    movups [rdi+16],xmm2
    movups [rdi+rcx-32],xmm3
.Lcopy_pair16:
    movups [rdi],xmm0
    movups [rdi+rcx-16],xmm1
    xor eax,eax
    ret

    # Read both ends before writing even for a two-byte shift.
    # One byte needs a single load. Zero length must touch neither span.
.Lcopy_bytes:
    cmp ecx,8
    jb 6f
    mov rax,[rsi]
    mov rdx,[rsi+rcx-8]
    mov [rdi],rax
    mov [rdi+rcx-8],rdx
    xor eax,eax
    ret
6:
    cmp ecx,4
    jb 6f
    mov eax,[rsi]
    mov edx,[rsi+rcx-4]
    mov [rdi],eax
    mov [rdi+rcx-4],edx
    xor eax,eax
    ret
6:
    cmp ecx,2
    jb 6f
    mov ax,[rsi]
    mov dx,[rsi+rcx-2]
    mov [rdi],ax
    mov [rdi+rcx-2],dx
    xor eax,eax
    ret
6:
    cmp ecx,1
    jb 6f
    mov al,[rsi]
    mov [rdi],al
6:  xor eax,eax
    ret

    # Descend inside each AVX group as well as between groups.
.Lcopy_desc:
    .irp lane,3,2,1,0
        vmovdqu ymm\lane,[rsi+32*\lane]
    .endr
    .irp lane,3,2,1,0
        vmovdqa [r8+32*\lane],ymm\lane
    .endr
    add rsi,-128
    add r8,-128
    cmp r8,r9
    ja .Lcopy_desc
    jmp .Lcopy_edges
tx_copybytes_end:

.macro tx_byte_range error
    cmp r8,255
    ja \error
    cmp rdx,rsi
    ja \error
    sub rsi,rdx
    cmp rcx,rsi
    ja \error
.endm
# The caller saves RBX and any live cursor in RAX, RCX or RDX.
# Probe the OS vector state before querying AVX2. Class 1 uses SSE2.
.macro tx_require_avx fail
    xor eax,eax
    cpuid
    cmp eax,7
    jb \fail
    mov eax,1
    cpuid
    not ecx
    test ecx,0x18000000
    jne \fail
    xor ecx,ecx
    xgetbv
    not eax
    test al,6
    jne \fail
.endm
.macro tx_require_avx2 fail
    mov eax,7
    xor ecx,ecx
    cpuid
    test bl,32
    jz \fail
.endm
.macro tx_classify out,resume=0
.if \resume
    # A comparison can have verified all but the AVX2 bit.
    cmp \out,4
    je 80f
.endif
    tx_require_avx 81f
80: tx_require_avx2 81f
    mov \out,2
    jmp 82f
81:
    mov \out,1
82:
.endm
# The compiler specializes these fixed-size slots only when no
# other caller can write the dispatch byte during this call. Assemble
# the private forms independently for comparison with emitted code.
.macro tx_advance site,ptr,src,defer=0
\site:
.ifdef TX_SHORT_TASK
    .if \defer
    .byte 0x0f,0x1f,0x44,0x00,0x00
    .exitm
    .endif
.endif
.ifdef TX_PRIVATE_CACHE
    .byte 0x66,0x90
    mov byte ptr [\ptr],\src
.else
    lock cmpxchg byte ptr [\ptr],\src
.endif
.endm
.macro tx_publish site,ptr,src
\site:
.ifdef TX_PRIVATE_CACHE
    mov byte ptr [\ptr],\src
.else
    xchg byte ptr [\ptr],\src
.endif
.endm
.macro tx_splat dst,src
    movd \dst,\src
    punpcklbw \dst,\dst
    pshuflw \dst,\dst,0
    pshufd \dst,\dst,0
.endm

# (base, capacity, start, count, byte, dispatch). Return the first
# absolute index or exclusive end. Never load outside the checked range.
tx_findbyte:
    tx_byte_range 6f
    mov rax,rdx
    cmp rcx,16
    jb 3f
    # The range check makes the product four copies of the key.
    imul edx,r8d,0x01010101
    movd xmm0,edx
    pshufd xmm0,xmm0,0
    movdqu xmm1,[rdi+rax]
    pcmpeqb xmm1,xmm0
    pmovmskb edx,xmm1
    test edx,edx
    jz .Lfb_after
    bsf edx,edx
    add rax,rdx
    ret
.Lfb_after:
    add rax,16
    sub rcx,16
    cmp rcx,48
    jb .Lfb_tail
    movdqu xmm1,[rdi+rax]
    movdqu xmm2,[rdi+rax+16]
    movdqu xmm3,[rdi+rax+32]
    pcmpeqb xmm1,xmm0
    pcmpeqb xmm2,xmm0
    pcmpeqb xmm3,xmm0
    pmovmskb edx,xmm1
    test edx,edx
    jnz 2f
    add rax,16
    pmovmskb edx,xmm2
    test edx,edx
    jnz 2f
    add rax,16
    pmovmskb edx,xmm3
    test edx,edx
    jnz 2f
    add rax,16
    sub rcx,48
    jz 5f
    cmp rcx,192
    jb .Lfb_tail
    # A private zero-initialized task byte caches the feature decision.
    # Multiples of three count deferred comparisons and searches.
    # Four needs only leaf 7. On a miss EDX is zero until
    # we load the byte, including the path without storage.
    test r9,r9
    jz .Lfb_wait
    movzx edx,byte ptr [r9]
.Lfb_dispatch:
    cmp edx,2
    je .Lfb_wide
    cmp edx,1
    jne .Lfb_wait
.Lfb_narrow:
    # Align inside the known 64-byte miss. RCX holds the last legal
    # group start, including an exact fit.
    lea rsi,[rdi+rax]
.Lfb_align:
    lea rcx,[rsi+rcx-64]
    and rsi,-16
7:  movdqa xmm1,[rsi]
    pcmpeqb xmm1,xmm0
    movdqa xmm2,[rsi+16]
    pcmpeqb xmm2,xmm0
    movdqa xmm3,[rsi+32]
    pcmpeqb xmm3,xmm0
    movdqa xmm4,[rsi+48]
    pcmpeqb xmm4,xmm0
    # Keep masks A, A|B, C, A|B|C|D. Earlier empty lanes drop out.
    por xmm2,xmm1
    por xmm4,xmm3
    por xmm4,xmm2
    pmovmskb edx,xmm4
    test edx,edx
    jnz .Lfb_match
    add rsi,64
    cmp rsi,rcx
    jbe 7b
    # R8 is the validated key or zero on a full scan. Only the
    # bounded prefix stores a slice end here, at least 8192.
    cmp r8,255
    ja .Lfb_restart
    # Resume at the first unchecked byte.
    mov rax,rsi
    sub rax,rdi
    add rcx,64
    sub rcx,rsi
.Lfb_tail:
    # At least one full vector has been checked. Stop at the final
    # window and include only previously cleared bytes in its overlap.
    lea rcx,[rax+rcx-16]
    cmp rax,rcx
    jae .Lfb_final
1:  movdqu xmm1,[rdi+rax]
    pcmpeqb xmm1,xmm0
    pmovmskb edx,xmm1
    test edx,edx
    jnz 2f
    add rax,16
    cmp rax,rcx
    jb 1b
.Lfb_final:
    mov rax,rcx
    movdqu xmm1,[rdi+rax]
    pcmpeqb xmm1,xmm0
    pmovmskb edx,xmm1
    test edx,edx
    jnz 2f
    add rax,16
    ret
2:  bsf edx,edx
    add rax,rdx
    ret
3:  test rcx,rcx
    jz 5f
4:  cmp [rdi+rax],r8b
    je 5f
    inc rax
    dec rcx
    jnz 4b
5:  ret
6:  mov rax,-1
    ret

.Lfb_wide:
    # Rewind into the checked prefix. RCX is the last legal start
    # for a full group. The final overlapping group also ends in range.
    lea rsi,[rdi+rax]
    lea rcx,[rsi+rcx-128]
    and rsi,-64
    vpbroadcastb ymm0,xmm0
    # Each lane is 0 or 255. Unsigned max and OR agree on those
    # values. Use OR on short scans and interleave two groups on
    # streaming inputs. Keep all four masks for ordered resolution.
.macro tx_group offset,combine,hit
    vpcmpeqb ymm1,ymm0,[rsi+\offset]
    vpcmpeqb ymm2,ymm0,[rsi+\offset+32]
    vpcmpeqb ymm3,ymm0,[rsi+\offset+64]
    vpcmpeqb ymm4,ymm0,[rsi+\offset+96]
    \combine ymm5,ymm1,ymm2
    \combine ymm6,ymm3,ymm4
    \combine ymm5,ymm5,ymm6
    vpmovmskb edx,ymm5
    test edx,edx
    jnz \hit
.endm
    mov rax,rcx
    sub rax,rsi
    cmp rax,32768-128
    jb .Lfb_again
    lea rax,[rcx-128]
.Lfb_twice:
    sub rsi,-128
    tx_group -128,vpmaxub,.Lfb_prior
    tx_group 0,vpmaxub,.Lfb_resolve
    sub rsi,-128
    cmp rsi,rax
    jbe .Lfb_twice
    cmp rsi,rcx
    ja .Lfb_rest
.Lfb_again:
    tx_group 0,vpor,.Lfb_resolve
.purgem tx_group
    sub rsi,-128
    cmp rsi,rcx
    jbe .Lfb_again
.Lfb_rest:
    lea rax,[rcx+128]
    cmp rsi,rax
    jae .Lfb_miss
    mov rsi,rcx
    jmp .Lfb_again
.Lfb_miss:
    sub rax,rdi
    vzeroupper
    ret
.Lfb_prior:
    sub rsi,128
.Lfb_resolve:
    sub rsi,rdi
    vpmovmskb edx,ymm1
    test edx,edx
    jnz .Lfb_lane
    add rsi,32
    vpmovmskb edx,ymm2
    test edx,edx
    jnz .Lfb_lane
    add rsi,32
    vpmovmskb edx,ymm3
    test edx,edx
    jnz .Lfb_lane
    add rsi,32
    vpmovmskb edx,ymm4
.Lfb_lane:
    bsf edx,edx
    lea rax,[rsi+rdx]
    vzeroupper
    ret

.Lfb_match:
    mov rax,rsi
    sub rax,rdi
    jmp .Lfb_check
    .irp n,4,3,2
.Lfb_hit\n:
        add rax,16
    .endr
.Lfb_hit1:
    bsf esi,esi
    add rax,rsi
    ret
.Lfb_wait:
    # Screen bytes 64..127. Only a partial decision (4) skips
    # the second pass over 128..191. Both groups fit at length 256.
    .irp n,1,2,3,4
        movdqu xmm\n,[rdi+rax+16*(\n-1)]
    .endr
    .irp n,1,2,3,4
        pcmpeqb xmm\n,xmm0
    .endr
.Lfb_check:
    # Test masks in address order. An aligned match always returns
    # here because its fourth mask includes all four vectors.
    .irp n,1,2,3,4
        pmovmskb esi,xmm\n
        test esi,esi
        jnz .Lfb_hit\n
    .endr
    # Local tags never enter the cache. After count twelve, tag
    # 13 starts detection from 128 so a wide group still fits.
    # Tag 14 continues from 192. Both LEAs preserve the flags.
    cmp edx,13
    je .Lfb_detect
    lea rax,[rax+64]
    lea rcx,[rcx-64]
    ja .Lfb_span
    cmp edx,12
    je .Lfb_final_wait
    cmp edx,4
    je .Lfb_detect
    test r9,r9
    jz .Lfb_replay
    mov r11,rax
    mov eax,edx
    add edx,3
    tx_advance tx_scan_defer,r9,dl,1
    mov rax,r11
.Lfb_replay:
    mov dl,13
.Lfb_final_wait:
    inc edx
    jmp .Lfb_wait
.Lfb_span:
    # The compiler adjusts this operand for bounded standalone tasks.
    .equ TX_SCAN_PREFIX,192
    .equ TX_ONCE_LIMIT,131073-TX_SCAN_PREFIX
.ifdef TX_SINGLE_SEARCH
    cmp rcx,TX_ONCE_LIMIT
.else
    cmp rcx,8192-TX_SCAN_PREFIX
.endif
    .set tx_search_limit,.-4
    # A long scan saves its real end in R8 and uses a 2 KiB
    # boundary. A shorter scan keeps its key and remaining length.
    lea rsi,[rdi+rax]
    lea r10,[rsi+rcx]
    cmovae r8,r10
    mov edx,2048-TX_SCAN_PREFIX
    cmovae rcx,rdx
    jmp .Lfb_align
.Lfb_restart:
    # All 29 aligned groups missed, so EDX is zero for a full probe.
    # Restore the remaining range and mark any SSE2 fallback as final.
    mov rax,rsi
    sub rax,rdi
    mov rcx,r8
    xor r8d,r8d
    sub rcx,rsi
.Lfb_detect:
    # Preserve RBX, cursor and length across the serializing probes.
    push rbx
    mov r11,rax
    mov r10,rcx
    tx_classify edx,1
    mov rcx,r10
    mov rax,r11
    pop rbx
    test r9,r9
    jz .Lfb_dispatch
    # Multiple readers may initialize concurrently. Publish a
    # complete byte atomically. No pointer is read from the cache.
    mov r10d,edx
    tx_publish tx_scan_done,r9,r10b
    jmp .Lfb_dispatch
tx_findbyte_end:

# Same bounds and miss sentinel, scanning backwards from start+count.
tx_rfindbyte:
    tx_byte_range 6f
    lea rax,[rdx+rcx]
    mov rsi,rax
    cmp rcx,16
    jb 3f
    tx_splat xmm0,r8d
1:  sub rax,16
    movdqu xmm1,[rdi+rax]
    pcmpeqb xmm1,xmm0
    pmovmskb edx,xmm1
    test edx,edx
    jnz 2f
    sub rcx,16
    cmp rcx,16
    jae 1b
    jmp 3f
2:  bsr edx,edx
    add rax,rdx
    ret
3:  test rcx,rcx
    jz 4f
    dec rax
    dec rcx
    cmp [rdi+rax],r8b
    jne 3b
    ret
4:  mov rax,rsi
    ret
6:  mov rax,-1
    ret
tx_rfindbyte_end:

# wordspans(b,start,n,out,limit) records alternating absolute start
# and exclusive end offsets. R9 is the number of offsets committed.
tx_wordspans:
    sub rsi,rdx
    jb .Lwordspans_bad
    cmp rcx,rsi
    ja .Lwordspans_bad
    shr r9,1
    cmp r10,r9
    ja .Lwordspans_bad
    lea rsi,[rdx+rcx]
    xor r9d,r9d
    xor r11d,r11d
    add r10d,r10d
    jz .Lwordspans_done
    cmp rcx,16
    jb .Lwordspans_tail
    mov eax,0x20202020
    movd xmm2,eax
    pshufd xmm2,xmm2,0
    mov eax,0x09090909
    movd xmm3,eax
    pshufd xmm3,xmm3,0
    cmp rcx,128
    jb .Lwordspans_block
.Lwordspans_pair:
    # Classify two complete blocks before enumerating any edges.
    movdqu xmm0,[rdi+rdx]
    movdqu xmm4,[rdi+rdx+16]
    movdqa xmm1,xmm0
    movdqa xmm5,xmm4
    pcmpeqb xmm0,xmm2
    pcmpeqb xmm1,xmm3
    pcmpeqb xmm4,xmm2
    pcmpeqb xmm5,xmm3
    por xmm0,xmm1
    por xmm4,xmm5
    pmovmskb eax,xmm0
    pmovmskb ecx,xmm4
    shl ecx,16
    or eax,ecx
    not eax
    lea ecx,[r11+rax*2]
    xor ecx,eax
    mov r11d,eax
    shr r11d,31
    test ecx,ecx
    jz .Lwordspans_pair_next
.Lwordspans_pair_edge:
    bsf eax,ecx
    add rax,rdx
    mov [r8+r9*8],rax
    inc r9d
    cmp r9d,r10d
    je .Lwordspans_done
    lea eax,[rcx-1]
    and ecx,eax
    jnz .Lwordspans_pair_edge
.Lwordspans_pair_next:
    add rdx,32
    mov rcx,rsi
    sub rcx,rdx
    cmp rcx,32
    jae .Lwordspans_pair
    test ecx,ecx
    jz .Lwordspans_close
    cmp ecx,16
    jb .Lwordspans_overlap
.Lwordspans_block:
    movdqu xmm0,[rdi+rdx]
    movdqa xmm1,xmm0
    pcmpeqb xmm0,xmm2
    pcmpeqb xmm1,xmm3
    por xmm0,xmm1
    pmovmskb eax,xmm0
    xor eax,65535
.Lwordspans_mask:
    # A set bit denotes a word byte. A change from the preceding
    # bit marks an edge. Only bit 15 carries into the next block.
    lea ecx,[r11+rax*2]
    xor ecx,eax
    mov r11d,eax
    shr r11d,15
    and ecx,65535
    jz .Lwordspans_next
.Lwordspans_edge:
    bsf eax,ecx
    add rax,rdx
    mov [r8+r9*8],rax
    inc r9d
    cmp r9d,r10d
    je .Lwordspans_done
    lea eax,[rcx-1]
    and ecx,eax
    jnz .Lwordspans_edge
.Lwordspans_next:
    add rdx,16
    mov rcx,rsi
    sub rcx,rdx
    jb .Lwordspans_done
    je .Lwordspans_close
    cmp rcx,16
    jae .Lwordspans_block
.Lwordspans_overlap:
    # All full blocks are consumed. Load the last 16 bytes of the slice
    # and shift out the overlap. High zeros close any trailing word.
    movdqu xmm0,[rdi+rsi-16]
    movdqa xmm1,xmm0
    pcmpeqb xmm0,xmm2
    pcmpeqb xmm1,xmm3
    por xmm0,xmm1
    pmovmskb eax,xmm0
    xor eax,65535
    neg ecx
    add ecx,16
    shr eax,cl
    jmp .Lwordspans_mask
.Lwordspans_tail:
    cmp rdx,rsi
    jae .Lwordspans_close
    movzx eax,byte ptr [rdi+rdx]
    xor ecx,ecx
    cmp al,9
    je .Lwordspans_byte
    cmp al,32
    setne cl
.Lwordspans_byte:
    cmp r11d,ecx
    je .Lwordspans_advance
    mov r11d,ecx
    mov [r8+r9*8],rdx
    inc r9d
    cmp r9d,r10d
    je .Lwordspans_done
.Lwordspans_advance:
    inc rdx
    jmp .Lwordspans_tail
.Lwordspans_close:
    test r11d,r11d
    jz .Lwordspans_done
    mov [r8+r9*8],rsi
    inc r9d
.Lwordspans_done:
    mov eax,r9d
    shr eax,1
    ret
.Lwordspans_bad:
    mov rax,-1
    ret
tx_wordspans_end:

# (base, capacity, start, count, byte, skip). Skip whole groups, then
# consume one set bit per skipped match. The low bit left in the mask is the first hit.
tx_find_skip:
    tx_byte_range 9f
    test r9,r9
    js 9f
    lea rax,[rdx+rcx]
    cmp r9,rcx
    jae 8f
    mov rax,rdx
    # skip < count proves that the scalar path has a byte to read.
    cmp rcx,8
    jb 5f
    imul edx,r8d,0x01010101
    movd xmm0,edx
    pshufd xmm0,xmm0,0
    cmp rcx,16
    jb .Lskip_short
    cmp r9,16
    jae .Lskip_group
1:  movdqu xmm1,[rdi+rax]
    pcmpeqb xmm1,xmm0
    pmovmskb edx,xmm1
    test edx,edx
    jz 3f
2:  test r9,r9
    jz 7f
    dec r9
    lea esi,[rdx-1]
    and edx,esi
    jnz 2b
3:  add rax,16
    sub rcx,16
    cmp rcx,16
    jae 1b
    test rcx,rcx
    jz 8f
5:  cmp [rdi+rax],r8b
    jne 6f
    test r9,r9
    jz 8f
    dec r9
6:  inc rax
    dec rcx
    jnz 5b
    ret
7:  bsf edx,edx
    add rax,rdx
8:  ret
9:  mov rax,-1
    ret
.Lskip_short:
    # Two in-bounds eight-byte windows cover 8..15 bytes.
    movq xmm1,[rdi+rax]
    lea rsi,[rax+rcx]
    movhps xmm1,[rdi+rsi-8]
    pcmpeqb xmm1,xmm0
    pmovmskb edx,xmm1
    # Align the second mask at bit count-8 before taking the union.
    # A duplicated hit must consume only one skip.
    movzx r8d,dl
    and edx,0xff00
    shl edx,cl
    shr edx,16
    or edx,r8d
    jz .Lskip_none
.Lskip_pick:
    test r9,r9
    jz 7b
    dec r9
    lea ecx,[rdx-1]
    and edx,ecx
    jnz .Lskip_pick
.Lskip_none:
    mov rax,rsi
    ret
# Count a whole 128-byte group for distant columns. Each of the
# sixteen byte lanes accumulates at most eight hits. If the requested
# match is inside this group, locate it with the original mask loop.
.Lskip_group:
    cmp rcx,128
    jb 1b
    pxor xmm2,xmm2
    pxor xmm3,xmm3
    .irp pos,0,32,64,96
        movdqu xmm1,[rdi+rax+\pos]
        movdqu xmm4,[rdi+rax+\pos+16]
        pcmpeqb xmm1,xmm0
        pcmpeqb xmm4,xmm0
        psubb xmm2,xmm1
        psubb xmm3,xmm4
    .endr
    paddb xmm2,xmm3
    pxor xmm3,xmm3
    psadbw xmm2,xmm3
    pshufd xmm1,xmm2,0x4e
    paddq xmm2,xmm1
    movd edx,xmm2
    cmp r9,rdx
    jb 1b
    sub r9,rdx
    add rax,128
    sub rcx,128
    jz 8b
    cmp rcx,16
    jb 5b
    cmp r9,16
    jae .Lskip_group
    jmp 1b
tx_find_skip_end:

# (base, capacity, start, count, bitmap, map size, width, dispatch).
# Bit c%8 in byte c/8 selects c. The first qualifying run wins.
tx_findrun:
    sub rsi,rdx
    jb .Lrun_bad
    cmp rcx,rsi
    ja .Lrun_bad
    cmp r9,32
    jb .Lrun_bad
    mov rax,rdx
    test r10,r10
    js .Lrun_bad
    jz .Lrun_return
    lea rsi,[rdx+rcx]
    cmp r10,rcx
    ja .Lrun_miss
    cmp rcx,32
    jb .Lrun_scalar
    cmp r10,16
    ja .Lrun_scalar
    test r11,r11
    jz .Lrun_scalar
    movzx edx,byte ptr [r11]
    cmp edx,2
    je .Lrun_wide
    cmp edx,1
    je .Lrun_scalar
    mov r9,rax
    push rbx
    tx_classify edx
    pop rbx
    mov rax,r9
    mov [r11],dl
    cmp edx,2
    jne .Lrun_scalar

.Lrun_wide:
    # Both halves of the table are replicated in both lanes. Use
    # the input sign bit to select the half and its low bits to
    # select a single bit in that byte.
    vbroadcasti128 ymm4,[r8]
    vbroadcasti128 ymm5,[r8+16]
    vbroadcasti128 ymm6,[rip+.Lrun_bits]
    vpbroadcastb ymm7,byte ptr [rip+.Lrun_low]
    vpbroadcastb ymm8,byte ptr [rip+.Lrun_index]
    lea r9,[rsi-32]
    mov edx,33
    sub edx,r10d
.Lrun_block:
    vmovdqu ymm0,[rdi+rax]
    vpsrlw ymm1,ymm0,3
    vpand ymm1,ymm1,ymm8
    vpshufb ymm2,ymm4,ymm1
    vpshufb ymm3,ymm5,ymm1
    vpblendvb ymm2,ymm2,ymm3,ymm0
    vpand ymm0,ymm0,ymm7
    vpshufb ymm1,ymm6,ymm0
    vpand ymm2,ymm2,ymm1
    vpcmpeqb ymm2,ymm2,ymm1
    vpmovmskb r11d,ymm2
    test r11d,r11d
    jz .Lrun_next
    # If M represents k successive members then M & (M >> s)
    # represents k+s for 0 <= s <= k. Double up to the final step.
    cmp r10d,1
    je .Lrun_hit
    mov ecx,r11d
    shr ecx,1
    and r11d,ecx
    jz .Lrun_next
    cmp r10d,2
    je .Lrun_hit
    mov ecx,r10d
    sub ecx,2
    cmp ecx,2
    jbe .Lrun_last
    mov ecx,r11d
    shr ecx,2
    and r11d,ecx
    jz .Lrun_next
    mov ecx,r10d
    sub ecx,4
    cmp ecx,4
    jbe .Lrun_last
    mov ecx,r11d
    shr ecx,4
    and r11d,ecx
    jz .Lrun_next
    mov ecx,r10d
    sub ecx,8
.Lrun_last:
    vmovd xmm0,r11d
    shr r11d,cl
    vmovd ecx,xmm0
    and r11d,ecx
    jnz .Lrun_hit
.Lrun_next:
    # Leave width-1 bytes for a possible cross-window match.
    add rax,rdx
    cmp rax,r9
    jbe .Lrun_block
    vzeroupper
.Lrun_scalar:
    xor ecx,ecx
    cmp rax,rsi
    jae .Lrun_return
1:  movzx edx,byte ptr [rdi+rax]
    inc rax
    bt qword ptr [r8],rdx
    jnc .Lrun_scalar
    inc rcx
    cmp rcx,r10
    je 2f
    cmp rax,rsi
    jb 1b
.Lrun_miss:
    mov rax,rsi
.Lrun_return:
    ret
2:  sub rax,r10
    ret
.Lrun_hit:
    bsf r11d,r11d
    add rax,r11
    vzeroupper
    ret
.Lrun_bad:
    mov rax,-1
    ret
.Lrun_bits:
    .byte 1,2,4,8,16,32,64,128,1,2,4,8,16,32,64,128
.Lrun_low:
    .byte 7
.Lrun_index:
    .byte 15
tx_findrun_end:

# Only the optimizing x86 task adapter supplies a non-null feature
# byte in RAX. Use a confirmed decision immediately. Short cold calls
# avoid CPUID. A long call resolves any pending state in one probe.
.macro tx_wide_gate plain
    cmp rcx,128
    jb \plain
    cmp byte ptr [rax],2
    je .Lwide_ready\@
    cmp byte ptr [rax],1
    je \plain
    cmp rcx,4096
    jb \plain
    push rbx
    push rcx
    push rdx
    push rax
    tx_classify edx
    pop rbx
    cmp edx,2
    xchg byte ptr [rbx],dl
    pop rdx
    pop rcx
    pop rbx
    jne \plain
.Lwide_ready\@:
.endm

# Fold at most 63 groups of four vectors. Each byte lane counts at
# most 252 hits before widening, including an all-equal input.
tx_wide_countbyte:
    tx_wide_gate tx_countbyte
    tx_byte_range .Lwc_bad
    add rdi,rdx
    vmovd xmm0,r8d
    vpbroadcastb ymm0,xmm0
    vpxor ymm3,ymm3,ymm3
    vpxor ymm2,ymm2,ymm2
.Lwc_group:
    mov esi,8064
    cmp rcx,rsi
    cmovb rsi,rcx
    and esi,-128
    sub rcx,rsi
    vpxor ymm4,ymm4,ymm4
    vpxor ymm5,ymm5,ymm5
1:  vpcmpeqb ymm1,ymm0,[rdi]
    vpcmpeqb ymm6,ymm0,[rdi+32]
    vpsubb ymm4,ymm4,ymm1
    vpsubb ymm5,ymm5,ymm6
    vpcmpeqb ymm1,ymm0,[rdi+64]
    vpcmpeqb ymm6,ymm0,[rdi+96]
    vpsubb ymm4,ymm4,ymm1
    vpsubb ymm5,ymm5,ymm6
    sub rdi,-128
    sub esi,128
    jnz 1b
    vpaddb ymm1,ymm4,ymm5
    vpsadbw ymm1,ymm1,ymm2
    vpaddq ymm3,ymm3,ymm1
    cmp rcx,128
    jae .Lwc_group
    vextracti128 xmm1,ymm3,1
    vpaddq xmm3,xmm3,xmm1
    vzeroupper
    cmp rcx,16
    jae .Lwc_tail
    jmp .Lwc_reduce
.Lwc_bad:
    mov rax,-1
    ret

# Sum 0/1 lanes into two 64-bit counters with baseline SSE2.
tx_countbyte:
    tx_byte_range 6f
    xor eax,eax
    add rdi,rdx
    cmp rcx,16
    jb 3f
    tx_splat xmm0,r8d
    pxor xmm2,xmm2
    pxor xmm3,xmm3
.Lwc_tail:
    mov eax,1
    tx_splat xmm4,eax
1:  movdqu xmm1,[rdi]
    pcmpeqb xmm1,xmm0
    pand xmm1,xmm4
    psadbw xmm1,xmm2
    paddq xmm3,xmm1
    add rdi,16
    sub rcx,16
    cmp rcx,16
    jae 1b
.Lwc_reduce:
    pshufd xmm1,xmm3,0x4e
    paddq xmm3,xmm1
    movq rax,xmm3
3:  test rcx,rcx
    jz 5f
4:  cmp [rdi],r8b
    sete dl
    movzx edx,dl
    add rax,rdx
    inc rdi
    dec rcx
    jnz 4b
5:  ret
6:  mov rax,-1
    ret
tx_countbyte_end:

# Check both byte keys and the entire slice before modifying any byte.
# Reads stay ahead of writes. Clear only the unused suffix of the slice.
tx_dropbefore:
    tx_byte_range 6f
    cmp r9,255
    ja 6f
    add rdi,rdx
    xor eax,eax
    xor edx,edx
1:  cmp rdx,rcx
    jae 4f
    movzx esi,byte ptr [rdi+rdx]
    inc rdx
    cmp sil,r8b
    jne 3f
    cmp rdx,rcx
    jae 3f
    cmp [rdi+rdx],r9b
    je 1b
3:  mov [rdi+rax],sil
    inc rax
    jmp 1b
4:  cmp rdx,rax
    jbe 5f
    dec rdx
    mov byte ptr [rdi+rdx],0
    jmp 4b
5:  ret
6:  mov rax,-1
    ret
tx_dropbefore_end:

# Two independent (base, capacity, start, count) slices. rdx is the
# exclusive end of legal candidate starts. Every vector lane fits the
# complete needle. Test first, middle and final bytes together, then
# verify the interior of longer candidates in ascending address order.
tx_wide_findbytes:
    tx_wide_gate tx_findbytes
    cmp rdx,rsi
    ja .Lwf_bad
    sub rsi,rdx
    cmp rcx,rsi
    ja .Lwf_bad
    cmp r10,r9
    ja .Lwf_bad
    sub r9,r10
    cmp r11,r9
    ja .Lwf_bad
    mov rax,rdx
    test r11,r11
    jz .Lwf_done
    add rax,rcx
    sub rcx,r11
    jb .Lwf_done
    add r8,r10
    mov rsi,rdi
    add rdi,rdx
    lea rdx,[rdi+rcx+1]
    xor r9d,r9d
    cmp rcx,31
    jb .Lwf_scalar
    lea r9,[rdx-32]
    vpbroadcastb ymm0,[r8]
    vpbroadcastb ymm2,[r8+r11-1]
    cmp r11,2
    jbe .Lwf_short
    mov r10,r11
    shr r10,1
    vpbroadcastb ymm1,[r8+r10]
    # For three-byte patterns, skip four vectors at a time when no
    # lane has both endpoints. Any candidate returns to the ordered
    # three-byte checks at the start of this group.
    cmp r11,3
    jne 1f
    cmp rcx,127
    jb 1f
    lea rcx,[rdx-128]
.Lwf_four:
    vpcmpeqb ymm3,ymm0,[rdi]
    vpcmpeqb ymm4,ymm2,[rdi+2]
    vpcmpeqb ymm5,ymm0,[rdi+32]
    vpcmpeqb ymm6,ymm2,[rdi+34]
    vpand ymm3,ymm3,ymm4
    vpand ymm5,ymm5,ymm6
    vpcmpeqb ymm4,ymm0,[rdi+64]
    vpcmpeqb ymm6,ymm2,[rdi+66]
    vpor ymm3,ymm3,ymm5
    vpcmpeqb ymm5,ymm0,[rdi+96]
    vpcmpeqb ymm7,ymm2,[rdi+98]
    vpand ymm4,ymm4,ymm6
    vpand ymm5,ymm5,ymm7
    vpor ymm4,ymm4,ymm5
    vpor ymm3,ymm3,ymm4
    vpmovmskb eax,ymm3
    test eax,eax
    jnz 1f
    add rdi,128
    cmp rdi,rcx
    jbe .Lwf_four
    cmp rdi,r9
    ja .Lwf_tail
1:  vpcmpeqb ymm3,ymm0,[rdi]
    vpcmpeqb ymm4,ymm1,[rdi+r10]
    vpcmpeqb ymm5,ymm2,[rdi+r11-1]
    vpand ymm3,ymm3,ymm4
    vpand ymm3,ymm3,ymm5
    vpmovmskb eax,ymm3
    test eax,eax
    jnz 2f
    add rdi,32
    cmp rdi,r9
    jbe 1b
    jmp .Lwf_tail
.Lwf_short:
    vpcmpeqb ymm3,ymm0,[rdi]
    vpcmpeqb ymm4,ymm2,[rdi+r11-1]
    vpand ymm3,ymm3,ymm4
    vpmovmskb eax,ymm3
    test eax,eax
    jnz 2f
    add rdi,32
    cmp rdi,r9
    jbe .Lwf_short
.Lwf_tail:
    # At most 31 legal starts remain. Reuse the scalar verifier.
    vzeroupper
    jmp .Lwf_scalar
2:  bsf eax,eax
    add rdi,rax
    # The low halves contain the same broadcasts as SSE2. Rebase
    # its final legal window before a false candidate can resume it.
    vzeroupper
    add r9,16
    jmp .Lwf_verify
.Lwf_bad:
    mov rax,-1
.Lwf_done:
    ret

tx_findbytes:
    cmp rdx,rsi
    ja 9f
    sub rsi,rdx
    cmp rcx,rsi
    ja 9f
    cmp r10,r9
    ja 9f
    sub r9,r10
    cmp r11,r9
    ja 9f
    mov rax,rdx
    test r11,r11
    jz 8f
    add rax,rcx
    sub rcx,r11
    jb 8f
    add r8,r10
    mov rsi,rdi
    add rdi,rdx
    lea rdx,[rdi+rcx+1]
    xor r9d,r9d
    cmp rcx,15
    jb 4f
    lea r9,[rdx-16]
    movzx eax,byte ptr [r8]
    tx_splat xmm0,eax
    movzx eax,byte ptr [r8+r11-1]
    tx_splat xmm2,eax
    cmp r11,2
    jbe .Ltx_short
    mov r10,r11
    shr r10,1
    movzx eax,byte ptr [r8+r10]
    tx_splat xmm1,eax
1:  movdqu xmm3,[rdi]
    movdqu xmm4,[rdi+r10]
    movdqu xmm5,[rdi+r11-1]
    pcmpeqb xmm3,xmm0
    pcmpeqb xmm4,xmm1
    pcmpeqb xmm5,xmm2
    pand xmm3,xmm4
    pand xmm3,xmm5
    pmovmskb eax,xmm3
    test eax,eax
    jnz 2f
    add rdi,16
    cmp rdi,r9
    jbe 1b
    cmp rdi,rdx
    je 5f
    # Only a clear mask reaches here. Overlapping lanes already missed,
    # and the last window ends exactly at the exclusive limit.
    mov rdi,r9
    jmp 1b
2:  bsf eax,eax
    add rdi,rax
.Lwf_verify:
    cmp r11,3
    jbe 7f
    mov ecx,1
3:  mov al,[rdi+rcx]
    cmp al,[r8+rcx]
    jne 6f
    inc rcx
    cmp rcx,r11
    jb 3b
    jmp 7f
6:  inc rdi
    cmp rdi,r9
    jbe 1b
.Lwf_scalar:
4:  cmp rdi,rdx
    jae 5f
    xor ecx,ecx
    cmp r11,2
    jb 3b
    # Every remaining legal start has room for the two-byte prefix.
    movzx eax,word ptr [r8]
.Lwf_seek:
    cmp ax,[rdi]
    je .Lwf_prefix
    inc rdi
    cmp rdi,rdx
    jb .Lwf_seek
    jmp 5f
.Lwf_prefix:
    cmp r11,2
    je 7f
    mov ecx,2
    jmp 3b
5:  lea rdi,[rdx+r11-1]
7:  mov rax,rdi
    sub rax,rsi
8:  ret
9:  mov rax,-1
    ret
.Ltx_short:
    movdqu xmm3,[rdi]
    movdqu xmm4,[rdi+r11-1]
    pcmpeqb xmm3,xmm0
    pcmpeqb xmm4,xmm2
    pand xmm3,xmm4
    pmovmskb eax,xmm3
    test eax,eax
    jnz 2b
    add rdi,16
    cmp rdi,r9
    jbe .Ltx_short
    cmp rdi,rdx
    je 5b
    # Only a clear mask reaches here. Overlapping lanes already missed,
    # and the last window ends exactly at the exclusive limit.
    mov rdi,r9
    jmp .Ltx_short
tx_findbytes_end:

# Find the earliest pair at a fixed nonnegative distance. The same
# byte mask applies to the pattern and the input. RDX is the candidate
# offset, RCX the miss result and RSI the exclusive end of legal starts.
.macro tx_pair_bounds
    sub rsi,rdx
    jb .Lpair_bad
    cmp rcx,rsi
    ja .Lpair_bad
    mov rax,r9
    or rax,r10
    or rax,r11
    cmp rax,255
    ja .Lpair_bad
    test r8,r8
    js .Lpair_bad
    mov rsi,rcx
    add rcx,rdx
    cmp r8,rsi
    jae .Lpair_miss
    mov rsi,rcx
    sub rsi,r8
    add r8,rdi
    and r9d,r11d
    and r10d,r11d
.endm
tx_wide_findpair:
    tx_wide_gate tx_findpair
    tx_pair_bounds
    vmovd xmm0,r9d
    vmovd xmm1,r10d
    vmovd xmm2,r11d
    vpbroadcastb ymm0,xmm0
    vpbroadcastb ymm1,xmm1
    vpbroadcastb ymm2,xmm2
    mov rax,rsi
    sub rax,rdx
    cmp rax,32
    jb .Lpair_tail
    lea r11,[rsi-32]
.Lpair_wide:
    vpand ymm3,ymm2,[rdi+rdx]
    vpand ymm4,ymm2,[r8+rdx]
    vpcmpeqb ymm3,ymm3,ymm0
    vpcmpeqb ymm4,ymm4,ymm1
    vpand ymm3,ymm3,ymm4
    vpmovmskb eax,ymm3
    test eax,eax
    jnz .Lpair_found
    add rdx,32
    cmp rdx,r11
    jbe .Lpair_wide
.Lpair_tail:
    vmovd r11d,xmm2
    vzeroupper
    jmp .Lpair_scalar
.Lpair_found:
    vzeroupper
    bsf eax,eax
    add rax,rdx
    ret

tx_findpair:
    tx_pair_bounds
    mov rax,rsi
    sub rax,rdx
    cmp rax,16
    jb .Lpair_scalar
    imul eax,r9d,0x01010101
    movd xmm0,eax
    pshufd xmm0,xmm0,0
    imul eax,r10d,0x01010101
    movd xmm1,eax
    pshufd xmm1,xmm1,0
    imul eax,r11d,0x01010101
    movd xmm2,eax
    pshufd xmm2,xmm2,0
    sub rsi,16
.Lpair_narrow:
    movdqu xmm3,[rdi+rdx]
    movdqu xmm4,[r8+rdx]
    pand xmm3,xmm2
    pand xmm4,xmm2
    pcmpeqb xmm3,xmm0
    pcmpeqb xmm4,xmm1
    pand xmm3,xmm4
    pmovmskb eax,xmm3
    test eax,eax
    jnz .Lpair_low
    add rdx,16
    cmp rdx,rsi
    jbe .Lpair_narrow
    add rsi,16
    jmp .Lpair_scalar
.Lpair_low:
    bsf eax,eax
    add rax,rdx
    ret
.Lpair_scalar:
    cmp rdx,rsi
    jae .Lpair_miss
1:  movzx eax,byte ptr [rdi+rdx]
    and eax,r11d
    cmp eax,r9d
    jne 2f
    movzx eax,byte ptr [r8+rdx]
    and eax,r11d
    cmp eax,r10d
    je 3f
2:  inc rdx
    cmp rdx,rsi
    jb 1b
.Lpair_miss:
    mov rax,rcx
    ret
3:  mov rax,rdx
    ret
.Lpair_bad:
    mov rax,-1
    ret
tx_findpair_end:

# Inline preparation for number(fd,u64). Pass an exact, nonempty slice
# to the write adapter. The caller releases these 32 bytes after the call.
tx_unsigned:
    mov rax,rsi
    mov rsi,rsp
    sub rsp,32
    mov r10d,10
1:  xor edx,edx
    div r10
    add dl,48
    dec rsi
    mov [rsi],dl
    test rax,rax
    jnz 1b
    lea rdx,[rsp+32]
    sub rdx,rsi
    mov r8,rdx
    xor ecx,ecx
tx_unsigned_end:

# putnum receives a byte buffer, capacity, offset, unsigned magnitude
# and sign mask. Stage all digits first so an error never writes a prefix.
tx_digits:
    cmp rdx,rsi
    ja 9f
    sub rsi,rdx
    add rdi,rdx
    mov r11,rdx
    mov rax,rcx
    mov r9,rsp
    sub rsp,32
    mov r10d,10
1:  xor edx,edx
    div r10
    add dl,48
    dec r9
    mov [r9],dl
    test rax,rax
    jnz 1b
    test r8,r8
    jz 2f
    dec r9
    mov byte ptr [r9],45
2:  lea rcx,[rsp+32]
    sub rcx,r9
    cmp rcx,rsi
    ja 8f
    lea rax,[r11+rcx]
    mov rsi,r9
    rep movsb
    add rsp,32
    ret
8:  add rsp,32
9:  mov rax,-1
    ret
tx_digits_end:

# Optimized arg(i,b). A probe can touch the rest of the
# terminating block on the same mapped page. Only the first zero
# contributes to the length. No store occurs until it fits.
tx_argscan:
    cmp rdi,[r14]
    jae 8f
    test rdx,rdx
    js 8f
    mov rax,rsi
    add rax,rdx
    jc 8f
    mov r9,[r14+rdi*8+8]
    xor eax,eax
    lea rdi,[rdx-16]
    pxor xmm0,xmm0
1:  cmp rax,rdi
    jg 4f
    # Stay within the current readable page. Near its end, step
    # by bytes until the terminator or the start of the next page.
    lea ecx,[r9+rax]
    and ecx,4095
    cmp ecx,4080
    ja 4f
    movdqu xmm1,[r9+rax]
    pcmpeqb xmm1,xmm0
    pmovmskb ecx,xmm1
    test ecx,ecx
    jnz 6f
    add rax,16
    jmp 1b
4:  cmp byte ptr [r9+rax],0
    je 5f
    cmp rax,rdx
    jae 9f
    inc rax
    jmp 1b
6:  bsf ecx,ecx
    add rax,rcx
5:  mov rdi,rsi
    mov rsi,r9
    mov rcx,rax
    cld
    rep movsb
    ret
8:  mov rax,-22
    ret
9:  mov rax,-7
    ret
tx_argscan_end:

# Two read-only slices with the cmpbytes ABI. Each of the two SSE2
# lanes accumulates at most 255 * 2^28. No padding or alignment required.
tx_sadbytes:
    sub rsi,rdx
    jb 9f
    cmp r10,rsi
    ja 9f
    sub r8,r9
    jb 9f
    cmp r10,r8
    ja 9f
    add rdi,rdx
    lea rsi,[rcx+r9]
    xor eax,eax
    cmp r10,16
    jb 2f
    pxor xmm2,xmm2
1:  movdqu xmm0,[rdi]
    movdqu xmm1,[rsi]
    psadbw xmm0,xmm1
    paddq xmm2,xmm0
    add rdi,16
    add rsi,16
    sub r10,16
    cmp r10,16
    jae 1b
    pshufd xmm0,xmm2,0x4e
    paddq xmm2,xmm0
    movq rax,xmm2
2:  test r10,r10
    jz 4f
3:  movzx ecx,byte ptr [rdi]
    movzx edx,byte ptr [rsi]
    sub ecx,edx
    mov edx,ecx
    neg edx
    cmovs edx,ecx
    add rax,rdx
    inc rdi
    inc rsi
    dec r10
    jnz 3b
4:  xor edx,edx
    ret
9:  mov edx,-1
    ret
tx_sadbytes_end:

# One read-only slice: rdi base, rsi capacity, rdx start, rcx length.
# Return the absolute end of the longest well-formed UTF-8 prefix, so a
# valid slice returns start+length. Blocks of 16 ASCII bytes are skipped
# with SSE2. A multibyte sequence must be complete, shortest-form, below
# U+110000 and outside the surrogates (Unicode table 3-7).
tx_utf8:
    sub rsi,rdx
    jb 9f
    cmp rcx,rsi
    ja 9f
    add rdi,rdx
    mov r8,rdx
    mov r11,rdi
    lea r9,[rdi+rcx]
1:  mov rax,r9
    sub rax,rdi
    jz 8f
    cmp rax,16
    jb 2f
    movdqu xmm0,[rdi]
    pmovmskb eax,xmm0
    test eax,eax
    jnz 3f
    add rdi,16
    jmp 1b
3:  bsf eax,eax
    add rdi,rax
    jmp 4f
2:  cmp byte ptr [rdi],0x80
    jae 4f
    inc rdi
    jmp 1b
4:  movzx eax,byte ptr [rdi]
    mov r10,r9
    sub r10,rdi
    mov edx,0x80
    mov esi,0xbf
    cmp eax,0xc2
    jb 8f
    cmp eax,0xe0
    jb 5f
    cmp eax,0xf0
    jb 6f
    cmp eax,0xf4
    ja 8f
    mov ecx,0x90
    cmp eax,0xf0
    cmove edx,ecx
    mov ecx,0x8f
    cmp eax,0xf4
    cmove esi,ecx
    mov ecx,3
    jmp 7f
6:  mov ecx,0xa0
    cmp eax,0xe0
    cmove edx,ecx
    mov ecx,0x9f
    cmp eax,0xed
    cmove esi,ecx
    mov ecx,2
    jmp 7f
5:  mov ecx,1
7:  cmp r10,rcx
    jbe 8f
    movzx eax,byte ptr [rdi+1]
    sub eax,edx
    sub esi,edx
    cmp eax,esi
    ja 8f
    cmp ecx,2
    jb 10f
    movzx eax,byte ptr [rdi+2]
    and eax,0xc0
    cmp eax,0x80
    jne 8f
    cmp ecx,3
    jb 10f
    movzx eax,byte ptr [rdi+3]
    and eax,0xc0
    cmp eax,0x80
    jne 8f
10: lea rdi,[rdi+rcx+1]
    jmp 1b
8:  sub rdi,r11
    lea rax,[rdi+r8]
    xor edx,edx
    ret
9:  mov edx,-1
    ret
tx_utf8_end:

# New read-only slices return all 64 result bits and a separate status.
# rdi, rsi, rdx and rcx, r8, r9 each hold base, capacity, start.
# r10 is the length and r11 the optional shared feature byte.
tx_cmpbytes:
    sub r8,r9
    jb .Lcmp_bad
    cmp r10,r8
    ja .Lcmp_bad
    add rcx,r9
    jmp .Lcmp_left
# Same start in RDX and minimum capacity in RSI. Neither entry
# reads a byte until it has established both ranges.
tx_cmpbytes_shared:
    add rcx,rdx
.Lcmp_left:
    sub rsi,rdx
    jb .Lcmp_bad
    cmp r10,rsi
    ja .Lcmp_bad
    add rdi,rdx
    mov rsi,rcx
# The strided loop proves both ranges and supplies adjusted bases.
tx_cmpbytes_valid:
    xor edx,edx
    cmp r10,32
    ja .Lcmp_wide
    cmp r10,16
    ja .Lcmp_mid
    cmp r10d,8
    jb .Lcmp_short
    # The first and last words cover 8 through 16 bytes. The
    # final word can only decide after the first word matched.
    mov rax,[rdi]
    mov rcx,[rsi]
    cmp rax,rcx
    cmove rax,[rdi+r10-8]
    cmove rcx,[rsi+r10-8]
.Lcmp_word_order:
    # Zero extension lets the final two-byte and four-byte words
    # share a 64-bit reversal. SETA and MOVZX preserve the borrow.
    # Subtract it from the greater-than bit for -1, 0 or 1.
    bswap rax
    bswap rcx
    cmp rax,rcx
    seta al
    movzx eax,al
    sbb rax,0
    ret
.Lcmp_bad:
    mov edx,-1
    ret
.Lcmp_mid:
    # Skip both windows on a differing leading byte.
    mov al,[rdi]
    cmp al,[rsi]
    jne .Lcmp_order
    # For 17 through 32 bytes concatenate the equality masks of
    # the first and last vectors. Any repeated bytes in the second
    # vector have already matched if the first vector was equal.
    movups xmm0,[rdi]
    movups xmm1,[rsi]
    movups xmm2,[rdi+r10-16]
    movups xmm3,[rsi+r10-16]
    pcmpeqb xmm0,xmm1
    pcmpeqb xmm2,xmm3
    pmovmskb ecx,xmm0
    pmovmskb eax,xmm2
    shl eax,16
    or ecx,eax
    inc ecx
    # A set final bit makes BSF defined even for equal slices.
    # Equality and a last-byte mismatch both select the last byte.
    bts ecx,31
    bsf ecx,ecx
    lea eax,[r10+rcx-32]
    cmp ecx,16
    cmovae ecx,eax
.Lcmp_pick:
    movzx r8d,byte ptr [rdi+rcx]
    xor eax,eax
    cmp r8b,[rsi+rcx]
    seta al
    sbb rax,0
    ret
.Lcmp_wide:
    cmp r10,64
    jbe .Lcmp_group
    # The equality bits are one through the equal prefix. Adding
    # one carries to the first unequal byte, or wraps on equality.
.macro tx_lex16 disp=0
    movups xmm0,[rdi+\disp]
    movups xmm1,[rsi+\disp]
    pcmpeqb xmm0,xmm1
    pmovmskb ecx,xmm0
    inc cx
.endm
.macro tx_lex128 disp,resolve
    .irp n,0,1,2,3
        vmovdqu ymm\n,[rdi+\disp+32*\n]
        vpcmpeqb ymm\n,ymm\n,[rdi+rsi+\disp+32*\n]
    .endr
    vpand ymm4,ymm0,ymm1
    vpand ymm5,ymm2,ymm3
    vpand ymm4,ymm4,ymm5
    vpmovmskb eax,ymm4
    inc eax
    jnz \resolve
.endm
    tx_lex16
    jnz .Lcmp_lane
    # A cached AVX2 decision can still bypass the rest of the prefix.
    cmp r10,128
    jbe .Lcmp_cold
    # Keep the observed byte in EAX across the remaining prefix.
    # Shared deferrals still compare it with the live value.
    xor eax,eax
    test r11,r11
    jz .Lcmp_cold
    movzx eax,byte ptr [r11]
    cmp al,2
    je .Lcmp_hot
.Lcmp_cold:
    tx_lex16 16
    jnz .Lcmp_second
    tx_lex16 32
    jnz .Lcmp_third
    tx_lex16 48
    jnz .Lcmp_fourth
    cmp r10,256
    jae .Lcmp_next64
    # With the first 64 equal, lengths through 80 need just one vector.
    cmp r10,81
    jb .Lcmp_final
    cmp r10,128
    ja .Lcmp_few
    jmp .Lcmp_final64
.Lcmp_final:
    lea rdi,[rdi+r10-16]
    lea rsi,[rsi+r10-16]
    tx_lex16
    jnz .Lcmp_lane
.Lcmp_equal:
    xor eax,eax
    ret
.Lcmp_next64:
    # Only this second prefix group carries a length of at least 256.
    # Reuse the final window checks before updating the feature byte.
    add rdi,64
    add rsi,64
    jmp .Lcmp_ordered
.Lcmp_final64:
    # The final four vectors can overlap the verified prefix.
    lea rdi,[rdi+r10-64]
    lea rsi,[rsi+r10-64]
.Lcmp_ordered:
    tx_lex16 0
    jnz .Lcmp_lane
    tx_lex16 16
    jnz .Lcmp_second
    tx_lex16 32
    jnz .Lcmp_third
    tx_lex16 48
    jnz .Lcmp_fourth
    # A suffix ends here. Dispatch from the second equal group.
    # Keep 64 verified bytes for alignment and the same exclusive end.
    cmp r10,256
    jb .Lcmp_equal
    sub r10,64
    jmp .Lcmp_choose
.purgem tx_lex16
.Lcmp_fourth:
    add rdi,16
    add rsi,16
.Lcmp_third:
    add rdi,16
    add rsi,16
.Lcmp_second:
    add rdi,16
    add rsi,16
.Lcmp_lane:
    bsf ecx,ecx
    movzx eax,byte ptr [rdi+rcx]
    cmp al,[rsi+rcx]
.Lcmp_order:
    sbb rax,rax
    or rax,1
    ret
.Lcmp_group_diff:
    # The masks are A, A&B, C, A&B&C&D. Only inspect a cumulative
    # mask after all preceding vectors have matched in full.
    add rdi,rsi
    pmovmskb ecx,xmm0
    inc cx
    jnz .Lcmp_lane
    pmovmskb ecx,xmm1
    inc cx
    jnz .Lcmp_second
    pmovmskb ecx,xmm2
    inc cx
    jnz .Lcmp_third
    pmovmskb ecx,xmm3
    inc cx
    jmp .Lcmp_fourth
.Lcmp_short:
    # For lengths below eight, test the first byte before choosing
    # a word width. No later difference can override this one.
    test r10d,r10d
    jz .Lcmp_equal
    mov al,[rdi]
    cmp al,[rsi]
    jne .Lcmp_order
    cmp r10d,4
    jb .Lcmp_bytes
    mov eax,[rdi]
    mov ecx,[rsi]
    cmp eax,ecx
    jne .Lcmp_word_order
    mov eax,[rdi+r10-4]
    mov ecx,[rsi+r10-4]
    jmp .Lcmp_word_order
.Lcmp_bytes:
    # Only two or three bytes need the final two-byte window.
    cmp r10d,1
    je .Lcmp_equal
    movzx eax,word ptr [rdi+r10-2]
    movzx ecx,word ptr [rsi+r10-2]
    jmp .Lcmp_word_order
.Lcmp_dispatch:
    cmp al,2
    jne .Lcmp_narrow
# After an equal head, the final window suffices whenever the
# windows meet or overlap. RSI is now the distance between bases.
.Lcmp_hot:
    lea rcx,[rdi+r10-128]
    sub rsi,rdi
    tx_lex128 0,.Lcmp_mismatch
    sub rdi,-128
    cmp rdi,rcx
    jae .Lcmp_end
    # Bridge a gap of up to two vectors without entering the loop.
    # If the mask fails, one of these two vectors must differ.
    lea rax,[rdi+64]
    cmp rax,rcx
    jb .Lcmp_bulk
    vmovdqu ymm0,[rdi]
    vmovdqu ymm1,[rdi+32]
    vpcmpeqb ymm0,ymm0,[rdi+rsi]
    vpcmpeqb ymm1,ymm1,[rdi+rsi+32]
    vpand ymm4,ymm0,ymm1
    vpmovmskb eax,ymm4
    inc eax
    jnz .Lcmp_mismatch
    jmp .Lcmp_end
.Lcmp_bulk:
    # Round down within the known equal 128-byte prefix. Keep
    # the group starting exactly at RCX for the suffix check.
    and rdi,-64
    lea r8,[rcx-128]
    cmp rdi,r8
    jae .Lcmp_single
    # One or two 128-byte groups fit. Keep masks in address
    # order so later mismatches can never change the answer.
.Lcmp_twice:
    sub rdi,-128
    tx_lex128 -128,.Lcmp_prior
.Lcmp_single:
    tx_lex128 0,.Lcmp_mismatch
.purgem tx_lex128
    sub rdi,-128
    cmp rdi,r8
    jb .Lcmp_twice
    cmp rdi,rcx
    jb .Lcmp_single
# The suffix starts 128 bytes before the checked end. Test its
# first vector, then the middle pair, then the final vector.
# Preserve address order even when this overlaps the head.
.Lcmp_end:
    mov rdi,rcx
    vmovdqu ymm0,[rdi]
    vpcmpeqb ymm0,ymm0,[rdi+rsi]
    vpmovmskb ecx,ymm0
    inc ecx
    jnz .Lcmp_suffix_first
    .irp n,1,2,3
        vmovdqu ymm\n,[rdi+32*\n]
        vpcmpeqb ymm\n,ymm\n,[rdi+rsi+32*\n]
    .endr
    vpand ymm4,ymm1,ymm2
    vpmovmskb eax,ymm4
    inc eax
    jnz .Lcmp_mismatch
    vpmovmskb ecx,ymm3
    inc ecx
    jnz .Lcmp_last
    vzeroupper
    xor eax,eax
    ret
.Lcmp_last:
    add rdi,96
.Lcmp_suffix_first:
    jmp .Lcmp_finish
.Lcmp_prior:
    add rdi,-128
.Lcmp_mismatch:
    .irp n,0,1,2
        vpmovmskb ecx,ymm\n
        inc ecx
        jnz .Lcmp_finish
        add rdi,32
    .endr
    vpmovmskb ecx,ymm3
    inc ecx
.Lcmp_finish:
    # Reconstruct the right pointer once the first unequal lane is known.
    add rsi,rdi
    vzeroupper
    jmp .Lcmp_lane
.macro tx_lex64
    .irp n,0,1,2,3
        movups xmm\n,[rdi+rsi+16*\n]
        pcmpeqb xmm\n,[rsi+16*\n]
    .endr
    pand xmm1,xmm0
    pand xmm3,xmm2
    pand xmm3,xmm1
    pmovmskb ecx,xmm3
    inc cx
    jnz .Lcmp_group_diff
    add rsi,64
.endm
.Lcmp_narrow:
    cmp r10,4096-64
    jb .Lcmp_few
    # R8 is the last legal start of three groups. RAX is zero
    # for a full narrow scan. RDI holds the distance between bases.
    lea r8,[rsi+r10-192]
    xor eax,eax
    sub rdi,rsi
    add rsi,64
    jmp .Lcmp_bulk_enter
.Lcmp_choose:
    test eax,eax
    jnz .Lcmp_classify
    # Two equal groups. With no classification yet, screen one
    # aligned triple before spending a deferred call. Keep 128
    # bytes for the narrow restart and its final window.
    cmp r10,384-64
    jb .Lcmp_few
.Lcmp_bulk_prefix:
    # At 128 KiB or more, keep the 21 triples starting in group
    # two. R8 bounds the last triple, EAX saves the restart delta.
    sub rdi,rsi
    lea r8,[rsi+4096-64-192]
    mov eax,4096-128
    cmp r10,131072-64
    jae .Lcmp_bulk_enter
    add rsi,64
    mov r8,rsi
    mov eax,192
.Lcmp_bulk_enter:
    and rsi,-16
.Lcmp_bulk_loop:
    tx_lex64
    tx_lex64
    tx_lex64
    cmp rsi,r8
    jbe .Lcmp_bulk_loop
    test rax,rax
    jnz .Lcmp_bulk_rest
    # Change the last legal triple start to the last single start.
    sub r8,-128
    cmp rsi,r8
    jbe .Lcmp_more
    jmp .Lcmp_res
.Lcmp_bulk_rest:
    # Back up to the nominal last group. Both continuations round
    # the following cursor down to or before the verified end.
    lea rsi,[r8+128]
    add rdi,rsi
    sub r10,rax
    cmp eax,192
    jne .Lcmp_detect
    xor eax,eax
    test r11,r11
    jz .Lcmp_narrow
    # Only advance the value we observed. Another caller may have
    # already completed a probe or consumed part of the allowance.
.Lcmp_defer:
    lea ecx,[rax+3]
    tx_advance tx_cmp_defer,r11,cl,1
    jmp .Lcmp_narrow
.Lcmp_few:
    # At least 128 bytes remain. Round the right
    # cursor down within that prefix so PCMPEQB can read it directly.
    # RDI holds the difference between bases. R8 is the last legal
    # start of a full group, including an exact fit.
    lea r8,[rsi+r10-64]
    sub rdi,rsi
    add rsi,64
    and rsi,-16
.Lcmp_more:
    tx_lex64
    cmp rsi,r8
    jbe .Lcmp_more
.purgem tx_lex64
.Lcmp_res:
    # Cover the last 1 to 63 bytes with a window ending at the slice end.
    # Any bytes before the cursor are already equal.
    lea r10,[r8+64]
    sub r10,rsi
    jz .Lcmp_equal
    add rdi,rsi
    cmp r10,16
    jbe .Lcmp_final
    cmp r10,32
    jbe .Lcmp_mid
    jmp .Lcmp_final64
.Lcmp_classify:
    cmp eax,3
    jb .Lcmp_narrow
    # A pending comparison has no feature information yet. Class
    # four certifies leaf 7 exists and AVX state is enabled by the OS.
    cmp eax,4
    je .Lcmp_resume
    cmp eax,6
    jae .Lcmp_detect
    cmp r10,8192-64
    jb .Lcmp_defer
    jmp .Lcmp_detect
.Lcmp_resume:
    cmp r10,8192-64
    jae .Lcmp_avx
    push rbx
.Lcmp_leaf7:
    tx_require_avx2 .Lcmp_plain
    mov al,2
    jmp .Lcmp_publish
.Lcmp_plain:
    mov al,1
.Lcmp_publish:
    pop rbx
    xor edx,edx
    test r11,r11
    jz 1f
    mov ecx,eax
    tx_publish tx_cmp_done,r11,cl
1:  jmp .Lcmp_dispatch
.Lcmp_detect:
    push rbx
    tx_require_avx .Lcmp_plain
    # For long slices, AVX can test a whole group using bitwise
    # differences. Leave the AVX2 query to a search or shorter call.
    cmp r10,8192-64
    jb .Lcmp_leaf7
    pop rbx
    xor edx,edx
    test r11,r11
    jz .Lcmp_avx
    # Only zero or pending may change to four. Never replace a full
    # decision published during the probe by a concurrent caller.
    movzx eax,byte ptr [r11]
    test eax,eax
    jz .Lcmp_stage
    cmp al,4
    je .Lcmp_avx
    cmp al,3
    jb .Lcmp_avx
.Lcmp_stage:
    mov cl,4
    tx_advance tx_cmp_stage,r11,cl
.Lcmp_avx:
    # Round down into the equal prefix. RSI and R8 point to the
    # middle of the current and last legal 256-byte groups.
    lea r8,[rsi+r10-128]
    sub rdi,rsi
    add rsi,64
    and rsi,-64
    sub rsi,-128
.Lcmp_avx_more:
    # Treat all input bits as data. VPTEST sets ZF exactly when
    # all eight XOR results are zero, including the low bits.
    .irp n,0,1,2,3
        vmovups ymm\n,[rsi-128+32*\n]
        vxorps ymm\n,ymm\n,[rdi+rsi-128+32*\n]
    .endr
    vorps ymm4,ymm0,ymm1
    vorps ymm5,ymm2,ymm3
    vorps ymm5,ymm4,ymm5
    .irp n,0,1,2,3
        vmovups ymm\n,[rsi+32*\n]
        vxorps ymm\n,ymm\n,[rdi+rsi+32*\n]
    .endr
    vorps ymm4,ymm0,ymm1
    vorps ymm2,ymm2,ymm3
    vorps ymm4,ymm4,ymm2
    vorps ymm5,ymm4,ymm5
    vptest ymm5,ymm5
    jnz .Lcmp_avx_done
    add rsi,256
    cmp rsi,r8
    jbe .Lcmp_avx_more
.Lcmp_avx_done:
    # Retry a differing group in order or scan the remaining bytes.
    # Restore the SSE2 cursor and last legal 64-byte group start.
    vzeroupper
    add rsi,-128
    add r8,64
    cmp rsi,r8
    jbe .Lcmp_more
    jmp .Lcmp_res
.Lcmp_group:
    # Leave immediately when an unequal first byte decides the sign.
    mov al,[rdi]
    cmp al,[rsi]
    jne .Lcmp_order
    # For 33 through 64 bytes use two 32-byte windows. Put the
    # first window in the low half and the final window in the high
    # half. Map an upper-half bit i back to the byte at n + i - 64.
    movups xmm0,[rdi]
    movups xmm1,[rsi]
    movups xmm2,[rdi+16]
    movups xmm3,[rsi+16]
    movups xmm4,[rdi+r10-32]
    movups xmm5,[rsi+r10-32]
    movups xmm6,[rdi+r10-16]
    movups xmm7,[rsi+r10-16]
    pcmpeqb xmm0,xmm1
    pcmpeqb xmm2,xmm3
    pcmpeqb xmm4,xmm5
    pcmpeqb xmm6,xmm7
    pmovmskb ecx,xmm0
    pmovmskb eax,xmm2
    pmovmskb r8d,xmm4
    pmovmskb r9d,xmm6
    shl eax,16
    or ecx,eax
    shl r9d,16
    or r8d,r9d
    shl r8,32
    or rcx,r8
    inc rcx
    bts rcx,63
    bsf rcx,rcx
    lea eax,[r10+rcx-64]
    cmp ecx,32
    cmovae ecx,eax
    jmp .Lcmp_pick
tx_cmpbytes_end:

# Validate byte offset and length by subtraction, including empty
# slices. Do not round a partial final word down to a shorter slice.
.macro tx_word_slice
    sub rsi,rdx
    jb 9f
    cmp rcx,rsi
    ja 9f
    test cl,7
    jnz 9f
    add rdi,rdx
    xor edx,edx
    xor eax,eax
.endm

tx_sum64:
    tx_word_slice
    cmp rcx,256
    jae .Lsum64_probe
.Lsum64_scalar:
    cmp rcx,32
    jb 2f
1:
    .irp n,0,8,16,24
        add rax,[rdi+\n]
        jo 8f
    .endr
    add rdi,32
    sub rcx,32
    cmp rcx,32
    jae 1b
2:  test rcx,rcx
    jz 4f
3:  add rax,[rdi]
    jo 8f
    add rdi,8
    sub rcx,8
    jnz 3b
4:  ret
8:  mov rax,-75
    mov edx,1
    ret
9:  mov edx,-1
    ret
.Lsum64_probe:
    # At most 2^26 words. If each x is in [-2^32, 2^32), every
    # prefix has magnitude at most 2^58, including across blocks.
    # Check the first 64 bytes early to reject wide inputs cheaply.
    cmp rcx,0x20000000
    ja .Lsum64_scalar
    mov r8,rdi
    mov rsi,rcx
    and rsi,-64
    add rsi,rdi
    pcmpeqd xmm4,xmm4
    psllq xmm4,63
    psrlq xmm4,31
    lea r9,[r8+64]
.Lsum64_block:
    pxor xmm0,xmm0
    pxor xmm1,xmm1
    pxor xmm2,xmm2
    pxor xmm3,xmm3
.Lsum64_loop:
    movdqu xmm5,[r8]
    movdqu xmm6,[r8+16]
    movdqu xmm7,[r8+32]
    movdqu xmm8,[r8+48]
    paddq xmm0,xmm5
    paddq xmm1,xmm6
    paddq xmm0,xmm7
    paddq xmm1,xmm8
    # For each word, (x + 2^32) mod 2^64 fits in 33 bits exactly
    # on that interval. OR preserves any out-of-range high bit.
    paddq xmm5,xmm4
    paddq xmm6,xmm4
    paddq xmm7,xmm4
    paddq xmm8,xmm4
    por xmm2,xmm5
    por xmm3,xmm6
    por xmm2,xmm7
    por xmm3,xmm8
    add r8,64
    cmp r8,r9
    jb .Lsum64_loop
    por xmm2,xmm3
    movhlps xmm5,xmm2
    por xmm5,xmm2
    movq r9,xmm5
    shr r9,33
    # RAX, RDI and RCX still describe the last proven prefix.
    # Replay from the first unproven block in the original order.
    jnz .Lsum64_scalar
    paddq xmm0,xmm1
    movhlps xmm1,xmm0
    paddq xmm0,xmm1
    movq r9,xmm0
    add rax,r9
    add rcx,rdi
    sub rcx,r8
    mov rdi,r8
    cmp r8,rsi
    je .Lsum64_scalar
    lea r9,[r8+4096]
    cmp r9,rsi
    cmova r9,rsi
    jmp .Lsum64_block
tx_sum64_end:

tx_wrap_sum64:
    tx_word_slice
    .macro tx_wrap_group
        .irp n,0,1,2,3
            movups xmm4,[rdi+16*\n]
            paddq xmm\n,xmm4
        .endr
        add rdi,64
    .endm
    cmp rcx,64
    jb .Lwrap_tail
    pxor xmm0,xmm0
    pxor xmm1,xmm1
    pxor xmm2,xmm2
    pxor xmm3,xmm3
    # A single group per trip skips the parity branch for short sums.
    cmp rcx,512
    jae .Lwrap_vectors
1:  tx_wrap_group
    sub rcx,64
    cmp rcx,64
    jae 1b
.Lwrap_total:
    paddq xmm0,xmm2
    paddq xmm1,xmm3
    paddq xmm0,xmm1
.Lwrap_fold:
    movhlps xmm1,xmm0
    paddq xmm0,xmm1
    movq rax,xmm0
.Lwrap_tail:
    # Zero to seven whole words. Stop after the first word of an odd pair.
    test ecx,ecx
    jz 4f
3:  add rax,[rdi]
    sub ecx,8
    jz 4f
    add rdi,16
    add rax,[rdi-8]
    sub ecx,8
    jnz 3b
4:  ret
9:  mov edx,-1
    ret
.Lwrap_vectors:
    # Pay for CPUID and OS state checks only at 512 KiB or more.
    cmp rcx,524288
    jae .Lwrap_probe
.Lwrap_base:
    # The last full group starts below end - 63. Enter halfway for odd counts.
    lea rsi,[rdi+rcx-63]
    test cl,64
    jnz 2f
1:  tx_wrap_group
2:  tx_wrap_group
    .purgem tx_wrap_group
    cmp rdi,rsi
    jb 1b
    and ecx,63
    jmp .Lwrap_total
.Lwrap_probe:
    push rbx
    mov rsi,rcx
    tx_classify eax
    pop rbx
    mov rcx,rsi
    xor edx,edx
    cmp eax,2
    jne .Lwrap_base
    xor eax,eax
    # Align in at most three whole words. Keep byte-misaligned slices intact.
    test dil,7
    jnz .Lwrap_seed
    jmp 6f
5:  add rax,[rdi]
    add rdi,8
    sub rcx,8
6:  test dil,31
    jnz 5b
.Lwrap_seed:
    vmovq xmm0,rax
    vpxor xmm1,xmm1,xmm1
    lea rsi,[rdi+rcx-63]
    test cl,64
    jnz 2f
1:  vpaddq ymm0,ymm0,[rdi]
    vpaddq ymm1,ymm1,[rdi+32]
    add rdi,64
2:  vpaddq ymm0,ymm0,[rdi]
    vpaddq ymm1,ymm1,[rdi+32]
    add rdi,64
    cmp rdi,rsi
    jb 1b
    and ecx,63
    vpaddq ymm0,ymm0,ymm1
    vextracti128 xmm1,ymm0,1
    vzeroupper
    paddq xmm0,xmm1
    jmp .Lwrap_fold
tx_wrap_sum64_end:
.purgem tx_word_slice

# Collect four low halves and mark matching keys and zero keys.
# XMM2 holds copies of the key. XMM3 holds zero.
.macro tx_candidates4 dst,tmp,off
    movdqu \dst,[rdi+rax*8+\off]
    movdqu \tmp,[rdi+rax*8+\off+16]
    shufps \dst,\tmp,0x88
    movdqa \tmp,\dst
    pcmpeqd \dst,xmm2
    pcmpeqd \tmp,xmm3
    por \dst,\tmp
.endm

# map32 storage is opaque. The header contains the active capacity (u32,
# zero before the first insertion), slot of key 0 plus one (u32), and
# count (u32) and displacement flag (u32). The 512 MiB storage limit
# keeps the count below 2^26. Each row holds a u32 key and a u32 value.
# A successful insertion away from home sets the flag until reset.
# With no such insertion a nonzero query needs just one comparison.
# A zero query always takes the tagged path, even on an empty table.
# RDI = base, RSI = declared limit, RDX = key or capacity, RCX = value.
# The called and inlined forms share the same bounded search. Choose
# the miss result at assembly time. R10 must survive the called form.
.macro tx_probe32 miss
    test edx,edx
    jz 9f
    mov esi,[rdi]
    test esi,esi
    jz 3f
    lea eax,[rsi-1]
    and eax,edx
    cmp dword ptr [rdi+12],0
    je 16f
    # Probe [home,capacity), then [0,home). Keep short chains scalar.
    # ESI is the current end and R8D is the end after wrapping.
    mov r8d,eax
1:  mov ecx,[rdi+rax*8+16]
    cmp ecx,edx
    je 5f
    test ecx,ecx
    jz 2f
4:  inc eax
    cmp eax,esi
    jae 7f
    mov ecx,[rdi+rax*8+16]
    cmp ecx,edx
    je 5f
    test ecx,ecx
    jz 2f
    inc eax
    # Signed last start for four whole slots, even when end < 4.
    lea r9d,[rsi-4]
    cmp eax,r9d
    jg 8f
    movd xmm2,edx
    pshufd xmm2,xmm2,0
    pxor xmm3,xmm3
0:  tx_candidates4 xmm0,xmm1,16
    movmskps ecx,xmm0
    test ecx,ecx
    jnz 0f
    add eax,4
    cmp eax,r9d
    jle 0b
8:  cmp eax,esi
    jb 1b
7:  xor eax,eax
    mov esi,r8d
    xor r8d,r8d
    test esi,esi
    jnz 1b
    jmp 3f
    # The first candidate either matches or has a zero key. Only
    # a tagged zero requires another probe for this nonzero query.
0:  bsf ecx,ecx
    add eax,ecx
    lea r9d,[rax+1]
    cmp [rdi+4],r9d
    je 4b
    # The inline fallback already lives in R10. Compare first so the
    # payload load can overwrite the index without changing flags.
16:
    .ifc \miss,r10
    cmp [rdi+rax*8+16],edx
    mov eax,[rdi+rax*8+20]
    cmovne rax,r10
    .else
    # Both slot reads use the original index. MOV preserves the comparison.
    mov r9d,[rdi+rax*8+20]
    cmp [rdi+rax*8+16],edx
    mov rax,\miss
    cmove rax,r9
    .endif
    jmp 6f
    # A different key skips the tagged slot, even with a zero payload.
2:  lea r9d,[rax+1]
    cmp [rdi+4],r9d
    je 4b
3:  mov rax,\miss
    jmp 6f
    # The tag is zero for absence or one plus a live index below 2^26.
    # Decrementing it sets the sign bit only for absence.
9:  mov eax,[rdi+4]
    dec eax
    js 3b
5:  mov eax,[rdi+rax*8+20]
6:
.endm
tx_get32:
    mov eax,edx
    cmp rax,rdx
    jne .Lget32_range
    tx_probe32 -2
    ret
.Lget32_range:
    mov rax,-34
    ret
tx_get32_end:

# The caller has checked the key before entering the inline form.
tx_default32:
    tx_probe32 r10
tx_default32_end:
.purgem tx_probe32

# get32s gets a pointer to nine task stack words in reverse argument
# order. Check the whole input and output envelopes before any access.
# The input bound proves rows*width <= capacity/4, including padded rows.
tx_get32s:
    mov r8,[rsi]                     # keys per row
    test r8,r8
    jle .Lquery_bad
    mov r9,[rsi+8]                   # stride
    mov rax,r9
    sar rax,2
    cmp r8,rax
    jg .Lquery_bad
    mov rdx,[rsi+24]                 # source start
    mov rcx,[rsi+32]
    sub rcx,rdx
    jb .Lquery_bad
    mov rax,[rsi+48]                 # destination start
    cmp rax,[rsi+56]
    ja .Lquery_bad
    mov r11,[rsi+16]                 # rows
    test r11,r11
    js .Lquery_bad
    jz .Lquery_return
    lea r10,[r8*4]
    sub rcx,r10
    jb .Lquery_bad
    lea rax,[r11-1]
    imul rax,r9
    jo .Lquery_bad
    cmp rax,rcx
    ja .Lquery_bad
    sub r9,r10                       # padding between rows
    mov r10,r8
    imul r10,r11
    lea r10,[r10+r10*4]
    add r10,[rsi+48]
    cmp r10,[rsi+56]
    ja .Lquery_bad
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r10                     # return offset, free R10 for the pair stride
    mov rbx,[rsi+40]
    add rbx,rdx
    mov rbp,[rsi+64]
    add rbp,[rsi+48]
    mov r12,r11
    mov r13,r8
    mov r14,r9
    mov esi,[rdi]
    test esi,esi
    jz .Lquery_empty
    dec esi
    cmp dword ptr [rdi+12],0
    jne .Lquery_collisions
    # Outside a probe chain a zero key must live at home if present.
    # The only possible false match is key zero against an empty slot.
    # Replace the comparison word by 1 exactly for query=0, tag=0.
    xor r8d,r8d
    lea r9d,[r8+1]
    sub r9d,[rdi+4]
    # With two keys per row use the original stride between pairs.
    # Other even rows step by eight within each row.
    lea r10,[r14+8]
    cmp r13,2
    je .Lquery_collapse
    lea r10d,[r8+8]
    test r14,r14
    jnz .Lquery_pick
.Lquery_collapse:
    imul r13,r12
    lea r12d,[r8+1]
.Lquery_pick:
    test r13b,1
    jnz .Lquery_row
    shr r13,1
    mov r11,r13
    # Scan a prefix of misses without dirtying already zero output.
    # A cleared displacement flag makes the tag either zero or one.
    # With no tag, a stored zero cannot satisfy a query for key zero.
    .macro tx_query_hit
    mov eax,edx
    and eax,esi
    cmp edx,[rdi+rax*8+16]
    jne 2f
    cmp edx,r9d
    jae .Lquery_compute
2:
    .endm
.Lquery_prefix:
    mov rcx,[rbx]
    mov edx,ecx
    tx_query_hit
    mov edx,[rbx+4]
    tx_query_hit
    .purgem tx_query_hit
.Lquery_blank:
    movzx eax,word ptr [rbp+8]
    or rax,[rbp]
    jnz .Lquery_compute
    add rbx,r10
    add rbp,10
    dec r11
    jnz 1f
    add rbx,r14
    dec r12
    jz .Lquery_done
    mov r11,r13
    # A repeated pair still needs its own ten-byte output check.
1:  cmp rcx,[rbx]
    je .Lquery_blank
    jmp .Lquery_prefix
    # Only the normal writer can reuse the preceding ten output bytes.
    # At least one pair has been written and both input keys match it.
.Lquery_same:
    movq xmm0,[rbp-10]
    movzx ecx,word ptr [rbp-2]
.Lquery_repeat:
    movq [rbp],xmm0
    mov [rbp+8],cx
    add rbx,r10
    add rbp,10
    dec r11
    jnz 1f
    add rbx,r14
    dec r12
    jz .Lquery_done
    mov r11,r13
1:  cmp rax,[rbx]
    je .Lquery_repeat
    jmp .Lquery_compute
.Lquery_pairs:
    mov r11,r13
.Lquery_pair:
    cmp rax,[rbx]
    je .Lquery_same
.Lquery_compute:
    .macro tx_home off
    mov edx,[rbx+4*\off]
    mov eax,edx
    and eax,esi
    mov ecx,[rdi+rax*8+20]
    mov eax,[rdi+rax*8+16]
    cmp edx,r9d
    cmovb eax,r9d
    cmp eax,edx
    sete byte ptr [rbp+5*\off]
    cmovne ecx,r8d
    mov [rbp+5*\off+1],ecx
    .endm
    tx_home 0
    tx_home 1
    # Source and destination cannot alias. Retain the pair in RAX
    # for comparison after the stores and across the row boundary.
    mov rax,[rbx]
    add rbx,r10
    add rbp,10
    dec r11
    jnz .Lquery_pair
    add rbx,r14
    dec r12
    jnz .Lquery_pairs
    jmp .Lquery_done
.Lquery_row:
    mov r11,r13
.Lquery_direct:
    tx_home 0
    .purgem tx_home
    add rbx,4
    add rbp,5
    dec r11
    jnz .Lquery_direct
    add rbx,r14
    dec r12
    jnz .Lquery_row
    jmp .Lquery_done

.Lquery_collisions:
    add rdi,16
    pxor xmm3,xmm3
    mov r10d,[rdi-12]
    dec r10d
    mov eax,[rdi-8]
    jmp .Ltiny
.Lquery_near_row:
    mov r11,r13
.Lquery_near:
    mov edx,[rbx]
    mov eax,edx
    and eax,esi
    cmp eax,r10d
    cmove eax,r9d
    test edx,edx
    cmovz eax,r10d
    mov rcx,[rdi+rax*8]
    cmp ecx,edx
    jne .Lquery_neighbor
.Lquery_found:
    shr rcx,32
    mov byte ptr [rbp],1
.Lquery_emit:
    mov [rbp+1],ecx
    add rbx,4
    add rbp,5
    dec r11
    jnz .Lquery_near
    add rbx,r14
    dec r12
    jg .Lquery_near_row
    jmp .Lquery_finish
.Lquery_neighbor:
    # A mismatching query cannot be zero. Skip the tagged slot before
    # interpreting a zero low word as a vacancy, including on wrap.
    test ecx,ecx
    jz .Lquery_vacant
    inc eax
    and eax,esi
    cmp eax,r10d
    cmove eax,r9d
    mov rcx,[rdi+rax*8]
    cmp ecx,edx
    je .Lquery_found
    test ecx,ecx
    jnz .Lquery_third
.Lquery_vacant:
    mov byte ptr [rbp],0
    jmp .Lquery_emit
.Lquery_displaced:
    mov r11,r13
.Lquery_probe:
    mov edx,[rbx]
    mov eax,edx
    and eax,esi
    mov r8d,eax
    # R9D is the last possible start of an eight-slot group.
    # Inspect [home,capacity) first, then [0,home) on wrap.
    # A segment shorter than eight can have a negative limit.
    lea r9d,[rsi-7]
.Lquery_slot:
    mov rcx,[rdi+rax*8]
    test rcx,rcx
    jz .Lquery_tag
.Lquery_match:
    cmp ecx,edx
    je .Lquery_hit
    inc eax
    movd xmm2,edx
    pshufd xmm2,xmm2,0
.Lquery_check:
    cmp eax,r9d
    jle .Lquery_scan
    # r9d is capacity minus eight. Four complete slots still fit here
    # when the index is at most capacity minus four.
    lea ecx,[r9+4]
    cmp eax,ecx
    jg .Lquery_tail
    tx_candidates4 xmm0,xmm1,0
    movmskps ecx,xmm0
    test ecx,ecx
    jnz .Lfour_candidate
    add eax,4
    jmp .Lquery_tail
.Lfour_candidate:
    bsf ecx,ecx
    add eax,ecx
    jmp .Lquery_slot
.Lquery_scan:
    tx_candidates4 xmm0,xmm1,0
    tx_candidates4 xmm4,xmm5,32
    # Each matching lane sets two adjacent bits in slot order.
    packssdw xmm0,xmm4
    pmovmskb ecx,xmm0
    test ecx,ecx
    jnz .Lquery_candidate
    add eax,8
    cmp eax,r9d
    jle .Lquery_scan
.Lquery_tail:
    # The general loop no longer needs the cached tag. Keep its span
    # end in R10D and finish the remaining slots without vector setup.
    lea r10d,[r9+8]
    cmp eax,r10d
    je .Lquery_end
.Lquery_rest:
    mov rcx,[rdi+rax*8]
    test rcx,rcx
    jz .Lquery_tag
    cmp ecx,edx
    je .Lquery_hit
    inc eax
    cmp eax,r10d
    jne .Lquery_rest
.Lquery_end:
    # At the physical end, only the prefix below home remains.
    # Reaching home at the end of that prefix exhausts the cycle.
    cmp eax,r8d
    je .Lquery_miss
    xor eax,eax
    lea r9d,[r8-8]
    jmp .Lquery_check
.Lquery_candidate:
    bsf ecx,ecx
    shr ecx,1
    add eax,ecx
    # The lane either matched or had a zero key. Only a tagged zero
    # requires another probe decision. Every other zero is an empty
    # slot with zero payload, already the required value for a miss.
    lea ecx,[rax+1]
    cmp [rdi-12],ecx
    je .Lquery_zero_lane
.Lquery_untagged:
    mov rcx,[rdi+rax*8]
    test ecx,ecx
    setnz byte ptr [rbp]
    shr rcx,32
.Lquery_result:
    mov [rbp+1],ecx
    add rbx,4
    add rbp,5
    dec r11
    jnz .Lquery_probe
    add rbx,r14
    dec r12
    jnz .Lquery_displaced
    jmp .Lquery_done
.Lquery_tag:
    lea ecx,[rax+1]
    cmp [rdi-12],ecx
    jne .Lquery_miss
    xor ecx,ecx
    jmp .Lquery_match
.Lquery_miss:
    xor ecx,ecx
    mov byte ptr [rbp],0
    jmp .Lquery_result
.Lquery_hit:
    shr rcx,32
    mov byte ptr [rbp],1
    jmp .Lquery_result
.Lquery_empty:
    mov rdi,rbp
    mov rcx,r13
    imul rcx,r12
    lea rcx,[rcx+rcx*4]
    xor eax,eax
    rep stosb
.Lquery_done:
    pop rax
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
.Lquery_return:
    ret
.Lquery_bad:
    mov rax,-22
    ret
    # Two eligible keys mismatched. With at least eight slots, the
    # first five offsets remain distinct across wrap. For tag distances
    # zero or one, the next eligible slot is at offset three.
.Lquery_third:
    cmp esi,7
    jb .Lquery_retry
    mov ecx,r10d
    sub ecx,edx
    and ecx,esi
    lea eax,[rdx+3]
    cmp ecx,2
    ja .Lquery_later
    jb .Lquery_short
    # At distances two and three the tag consumes one of those
    # offsets. Probe the other first, then offset four. Both are
    # untagged. Never look past a vacancy in the first slot.
.Lquery_pair_start:
    and eax,esi
    mov rcx,[rdi+rax*8]
    test ecx,ecx
    je .Lquery_vacant
    lea eax,[rdx+4]
    and eax,esi
    mov r8,[rdi+rax*8]
    cmp ecx,edx
    cmovne rcx,r8
    # The selected slot must match or be vacant. A vacant slot
    # supplies both a clear presence byte and a zero high word.
    mov r8d,ecx
    test ecx,ecx
    cmovz r8d,edx
    cmp r8d,edx
    jne .Lquery_retry
    test ecx,ecx
    setne byte ptr [rbp]
    shr rcx,32
    jmp .Lquery_emit
.Lquery_short:
    and eax,esi
    mov rcx,[rdi+rax*8]
    cmp ecx,edx
    je .Lquery_found
    test ecx,ecx
    jnz .Lquery_retry
    jmp .Lquery_vacant
    # An eight-slot group can reach slot zero only after wrapping.
    # The query then has nonzero home and cannot be key zero.
.Lquery_zero_lane:
    test eax,eax
    jnz .Lquery_slot
    # Each candidate contributes two bits. Discard only the tag.
    # No other slot in this group can hide a zero key.
    pmovmskb eax,xmm0
    and eax,-4
    jz .Lquery_after_tag
    bsf eax,eax
    shr eax,1
    jmp .Lquery_untagged
.Lquery_after_tag:
    # EAX is zero, and the entire group is exhausted.
    mov al,8
    jmp .Lquery_check
    # A tag at distance three leaves offset two available.
.Lquery_later:
    cmp ecx,3
    ja .Lquery_retry
    dec eax
    jmp .Lquery_pair_start
    # DEC R12 at row end leaves zero on ordinary completion. With
    # reuse active R12 starts at zero and goes negative once per row
    # computed by the short loop. R13 counts rows including this one.
.Lquery_finish:
    jns .Lquery_done
    # The first row computed both keys. Later rows only computed
    # the first, so advance past the copied second reply as well.
    cmp r12,-1
    je .Lquery_burst
    add rbx,4
    add rbp,5
    jmp .Lquery_test
    # At least two rows were checked at setup. Keep the first ten
    # reply bytes in CX and XMM1 for the initial run of equal pairs.
.Lquery_burst:
    movq rax,xmm6
    psrlq xmm6,32
    movq xmm1,[rbp-8]
    mov cx,[rbp-10]
.Lquery_whole:
    cmp rax,[rbx]
    jne .Lquery_test
    mov [rbp],cx
    movq [rbp+2],xmm1
    lea rbx,[rbx+r14+8]
    add rbp,10
    dec r13
    cmp r13,1
    ja .Lquery_whole
    jmp .Lquery_done
    # Only the second key must now agree. Copy eight bytes at offset
    # two, then overwrite bytes zero through four with the fresh answer.
    # A changed second key ends reuse permanently for this call.
.Lquery_test:
    dec r13
    jz .Lquery_done
    movd eax,xmm6
    cmp eax,[rbx+4]
    jne .Lquery_change
    movq [rbp+2],xmm1
    mov r11d,1
    jmp .Lquery_near
.Lquery_change:
    mov r12,r13
    mov r13d,2
    jmp .Lquery_near_row
    # Restore the ordinary row count and width before general search.
    # During the first row R11 still counts the unprocessed keys.
    # A later retry starts at column one and rewrites the whole row.
.Lquery_retry:
    test r12,r12
    jg .Lquery_probe
    jz .Lquery_restore
    mov r11d,2
.Lquery_restore:
    mov r12,r13
    mov r13d,2
    jmp .Lquery_probe
    # Skip the tag with its masked successor. Consider reuse only for
    # two-key rows whose first two second-column keys match. The input
    # and output cannot alias, and all probes see the same map.
.Lquery_setup:
    lea r9d,[r10+1]
    and r9d,esi
    cmp r13,2
    jne .Lquery_near_row
    cmp r12,2
    jb .Lquery_near_row
    mov eax,[rbx+4]
    cmp eax,[rbx+r14+12]
    jne .Lquery_near_row
    movq xmm6,[rbx]
    mov r11,r13
    mov r13,r12
    xor r12d,r12d
    jmp .Lquery_near

    # Amortize a bounded copy over a long batch. EAX is the number of
    # live entries. The immutable map has at most one slot per key.
.Ltiny:
    cmp eax,8
    ja .Ltiny_fallback
    cmp r12,16
    jb .Ltiny_fallback
    # Eight keys, eight payloads and a zero payload for a miss.
    mov r11d,eax
    sub rsp,72
    movdqu [rsp],xmm3
    movdqu [rsp+16],xmm3
    mov dword ptr [rsp+64],0
    xor r8d,r8d
    xor eax,eax
    mov r9d,esi
    # Visit min(capacity,16) distinct slots. Small tables start at
    # zero. Otherwise center on the zero tag or first query home.
    cmp r9d,15
    jbe .Ltiny_copy
    mov r9d,15
    mov eax,[rbx]
    test r10d,r10d
    cmovns eax,r10d
    sub eax,7
    and eax,esi
.Ltiny_copy:
    mov rcx,[rdi+rax*8]
    test ecx,ecx
    jnz .Ltiny_insert
    cmp eax,r10d
    jne .Ltiny_skip
    # Each copied slot is live and distinct. Reaching the header
    # count certifies completeness even with gaps or wraparound.
.Ltiny_insert:
    mov [rsp+r8*4],ecx
    shr rcx,32
    mov [rsp+r8*4+32],ecx
    inc r8d
    cmp r8d,r11d
    je .Ltiny_ready
.Ltiny_skip:
    inc eax
    and eax,esi
    dec r9d
    jns .Ltiny_copy
    add rsp,72
    # No output or source progress until the whole set was found.
.Ltiny_fallback:
    test r10d,r10d
    jns .Lquery_setup
    jmp .Lfront_begin
    # Each live lane owns two mask bits. Exclude the zero padding
    # even when searching for zero in a map without a tag.
.Ltiny_ready:
    lea ecx,[r8+r8]
    mov edx,1
    shl edx,cl
    dec edx
    movdqu xmm4,[rsp]
    movdqu xmm5,[rsp+16]
    # Save the row count only for a repeated initial pair. Compute
    # one row, copy identical replies, then resume at the first change.
    xor r9d,r9d
    cmp r13,2
    jne .Ltiny_row
    mov r8,[rbx]
    cmp r8,[rbx+r14+8]
    jne .Ltiny_row
    mov r11d,2
    mov r9,r12
    mov r12d,1
    jmp .Ltiny_key
.Ltiny_save:
    lea r12,[r9-1]
    xor r9d,r9d
    movq xmm1,[rbp-10]
    movzx ecx,word ptr [rbp-2]
.Ltiny_burst:
    cmp r8,[rbx]
    jne .Ltiny_row
    movq [rbp],xmm1
    mov [rbp+8],cx
    lea rbx,[rbx+r14+8]
    add rbp,10
    dec r12
    jnz .Ltiny_burst
    jmp .Ltiny_done
.Ltiny_row:
    mov r11,r13
.Ltiny_key:
    movd xmm0,[rbx]
    pshufd xmm0,xmm0,0
    movdqa xmm1,xmm0
    pcmpeqd xmm0,xmm4
    pcmpeqd xmm1,xmm5
    packssdw xmm0,xmm1
    pmovmskb eax,xmm0
    and eax,edx
    setnz byte ptr [rbp]
    # Bit 16 selects the zero payload at offset 64. A matching
    # lane i selects offset 32 + 2*(2*i). BSF always has a set bit.
    or eax,65536
    bsf eax,eax
    mov ecx,[rsp+rax*2+32]
    mov [rbp+1],ecx
    add rbx,4
    add rbp,5
    dec r11
    jnz .Ltiny_key
    add rbx,r14
    dec r12
    jnz .Ltiny_row
    test r9,r9
    jnz .Ltiny_save
.Ltiny_done:
    add rsp,72
    jmp .Lquery_done

    # Without a zero key, a zero low word is always an empty slot.
    # Start at home and widen once per batch if four lanes miss.
    # A short physical tail or an unresolved eight-lane window hands
    # the current key and all later keys to the full wrapping probe.
    # Only a completed reply advances the cursors and column count.
.Lfront_begin:
    mov r11,r13
    .macro tx_front lanes, retry
    lea r9d,[rsi-(\lanes-1)]
.Lfront_next\@:
    mov eax,[rbx]
    movd xmm2,eax
    and eax,esi
    cmp eax,r9d
    jg .Lquery_probe
    pshufd xmm2,xmm2,0
    tx_candidates4 xmm0,xmm1,0
    .if \lanes == 4
    movmskps ecx,xmm0
    .else
    tx_candidates4 xmm4,xmm5,32
    packssdw xmm0,xmm4
    pmovmskb ecx,xmm0
    .endif
    bsf ecx,ecx
    jz \retry
    .if \lanes == 8
    shr ecx,1
    .endif
    add eax,ecx
    # The first candidate is either the requested key or an empty
    # slot, whose value half is also zero.
    cmp dword ptr [rdi+rax*8],1
    setae byte ptr [rbp]
    mov ecx,[rdi+rax*8+4]
    mov [rbp+1],ecx
    add rbx,4
    add rbp,5
    dec r11
    jnz .Lfront_next\@
    add rbx,r14
    dec r12
    mov r11,r13
    jnz .Lfront_next\@
    jmp .Lquery_done
    .endm
    tx_front 4,.Lfront_widen
.Lfront_widen:
    tx_front 8,.Lquery_probe
    .purgem tx_front
tx_get32s_end:

tx_count32:
    mov eax,[rdi+8]
    ret
tx_count32_end:

tx_put32:
    mov r9,rcx
    or r9,rdx
    shr r9,32
    jnz 8f
    mov eax,[rdi]
    test eax,eax
    jnz 1f
    mov [rdi],esi
    mov eax,esi
1:  lea esi,[rax-1]
    mov eax,edx
    and eax,esi
    mov r8d,eax
2:  mov r9,[rdi+rax*8+16]
    test r9,r9
    jz 4f
3:  cmp r9d,edx
    je 6f
    inc eax
    and eax,esi
    cmp eax,r8d
    jne 2b
    mov rax,-28
    ret
4:  lea r10d,[rax+1]
    cmp [rdi+4],r10d
    je 3b
    inc dword ptr [rdi+8]
    cmp eax,r8d
    je 7f
    mov dword ptr [rdi+12],1
7:  test edx,edx
    jnz 6f
    mov [rdi+4],r10d
6:  shl rcx,32
    or rcx,rdx
    mov [rdi+rax*8+16],rcx
    xor eax,eax
    ret
8:  mov rax,-34
    ret
tx_put32_end:

# put32s(map, limit, src, capacity, start, count, stride). Validate
# the whole strided range before touching either object. Each packed
# word has a little-endian key followed by its value. On a full table
# commit only the successful prefix, just like successive put32 calls.
tx_put32s:
    cmp r8,rcx
    ja 9f
    cmp r10,8
    jl 9f
    test r9,r9
    js 9f
    jz 8f
    sub rcx,r8
    sub rcx,8
    jb 9f
    lea rax,[r9-1]
    imul rax,r10
    jo 9f
    cmp rax,rcx
    ja 9f
    add rdx,r8
    lea rcx,[rdx+rax]
    mov eax,[rdi]
    test eax,eax
    cmovz eax,esi
    mov [rdi],eax
    lea esi,[rax-1]
    # On large batches a first probe into untouched anonymous storage
    # can fault twice, once for the zero page and again on the store.
    # Write zero to the first capacity/256 home slots before probing.
    # An empty map has only zero slots. Each target would be probed
    # by this batch because count >= capacity/8 and even all distinct
    # keys cannot fill the table before the end of this short prefix.
    cmp r9,4096
    jb .Lrows_ready
    cmp dword ptr [rdi+8],0
    jne .Lrows_ready
    shr eax,3
    cmp r9,rax
    jb .Lrows_ready
    shr eax,5
    jz .Lrows_ready
    mov r11,rdx
.Lrows_home:
    mov r9d,[r11]
    and r9d,esi
    mov qword ptr [rdi+r9*8+16],0
    add r11,r10
    dec eax
    jnz .Lrows_home
.Lrows_ready:
    push rbx
    push r12
    push r13
    mov ebx,[rdi+4]
    dec ebx
    mov r9d,[rdi+8]
    add rdi,16
    # With all live keys at home, the tag is either zero or one.
    # EBX holds tag-1. Negating gives the minimum key that can match
    # by its low word alone, including a stored zero with zero payload.
    cmp dword ptr [rdi-4],0
    jne 1f
    mov r12d,ebx
    neg r12d
    # Commit each row before trying the next. Both lanes can insert
    # through the same store and resume with the second lane.
    .macro tx_home_update
    mov r8,[rdx]
    mov eax,r8d
    and eax,esi
    mov r11d,[rdi+rax*8]
    cmp r11d,r8d
    jne .Lrows_new
    cmp r8d,r12d
    jb .Lrows_zero
    .endm
    .macro tx_home_commit
    mov [rdi+rax*8],r8
    cmp rdx,rcx
    lea rdx,[rdx+r10]
    .endm
.Lrows_direct:
    tx_home_update
.Lrows_set:
    tx_home_commit
    je 5f
    tx_home_update
    tx_home_commit
    jne .Lrows_direct
    jmp 5f
    .purgem tx_home_commit
    .purgem tx_home_update
    # A different live key forces the original ordered search for
    # this row and the rest of the batch. Nothing has changed yet.
.Lrows_new:
    test r11d,r11d
    jnz .Lrows_search
    cmp eax,ebx
    je .Lrows_search
    inc r9d
    jmp .Lrows_set
.Lrows_zero:
    xor r12d,r12d
    xor ebx,ebx
    inc r9d
    jmp .Lrows_set
1:  mov r8,[rdx]
.Lrows_search:
    mov eax,r8d
    and eax,esi
    mov r11d,eax
2:  cmp qword ptr [rdi+rax*8],0
    jne 4f
    cmp eax,ebx
    je 4f
    inc r9d
    cmp eax,r11d
    je 7f
    mov dword ptr [rdi-4],1
7:  test r8d,r8d
    cmovz ebx,eax
3:  mov [rdi+rax*8],r8
    cmp rdx,rcx
    lea rdx,[rdx+r10]
    je 5f
    # A nonzero key in the next slot can only be a replacement.
    # A live tag permits direct replacement of zero. Otherwise insertion
    # must search from home to preserve the original row order.
    mov r8,[rdx]
    test r8d,r8d
    jz .Lrows_tag
    inc eax
    and eax,esi
    cmp [rdi+rax*8],r8d
    je 3b
    # A nonzero match one past home proves replacement. Never insert here.
    lea eax,[r8+1]
    and eax,esi
    cmp [rdi+rax*8],r8d
    je 3b
    # If the second prediction reached the tag, also try its successor.
    # Only an exact nonzero key permits replacement at this index.
    cmp eax,ebx
    jne .Lrows_search
    inc eax
    and eax,esi
    cmp [rdi+rax*8],r8d
    je 3b
    jmp .Lrows_search
.Lrows_tag:
    # A live zero tag points to the unique key, even with zero payload.
    mov eax,ebx
    test eax,eax
    jns 3b
    jmp .Lrows_search
4:  cmp [rdi+rax*8],r8d
    je 3b
    inc eax
    and eax,esi
    cmp eax,r11d
    je .Lrows_full
    # Limit the run to the physical end or the original slot.
    # Reserve eight slots before the first group and after each miss.
    lea r12d,[rsi+1]
    cmovb r12d,r11d
    sub r12d,eax
    sub r12d,8
    jb 2b
    movd xmm2,r8d
    pshufd xmm2,xmm2,0
    pxor xmm3,xmm3
.Lrows_scan:
    tx_candidates4 xmm0,xmm1,0
    tx_candidates4 xmm4,xmm5,32
    packssdw xmm0,xmm4
    pmovmskb r13d,xmm0
    test r13d,r13d
    jnz .Lrows_candidate
    add eax,8
    sub r12d,8
    jae .Lrows_scan
    and eax,esi
    cmp eax,r11d
    jne 2b
    jmp .Lrows_full
.Lrows_candidate:
    # Two mask bits per slot. Check the first candidate against the tag.
    bsf r13d,r13d
    shr r13d,1
    add eax,r13d
    jmp 2b
.Lrows_full:
    mov rax,-28
    jmp 6f
5:  xor eax,eax
6:  inc ebx
    mov [rdi-12],ebx
    mov [rdi-8],r9d
    pop r13
    pop r12
    pop rbx
    ret
8:  xor eax,eax
    ret
9:  mov rax,-22
    ret
tx_put32s_end:
.purgem tx_candidates4

# Inactive slots are always zero. Clear the old active range even when
# shrinking so a later growth cannot restore an old key.
tx_reset32:
    cmp rdx,rsi
    ja 9f
    test rdx,rdx
    jz 9f
    lea rcx,[rdx-1]
    test rdx,rcx
    jnz 9f
    mov ecx,[rdi]
    mov [rdi],rdx
    add rdi,8
    inc ecx
    xor eax,eax
    rep stosq
    ret
9:  mov rax,-22
    ret
tx_reset32_end:

# parse64(base, capacity, offset, length). Check the complete field before
# testing the signed limit. The magnitude of 19 digits always fits a u64.
tx_parse64:
    sub rsi,rdx
    jb 9f
    cmp rcx,rsi
    ja 9f
    test rcx,rcx
    jz 7f
    add rdi,rdx
    xor r8d,r8d
    cmp byte ptr [rdi],45
    sete r8b
    add rdi,r8
    sub rcx,r8
    neg r8
    lea rdx,[rcx-1]
    cmp rdx,18
    ja 7f
    xor eax,eax
    # Save the digit end. The same loop consumes a complete short
    # field or the one to three digits before a final 16-byte block.
    lea rsi,[rdi+rcx]
    cmp ecx,8
    jb 1f
    cmp ecx,16
    jbe 2f
    sub ecx,16
1:  movzx edx,byte ptr [rdi]
    sub edx,48
    cmp edx,9
    ja 7f
    lea eax,[rax+rax*4]
    lea eax,[rdx+rax*2]
    inc rdi
    dec ecx
    jnz 1b
    # Exactly zero or sixteen bytes remain.
    sub rsi,rdi
    jne 3f
6:  xor rax,r8
    sub rax,r8
    xor edx,edx
    ret
7:  mov rax,-22
8:  xor edx,edx
    inc edx
    ret
9:  mov edx,-1
    ret
3:  mov ecx,esi

    # Two in-bounds loads cover 8..16 digits. Check both copies of
    # overlapping digits, then shift duplicates out of the low lane.
2:  movq xmm0,[rdi]
    movhps xmm0,[rdi+rcx-8]
    mov edx,0x30303030
    movd xmm1,edx
    pshufd xmm1,xmm1,0
    psubb xmm0,xmm1
    mov edx,0x09090909
    movd xmm1,edx
    pshufd xmm1,xmm1,0
    pminub xmm1,xmm0
    pcmpeqb xmm1,xmm0
    pmovmskb edx,xmm1
    cmp dx,-1
    jne 7b
    mov edx,16
    sub edx,ecx
    shl edx,3
    movd xmm2,edx
    # Widen the last eight digits before shifting. Only the low
    # half of the shifted register contributes to the first group.
    pxor xmm3,xmm3
    movdqa xmm1,xmm0
    punpckhbw xmm1,xmm3
    psllq xmm0,xmm2
    punpcklbw xmm0,xmm3

    # Each coefficient pair has high word 1. Adjacent digits form
    # pairs then groups of four and eight. Packing 99 or 9999 is exact.
    mov edx,0x0001000a
    movd xmm2,edx
    pshufd xmm2,xmm2,0
    pmaddwd xmm0,xmm2
    pmaddwd xmm1,xmm2
    packssdw xmm0,xmm1
    mov dl,100
    movd xmm2,edx
    pshufd xmm2,xmm2,0
    pmaddwd xmm0,xmm2
    packssdw xmm0,xmm3
    mov dx,10000
    movd xmm2,edx
    pshufd xmm2,xmm2,0
    pmaddwd xmm0,xmm2
    movq rdx,xmm0
    mov ecx,edx
    shr rdx,32
    imul rax,rax,100000000
    add rax,rcx
    imul rax,rax,100000000
    add rax,rdx
    mov rdx,0x7fffffffffffffff
    sub rdx,r8
    cmp rax,rdx
    jbe 6b
    mov rax,-75
    jmp 8b
tx_parse64_end:

# parse64s(dst, dst_capacity, offset, src, src_capacity, start, n, sep).
# Validate the entire stream and count terminators before the first store.
tx_parse64s:
    sub rsi,rdx
    jb .Lfields_range
    sub r8,r9
    jb .Lfields_range
    cmp r10,r8
    ja .Lfields_range
    cmp r11,255
    ja .Lfields_sep
    cmp r11b,45
    je .Lfields_sep
    lea eax,[r11-48]
    cmp eax,9
    jbe .Lfields_sep
    mov rax,rdx
    test r10,r10
    jz .Lfields_empty
    add r9,rcx
    add r10,r9
    cmp byte ptr [r10-1],r11b
    jne .Lfields_sep
    push rbx
    push rbp
    push r12
    push r13
    push r14
    push r15
    mov r8,rdx
    add rdi,rdx
    imul eax,r11d,0x01010101
    movd xmm4,eax
    pshufd xmm4,xmm4,0
    mov eax,0x30303030
    movd xmm5,eax
    pshufd xmm5,xmm5,0
    mov eax,0x09090909
    movd xmm7,eax
    pshufd xmm7,xmm7,0
    mov eax,0x2d2d2d2d
    movd xmm8,eax
    pshufd xmm8,xmm8,0
    pxor xmm6,xmm6
    pxor xmm3,xmm3
    mov r12,r9
    mov r13,r9
    mov r14d,1
    mov r15d,1
    jmp .Lfields_probe

    # Check the digit, sign and separator masks. Carry the last lane's
    # separator and non-digit bits across block boundaries. If any byte
    # is malformed, resume in field order from the first unchecked field.
.Lfields_block:
    movdqu xmm0,[r12]
    movdqa xmm1,xmm0
    pcmpeqb xmm1,xmm4
    pmovmskb ecx,xmm1
    movdqa xmm2,xmm0
    pcmpeqb xmm2,xmm8
    pmovmskb edx,xmm2
    psubb xmm0,xmm5
    movdqa xmm2,xmm7
    pminub xmm2,xmm0
    pcmpeqb xmm2,xmm0
    pmovmskb eax,xmm2
    mov ebx,ecx
    or ebx,edx
    xor eax,65535
    cmp eax,ebx
    jne .Lfields_scalar
    lea ebx,[r14+rcx*2]
    not ebx
    test edx,ebx
    jnz .Lfields_scalar
    lea edx,[r15+rax*2]
    test ecx,edx
    jnz .Lfields_scalar
    mov r14d,ecx
    shr r14d,15
    mov r15d,eax
    shr r15d,15

    # Only the first separator can finish a field spanning two blocks.
    # Nineteen digits below the limit's eight-byte prefix always fit.
    bsf edx,ecx
    jz .Lfields_next
    lea rax,[r12+rdx]
    sub rax,r13
    cmp eax,19
    jb .Lfields_count
    xor ebx,ebx
    cmp byte ptr [r13],45
    sete bl
    sub eax,ebx
    cmp eax,19
    ja .Lfields_syntax
    jb .Lfields_count
    mov rax,[r13+rbx]
    bswap rax
    mov rdx,0x3932323333373230
    cmp rax,rdx
    ja .Lfields_overflow
    jb .Lfields_count
    mov rax,[r13+rbx+8]
    bswap rax
    mov rdx,0x3336383534373735
    cmp rax,rdx
    ja .Lfields_overflow
    jb .Lfields_count
    # Bytes 16..18, followed by the checked separator. Only the last
    # decimal digit of the positive limit changes for a negative field.
    mov eax,[r13+rbx+16]
    bswap eax
    shr eax,8
    add ebx,0x383037
    cmp eax,ebx
    ja .Lfields_overflow
.Lfields_count:
    bsr edx,ecx
    lea r13,[r12+rdx+1]
    pxor xmm0,xmm0
    psubb xmm0,xmm1
    psadbw xmm0,xmm3
    paddq xmm6,xmm0
.Lfields_next:
    add r12,16
.Lfields_probe:
    lea rax,[r12+16]
    cmp rax,r10
    jbe .Lfields_block
.Lfields_scalar:
    pshufd xmm0,xmm6,0x4e
    paddq xmm0,xmm6
    movq rbx,xmm0
    cmp r13,r10
    je .Lfields_capacity
    # A checked final separator bounds the scalar tail. Ignore the
    # magnitude until the field has passed the length and syntax tests.
1:  xor ebp,ebp
    cmp byte ptr [r13],45
    sete bpl
    add r13,rbp
    mov rcx,r13
    xor eax,eax
2:  movzx edx,byte ptr [r13]
    inc r13
    cmp dl,r11b
    je 3f
    sub edx,48
    cmp edx,9
    ja .Lfields_syntax
    lea rax,[rax+rax*4]
    lea rax,[rdx+rax*2]
    jmp 2b
3:  lea rdx,[r13-2]
    sub rdx,rcx
    cmp rdx,18
    ja .Lfields_syntax
    mov rdx,0x7fffffffffffffff
    add rdx,rbp
    cmp rax,rdx
    ja .Lfields_overflow
    inc rbx
    cmp r13,r10
    jb 1b
.Lfields_capacity:
    shl rbx,3
    cmp rbx,rsi
    ja .Lfields_space
    add r8,rbx
    mov eax,0x0001000a
    movd xmm6,eax
    pshufd xmm6,xmm6,0
    mov eax,0x00010064
    movd xmm7,eax
    pshufd xmm7,xmm7,0
    mov eax,0x00012710
    movd xmm8,eax
    pshufd xmm8,xmm8,0
    lea rbp,[rip+.Lfields_mask]
    lea rsi,[r9+19]
    # Convert the first few fields without an out-of-slice backread.
    jmp .Lfields_digits
.Lfields_head:
    cmp r9,r10
    je .Lfields_done
    cmp r9,rsi
    jb .Lfields_digits
    mov r12,r9
.Lfields_more:
    lea rax,[r12+32]
    cmp rax,r10
    ja .Lfields_tail
    movdqu xmm0,[r12]
    movdqu xmm1,[r12+16]
    pcmpeqb xmm0,xmm4
    pcmpeqb xmm1,xmm4
    pmovmskb ebx,xmm0
    pmovmskb edx,xmm1
    shl edx,16
    or ebx,edx
    # A valid field occupies at most 21 bytes including sign and separator.
.Lfields_field:
    # Break the false BSF dependency on the previous decoded value.
    xor eax,eax
    bsf eax,ebx
    lea edx,[rbx-1]
    and ebx,edx
    lea rcx,[r12+rax]
    xor r13d,r13d
    cmp byte ptr [r9],45
    sete r13b
    add r9,r13
    neg r13
    mov rdx,rcx
    sub rdx,r9
    xor r14d,r14d
    cmp edx,16
    jbe .Lfields_join
    # Peel up to three leading digits. Loads stay within the slice
    # even for a 17-digit field because this loop starts after byte 19.
    movzx eax,byte ptr [rcx-19]
    sub eax,48
    imul eax,eax,100
    cmp edx,19
    cmove r14d,eax
    movzx eax,byte ptr [rcx-18]
    sub eax,48
    lea eax,[rax+rax*4]
    lea eax,[r14+rax*2]
    cmp edx,18
    cmovae r14d,eax
    movzx eax,byte ptr [rcx-17]
    lea r14d,[r14+rax-48]
    mov edx,16
.Lfields_join:
    # Right-align the last 16 digits before the separator, masking any
    # preceding bytes. The same three exact reductions cover every width.
    movdqu xmm0,[rcx-16]
    movdqu xmm1,[rbp+rdx]
    psubb xmm0,xmm5
    pand xmm0,xmm1
    movdqa xmm1,xmm0
    punpcklbw xmm0,xmm3
    punpckhbw xmm1,xmm3
    pmaddwd xmm0,xmm6
    pmaddwd xmm1,xmm6
    packssdw xmm0,xmm1
    pmaddwd xmm0,xmm7
    packssdw xmm0,xmm3
    pmaddwd xmm0,xmm8
    movq rax,xmm0
    mov edx,eax
    shr rax,32
    imul r14,r14,100000000
    add r14,rdx
    imul r14,r14,100000000
    add rax,r14
    xor rax,r13
    sub rax,r13
    mov [rdi],rax
    add rdi,8
    lea r9,[rcx+1]
    test ebx,ebx
    jnz .Lfields_field
    add r12,32
    jmp .Lfields_more

.Lfields_tail:
    cmp r9,r10
    je .Lfields_done
.Lfields_digits:
    xor edx,edx
    cmp byte ptr [r9],45
    sete dl
    add r9,rdx
    neg rdx
    xor eax,eax
1:  movzx ecx,byte ptr [r9]
    inc r9
    cmp cl,r11b
    je 2f
    sub ecx,48
    lea rax,[rax+rax*4]
    lea rax,[rcx+rax*2]
    jmp 1b
2:  xor rax,rdx
    sub rax,rdx
    mov [rdi],rax
    add rdi,8
    jmp .Lfields_head
.Lfields_done:
    mov rax,r8
    xor edx,edx
    jmp .Lfields_pop
.Lfields_space:
    mov rax,-28
    jmp .Lfields_fail
.Lfields_syntax:
    mov rax,-22
    jmp .Lfields_fail
.Lfields_overflow:
    mov rax,-75
.Lfields_fail:
    mov edx,1
.Lfields_pop:
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbp
    pop rbx
    ret
.Lfields_empty:
    xor edx,edx
    ret
.Lfields_sep:
    mov rax,-22
    mov edx,1
    ret
.Lfields_range:
    mov edx,-1
    ret
.Lfields_mask:
    .quad 0,0,-1,-1
tx_parse64s_end:

# radix64(dst, capacity, at, work, capacity, start, count, key_bytes).
# Both banks are writable and separate. Validate offsets by subtraction
# and record counts by division before forming pointers or byte lengths.
tx_radix64:
    dec r11
    cmp r11,7
    ja .Lradix_invalid
    sub rsi,rdx
    jb .Lradix_invalid
    sub r8,r9
    jb .Lradix_invalid
    cmp rsi,r8
    cmova rsi,r8
    shr rsi,3
    cmp r10,rsi
    ja .Lradix_invalid
    test r10,r10
    jz .Lradix_done
    add rdi,rdx
    lea rsi,[rcx+r9]
    shl r10,3
    mov ecx,7
    sub ecx,r11d
    shl ecx,3
    mov r11,rdi
    mov r9,-1
    shr r9,cl

    # Only a strictly decreasing sequence can be reversed as a whole.
    # A tie in that direction must go through the stable passes.
    cmp r10,8
    je .Lradix_copy
    mov rax,[rsi]
    and rax,r9
    mov edx,8
    mov rcx,[rsi+rdx]
    and rcx,r9
    cmp rcx,rax
    jb .Lradix_down
1:  add rdx,8
    cmp rdx,r10
    je .Lradix_copy
    mov rax,rcx
    mov rcx,[rsi+rdx]
    and rcx,r9
    cmp rcx,rax
    jae 1b
    jmp .Lradix_unsorted
.Lradix_down:
    add rdx,8
    cmp rdx,r10
    je .Lradix_reverse
    mov rax,rcx
    mov rcx,[rsi+rdx]
    and rcx,r9
    cmp rcx,rax
    jb .Lradix_down

.Lradix_unsorted:
    # A digit varies iff some bit differs from the first record.
    # Reduce pairs without reading a partial vector at the end.
    movq xmm0,[rsi]
    punpcklqdq xmm0,xmm0
    pxor xmm1,xmm1
    xor edx,edx
    mov r8,r10
    and r8,-16
    jz 2f
1:  movdqu xmm2,[rsi+rdx]
    pxor xmm2,xmm0
    por xmm1,xmm2
    add rdx,16
    cmp rdx,r8
    jb 1b
2:  cmp rdx,r10
    je 3f
    movq xmm2,[rsi+rdx]
    pxor xmm2,xmm0
    movq xmm2,xmm2
    por xmm1,xmm2
3:  movhlps xmm2,xmm1
    por xmm1,xmm2
    movq rax,xmm1
    and r9,rax
    jz .Lradix_copy

    # Each slot holds a byte count, then an exclusive prefix, then
    # a write cursor. Even the final cursor fits the 512 MiB limit.
    sub rsp,1024
    xor r8d,r8d
.Lradix_pass:
    test r9b,r9b
    jz .Lradix_next
    mov rdx,rdi
    mov rdi,rsp
    mov ecx,128
    xor eax,eax
    rep stosq
    mov rdi,rdx
    add r8,rsi
1:  movzx eax,byte ptr [r8+rcx]
    add dword ptr [rsp+rax*4],8
    add rcx,8
    cmp rcx,r10
    jb 1b
    xor ecx,ecx
    xor eax,eax
2:  mov edx,[rsp+rcx]
    mov [rsp+rcx],eax
    add eax,edx
    add ecx,4
    cmp ecx,1024
    jb 2b
    # Forward traversal preserves the input order within each bucket.
    xor ecx,ecx
3:  movzx eax,byte ptr [r8+rcx]
    mov edx,[rsp+rax*4]
    add dword ptr [rsp+rax*4],8
    mov rax,[rsi+rcx]
    mov [rdi+rdx],rax
    add rcx,8
    cmp rcx,r10
    jb 3b
    sub r8,rsi
    xchg rdi,rsi
.Lradix_next:
    inc r8
    shr r9,8
    jnz .Lradix_pass
    add rsp,1024
    cmp rsi,r11
    je .Lradix_done
.Lradix_copy:
    mov rcx,r10
    shr rcx,3
    rep movsq
.Lradix_done:
    xor eax,eax
    ret
.Lradix_reverse:
    sub r10,8
    mov rax,[rsi+r10]
    mov [rdi],rax
    add rdi,8
    test r10,r10
    jnz .Lradix_reverse
    jmp .Lradix_done
.Lradix_invalid:
    mov rax,-22
    ret
tx_radix64_end:
