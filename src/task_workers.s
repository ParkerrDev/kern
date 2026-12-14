.include "native/task/workers-x86_64.s"
.include "native/task/pool-x86_64.s"
.bss
pool_seen: .quad 0
allow_workers: .quad 0
workers_seen: .quad 0
.text
pool_capacity:
    error "E75 poll needs a writable buffer of at least 8192 bytes"
pool_policy:
    error "E93 pool requires offer and poll in the same task"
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
3:  cmp r12,T_POOL
    jne 3f
    or qword ptr [pool_seen],1
    cmp qword ptr [arm_target],0
    jne 5f
    mov esi,offset tx_pool
    mov ecx,tx_pool_end-tx_pool
    call append_code
    jmp 6f
5:  arm TPOOL
6:  call t_hole
    push rax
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
    cmp r12,T_POOL
    jne 6f
    cmp qword ptr [arm_target],0
    jne 4f
    mov esi,offset tx_pool_end
    mov ecx,tx_pool_ops-tx_pool_end
    call append_code
    jmp 5f
4:  arm TPOOL_END
5:  pop rdi
    call patch
6:  dual TWORK_OK,0x48,0x83,0xf8,0xff,0x0f,0x8c
    call t_reject
    xor eax,eax
    ret

# The two operations are emitted at first use behind a jump. Calls use
# ordinary buffer checks, hidden capacity and the standard adapter ABI.
.bss
pool_offer: .quad 0
pool_poll: .quad 0
.text
t_pool_operation:
    push rdi
    cmp qword ptr [pool_offer],0
    jne 3f
    dual JMP,0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [pool_offer],rax
    cmp qword ptr [arm_target],0
    jne 1f
    add rax,tx_pool_poll-tx_pool_ops
    mov [pool_poll],rax
    mov esi,offset tx_pool_ops
    mov ecx,tx_pool_finish-tx_pool_ops
    call append_code
    jmp 2f
1:  arm TOFFER
    mov rax,[code_end]
    mov [pool_poll],rax
    arm TPOLL
2:  pop rdi
    call patch
3:  pop rdi
    mov rax,[pool_offer]
    cmp edi,26
    je t_call
    mov rax,[pool_poll]
    jmp t_call
