.intel_syntax noprefix
# Linux AMD64, CUDA driver API. One context, one stream, one bounded arena.
.equ LIMIT, 1048576
.equ PLANE, LIMIT * 4
.equ CAPACITY, PLANE * 3 + 9000 * 4
.equ RETAINED, 1
.equ LOADED, 2
.equ ALLOCATED, 4
.equ PENDING, 8

.section .rodata
direct_arg: .asciz "direct"
names:
name_add:    .asciz "vector_add"
name_reduce: .asciz "bounded_reduction"
name_scan:   .asciz "prefix_scan"
name_carry:  .asciz "add_offsets"
name_matrix: .asciz "tiled_matmul"
.balign 4
name_offsets:
    .long name_add-names, name_reduce-names, name_scan-names
    .long name_carry-names, name_matrix-names
device_fmt: .asciz "device %s sm_89 buffers=%u\n"
kernel_fmt: .asciz "kernel %s sm_%d registers=%d shared=%d local=%d\n"
error_fmt:  .asciz "%s\n"
cuda_msg:   .asciz "CUDA driver error"
image_msg:  .asciz "expected a bounded ELF64 SM89 cubin"
arch_msg:   .asciz "requires physical sm_89"
head_msg:   .asciz "insufficient GPU headroom"
kernel_msg: .asciz "kernel is not sm_89"
input_msg:  .asciz "invalid input, truncated case or trailing data"
bounds_msg: .asciz "input exceeds bound"
output_msg: .asciz "short output"
release_msg: .asciz "CUDA cleanup failed"

.bss
.balign 16
device:      .skip 4
arch:        .skip 4
regs:        .skip 4
shared:      .skip 4
local:       .skip 4
holds:       .skip 4
direct:      .skip 4
image_size:  .skip 4
context:     .skip 8
module:      .skip 8
free_bytes:  .skip 8
total_bytes: .skip 8
error_name:  .skip 8
model:       .skip 256
kernels:
vector:      .skip 8
reduce:      .skip 8
scan:        .skip 8
carry:       .skip 8
matrix:      .skip 8
a_dev:       .skip 8
b_dev:       .skip 8
out_dev:     .skip 8
temp_dev:    .skip 8
params:      .skip 32
arg0:        .skip 8
arg1:        .skip 8
arg2:        .skip 8
arg3:        .skip 8
history:     .skip 48
pair:        .skip 8
.balign 64
image:       .skip LIMIT + 1
.balign 64
host:        .skip PLANE * 2

.macro cuda fn
    call \fn@PLT
    test eax, eax
    jnz .Ldriver_failure
.endm

.macro attribute where, number
    lea rdi, [rip+\where]
    mov esi, \number
    mov rdx, r12
    cuda cuFuncGetAttribute
.endm

.macro copyq dst, src
    mov rax, [rip+\src]
    mov [rip+\dst], rax
.endm

.text
.globl _start
.type _start, @function
_start:
    # rbp is the original aligned process stack and the error unwind point.
    mov rbp, rsp
    cmp qword ptr [rbp], 2
    je .Largs_ok
    cmp qword ptr [rbp], 3
    jne .Lusage
    mov rdi, [rbp+24]
    lea rsi, [rip+direct_arg]
    call strcmp@PLT
    test eax, eax
    jnz .Lusage
    mov dword ptr [rip+direct], 1
.Largs_ok:
    mov edi, 13
    mov esi, 1
    call signal@PLT
    cmp rax, -1
    je .Lwrite_failure
    mov edi, 25
    mov esi, 1
    call signal@PLT
    cmp rax, -1
    je .Lwrite_failure

    # Read one extra byte to detect an oversized image without trusting a
    # prior length query. Always submit the retained copy, never reopen it.
    mov eax, 257
    mov edi, -100
    mov rsi, [rbp+16]
    mov edx, 0x80800             # O_CLOEXEC | O_NONBLOCK
    xor r10d, r10d
    syscall
    test rax, rax
    js .Lbad_image
    mov edi, eax
    lea rsi, [rip+image]
    mov edx, LIMIT + 1
.Limage_read:
    xor eax, eax
    syscall
    cmp rax, -4
    je .Limage_read
    test rax, rax
    js .Limage_close_bad
    jz .Limage_eof
    add rsi, rax
    sub rdx, rax
    jnz .Limage_read
.Limage_close_bad:
    mov eax, 3
    syscall
    jmp .Lbad_image
.Limage_eof:
    mov ebx, LIMIT + 1
    sub ebx, edx
    mov eax, 3
    syscall
    test rax, rax
    js .Lbad_image
    cmp ebx, 64
    jb .Lbad_image
    mov [rip+image_size], ebx
    lea rdi, [rip+image]
    cmp dword ptr [rdi], 0x464c457f
    jne .Lbad_image
    cmp word ptr [rdi+4], 0x0102
    jne .Lbad_image
    cmp word ptr [rdi+18], 190   # EM_CUDA
    jne .Lbad_image
    cmp byte ptr [rdi+49], 89
    jne .Lbad_image
    cmp word ptr [rdi+52], 64
    jne .Lbad_image

    # Bound both ELF tables and all file-backed segments and sections.
    cmp word ptr [rdi+54], 56
    jne .Lbad_image
    movzx ecx, word ptr [rdi+56]
    test ecx, ecx
    jz .Lbad_image
    mov rsi, [rdi+32]
    imul eax, ecx, 56
    add rax, rsi
    jc .Lbad_image
    cmp rax, rbx
    ja .Lbad_image
    add rsi, rdi
.Lsegment:
    mov rax, [rsi+8]
    add rax, [rsi+32]
    jc .Lbad_image
    cmp rax, rbx
    ja .Lbad_image
    add rsi, 56
    dec ecx
    jnz .Lsegment
    cmp word ptr [rdi+58], 64
    jne .Lbad_image
    movzx ecx, word ptr [rdi+60]
    cmp cx, [rdi+62]
    jbe .Lbad_image
    mov rsi, [rdi+40]
    imul eax, ecx, 64
    add rax, rsi
    jc .Lbad_image
    cmp rax, rbx
    ja .Lbad_image
    add rsi, rdi
.Lsection:
    cmp dword ptr [rsi+4], 8     # SHT_NOBITS
    je .Lnext_section
    mov rax, [rsi+24]
    add rax, [rsi+32]
    jc .Lbad_image
    cmp rax, rbx
    ja .Lbad_image
.Lnext_section:
    add rsi, 64
    dec ecx
    jnz .Lsection

    xor edi, edi
    cuda cuInit
    lea rdi, [rip+device]
    xor esi, esi
    cuda cuDeviceGet
    lea rdi, [rip+arch]
    mov esi, 75
    mov edx, [rip+device]
    cuda cuDeviceGetAttribute
    cmp dword ptr [rip+arch], 8
    jne .Lbad_arch
    lea rdi, [rip+arch]
    mov esi, 76
    mov edx, [rip+device]
    cuda cuDeviceGetAttribute
    cmp dword ptr [rip+arch], 9
    jne .Lbad_arch
    lea rdi, [rip+model]
    mov esi, 256
    mov edx, [rip+device]
    cuda cuDeviceGetName
    mov byte ptr [rip+model+255], 0
    mov edi, 2
    lea rsi, [rip+device_fmt]
    lea rdx, [rip+model]
    mov ecx, CAPACITY
    xor eax, eax
    call dprintf@PLT
    test eax, eax
    js .Lwrite_failure
    lea rdi, [rip+context]
    mov esi, [rip+device]
    cuda cuDevicePrimaryCtxRetain
    or dword ptr [rip+holds], RETAINED
    mov rdi, [rip+context]
    cuda cuCtxSetCurrent
    lea rdi, [rip+free_bytes]
    lea rsi, [rip+total_bytes]
    cuda cuMemGetInfo_v2
    cmp qword ptr [rip+free_bytes], 192 * 1024 * 1024
    jb .Lheadroom

    lea rdi, [rip+module]
    lea rsi, [rip+image]
    cuda cuModuleLoadData
    or dword ptr [rip+holds], LOADED
    lea rsi, [rip+image]
    mov edx, [rip+image_size]
    call .Lwrite
    lea rdi, [rip+a_dev]
    mov esi, CAPACITY
    cuda cuMemAlloc_v2
    or dword ptr [rip+holds], ALLOCATED
    mov rax, [rip+a_dev]
    add rax, PLANE
    mov [rip+b_dev], rax
    add rax, PLANE
    mov [rip+out_dev], rax
    add rax, PLANE
    mov [rip+temp_dev], rax

    xor ebx, ebx
.Llookup:
    lea rsi, [rip+name_offsets]
    mov eax, [rsi+rbx*4]
    lea r13, [rip+names]
    add r13, rax
    lea r14, [rip+kernels]
    lea rdi, [r14+rbx*8]
    mov rsi, [rip+module]
    mov rdx, r13
    cuda cuModuleGetFunction
    mov r12, [r14+rbx*8]
    attribute arch, 6
    cmp dword ptr [rip+arch], 89
    jne .Lbad_kernel
    attribute regs, 4
    attribute shared, 1
    attribute local, 3
    sub rsp, 16
    mov eax, [rip+local]
    mov [rsp], rax
    mov edi, 2
    lea rsi, [rip+kernel_fmt]
    mov rdx, r13
    mov ecx, [rip+arch]
    mov r8d, [rip+regs]
    mov r9d, [rip+shared]
    xor eax, eax
    call dprintf@PLT
    add rsp, 16
    test eax, eax
    js .Lwrite_failure
    cmp dword ptr [rip+direct], 0
    jne .Lparams
    inc ebx
    cmp ebx, 5
    jb .Llookup
.Lparams:
    lea rax, [rip+arg0]
    lea rdx, [rip+params]
    xor ecx, ecx
.Lpointer:
    mov [rdx+rcx*8], rax
    add rax, 8
    inc ecx
    cmp ecx, 4
    jb .Lpointer

    # r15d cases left, r14d opcode, r13d element count.
    lea rsi, [rip+pair]
    mov edx, 4
    call .Lread
    mov r15d, [rip+pair]
    test r15d, r15d
    jz .Lbad_input
    cmp r15d, 20
    ja .Lbad_input
.Lcase:
    lea rsi, [rip+pair]
    mov edx, 8
    call .Lread
    mov r14d, [rip+pair]
    mov r13d, [rip+pair+4]
    test r14d, r14d
    jz .Lbad_input
    cmp r14d, 6
    ja .Lbad_input
    cmp dword ptr [rip+direct], 0
    je .Lcount
    cmp r14d, 1
    jne .Lbad_input
.Lcount:
    test r13d, r13d
    jz .Lbad_input
    cmp r13d, LIMIT
    ja .Lbad_input
    mov r12d, r13d
    cmp r14d, 2
    je .Lpayload
    cmp r14d, 3
    je .Lpayload
    add r12d, r13d
.Lpayload:
    lea rsi, [rip+host]
    lea edx, [r12*4]
    call .Lread
    lea rsi, [rip+host]
    xor ecx, ecx
.Lvalidate:
    mov eax, [rsi+rcx*4]
    add eax, 16
    cmp eax, 31
    ja .Lbad_bound
    inc ecx
    cmp ecx, r12d
    jb .Lvalidate

    mov rdi, [rip+a_dev]
    lea rsi, [rip+host]
    lea edx, [r13*4]
    cuda cuMemcpyHtoD_v2
    or dword ptr [rip+holds], PENDING
    cmp r12d, r13d
    je .Lpoison
    mov rdi, [rip+b_dev]
    lea rsi, [rip+host]
    lea rsi, [rsi+r13*4]
    lea edx, [r13*4]
    cuda cuMemcpyHtoD_v2
.Lpoison:
    mov rdi, [rip+out_dev]
    mov esi, 0xa5a5a5a5
    mov edx, r13d
    cuda cuMemsetD32_v2
    copyq arg0, a_dev
    copyq arg1, b_dev
    copyq arg2, out_dev
    mov [rip+arg3], r13
    cmp r14d, 2
    je .Lreduction
    cmp r14d, 3
    je .Linclusive
    cmp r14d, 4
    je .Lsquare
    cmp r14d, 6
    je .Lsquare

    # The application first adds in place into A. The following scan
    # consumes that complete device result on the same default stream.
    cmp r14d, 5
    jne .Lvector
    copyq arg2, a_dev
.Lvector:
    mov rdi, [rip+vector]
    lea esi, [r13+255]
    shr esi, 8
    call .Llaunch_linear
    cmp r14d, 1
    je .Lcomplete
.Linclusive:
    copyq arg0, a_dev
    copyq arg1, out_dev
    copyq arg2, temp_dev
    mov [rip+arg3], r13
    xor ebx, ebx
.Lscan:
    mov r12d, [rip+arg3]
    add r12d, 255
    shr r12d, 8
    mov rdi, [rip+scan]
    mov esi, r12d
    call .Llaunch_linear
    cmp r12d, 1
    je .Lunwind
    cmp ebx, 48
    jae .Lbad_bound
    # Save dst, prefix and n for the matching offsets pass. Totals and
    # prefix each take groups words. The next level follows these arrays.
    lea rdx, [rip+history]
    add rdx, rbx
    mov rax, [rip+arg1]
    mov [rdx], rax
    mov rax, [rip+arg3]
    mov [rdx+16], rax
    mov rax, [rip+arg2]
    mov [rip+arg0], rax
    lea rax, [rax+r12*4]
    mov [rdx+8], rax
    mov [rip+arg1], rax
    lea rax, [rax+r12*4]
    mov [rip+arg2], rax
    mov [rip+arg3], r12
    add ebx, 24
    jmp .Lscan
.Lunwind:
    test ebx, ebx
    jz .Lcomplete
    sub ebx, 24
    lea rdx, [rip+history]
    add rdx, rbx
    mov rax, [rdx]
    mov [rip+arg0], rax
    mov rax, [rdx+8]
    mov [rip+arg1], rax
    mov rax, [rdx+16]
    mov [rip+arg2], rax
    lea esi, [rax+255]
    shr esi, 8
    mov rdi, [rip+carry]
    call .Llaunch_linear
    jmp .Lunwind

.Lreduction:
    mov r12d, r13d
    xor ebx, ebx
.Lreduce:
    mov [rip+arg2], r12
    add r12d, 255
    shr r12d, 8
    mov rax, [rip+out_dev]
    cmp r12d, 1
    je .Lreduce_ready
    mov rax, [rip+b_dev]
    test ebx, ebx
    cmovnz rax, [rip+temp_dev]
.Lreduce_ready:
    mov [rip+arg1], rax
    mov esi, r12d
    mov rdi, [rip+reduce]
    call .Llaunch_linear
    cmp r12d, 1
    je .Lcomplete
    copyq arg0, arg1
    inc ebx
    cmp ebx, 3
    jb .Lreduce
    jmp .Lbad_bound

.Lsquare:
    mov r12d, 32
    cmp r13d, 1024
    je .Lwidth
    mov r12d, 256
    cmp r13d, 65536
    je .Lwidth
    mov r12d, 1024
    cmp r13d, LIMIT
    jne .Lbad_input
.Lwidth:
    mov [rip+arg3], r12
    shr r12d, 4
    mov ebx, 1
    cmp r14d, 6
    jne .Lmatmul
    mov ebx, 4
.Lmatmul:
    mov rdi, [rip+matrix]
    mov esi, r12d
    mov edx, r12d
    mov r8d, 16
    mov r9d, 16
    call .Llaunch
    dec ebx
    jnz .Lmatmul
.Lcomplete:
    cuda cuCtxSynchronize
    and dword ptr [rip+holds], ~PENDING
    cmp r14d, 2
    jne .Lresult
    mov r13d, 1
.Lresult:
    lea rdi, [rip+host]
    mov rsi, [rip+out_dev]
    lea edx, [r13*4]
    cuda cuMemcpyDtoH_v2
    lea rsi, [rip+host]
    lea edx, [r13*4]
    call .Lwrite
    dec r15d
    jnz .Lcase

.Lcheck_eof:
    xor edi, edi
    lea rsi, [rip+pair]
    mov edx, 1
    xor eax, eax
    syscall
    cmp rax, -4
    je .Lcheck_eof
    test rax, rax
    jnz .Lbad_input
    xor r15d, r15d
    jmp .Lcleanup

# rdi = function, esi = grid X. Matrix calls also set grid Y, block X/Y.
.Llaunch_linear:
    mov edx, 1
    mov r8d, 256
    mov r9d, 1
.Llaunch:
    mov ecx, 1                   # grid Z
    sub rsp, 40
    mov qword ptr [rsp], 1       # block Z
    mov qword ptr [rsp+8], 0     # dynamic shared bytes
    mov qword ptr [rsp+16], 0    # default stream
    lea rax, [rip+params]
    mov [rsp+24], rax
    mov qword ptr [rsp+32], 0    # no extra launch configuration
    cuda cuLaunchKernel
    add rsp, 40
    ret

.Lread:
    xor edi, edi
.Lread_more:
    xor eax, eax
    syscall
    cmp rax, -4
    je .Lread_more
    test rax, rax
    jle .Lbad_input
    add rsi, rax
    sub rdx, rax
    jnz .Lread_more
    ret
.Lwrite:
    mov edi, 1
.Lwrite_more:
    mov eax, 1
    syscall
    cmp rax, -4
    je .Lwrite_more
    test rax, rax
    jle .Lwrite_failure
    add rsi, rax
    sub rdx, rax
    jnz .Lwrite_more
    ret

.Lbad_image:
    lea rdx, [rip+image_msg]
    jmp .Lfailure
.Lbad_arch:
    lea rdx, [rip+arch_msg]
    jmp .Lfailure
.Lheadroom:
    lea rdx, [rip+head_msg]
    jmp .Lfailure
.Lbad_kernel:
    lea rdx, [rip+kernel_msg]
    jmp .Lfailure
.Lbad_input:
    lea rdx, [rip+input_msg]
    jmp .Lfailure
.Lbad_bound:
    lea rdx, [rip+bounds_msg]
    jmp .Lfailure
.Lwrite_failure:
    lea rdx, [rip+output_msg]
    jmp .Lfailure
.Ldriver_failure:
    mov rsp, rbp
    mov edi, eax
    lea rsi, [rip+error_name]
    call cuGetErrorName@PLT
    lea rdx, [rip+cuda_msg]
    test eax, eax
    jnz .Lfailure
    mov rdx, [rip+error_name]
.Lfailure:
    mov rsp, rbp
    mov r15d, 1
    mov edi, 2
    lea rsi, [rip+error_fmt]
    xor eax, eax
    call dprintf@PLT

# Release only successfully acquired resources. Keep the first error even
# if synchronization or a later cleanup call also reports a driver error.
.Lcleanup:
    xor ebx, ebx
    test dword ptr [rip+holds], PENDING
    jz .Lfree
    call cuCtxSynchronize@PLT
    or ebx, eax
.Lfree:
    test dword ptr [rip+holds], ALLOCATED
    jz .Lunload
    mov rdi, [rip+a_dev]
    call cuMemFree_v2@PLT
    or ebx, eax
.Lunload:
    test dword ptr [rip+holds], LOADED
    jz .Lrelease
    mov rdi, [rip+module]
    call cuModuleUnload@PLT
    or ebx, eax
.Lrelease:
    test dword ptr [rip+holds], RETAINED
    jz .Lreleased
    xor edi, edi
    call cuCtxSetCurrent@PLT
    or ebx, eax
    mov edi, [rip+device]
    call cuDevicePrimaryCtxRelease_v2@PLT
    or ebx, eax
.Lreleased:
    test ebx, ebx
    jz .Lexit
    mov r15d, 1
    mov edi, 2
    lea rsi, [rip+error_fmt]
    lea rdx, [rip+release_msg]
    xor eax, eax
    call dprintf@PLT
    jmp .Lexit
.Lusage:
    mov r15d, 64
.Lexit:
    mov edi, r15d
    mov eax, 231
    syscall
    ud2
.size _start, .-_start
.section .note.GNU-stack,"",@progbits
