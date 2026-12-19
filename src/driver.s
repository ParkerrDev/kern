str synth_cmd, "synth"
str synth_tool, "/synthesis/cli.py"
str check_, "check"
str build_, "build"
str smt_, "smt"
str raw_, "--raw"
str optimize_flag, "--opt"
str io_flag, "--io"
str workers_flag, "--workers"
str net_flag, "--net"
str spawn_flag, "--spawn"
str files_flag, "--files"
str target_, "--target"
str target_arm, "aarch64"
str target_host, "x86_64"
str alone_, "--no-solver"
str output_, "-o"
str laws_, "--laws"
str default_out, "a.out"
str ok, "checked\n"
str warning, "warning: raw code is outside verification\n"
str usage, "metal [--json] check|smt|symbols|build|assumptions|expand FILE [--policy FILE] [--target x86_64|aarch64|wasm32 [--export NAME]... [--batch [--preserve-input]] [--simd|--relaxed-simd]] [--laws FILE [--strict]|--spec FILE] [--order] [--no-solver] [--parallel|--raw|--io [--opt] [--net|--workers]] [--map|--module|--stream [--chunks]] [-o PATH]\nmetal [--json] audit EXECUTABLE\nmetal session [--incremental]\nmetal synth search|profile|evolve|learn|refine|solve|improve|laws|design|shape|mesh|benchmark|encode|decode|replay ...\n"
str tmp_suffix, ".kern-tmp"
.bss
no_solver: .quad 0
laws_calls: .quad 0
output_info: .skip 144
input_info: .skip 144
.text
# Only the explicit synth command enters this path. Pass the original arguments
# after the verb to the installed driver, without a shell or a PATH lookup.
synth_main:
    mov eax,89
    mov edi,offset self
    mov esi,offset solverfile
    mov edx,4096
    syscall
    cmp rax,4096
    jae .Lsynth_failed
1:  dec rax
    js .Lsynth_failed
    cmp byte ptr [solverfile+rax],47
    jne 1b
    lea rdi,[solverfile+rax]
    mov esi,offset synth_tool
2:  lodsb
    stosb
    test al,al
    jnz 2b
    mov edi,offset solverfile
    lea rsi,[rsp+16]
    lea rdx,[rsp+16+r12*8]
    mov eax,59
    syscall
.Lsynth_failed:
    error "E06 unable to run synthesis/cli.py via /usr/bin/env"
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
    mov esi,offset session_cmd
    call streq
    jne .Lnot_session
    cmp r12,2
    je session_main
    cmp r12,3
    jne help
    mov rdi,[rsp+24]
    mov esi,offset incremental_flag
    call streq
    jne help
    mov qword ptr [incremental],1
    jmp session_main
.Lnot_session:
    mov rdi,[rsp+16]
    mov esi,offset synth_cmd
    call streq
    je synth_main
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
    mov esi,offset assumptions_cmd
    call streq
    jne .Lindex_cmd
    mov qword ptr [show_assumptions],1
    jmp 1f
.Lindex_cmd:
    mov rdi,[rsp+16]
    mov esi,offset index_cmd
    call streq
    jne .Lnot_symbols
    call symbols_init
    jmp 1f
.Lnot_symbols:
    mov rdi,[rsp+16]
    mov esi,offset expand_cmd
    call streq
    jne .Lnot_expand
    mov qword ptr [short_show],1
    jmp 1f
.Lnot_expand:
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
    mov esi,offset include_flag
    call streq
    jne .Lnot_include
    cmp qword ptr [include_root],0
    jne help
    cmp r13,r12
    jae help
    mov rax,[rsp+r13*8+8]
    mov [include_root],rax
    inc r13
    jmp .Lopt
.Lnot_include:
    mov rdi,r14
    mov esi,offset batch_flag
    call streq
    jne .Lnot_batch
    inc qword ptr [w_batch]
    cmp qword ptr [w_batch],1
    jne help
    jmp .Lopt
.Lnot_batch:
    mov rdi,r14
    mov esi,offset preserve_input_flag
    call streq
    jne .Lnot_preserve
    inc qword ptr [w_preserve]
    cmp qword ptr [w_preserve],1
    jne help
    jmp .Lopt
.Lnot_preserve:
    mov rdi,r14
    mov esi,offset simd_flag
    call streq
    je .Luse_simd
    mov rdi,r14
    mov esi,offset relaxed_flag
    call streq
    jne .Lnot_simd
    mov qword ptr [w_relaxed],1
.Luse_simd:
    inc qword ptr [w_simd]
    cmp qword ptr [w_simd],1
    jne help
    jmp .Lopt
.Lnot_simd:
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
    mov esi,offset module_flag
    call streq
    jne .Lnot_module
    cmp qword ptr [mode],1
    jne help
    inc qword ptr [module_mode]
    cmp qword ptr [module_mode],1
    jne help
    jmp .Lopt
.Lnot_module:
    mov rdi,r14
    mov esi,offset stream_flag
    call streq
    jne .Lnot_stream
    cmp qword ptr [mode],1
    ja help
    inc qword ptr [stream_mode]
    cmp qword ptr [stream_mode],1
    jne help
    jmp .Lopt
.Lnot_stream:
    mov rdi,r14
    mov esi,offset chunks_flag
    call streq
    jne .Lnot_chunks
    inc qword ptr [w_chunks]
    cmp qword ptr [w_chunks],1
    jne help
    jmp .Lopt
.Lnot_chunks:
    mov rdi,r14
    mov esi,offset optimize_flag
    call streq
    jne .Lnot_optimize
    inc qword ptr [t_opt]
    cmp qword ptr [t_opt],1
    jne help
    jmp .Lopt
.Lnot_optimize:
    mov rdi,r14
    mov esi,offset io_flag
    call streq
    jne .Lnot_io
    mov qword ptr [allow_io],1
    jmp .Lopt
.Lnot_io:
    mov rdi,r14
    mov esi,offset workers_flag
    call streq
    jne .Lnot_workers
    inc qword ptr [allow_workers]
    jmp .Lopt
.Lnot_workers:
    mov rdi,r14
    mov esi,offset spawn_flag
    call streq
    jne .Lnot_spawn
    inc qword ptr [allow_spawn]
    jmp .Lopt
.Lnot_spawn:
    mov rdi,r14
    mov esi,offset files_flag
    call streq
    jne .Lnot_files
    inc qword ptr [allow_files]
    jmp .Lopt
.Lnot_files:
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
    mov esi,offset order_flag
    call streq
    jne .Lnot_order
    inc qword ptr [order_enabled]
    cmp qword ptr [order_enabled],1
    jne help
    jmp .Lopt
.Lnot_order:
    mov rdi,r14
    mov esi,offset strict_opt
    call streq
    jne 4f
    cmp qword ptr [strict_mode],SPEC_MODE
    je .Lopt
    mov qword ptr [strict_mode],1
    jmp .Lopt
4:  cmp r13,r12
    jae help
    mov r15,[rsp+r13*8+8]
    inc r13
    mov rdi,r14
    mov esi,offset w_export_flag
    call streq
    jne .Lnot_export
    mov rax,[w_export_count]
    cmp rax,F_MAX
    jae large
    mov [w_export_names+rax*8],r15
    inc qword ptr [w_export_count]
    jmp .Lopt
.Lnot_export:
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
    mov esi,offset target_wasm
    call streq
    jne .Lnot_wasm
    mov qword ptr [wasm_target],1
    jmp .Lopt
.Lnot_wasm:
    mov rdi,r15
    mov esi,offset target_arm
    call streq
    jne help
.ifdef ENABLE_ARM
    mov qword ptr [arm_target],1
    jmp .Lopt
.else
    error "E63 aarch64 requires make cross and ./metal-cross"
.endif
.Lnot_target:
    mov rdi,r14
    mov esi,offset policy_flag
    call streq
    jne .Lnot_policy
    cmp qword ptr [policy_path],0
    jne help
    cmp qword ptr [show_assumptions],0
    jne help
    mov [policy_path],r15
    jmp .Lopt
.Lnot_policy:
    mov rdi,r14
    mov esi,offset laws_
    call streq
    je .Lset_laws
    mov rdi,r14
    mov esi,offset spec_opt
    call streq
    jne 2f
    mov qword ptr [strict_mode],SPEC_MODE
.Lset_laws:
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
    cmp qword ptr [stream_mode],0
    je 9f
    mov rax,[mode]
    or rax,[wasm_target]
    or rax,[w_chunks]
    jnz 9f
    # Native check can validate a standalone stream without writing it.
    cmp qword ptr [allow_io],1
    jne help
    mov rax,[symbols_base]
    or rax,[show_assumptions]
    jnz help
9:
    call wasm_profile
    cmp qword ptr [module_mode],0
    je .Lprofile
    cmp qword ptr [strict_mode],SPEC_MODE
    jne module_usage
    mov rax,[allow_io]
    or rax,[allow_parallel]
    or rax,[mapping]
    or rax,[session_page]
    jnz module_usage
.Lprofile:
    cmp qword ptr [stream_mode],0
    je 8f
    cmp qword ptr [allow_io],1
    jne stream_policy
    mov rax,[allow_workers]
    or rax,[allow_net]
    or rax,[allow_spawn]
    or rax,[allow_files]
    or rax,[t_opt]
    or rax,[mapping]
    or rax,[session_page]
    jnz stream_policy
8:
    mov rax,[show_assumptions]
    or rax,[policy_path]
    jz 6f
    call premise_profile
6:  cmp qword ptr [mapping],0
    je 7f
    mov rax,[output]
    cat r13,rax,map_suffix
    mov [map_name],r13
7:  mov rdi,[session_solver]
    test rdi,rdi
    jz 7f
    call protect_source
7:
    cmp qword ptr [t_opt],0
    je 1f
    cmp qword ptr [allow_io],1
    jne help
1:  cmp qword ptr [allow_parallel],0
    je .Lshared_flags
    cmp qword ptr [allow_parallel],1
    jne parallel_policy
    cmp qword ptr [allow_io],0
    jne parallel_policy
    cmp qword ptr [allow_raw],0
    jne parallel_policy
.Lshared_flags:
    cmp qword ptr [allow_workers],0
    je 7f
    cmp qword ptr [allow_workers],1
    jne workers_policy
    cmp qword ptr [allow_io],1
    jne workers_policy
    cmp qword ptr [allow_net],0
    jne workers_policy
7:
    cmp qword ptr [allow_spawn],0
    je 7f
    cmp qword ptr [allow_spawn],1
    jne proc_policy
    cmp qword ptr [allow_io],1
    jne proc_policy
    cmp qword ptr [allow_net],0
    jne proc_policy
7:
    cmp qword ptr [allow_files],0
    je 7f
    cmp qword ptr [allow_files],1
    jne files_policy
    cmp qword ptr [allow_io],1
    jne files_policy
    cmp qword ptr [allow_net],0
    jne files_policy
7:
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
    # SMT inspection, order checking and sessions all consume exact
    # bytes. Omit serialization only on the closed no-solver path.
    cmp qword ptr [no_solver],0
    je 1f
    cmp qword ptr [mode],2
    je 1f
    mov rax,[order_enabled]
    or rax,[session_page]
    jnz 1f
    mov qword ptr [omit_transcript],1
1:  call init_native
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
    cmp qword ptr [strict_mode],SPEC_MODE
    je 5f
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
    mov rax,[show_assumptions]
    or rax,[policy_path]
    jz 6f
    call assumptions_manifest
6:  mov rax,[workers_seen]
    cmp rax,[allow_workers]
    jne workers_policy
    mov rax,[spawn_seen]
    cmp rax,[allow_spawn]
    jne proc_policy
    mov rax,[files_seen]
    cmp rax,[allow_files]
    jne files_policy
    mov rax,[parallel_seen]
    cmp rax,[allow_parallel]
    jne parallel_policy
    cmp qword ptr [mode],2
    je .Ldump
    cmp qword ptr [order_enabled],0
    jne .Lfinite_proofs
    # Only try automatic projection when we have the full transcript.
    # An explicit --no-solver keeps its existing transcript-free path.
    cmp byte ptr [word_used],0
    je .Lordinary_proofs
    cmp qword ptr [omit_transcript],0
    jne .Lordinary_proofs
.Lfinite_proofs:
    call order_check
    test eax,eax
    jnz .Ltask_checked
.Lordinary_proofs:
    cmp qword ptr [no_solver],0
    je 3f
    cmp qword ptr [nqueries],0
    je 3f
    mov rax,[queries+Q_LINE]
    mov [here],rax
    mov rax,[queries+Q_FILE]
    mov [filename],rax
    error "E47 unresolved obligation needs the external solver"
3:  cmp qword ptr [session_page],0
    je .Lordinary_verify
    call session_dispatch
    jmp .Ltask_checked
.Lordinary_verify:
    call verify
.Ltask_checked:
    # Check and build share the final encoding limits. A native stream
    # needs the immutable tables, entry and checksum to fit as well.
    cmp qword ptr [mode],0
    jne .Lpublish_checks
    cmp qword ptr [wasm_target],0
    jne .Lcheck_wasm
    cmp qword ptr [stream_mode],0
    je .Lpublish_checks
    mov qword ptr [ghost],0
    call finish_lists
    call task_finish
    jmp .Lpublish_checks
.Lcheck_wasm:
    mov rax,[w_simd]
    or rax,[w_export_count]
    or rax,[stream_mode]
    test rax,rax
    je .Lpublish_checks
    call wasm_finish
.Lpublish_checks:
    cmp qword ptr [show_assumptions],0
    jne assumptions_publish
    cmp qword ptr [symbols_base],0
    jne symbols_publish
    cmp qword ptr [mode],0
    jne .Lbuild
    cmp qword ptr [session_page],0
    jne success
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
    cmp qword ptr [wasm_target],0
    je .Lnative_image
    call wasm_finish
    jmp 2f
.Lnative_image:
    call finish_lists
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
    cmp qword ptr [wasm_target],0
    je 3f
    mov edx,420
3:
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
    cmp qword ptr [include_root],0
    je .Lsingle_source
    cmp qword ptr [laws_only],0
    jne .Lsingle_source
    call include_source
    jmp .Lsource_ready
.Lsingle_source:
    call protect_source
    mov esi,offset source
1:  xor eax,eax
    mov edx,offset source+SOURCE_LIMIT+1
    sub rdx,rsi
    syscall
    test rax,rax
    js io_error
    jz 2f
    add rsi,rax
    cmp rsi,offset source+SOURCE_LIMIT
    ja large
    jmp 1b
2:  mov eax,3
    syscall
.Lsource_ready:
    call short_expand
    mov word ptr [rsi],0
    cmp qword ptr [short_show],0
    je .Lsource_expanded
    mov rdx,rsi
    mov esi,offset source
    sub rdx,rsi
    mov edi,1
    call write_all
    jmp success
.Lsource_expanded:
    call map_input
    cmp qword ptr [session_page],0
    je 3f
    call session_capture
3:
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
    cmp qword ptr [laws_only],0
    je .Ldeclarations
    cmp qword ptr [strict_mode],SPEC_MODE
    je check_spec
.Ldeclarations:
    cmp qword ptr [tok],ID
    jne 3f
    mov esi,offset ty_nat
    call nat_word
    jne 5f
    mov qword ptr [seq_mode],0
    call nat_block
    jmp 4f
5:  mov esi,offset seq_word
    call nat_word
    jne 6f
    mov qword ptr [seq_mode],1
    call nat_block
    jmp 4f
6:
    mov rdi,[lexeme]
    mov esi,offset table_name
    call streq
    jne 8f
    call table_declaration
    jmp 4f
8:  mov rdi,[lexeme]
    mov esi,offset list_name
    call streq
    jne 7f
    call list_declaration
    jmp 4f
7:  mov rdi,[lexeme]
    mov esi,offset query_name
    call streq
    jne 9f
    call query_declaration
    jmp 4f
9:  .irp form,icon,solid,path
        mov rdi,[lexeme]
        mov esi,offset geo_\form\()_name
        call streq
        jne 1f
        call geo_\form
        jmp 4f
1:
    .endr
    mov rdi,[lexeme]
    mov esi,offset task_name
    call streq
    je task_parse
    mov rdi,[lexeme]
    mov esi,offset layout_name
    call streq
    jne 3f
    call layout_decl
    jmp 4f
3:  call declaration
4:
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

.include "src/include.s"
