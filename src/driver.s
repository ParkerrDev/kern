str check_, "check"
str build_, "build"
str smt_, "smt"
str raw_, "--raw"
str io_flag, "--io"
str net_flag, "--net"
str target_, "--target"
str target_arm, "aarch64"
str target_host, "x86_64"
str alone_, "--no-solver"
str output_, "-o"
str laws_, "--laws"
str default_out, "a.out"
str ok, "checked\n"
str warning, "warning: raw code is outside verification\n"
str usage, "kern [--json] check|smt|symbols|build FILE [--target x86_64|aarch64] [--laws FILE] [--strict] [--no-solver] [--parallel|--raw|--io [--net]] [--map] [-o PATH]\nkern [--json] audit EXECUTABLE\n"
str tmp_suffix, ".kern-tmp"
.bss
no_solver: .quad 0
laws_calls: .quad 0
output_info: .skip 144
input_info: .skip 144
.text
_start:
    mov qword ptr [here],1
    mov qword ptr [heap],offset arena
    mov qword ptr [script_end],offset script
    mov qword ptr [current],offset funcs
    mov qword ptr [output],offset default_out
    mov r12,[rsp]
    cmp r12,2
    jb help
    mov rdi,[rsp+16]
    mov esi,offset json_flag
    call streq
    jne .Largc
    mov qword ptr [json_mode],1
    add rsp,8
    dec r12
.Largc:
    cmp r12,3
    jb help
    jne .Lcommand
    mov rdi,[rsp+16]
    mov esi,offset audit_verb
    call streq
    jne .Lcommand
    mov rax,[rsp+24]
    mov [filename],rax
    jmp audit_image
.Lcommand:
    mov rdi,[rsp+16]
    mov esi,offset index_cmd
    call streq
    jne .Lnot_symbols
    call symbols_init
    jmp 1f
.Lnot_symbols:
    mov rdi,[rsp+16]
    mov esi,offset check_
    call streq
    je 1f
    inc qword ptr [mode]
    mov rdi,[rsp+16]
    mov esi,offset build_
    call streq
    je 1f
    inc qword ptr [mode]
    mov rdi,[rsp+16]
    mov esi,offset smt_
    call streq
    jne help
1:  mov rax,[rsp+24]
    mov [filename],rax
    mov r13d,3
.Lopt:
    cmp r13,r12
    jae .Lcompile
    mov r14,[rsp+r13*8+8]
    inc r13
    mov rdi,r14
    mov esi,offset json_flag
    call streq
    jne .Lnot_json
    mov qword ptr [json_mode],1
    jmp .Lopt
.Lnot_json:
    mov rdi,r14
    mov esi,offset map_flag
    call streq
    jne .Lnot_map
    cmp qword ptr [mode],1
    jne help
    inc qword ptr [mapping]
    cmp qword ptr [mapping],1
    jne help
    jmp .Lopt
.Lnot_map:
    mov rdi,r14
    mov esi,offset io_flag
    call streq
    jne .Lnot_io
    mov qword ptr [allow_io],1
    jmp .Lopt
.Lnot_io:
    mov rdi,r14
    mov esi,offset net_flag
    call streq
    jne .Lnot_net
    mov qword ptr [allow_net],1
    jmp .Lopt
.Lnot_net:
    mov rdi,r14
    mov esi,offset parallel_flag
    call streq
    jne .Lnot_parallel
    inc qword ptr [allow_parallel]
    jmp .Lopt
.Lnot_parallel:
    mov rdi,r14
    mov esi,offset raw_
    call streq
    jne 1f
    mov qword ptr [allow_raw],1
    jmp .Lopt
1:  mov rdi,r14
    mov esi,offset alone_
    call streq
    jne 3f
    mov qword ptr [no_solver],1
    jmp .Lopt
3:  mov rdi,r14
    mov esi,offset strict_opt
    call streq
    jne 4f
    mov qword ptr [strict_mode],1
    jmp .Lopt
4:  cmp r13,r12
    jae help
    mov r15,[rsp+r13*8+8]
    inc r13
    mov rdi,r14
    mov esi,offset target_
    call streq
    jne .Lnot_target
    inc qword ptr [target_seen]
    cmp qword ptr [target_seen],1
    jne help
    mov rdi,r15
    mov esi,offset target_host
    call streq
    je .Lopt
    mov rdi,r15
    mov esi,offset target_arm
    call streq
    jne help
.ifdef ENABLE_ARM
    mov qword ptr [arm_target],1
    jmp .Lopt
.else
    error "E63 aarch64 requires make cross and ./kern-cross"
.endif
.Lnot_target:
    mov rdi,r14
    mov esi,offset laws_
    call streq
    jne 2f
    cmp qword ptr [lawsfile],0
    jne help
    mov [lawsfile],r15
    jmp .Lopt
2:  mov rdi,r14
    mov esi,offset output_
    call streq
    jne help
    cmp qword ptr [mode],1
    jne help
    mov [output],r15
    jmp .Lopt
help:
    cmp qword ptr [json_mode],0
    je 1f
    error "E00 invalid command, option or argument count"
1:
    mov edi,offset usage
    call say
    jmp bad_exit
.Lcompile:
    cmp qword ptr [mapping],0
    je 7f
    mov rax,[output]
    cat r13,rax,map_suffix
    mov [map_name],r13
7:
    cmp qword ptr [allow_parallel],0
    je .Lshared_flags
    cmp qword ptr [allow_parallel],1
    jne parallel_policy
    cmp qword ptr [allow_io],0
    jne parallel_policy
    cmp qword ptr [allow_raw],0
    jne parallel_policy
.Lshared_flags:
    cmp qword ptr [allow_net],0
    je 6f
    cmp qword ptr [allow_io],1
    jne task_policy
6:
    cmp qword ptr [strict_mode],0
    je 5f
    cmp qword ptr [allow_raw],0
    jne strict_usage
    cmp qword ptr [lawsfile],0
    je strict_usage
5:
    call init_native
    smt preamble
    call compile_file
    cmp qword ptr [task_mode],0
    jne .Lobligations
    cmp qword ptr [allow_io],0
    jne task_policy
    mov rax,[lawsfile]
    test rax,rax
    jz 1f
    mov [filename],rax
    mov qword ptr [laws_only],1
    cmp qword ptr [strict_mode],0
    je 5f
    call declare_alternative
5:
    call compile_file
    cmp qword ptr [laws_calls],0
    jne 1f
    error "E46 separate laws must reference a program function"
1:  cmp qword ptr [has_raw],0
    je 2f
    mov edi,offset warning
    cmp qword ptr [json_mode],0
    je 5f
    mov edi,offset json_raw
5:
    call say
2:
.Lobligations:
    mov rax,[parallel_seen]
    cmp rax,[allow_parallel]
    jne parallel_policy
    cmp qword ptr [mode],2
    je .Ldump
    cmp qword ptr [no_solver],0
    je 3f
    cmp qword ptr [nqueries],0
    je 3f
    mov rax,[queries+8]
    mov [here],rax
    mov rax,[queries+16]
    mov [filename],rax
    error "E47 unresolved obligation needs the external solver"
3:
    call verify
.Ltask_checked:
    cmp qword ptr [symbols_base],0
    jne symbols_publish
    cmp qword ptr [mode],0
    jne .Lbuild
    mov edi,offset ok
    cmp qword ptr [json_mode],0
    je 1f
    mov edi,offset json_check
1:
    call say
    jmp success
.Ldump:
    mov edi,1
    mov esi,offset script
    mov rdx,[script_end]
    sub rdx,rsi
    call write_all
    jmp success
.Lbuild:
    call map_end
    mov qword ptr [ghost],0
    cmp qword ptr [task_mode],0
    jne 1f
    call finish_native
    jmp 2f
1:  call task_finish
2:
    call map_publish
    mov r12,[output]
    cat r13,r12,tmp_suffix
    mov eax,2
    mov rdi,r13
    mov esi,193
    mov edx,493
    syscall
    test rax,rax
    js io_error
    mov rdi,rax
    mov esi,offset image
    mov rdx,[code_end]
    sub rdx,rsi
    call write_all
    mov eax,3
    syscall
    test rax,rax
    js io_error
    mov eax,82
    mov rdi,r13
    mov rsi,r12
    syscall
    test rax,rax
    js io_error
    jmp success
io_error:
    error "E06 unable to read source or publish executable"
compile_file:
    mov qword ptr [line],1
    mov qword ptr [here],1
    mov eax,2
    mov rdi,[filename]
    xor esi,esi
    xor edx,edx
    syscall
    test rax,rax
    js io_error
    mov rdi,rax
    call protect_source
    mov esi,offset source
1:  xor eax,eax
    mov edx,offset source+1048577
    sub rdx,rsi
    syscall
    test rax,rax
    js io_error
    jz 2f
    add rsi,rax
    cmp rsi,offset source+1048576
    ja large
    jmp 1b
2:  mov eax,3
    syscall
    mov word ptr [rsi],0
    call map_input
    mov rcx,rsi
    mov edi,offset source
    sub rcx,rdi
    jz bad_decl
    xor eax,eax
    repne scasb
    je bad_decl
    mov qword ptr [cursor],offset source
    call next
    cmp qword ptr [tok],0
    je bad_decl
.Ldeclarations:
    cmp qword ptr [tok],ID
    jne 3f
    mov rdi,[lexeme]
    mov esi,offset task_name
    call streq
    je task_parse
3:  call declaration
    cmp qword ptr [tok],0
    jne .Ldeclarations
    ret

# Compare the open source's device and inode with an existing output.
protect_source:
    cmp qword ptr [mode],1
    jne 2f
    push rdi
    mov eax,5
    mov esi,offset input_info
    syscall
    test rax,rax
    js io_error
    mov rdi,[output]
    call check_input_path
    cmp qword ptr [mapping],0
    je 1f
    mov rdi,[map_name]
    call check_input_path
1:  pop rdi
2:  ret
check_input_path:
    mov eax,4
    mov esi,offset output_info
    syscall
    cmp rax,-2
    je 2f
    test rax,rax
    js io_error
    mov rax,[input_info]
    cmp rax,[output_info]
    jne 2f
    mov rax,[input_info+8]
    cmp rax,[output_info+8]
    jne 2f
    error "E07 output would overwrite source"
2:  ret
