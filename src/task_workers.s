.include "native/task/workers-x86_64.s"
.include "native/task/pool-x86_64.s"
.bss
pool_seen: .quad 0
allow_workers: .quad 0
workers_seen: .quad 0
group_modes: .quad 0
batch_code: .quad 0
claim_code: .quad 0
.text
claim_policy:
    error "E93 claimpair needs a helper and a pool or sumjobs group with --io --workers"
batch_policy:
    error "E93 writebatch requires --io --workers and exclusively pipepool groups"
pool_capacity:
    error "E75 poll needs a writable buffer of at least 8192 bytes"
pool_policy:
    error "E93 pool needs offer and poll together, sumjobs permits both or neither"
workers_policy:
    error "E93 worker groups require --io --workers and a group in non-network task main"
workers_signature:
    error "E94 worker must be an earlier task procedure with two i64 parameters and an i64 result"

# workers(bound,job) returns -1 only before any child is created.
# Never retry a partially executed group. Invalid ranges, a failed
# join, a crashed child or an incomplete stream trap after reaping.
# Internal mode only. The three-argument ordered form returns a length.
.equ T_CAPTURE,-1
t_workers:
    cmp qword ptr [allow_workers],1
    jne workers_policy
    cmp qword ptr [t_main],0
    je workers_policy
    call t_clobber
    mov qword ptr [workers_seen],1
    mov eax,1
    cmp r12,T_PIPEPOOL
    je 1f
    mov eax,2
1:  or [group_modes],rax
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
    mov r13,[rbx+F_CODE]
    cmp r12,T_ORDERED
    jne 3f
    add qword ptr [stack_budget],64
    cmp qword ptr [tok],44
    jne 3f
    push r13
    call push_result
    call next
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_BUF
    jne task_buffer
    call t_access_write
    call t_buf_args
    pop r13
    mov r12,T_CAPTURE
3:  want 41
    cmp r12,T_SUMJOBS
    jne 7f
    or qword ptr [pool_seen],8
    add qword ptr [stack_budget],32
    call t_sum_adapter
    jmp 8f
7:  cmp r12,T_PIPEPOOL
    je 4f
    cmp r12,T_POOL
    jne 3f
4:  or qword ptr [pool_seen],1
8:  cmp qword ptr [arm_target],0
    jne 5f
    mov esi,offset tx_pool
    mov ecx,tx_pool_end-tx_pool
    cmp qword ptr [claim_code],0
    je 4f
    mov esi,offset tx_key_pool
    mov ecx,tx_key_pool_end-tx_key_pool
4:  call append_code
    jmp 6f
5:  cmp qword ptr [claim_code],0
    je 4f
    arm TKEYPOOL
    jmp 6f
4:  arm TPOOL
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
3:  cmp r12,T_CAPTURE
    jne 3f
    mov esi,offset tx_capture
    mov ecx,tx_capture_job-tx_capture
    jmp 4f
3:  cmp r12,T_PIPEPOOL
    jne 3f
    cmp qword ptr [batch_code],0
    je 5f
    mov esi,offset tx_batchpool
    mov ecx,tx_batchpool_job-tx_batchpool
    jmp 4f
5:  mov esi,offset tx_pipepool
    mov ecx,tx_pipepool_job-tx_pipepool
    jmp 4f
3:  mov esi,offset tx_workers
    mov ecx,tx_worker_job-tx_workers
4:  call append_code
    jmp 2f
1:  cmp r12,T_ORDERED
    jne 3f
    arm TORDERED
    jmp 2f
3:  cmp r12,T_CAPTURE
    jne 3f
    arm TCAPTURE
    jmp 2f
3:  cmp r12,T_PIPEPOOL
    jne 3f
    cmp qword ptr [batch_code],0
    je 5f
    arm TBATCHPOOL
    jmp 2f
5:  arm TPIPEPOOL
    jmp 2f
3:  arm TWORK
2:  mov rax,r13
    call t_jump
    cmp r12,T_SUMJOBS
    jne 7f
    cmp qword ptr [arm_target],0
    jne 8f
    mov esi,offset tx_sum_merge
    mov ecx,tx_sum_end-tx_sum_merge
    call append_code
    jmp 9f
8:  arm TSUM_MERGE
    jmp 9f
7:  cmp r12,T_PIPEPOOL
    je 9f
    cmp r12,T_POOL
    jne 6f
9:  cmp qword ptr [arm_target],0
    jne 4f
    mov esi,offset tx_pool_end
    mov ecx,tx_pool_limit-tx_pool_end
    cmp qword ptr [claim_code],0
    je 3f
    mov esi,offset tx_key_pool_end
    mov ecx,tx_key_pool_limit-tx_key_pool_end
3:  call append_code
    jmp 5f
4:  cmp qword ptr [claim_code],0
    je 3f
    arm TKEYPOOL_END
    jmp 5f
3:  arm TPOOL_END
5:  pop rdi
    call patch
6:  dual TWORK_OK,0x48,0x83,0xf8,0xff,0x0f,0x8c
    call t_reject
    xor eax,eax
    ret

# Reuse the pool's launch gate, exact joins, packet checks and cleanup.
# The main process jumps over this adapter. Every child enters it once
# with the usual (index,width) arguments. Return the adapter PC in r13.
t_sum_adapter:
    dual JMP,0xe9
    call t_hole
    push rax
    mov r13,[code_end]
    # x86 copies index then width before the inner call.
    dual TSUM_ARGS,0xff,0x74,0x24,0x10,0xff,0x74,0x24,0x10
    mov rax,[rbx+F_CODE]
    call t_direct_call
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_sum_save
    mov ecx,tx_sum_merge-tx_sum_save
    call append_code
    jmp 2f
1:  arm TSUM_SAVE
2:  pop rdi
    jmp patch

.pushsection .rodata
tx_sum_save:
    add rsp,16
    test rax,rax
    js 1f
    mov rcx,[rsp+16]
    mov rdi,[r15]
    mov [rdi+1024+rcx*8],rax
    xor eax,eax
    ret
1:  mov eax,2
    ret
tx_sum_merge:
    # Skip failed groups. The fresh shared mapping supplies zeros in
    # unused slots on a partial launch. Never return a truncated sum.
    test rax,rax
    jnz 3f
    mov rdi,[r15]
    mov ecx,16
1:  add rax,[rdi+1016+rcx*8]
    jo 2f
    dec ecx
    jnz 1b
    jmp 3f
2:  mov rax,-2
3:
tx_sum_end:
.popsection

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

# All callbacks precede main. If one can use writebatch, its adapter
# already exists when we emit each group. A use confined to main writes
# serially. Reuse the target's checked write for the entire retry loop.
t_batch_call:
    cmp qword ptr [batch_code],0
    jne 3f
    dual JMP,0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [batch_code],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_batch
    mov ecx,tx_batch_write-tx_batch
    call append_code
    jmp 2f
1:  arm TBATCH
2:  mov rax,[t_io]
    mov edx,[rax+4*(T_WRITE-T_ARGC)]
    add rax,rdx
    call t_jump
    pop rdi
    call patch
3:  mov rax,[batch_code]
    jmp t_call

# All helpers precede main, so a call in a helper selects the extended
# mapping before any group can be emitted. No mapping means a trap.
t_claim_operation:
    mov rax,[claim_code]
    test rax,rax
    jnz t_call
    dual JMP,0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [claim_code],rax
    cmp qword ptr [arm_target],0
    jne 1f
    mov esi,offset tx_claim
    mov ecx,tx_claim_end-tx_claim
    call append_code
    jmp 2f
1:  arm TCLAIM
2:  pop rdi
    call patch
    mov rax,[claim_code]
    jmp t_call
