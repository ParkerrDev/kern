.include "native/task/workers-x86_64.s"
.bss
allow_workers: .quad 0
workers_seen: .quad 0
.text
workers_policy:
    error "E93 worker groups require --io --workers and a group in non-network task main"
workers_signature:
    error "E94 worker must be an earlier task procedure with two i64 parameters and an i64 result"

# workers(bound,job) returns -1 only before any child is created.
# Never retry a partially executed group. Invalid ranges, a failed
# join, a crashed child or an incomplete stream trap after reaping.
t_workers:
    cmp qword ptr [allow_workers],1
    jne workers_policy
    cmp qword ptr [t_main],0
    je workers_policy
    call t_clobber
    mov qword ptr [workers_seen],1
    call next
    want 40
    call t_int
    want 44
    call t_lookup
    mov rbx,rax
    cmp rbx,[symbols_imports]
    jb workers_signature
    cmp qword ptr [rbx+T_KIND],T_PROC
    jne workers_signature
    cmp qword ptr [rbx+F_COUNT],2
    jne workers_signature
    mov rcx,[rbx+T_PARAMS]
    mov rax,[rcx]
    or rax,[rcx+8]
    or rax,[rbx+T_SORT]
    jne workers_signature
    want 41
    cmp r12,T_ORDERED
    jne 3f
    add qword ptr [stack_budget],64
3:  add qword ptr [stack_budget],4224
    cmp qword ptr [stack_budget],1048576
    ja large
    cmp qword ptr [arm_target],0
    jne 1f
    cmp r12,T_ORDERED
    jne 3f
    mov esi,offset tx_ordered
    mov ecx,tx_ordered_job-tx_ordered
    jmp 4f
3:  mov esi,offset tx_workers
    mov ecx,tx_worker_job-tx_workers
4:  call append_code
    jmp 2f
1:  cmp r12,T_ORDERED
    jne 3f
    arm TORDERED
    jmp 2f
3:  arm TWORK
2:  mov rax,[rbx+F_CODE]
    call t_jump
    dual TWORK_OK,0x48,0x83,0xf8,0xff,0x0f,0x8c
    call t_reject
    xor eax,eax
    ret
