# One private compiler session over pipes. The parent never parses a source
# or executes a generated program. Fork a fresh compiler for each frame.
# A single solver batch can survive between successful children.
str session_cmd, "session"
str session_null, "/dev/null"
.section .rodata
s_reply:   .asciz "{\"status\":0,\"proof\":\""
s_failed:  .asciz "{\"status\":1,\"proof\":\"rejected\",\"queries\":0}\n"
s_queries: .asciz "\",\"queries\":"
s_noproof: .asciz "none"
s_recheck: .asciz "fresh"
s_miss:    .asciz "miss"
s_hit:     .asciz "hit"
s_partial: .asciz "partial"
s_reused:  .asciz ",\"reused\":"
.balign 8
s_results: .quad s_noproof,s_recheck,s_miss,s_hit,s_partial

# Derive capacity and serialization from one ordered set of fields.
.macro profile_words write
    .irp field,arm_target,wasm_target,w_batch,w_preserve,w_simd,w_relaxed,strict_mode,allow_parallel,allow_raw,allow_io,allow_net,allow_workers,allow_spawn,allow_files,no_solver,order_enabled,t_opt,nqueries
        .if \write
            mov rax,[\field]
            stosq
        .else
            .set KEY_FLAGS,KEY_FLAGS+1
        .endif
    .endr
.endm
.set KEY_FLAGS,1                # policy presence precedes the fields
profile_words 0
.equ KEY_HEADER,8*(KEY_FLAGS+2)
.equ SOURCE_KEY,2*(SOURCE_LIMIT+8)
.equ KEY_MAX,SOURCE_KEY+SCRIPT_LIMIT+Q_LIMIT*32+KEY_HEADER
.equ C_LENGTH,0
.equ C_INVERSE,8
.equ C_RESULT,16
.equ C_QUERIES,24
.equ C_FIRST,32
.equ C_SECOND,C_FIRST+KEY_MAX
.equ C_REUSED,C_SECOND+KEY_MAX
.equ CACHE_SIZE,C_REUSED+8
.if CACHE_SIZE > 0x7fffffff
    .error "session storage exceeds signed displacement range"
.endif
.bss
.balign 8
session_page: .quad 0
session_key: .quad 0
session_end: .quad 0
session_solver: .quad 0
session_stat: .skip 144
session_now: .skip 144
session_magic: .quad 0
session_wait: .quad 0
session_bytes: .quad 0
session_frame: .skip 65536
.text

# Frames are LE32 length followed by two to 64 NUL-terminated argv
# strings. EOF is valid only before a new length. Never interpret shell text.
session_main:
    mov qword ptr [json_mode],1
    mov esi,CACHE_SIZE
    mov r10d,33                    # MAP_SHARED | MAP_ANONYMOUS
    call session_alloc
    mov [session_page],rax
    mov esi,KEY_MAX
    mov r10d,34                    # MAP_PRIVATE | MAP_ANONYMOUS
    call session_alloc
    mov [session_key],rax
    cmp qword ptr [incremental],0
    je 1f
    add rax,8*KEY_FLAGS
1:  mov [session_end],rax
    call session_pin
.Lsession_next:
    mov esi,offset session_bytes
    mov edx,4
    call session_read
    mov rdx,[session_bytes]
    test rdx,rdx
    jz session_protocol
    cmp rdx,65536
    ja session_protocol
    mov esi,offset session_frame
    call session_read
    cmp byte ptr [rsi-1],0
    jne session_protocol
    mov rbx,[session_page]
    mov qword ptr [rbx+C_RESULT],0
    mov qword ptr [rbx+C_QUERIES],0
    mov qword ptr [rbx+C_REUSED],0
    mov eax,57
    syscall
    test rax,rax
    js io_error
    jz session_child
    mov rdi,rax
    mov eax,61
    mov esi,offset session_wait
    xor edx,edx
    xor r10d,r10d
    syscall
    test rax,rax
    js io_error
    cmp dword ptr [session_wait],0
    jne .Lsession_reject
    mov rax,[rbx+C_RESULT]
    mov rdx,[incremental]
    add rdx,3
    cmp rax,rdx
    ja .Lsession_reject
    mov r12,[s_results+rax*8]
    mov rdi,[rbx+C_QUERIES]
    call decimal
    mov r8,rdi
    mov edi,offset arena
    parts s_reply,r12,s_queries,r8
    cmp qword ptr [incremental],0
    je 1f
    push rdi
    mov rdi,[rbx+C_REUSED]
    call decimal
    mov r8,rdi
    pop rdi
    parts s_reused,r8
1:  parts json_end
    mov edi,offset arena
    call session_write
    jmp .Lsession_next
.Lsession_reject:
    # A stopped, signalled or failing child never leaves a reusable entry.
    mov qword ptr [rbx+C_LENGTH],0
    mov qword ptr [rbx+C_INVERSE],0
    mov edi,offset s_failed
    call session_write
    jmp .Lsession_next

session_write:
    mov rsi,rdi
    xor edx,edx
1:  cmp byte ptr [rsi+rdx],0
    je 2f
    inc rdx
    jmp 1b
2:  mov edi,1
    jmp write_all

session_alloc:
    mov eax,9
    xor edi,edi
    mov edx,3
    mov r8,-1
    xor r9d,r9d
    syscall
    cmp rax,-4095
    jae io_error
    ret

session_read:
    xor edi,edi
1:  xor eax,eax
    syscall
    cmp rax,-4
    je 1b
    test rax,rax
    js io_error
    jz 2f
    add rsi,rax
    sub rdx,rax
    jnz 1b
    ret
2:  cmp rsi,offset session_bytes
    je success
session_protocol:
    error "E00 invalid compiler session frame"

session_child:
    # The request channel must not become a source, policy or solver input.
    mov eax,2
    mov edi,offset session_null
    xor esi,esi
    xor edx,edx
    syscall
    cmp rax,3
    jl io_error
    mov rdi,rax
    mov eax,33
    syscall
    test rax,rax
    js io_error
    mov eax,3
    syscall
    sub rsp,544
    mov r12d,1
    mov edi,offset session_frame
    mov rcx,[session_bytes]
    xor eax,eax
1:  cmp r12,65
    jae help
    inc r12
    mov [rsp+r12*8],rdi
    repne scasb
    test rcx,rcx
    jnz 1b
    mov rdi,[rsp+16]
    mov esi,offset check_
    call streq
    je .Largc
    mov rdi,[rsp+16]
    mov esi,offset build_
    call streq
    je .Largc
    jmp help

# Use a trusted installed ELF provider only. Pin the open inode under
# a Linux read lease. If unavailable, never accept or create a memo.
# A lease break requests SIGIO and GETLEASE ceases to report a read lease.
session_pin:
    call solver_path
    mov eax,2
    mov edi,offset solverfile
    mov esi,0x80900                # O_CLOEXEC | O_NONBLOCK | O_NOCTTY
    xor edx,edx
    syscall
    cmp rax,3
    jl .Lpin_done
    mov r12,rax
    mov rdi,rax
    mov eax,5
    mov esi,offset session_stat
    syscall
    test rax,rax
    js .Lpin_close
    mov eax,[session_stat+24]
    and eax,0xf000
    cmp eax,0x8000
    jne .Lpin_close
    mov eax,72                    # fcntl F_SETLEASE F_RDLCK
    mov esi,1024
    xor edx,edx
    syscall
    test rax,rax
    jnz .Lpin_close
    mov eax,17                    # pread, leave descriptor offset unchanged
    mov esi,offset session_magic
    mov edx,4
    xor r10d,r10d
    syscall
    cmp rax,4
    jne .Lpin_close
    cmp dword ptr [session_magic],0x464c457f
    jne .Lpin_close
    mov [session_solver],r12
    ret
.Lpin_close:
    mov eax,3
    mov rdi,r12
    syscall
.Lpin_done:
    ret

# Reject provider replacement or loss of the lease, even on a hit.
# Exclude atime. The compiler and dynamic dependencies are trusted for
# the lifetime of the session. All other session state is discarded on exit.
session_provider:
    # Invocation via --policy, source or output never selects a solver.
    mov eax,4
    mov edi,offset solverfile
    mov esi,offset session_now
    syscall
    test rax,rax
    js solver_error
    mov esi,offset session_stat
    mov edi,offset session_now
    mov ecx,9                     # dev through block count
    repe cmpsq
    jne solver_error
    add rsi,16
    add rdi,16
    mov ecx,4                     # mtime and ctime, including nanoseconds
    repe cmpsq
    jne solver_error
    mov eax,72
    mov rdi,[session_solver]
    mov esi,1025                  # F_GETLEASE
    syscall
    test rax,rax
    jne solver_error
    ret

# Execute the very descriptor whose lease was checked. Never fall back
# to another provider on this path.
session_solve:
    mov eax,322                   # execveat
    mov rdi,[session_solver]
    mov esi,offset empty
    mov edx,offset solver_args
    xor r10d,r10d
    mov r8d,4096                  # AT_EMPTY_PATH
    syscall
    jmp bad_exit

# Capture exact read bytes before loading any separate laws file.
# rsi is the source end, preserved for normal parsing.
session_capture:
    cmp qword ptr [incremental],0
    je 1f
    ret
1:  push rsi
    mov rax,rsi
    sub rax,offset source
    mov rcx,rax
    mov rdi,[session_end]
    lea rdx,[rdi+rax+8]
    sub rdx,[session_key]
    cmp rdx,SOURCE_KEY
    ja large
    stosq
    mov esi,offset source
    rep movsb
    mov [session_end],rdi
    pop rsi
    ret

# Key serialization uses only fixed-size words and length-prefixed bytes.
# Filenames, mode (check/build), and output paths do not affect proof.
session_context:
    mov rdi,[session_end]
    mov rdx,[nqueries]
    cmp rdx,Q_LIMIT
    ja large
    shl rdx,5
    add rdx,[script_end]
    sub rdx,offset script
    lea rdx,[rdi+rdx+KEY_HEADER]
    sub rdx,[session_key]
    cmp rdx,KEY_MAX
    ja large
    xor eax,eax
    cmp qword ptr [lawsfile],0
    jne 1f
    stosq                         # no second unit
1:  cmp qword ptr [policy_path],0
    setne al
    stosq                         # manifest verified afresh before lookup
    profile_words 1
    mov rax,[script_end]
    sub rax,offset script
    stosq
    mov rcx,rax
    mov esi,offset script
    rep movsb
    mov rcx,[nqueries]
    mov esi,offset queries
1:  mov rax,[rsi]                 # diagnostic identity
    stosq
    mov rax,[rsi+Q_LINE]               # line number
    stosq
    mov rax,[rsi+Q_POLARITY]              # expected polarity
    stosq
    mov rax,[rsi+Q_PREFIX]              # script prefix through the check
    sub rax,offset script
    stosq
    add rsi,Q_SIZE
    dec rcx
    jnz 1b
    sub rdi,[session_key]
    cmp rdi,KEY_MAX
    ja large
    mov r13,rdi
    ret

# One serialized worker at a time. Only a successful call to verify
# populates the two independent copies. The parent clears both lengths
# if compilation or publication later fails. No cache data is importable.
session_verify:
    cmp qword ptr [nqueries],0
    je verify
    save
    mov rbx,[session_page]
    mov rax,[nqueries]
    mov [rbx+C_QUERIES],rax
    mov qword ptr [rbx+C_RESULT],1
    cmp qword ptr [session_solver],0
    je .Lsession_fresh
    call session_provider
    call session_context
    cmp [rbx+C_LENGTH],r13
    jne .Lsession_miss
    mov rax,r13
    not rax
    cmp [rbx+C_INVERSE],rax
    jne .Lsession_miss
    .irp slot,C_FIRST,C_SECOND
        lea rdi,[rbx+\slot]
        mov rsi,[session_key]
        mov rcx,r13
        repe cmpsb
        jne .Lsession_miss
    .endr
    call session_provider
    mov qword ptr [rbx+C_RESULT],3
    done
.Lsession_miss:
    mov qword ptr [rbx+C_LENGTH],0
    push rbx
    push r13
    call verify
    pop r13
    pop rbx
    call session_provider
    .irp slot,C_FIRST,C_SECOND
        lea rdi,[rbx+\slot]
        mov rsi,[session_key]
        mov rcx,r13
        rep movsb
    .endr
    mov rax,r13
    not rax
    mov [rbx+C_INVERSE],rax
    mov [rbx+C_LENGTH],r13
    mov qword ptr [rbx+C_RESULT],2
    done
.Lsession_fresh:
    call verify
    done

.include "src/incremental.s"
