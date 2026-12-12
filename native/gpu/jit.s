.intel_syntax noprefix
# Linux AMD64, CUDA Driver API. Standard output is the completed cubin.
.section .rodata
.balign 4
options:
    .long 9, 2, 3, 4, 5, 6, 12  # target, wall time, two log buffers, verbose
input_name: .asciz "kernels.ptx"
timing_fmt: .asciz "kern_jit setup_ns=%lu create_ns=%lu add_ns=%lu complete_ns=%lu wall_ms_bits=%08x\n"
logs_fmt:   .asciz "driver info: %s\ndriver errors: %s\n"
error_fmt:  .asciz "%s\n"
bad_device: .asciz "physical SM89 and at least 192 MiB free required"
bad_image:  .asciz "driver returned an invalid SM89 image"
bad_output: .asciz "JIT output or clock failure"
bad_driver: .asciz "CUDA JIT driver error"
bad_release: .asciz "CUDA JIT cleanup failed"

.data
.balign 16
source:
    .incbin "native/gpu/kernels.ptx"
source_end:
    .byte 0
.if (source_end - source) > 1048576
    .error "oversized PTX input"
.endif
.if (source_end - source) == 0
    .error "missing PTX input"
.endif

.bss
.balign 16
values:       .skip 7 * 8
context:      .skip 8
state:        .skip 8
cubin:        .skip 8
cubin_size:   .skip 8
free_bytes:   .skip 8
total_bytes:  .skip 8
error_name:   .skip 8
driver_time:  .skip 4
gpu:          .skip 4
attr:         .skip 4
.balign 8
stamps:       .skip 5 * 8
info_log:     .skip 8193
error_log:    .skip 8193

.macro driver fn
    call \fn@PLT
    test eax, eax
    jnz .Ldriver_fail
.endm

.macro time_at n
    call .Lclock
    mov [rip+stamps+8*\n], rax
.endm

.text
.globl _start
.type _start, @function
_start:
    mov rbp, rsp
    xor r12d, r12d              # acquired context and linker state bits
    xor r13d, r13d              # final status
    cmp qword ptr [rbp], 1
    jne .Lusage
    mov edi, 13
    mov esi, 1
    call signal@PLT
    cmp rax, -1
    je .Loutput
    mov edi, 25
    mov esi, 1
    call signal@PLT
    cmp rax, -1
    je .Loutput
    lea rdi, [rip+source]
    mov ecx, source_end-source
    xor eax, eax
    repne scasb
    je .Lusage

    lea rax, [rip+values]
    mov qword ptr [rax], 89
    lea rdx, [rip+driver_time]
    mov [rax+8], rdx
    lea rdx, [rip+info_log]
    mov [rax+16], rdx
    mov qword ptr [rax+24], 8192
    lea rdx, [rip+error_log]
    mov [rax+32], rdx
    mov qword ptr [rax+40], 8192
    mov qword ptr [rax+48], 1

    time_at 0
    xor edi, edi
    driver cuInit
    lea rdi, [rip+gpu]
    xor esi, esi
    driver cuDeviceGet
    lea rdi, [rip+attr]
    mov esi, 75
    mov edx, [rip+gpu]
    driver cuDeviceGetAttribute
    cmp dword ptr [rip+attr], 8
    jne .Ldevice
    lea rdi, [rip+attr]
    mov esi, 76
    mov edx, [rip+gpu]
    driver cuDeviceGetAttribute
    cmp dword ptr [rip+attr], 9
    jne .Ldevice
    lea rdi, [rip+context]
    mov esi, [rip+gpu]
    driver cuDevicePrimaryCtxRetain
    or r12d, 1
    mov rdi, [rip+context]
    driver cuCtxSetCurrent
    lea rdi, [rip+free_bytes]
    lea rsi, [rip+total_bytes]
    driver cuMemGetInfo_v2
    cmp qword ptr [rip+free_bytes], 192 * 1024 * 1024
    jb .Ldevice

    time_at 1
    mov edi, 7
    lea rsi, [rip+options]
    lea rdx, [rip+values]
    lea rcx, [rip+state]
    driver cuLinkCreate_v2
    or r12d, 2
    time_at 2
    mov rdi, [rip+state]
    mov esi, 1                   # CU_JIT_INPUT_PTX
    lea rdx, [rip+source]
    mov ecx, source_end-source+1
    lea r8, [rip+input_name]
    xor r9d, r9d
    sub rsp, 16
    mov qword ptr [rsp], 0
    mov qword ptr [rsp+8], 0
    driver cuLinkAddData_v2
    add rsp, 16
    time_at 3
    mov rdi, [rip+state]
    lea rsi, [rip+cubin]
    lea rdx, [rip+cubin_size]
    driver cuLinkComplete
    time_at 4

    # The linker owns this storage. Write the image before cuLinkDestroy.
    mov rsi, [rip+cubin]
    mov rdx, [rip+cubin_size]
    test rsi, rsi
    jz .Limage
    cmp rdx, 64
    jb .Limage
    cmp rdx, 1048576
    ja .Limage
    cmp dword ptr [rsi], 0x464c457f
    jne .Limage
    cmp word ptr [rsi+4], 0x0102
    jne .Limage
    cmp word ptr [rsi+18], 190
    jne .Limage
    cmp byte ptr [rsi+49], 89
    jne .Limage
    mov edi, 1
.Lwrite:
    mov eax, 1
    syscall
    cmp rax, -4
    je .Lwrite
    test rax, rax
    jle .Loutput
    add rsi, rax
    sub rdx, rax
    jnz .Lwrite

    mov edi, 2
    lea rsi, [rip+timing_fmt]
    lea rax, [rip+stamps]
    mov rdx, [rax+8]
    sub rdx, [rax]
    mov rcx, [rax+16]
    sub rcx, [rax+8]
    mov r8, [rax+24]
    sub r8, [rax+16]
    mov r9, [rax+32]
    sub r9, [rax+24]
    sub rsp, 16
    mov eax, [rip+driver_time]
    mov [rsp], rax
    xor eax, eax
    call dprintf@PLT
    add rsp, 16
    test eax, eax
    js .Loutput
    jmp .Llogs

.Lclock:
    sub rsp, 16
    mov eax, 228
    mov edi, 1
    mov rsi, rsp
    syscall
    test rax, rax
    js .Loutput
    imul rax, [rsp], 1000000000
    add rax, [rsp+8]
    add rsp, 16
    ret

.Ldevice:
    lea rdx, [rip+bad_device]
    jmp .Lfailure
.Limage:
    lea rdx, [rip+bad_image]
    jmp .Lfailure
.Loutput:
    lea rdx, [rip+bad_output]
    jmp .Lfailure
.Ldriver_fail:
    mov rsp, rbp
    mov edi, eax
    lea rsi, [rip+error_name]
    call cuGetErrorName@PLT
    lea rdx, [rip+bad_driver]
    test eax, eax
    jnz .Lfailure
    mov rdx, [rip+error_name]
.Lfailure:
    mov rsp, rbp
    mov r13d, 1
    mov edi, 2
    lea rsi, [rip+error_fmt]
    xor eax, eax
    call dprintf@PLT
.Llogs:
    mov edi, 2
    lea rsi, [rip+logs_fmt]
    lea rdx, [rip+info_log]
    lea rcx, [rip+error_log]
    xor eax, eax
    call dprintf@PLT
    test eax, eax
    jns .Lcleanup
    mov r13d, 1
.Lcleanup:
    xor ebx, ebx
    test r12d, 2
    jz .Lrelease
    mov rdi, [rip+state]
    call cuLinkDestroy@PLT
    or ebx, eax
.Lrelease:
    test r12d, 1
    jz .Lexit
    xor edi, edi
    call cuCtxSetCurrent@PLT
    or ebx, eax
    mov edi, [rip+gpu]
    call cuDevicePrimaryCtxRelease_v2@PLT
    or ebx, eax
    test ebx, ebx
    jz .Lexit
    mov r13d, 1
    mov edi, 2
    lea rsi, [rip+error_fmt]
    lea rdx, [rip+bad_release]
    xor eax, eax
    call dprintf@PLT
    jmp .Lexit
.Lusage:
    mov r13d, 64
.Lexit:
    mov edi, r13d
    mov eax, 231
    syscall
    ud2
.size _start, .-_start
.section .note.GNU-stack,"",@progbits
