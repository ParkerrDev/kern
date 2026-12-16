# Functions are checked in declaration order. A definition becomes visible
# only after its body and contracts have been elaborated.
.equ F_COUNT,8
.equ F_CODE,16
.equ F_KIND,24
.equ LIST_READ,300
.equ LIST_COUNT,301
.equ TABLE_KIND,302
.equ DRAWING_KIND,303
.equ F_RAW,32
.equ F_RET,40
.equ F_REQ,48
.equ F_ARGS,56
.equ F_SIG,64
.equ F_ENS,72
.equ F_ABSTRACT,80
# After export, a non-entry function reuses three released term slots.
# Store the values, never pointers into the recycled declaration heap.
.equ F_RESULT_TAG,F_ARGS
.equ F_RESULT_LO,F_SIG
.equ F_RESULT_HI,F_ENS
.equ F_NARROW,88
.equ PARAM_RANGES,1
.equ PARAM_SOLVER,2
.equ F_FACTS,96
.equ F_NAMES,104
.equ F_AXIOM,112
.equ F_DIRECT,120
.equ F_CLOSURE,128
# Named assumptions and strict external laws are mutually exclusive.
.equ F_USES_MAIN,F_CLOSURE
.equ F_NAT,136
.equ F_LEFT,144
.equ F_RIGHT,152
.equ F_NEXT,160
.equ F_CALLED,168                 # referenced by an earlier checked runtime call
.equ F_INDEX,176
.equ F_TYPES,F_INDEX+IDX_SIZE
.equ F_BOUND,F_TYPES+32*8
.equ F_MAX,131072
.equ F_STORAGE,32*1024*1024
.equ F_REG,F_RIGHT                 # private entry for ordinary functions only
.equ F_STACK,F_LEFT                # only proof declarations use F_LEFT
.bss
f_root: .quad 0
f_count: .quad 0
# Check both descriptor count and space for the widest signature.
funcs: .skip F_STORAGE
decl_heap: .quad 0
stack_before: .quad 0
earlier_peak: .quad 0
last_callee: .quad 0
last_value: .quad 0
last_end: .quad 0
last_call: .quad 0
current: .quad 0
entry: .quad 0
raw_fn: .quad 0
unique: .quad 0
laws_only: .quad 0
summarize: .quad 0
.text
str main_name, "v_main"
str out_name, "v_out"
str ty_int, "v_int"
str ty_i64, "v_i64"
str ty_bool, "v_bool"
str ty_u8, "v_u8"
str ty_i32, "v_i32"
str ty_nat, "v_nat"
str declare_, "(declare-const "
str define_, "(define-fun "
str declare_fn, "(declare-fun "
# Only top-level nonrecursive definitions have this frame. Capture the
# name and body boundaries at emission. Never infer them by parsing SMT.
.macro export_term prefix, signature:vararg
    cmp qword ptr [omit_transcript],0
    jne .Lno_export\@
    mov rdi,[script_end]
    parts define_
    mov r11,rdi
    parts \prefix,r13,op_space,r8,\signature,space
    mov r10,rdi
    parts r9,end1
    mov [script_end],rdi
    cmp qword ptr [incremental],0
    je .Lno_export\@
    push r8
    call scope_definition
    pop r8
.Lno_export\@:
.endm

str fn_, "F"
str pred_, "P"
str post_, "E"
str facts_, "G"
str start_facts, "(G"
str start_fn, "(F"
str start_pred, "(P"
str start_post, "(E"
str sort_bool, " Bool "
str arg_out, "(v_out Int)"
str op_space, " ("
str end_space, ") "
str opaque_, "raw_"
str range8, "(and (<= 0 "
str hi8, ") (<= "
str end8, " 255))"
str range32, "(and (<= (- 2147483648) "
str end32, " 2147483647))"
str nat_, "(<= 0 "
str both_, "(and "
raw_error:
    error "E62 use .checked in a function body or raw fn with --raw for unchecked code"
declaration_room:
    cmp qword ptr [f_count],F_MAX
    jae large
    cmp rbx,offset funcs+F_STORAGE-F_BOUND
    ja large
    ret

# A declaration may retain types, its name, proof flags and exported
# solver text. The strict challenge also reads main's parameter list.
# Release local terms only after their symbol rows have been captured.
release_terms:
    mov qword ptr [difference_bytes],0
    cmp rbx,[entry]
    je 4f
    mov qword ptr [rbx+F_ARGS],0
    mov qword ptr [rbx+F_NAMES],0
    mov qword ptr [rbx+F_SIG],0
    mov qword ptr [rbx+F_ENS],0
    # R14 is the completed body for ordinary functions only. Never
    # publish an abstract fold, raw return or pending remainder scan.
    cmp qword ptr [rbx+F_KIND],FN
    jne .Lreleased
    mov rax,[rbx+F_RAW]
    or rax,[rbx+F_RET]
    or rax,[rbx+F_ABSTRACT]
    jnz .Lreleased
    ordinary_range r14,eax
    jne .Lreleased
    mov rax,[r14+KNOWN]
    mov [rbx+F_RESULT_TAG],rax
    mov rax,[r14+LO]
    mov [rbx+F_RESULT_LO],rax
    mov rax,[r14+HI]
    mov [rbx+F_RESULT_HI],rax
.Lreleased:
    cmp qword ptr [rbx+F_REQ],offset s_true
    je 1f
    mov qword ptr [rbx+F_REQ],offset empty
1:  cmp qword ptr [rbx+F_FACTS],0
    je 2f
    mov qword ptr [rbx+F_FACTS],offset empty
2:  mov rdi,[decl_heap]
    # A contextual declaration keyword can already be the lookahead.
    # Copy toward lower addresses, including its editor coordinates.
    cmp qword ptr [tok],ID
    jne 3f
    mov rsi,[lexeme]
    cmp qword ptr [symbols_base],0
    je 1f
    sub rsi,16
    movsq
    movsq
1:  mov [lexeme],rdi
1:  lodsb
    stosb
    test al,al
    jnz 1b
3:  mov [heap],rdi
4:  ret

# Every published record contains all fields written during elaboration.
publish_function:
    mov [rbx+F_NEXT],rax
    splice_name rbx,F_INDEX,IDX_NEW
    mov [current],rax
    inc qword ptr [f_count]
    ret
find_function:
    mov esi,offset f_root
    jmp name_find
opaque:
    inc qword ptr [unique]
    mov rdi,[unique]
    call decimal
    mov r8,rdi
    cat rax,opaque_,r8
    smt declare_,rax,space,s_int,end1,assert_,s_fits,rax,end2
    jmp integer

# Result is a type tag. Refinements are checked at the function boundary.
read_type:
    xor eax,eax
    cmp qword ptr [tok],58
    jne 1f
    call next
    call name
    mov r8,rax
    call primitive_type
    test rax,rax
    jns 1f
    mov rdi,r8
    call find_enum
    test rax,rax
    jnz 1f
    error "E21 unknown type"
1:  ret
primitive_type:
    .irp ty,i64,bool,int,u8,i32,nat
        mov rdi,r8
        mov esi,offset ty_\ty
        call streq
        je .Lt_\ty
    .endr
    mov rax,-1
    ret
.Lt_i64: xor eax,eax
1:  ret
.Lt_bool: mov eax,1
    ret
.Lt_int: mov eax,2
    ret
.Lt_u8: mov eax,3
    ret
.Lt_i32: mov eax,4
    ret
.Lt_nat: mov eax,5
    ret
# Refined integer parameters have the scalar integer sort. Named types
# retain descriptor identity at every call, including mathematical calls.
parameter_sort:
    xor edx,edx
    cmp r8,1
    sete dl
    cmp r8,ENUM_BASE
    cmovae rdx,r8
    ret
sort_name:
    cmp eax,1
    mov eax,offset s_int
    jne 1f
    mov eax,offset s_bool
1:  ret

parameters:
    save
    mov rbx,[current]
    mov qword ptr [rbx+F_ARGS],offset empty
    mov qword ptr [rbx+F_NAMES],offset empty
    mov qword ptr [rbx+F_SIG],offset empty
    mov qword ptr [rbx+F_REQ],offset s_true
    want 40
    cmp qword ptr [tok],41
    je .Lparams_end
.Lparam:
    call name
    mov r12,rax
    mov rdi,rax
    mov esi,offset out_name
    call streq
    je shadow
    call read_type
    mov r13,rax
    cmp qword ptr [rbx+F_KIND],FN
    jne 1f
    cmp eax,2
    je ghost_error
    cmp eax,5
    je ghost_error
1:  mov rcx,[rbx+F_COUNT]
    cmp rcx,32
    jae large
    mov [rbx+F_TYPES+rcx*8],rax
    inc qword ptr [rbx+F_COUNT]
    call sort_name
    mov r8,[rbx+F_ARGS]
    cat r8,r8,sopen,r12,space,rax,shut
    mov [rbx+F_ARGS],r8
    mov r8,[rbx+F_NAMES]
    cat r8,r8,space,r12
    mov [rbx+F_NAMES],r8
    mov r8,[rbx+F_SIG]
    cat r8,r8,space,rax
    mov [rbx+F_SIG],r8
    smt declare_,r12,space,rax,end1
    mov rax,r12
    mov r8,r13
    call parameter_sort
    call value
    mov r14,rax
    mov rdi,r12
    mov rsi,rax
    xor ecx,ecx
    call bind
    cmp r13,1
    je .Lparam_next
    cmp r13,2
    je .Lparam_next
    cmp r13,ENUM_BASE
    jae .Lenum_domain
    cmp r13,5
    je .Lnat
    mov qword ptr [r14+KNOWN],1
    cmp r13,3
    je .Lu8
    cmp r13,4
    je .Li32
    mov rax,0x8000000000000000
    mov [r14+LO],rax
    dec rax
    mov [r14+HI],rax
    cat rax,s_fits,r12,shut
    jmp .Ldomain
.Lenum_domain:
    cmp qword ptr [raw_fn],0
    jne raw_error
    mov rdi,r13
    mov rsi,r12
    call enum_domain
    jmp .Ldomain
.Lnat:
    mov qword ptr [rbx+F_NARROW],PARAM_SOLVER
    cat rax,nat_,r12,shut
    jmp .Ldomain
.Lu8:
    mov qword ptr [rbx+F_NARROW],PARAM_RANGES
    mov qword ptr [r14+LO],0
    mov qword ptr [r14+HI],255
    cat rax,range8,r12,hi8,r12,end8
    jmp .Ldomain
.Li32:
    mov qword ptr [rbx+F_NARROW],PARAM_RANGES
    mov qword ptr [r14+LO],-2147483648
    mov qword ptr [r14+HI],2147483647
    cat rax,range32,r12,hi8,r12,end32
.Ldomain:
    mov r8,[rbx+F_REQ]
    cat rax,both_,r8,space,rax,shut
    mov [rbx+F_REQ],rax
.Lparam_next:
    cmp qword ptr [tok],44
    jne .Lparams_end
    call next
    jmp .Lparam
.Lparams_end:
    want 41
    mov rcx,[rbx+F_COUNT]
    mov r8,offset bindings
1:  test rcx,rcx
    jz 2f
    lea rax,[rcx*8+8]
    mov [r8+B_SLOT],rax
    add r8,B_SIZE
    dec rcx
    jmp 1b
2:  mov r8,[rbx+F_REQ]
    smt assert_,r8,end1
    done
ghost_error:
    error "E22 mathematical values cannot enter runtime code"

# A pure body is checked in source order. Every earlier callee already
# has a stack bound. Hold out the last native call until the return
# expression is known. All nested argument calls count as ordinary calls.
begin_frame:
    mov rax,[stack_budget]
    mov [stack_before],rax
    xor eax,eax
    mov [stack_budget],rax
    mov [earlier_peak],rax
    mov [last_callee],rax
    mov [last_value],rax
    ret

remember_call:
    cmp qword ptr [ghost],0
    jne 2f
    # A task can reach earlier helpers through later verified functions.
    # A reference in a law or precondition does not count.
    mov qword ptr [rbx+F_CALLED],1
    mov rax,[last_callee]
    test rax,rax
    jz 1f
    mov rax,[rax+F_STACK]
    cmp rax,[earlier_peak]
    jbe 1f
    mov [earlier_peak],rax
1:  mov [last_callee],rbx
    mov rax,[code_end]
    mov [last_call],rax
    mov qword ptr [last_value],0
2:  ret

# F_STACK excludes the incoming argument slots. Each ordinary call
# nests under the whole local budget, which includes *all* pushes.
# A jump removes this frame before the target starts. The two peaks
# then combine by maximum, never by subtracting a guessed saving.
finish_frame:
    save
    mov r12,[framesize]
    add r12,16
    add r12,[stack_budget]
    mov r13,[earlier_peak]
    mov r15,[last_callee]
    test r15,r15
    jz .Lplain_return
    cmp qword ptr [wasm_target],0
    jne .Lnested_return
    cmp r14,[last_value]
    jne .Lnested_return
    mov rax,[code_end]
    cmp rax,[last_end]
    jne .Lnested_return
    cmp qword ptr [raw_fn],0
    jne .Lnested_return
    mov rax,[r15+F_COUNT]
    cmp rax,[rbx+F_COUNT]
    ja .Lnested_return
    add r12,r13
    cmp r12,[r15+F_STACK]
    cmovb r12,[r15+F_STACK]
    push r12                    # jump_return uses r12 as its argument count
    call jump_return
    pop r12
    mov rdx,[r15+F_REG]
    test rdx,rdx
    jz .Lrecord_stack
    mov rsi,[last_call]
    dec rsi                       # exclude push rax
    call register_return
    jmp .Lrecord_stack
.Lnested_return:
    cmp r13,[r15+F_STACK]
    cmovb r13,[r15+F_STACK]
.Lplain_return:
    add r12,r13
    cmp qword ptr [wasm_target],0
    jne .Lrecord_stack
    dual LEAVE,0xc9,0xc3
    mov rsi,[code_end]
    sub rsi,2
    xor edx,edx
    call register_return
.Lrecord_stack:
    mov [rbx+F_STACK],r12
    add r12,320
    cmp r12,[stack_before]
    cmovb r12,[stack_before]
    cmp r12,1048576
    jbe 1f
    error "E45 program exceeds the 1 MiB stack budget"
1:  mov [stack_budget],r12
    done

# Register entry for a closed, unary x86-64 body. rsi is the end of the
# expression, rdx the target's private entry or zero for a direct return.
# Accept exactly one argument load, optionally followed by a comparison
# with an immediate and a conditional replacement. No calls or memory
# effects can intervene. The original conservative stack bound still holds.
register_return:
    cmp qword ptr [rbx+F_COUNT],1
    jne .Lframed
    mov rax,[framesize]
    or rax,[allow_io]              # imported task helpers use the stack ABI
    or rax,[raw_fn]
    or rax,[arm_target]
    jnz .Lframed
    mov rdi,[rbx+F_CODE]
    sub rsi,rdi
    cmp rsi,18                  # ENTER, mov rax,[rbp+16] with disp32
    je .Largument
    cmp rsi,32
    jne .Lframed
    cmp dword ptr [rdi+11],0x10458b48
    jne .Lframed
    cmp word ptr [rdi+15],0x3d48
    jne .Lframed
    mov eax,[rdi+21]
    and eax,0xffffff
    cmp eax,0xc1c748
    jne .Lframed
    mov eax,[rdi+28]
    and eax,0xff00ffff
    cmp eax,0xc1000f48
    jne .Lframed
    movzx eax,byte ptr [rdi+30]
    and al,0xfe
    cmp al,0x44
    je .Lselector
    and al,0xfc
    cmp al,0x4c
    jne .Lframed
.Lselector:
    # Save the comparison and both operands before sliding the code.
    mov r8,[rdi+15]
    mov r9,[rdi+23]
    mov al,[rdi+31]
    jmp .Lword_entry
.Largument:
    cmp dword ptr [rdi+11],0x10858b48
    jne .Lframed
    cmp dword ptr [rdi+14],16
    jne .Lframed
.Lword_entry:
    # The launcher still passes main's argument on the stack.
    # All internal callers have the argument in rax already.
    cmp rbx,[entry]
    jne .Lword_body
    mov dword ptr [rdi],0x24448b48
    mov byte ptr [rdi+4],8
    add rdi,5
.Lword_body:
    mov [rbx+F_REG],rdi
    mov rcx,rdi
    cmp rsi,18
    je .Lword_exit
    mov [rdi],r8
    mov [rdi+8],r9
    mov [rdi+16],al
    add rcx,17
    jmp record_selector
.Lword_exit:
    test rdx,rdx
    jz .Lword_ret
    # All callees precede the caller. Use rel8 only if sign extension
    # recovers the exact displacement from the end of the instruction.
    sub rdx,rcx
    sub rdx,2
    movsx rax,dl
    cmp rax,rdx
    jne .Lword_far
    mov byte ptr [rcx],0xeb
    mov [rcx+1],dl
    add rcx,2
    jmp .Lword_finish
.Lword_far:
    sub rdx,3
    mov byte ptr [rcx],0xe9
    mov [rcx+1],edx
    add rcx,5
    jmp .Lword_finish
.Lword_ret:
    mov byte ptr [rcx],0xc3
    inc rcx
.Lword_finish:
    mov [code_end],rcx
.Lframed:
    ret

# A run consists of consecutive declarations. Each body accepts one
# argument in rax, selects a value and returns or transfers only to the
# immediately preceding member. Earlier declarations cannot refer forward.
# Store no pointers into transient parser storage.
.equ RUN_LIMIT,32
.equ RUN_SLOT,40
.bss
.balign 8
run_before: .quad 0
run_map: .quad 0
run_count: .quad 0
run_last: .quad 0
run_target: .quad 0
run_rows: .skip RUN_SLOT*RUN_LIMIT
.text
record_selector:
    test rdx,rdx
    jz .Lrun_new
    mov r10,[run_last]
    test r10,r10
    jz .Lrun_new
    # The entry adapter loads from the launcher stack. It must never
    # fall in the middle of a private run, even for a later call to main.
    cmp r10,[entry]
    je .Lrun_new
    cmp r10,[last_callee]
    jne .Lrun_new
    cmp [r10+F_NEXT],rbx
    je .Lrun_append
.Lrun_new:
    mov qword ptr [run_count],0
    mov [run_target],rdx
    mov r10,[run_before]
    mov [run_map],r10
.Lrun_append:
    mov [run_last],rbx
    imul r10,[run_count],RUN_SLOT
    add r10,offset run_rows
    mov [r10],rbx
    mov r11,[map_decl]
    mov [r10+8],r11
    mov [r10+16],r8
    mov [r10+24],r9
    mov [r10+32],al
    inc qword ptr [run_count]
    cmp qword ptr [run_count],RUN_LIMIT
    je .Lrun_pack
    cmp rbx,[entry]
    jne .Lword_exit
    cmp qword ptr [run_count],1
    je .Lword_exit

# Emit newest first so the value falls through into each successor.
# Keep every function addressable. The last exit points outside this
# interval, or returns. Recompute its displacement after compaction.
.Lrun_pack:
    mov rax,[run_rows]
    mov rdi,[rax+F_CODE]
    mov rax,[map_base]
    test rax,rax
    jz .Lrun_body
    mov rcx,[run_map]
    mov [rax+40],rcx
.Lrun_body:
    mov r11,[r10]
    mov [r11+F_CODE],rdi
    mov [code_end],rdi
    mov rdx,[r10+8]
    call map_line                  # clobbers rax, rcx, r8 and r9
    cmp r11,[entry]
    jne .Lrun_private
    mov dword ptr [rdi],0x24448b48
    mov byte ptr [rdi+4],8
    add rdi,5
.Lrun_private:
    mov [r11+F_REG],rdi
    mov rax,[r10+16]
    mov [rdi],rax
    mov rax,[r10+24]
    mov [rdi+8],rax
    mov al,[r10+32]
    mov [rdi+16],al
    add rdi,17
    sub r10,RUN_SLOT
    cmp r10,offset run_rows
    jae .Lrun_body
    mov qword ptr [run_last],0
    mov rdx,[run_target]
    mov rcx,rdi
    jmp .Lword_exit

# All arguments were evaluated left to right before any slot changes.
# The final value is still in the result register. Replace its push
# and the call suffix. Older argument values pop in reverse order.
# Destination i is frame+16+8*i, strictly above both saved words.
jump_return:
    mov rax,[last_call]
    mov [code_end],rax
    mov r12,[r15+F_COUNT]
    cmp qword ptr [arm_target],0
    jne .Larm_jump_return
    test r12,r12
    jz .Lx_jump
    dec qword ptr [code_end]        # push rax
    cmp qword ptr [r15+F_REG],0
    je 1f
    emit 0xc9,0xe9                 # leave, jmp to register entry
    mov rax,[r15+F_REG]
    jmp .Lx_delta
1:  emit 0x48,0x89,0x45,0x10       # mov [rbp+16],rax
    mov r13d,1
.Lx_transfer:
    cmp r13,r12
    jae .Lx_jump
    emit 0x8f,0x85                 # pop qword ptr [rbp+disp32]
    lea eax,[r13*8+16]
    call imm32
    inc r13d
    jmp .Lx_transfer
.Lx_jump:
    emit 0xc9,0xe9                 # leave, jmp rel32
    mov rax,[r15+F_CODE]
.Lx_delta:
    sub rax,[code_end]
    sub eax,4
    jmp imm32
.Larm_jump_return:
    test r12,r12
    jz .Larm_jump
    sub qword ptr [code_end],4     # str x0,[x28,#-8]!
    xor r13d,r13d
.Larm_transfer:
    mov eax,r13d
    shl eax,10
    add eax,0xf9000ba0              # str x0,[x29,#(16+8*i)]
    call imm32
    inc r13d
    cmp r13,r12
    jae .Larm_jump
    arm POP
    jmp .Larm_transfer
.Larm_jump:
    mov eax,0xaa1d03fc             # mov x28,x29
    call imm32
    mov eax,0xa8c17b9d             # ldp x29,x30,[x28],#16
    call imm32
    mov rax,[r15+F_CODE]
    call arm_branch
    jmp imm32

# Strict challenges replace direct main calls but keep helper definitions
# fixed. A helper that reaches main cannot serve as an independent reference.
# Earlier declarations already include their transitive dependencies.
strict_call:
    cmp rbx,[entry]
    je 1f
    cmp qword ptr [rbx+F_USES_MAIN],0
    je 2f
    cmp qword ptr [laws_only],0
    jne 3f
1:  mov rcx,[current]
    mov qword ptr [rcx+F_USES_MAIN],1
2:  ret
3:  error "E52 strict law helper depends on main, call main directly"

invoke_fn:
    save
    call find_function
    test rax,rax
    jnz .Ldeclared
    # Preserve existing declarations. Only unresolved names use the prelude.
    mov rdi,r9
    mov esi,offset min_name
    call streq
    je 1f
    mov rdi,r9
    mov esi,offset max_name
    call streq
    jne .Ltry_median
    mov ebx,1
    jmp extremum
1:  xor ebx,ebx
    jmp extremum
.Ltry_median:
    mov rdi,r9
    mov esi,offset median_name
    call streq
    je median_expr
    mov rdi,r9
    mov esi,offset ty_int
    call streq
    je bool_integer
    mov rdi,r9
    mov esi,offset clamp_name
    call streq
    jne word_lookup
    jmp clamp_expr
.Ldeclared:
    mov rbx,rax
    cmp qword ptr [rbx+F_KIND],LIST_READ
    je list_read
    cmp qword ptr [rbx+F_KIND],LIST_COUNT
    je list_count
    cmp qword ptr [rbx+F_KIND],FN
    jne 3f
    cmp qword ptr [laws_only],0
    je 1f
    inc qword ptr [laws_calls]
    jmp 1f
3:
    cmp qword ptr [rbx+F_KIND],DEF
    jne missing
    cmp qword ptr [rbx+F_NAT],0
    jne ghost_error
    cmp qword ptr [rbx+F_AXIOM],0
    je 4f
    call premise_use
4:
    cmp qword ptr [ghost],0
    je ghost_error
1:  cmp qword ptr [strict_mode],1
    jne 5f
    call strict_call
5:  cmp qword ptr [rbx+F_RAW],0
    je 2f
    cmp qword ptr [raw_fn],0
    je raw_error
    cmp qword ptr [ghost],0
    jne raw_error
2:  mov rbp,[rbx+F_NARROW]
    mov r12,offset empty
    xor r13d,r13d
    call next
    cmp qword ptr [tok],41
    je .Largs_done
.Larg:
    cmp r13,[rbx+F_COUNT]
    jae arity
    call expr
    mov r8,[rbx+F_TYPES+r13*8]
    call parameter_sort
    cmp [rax+SORT],rdx
    jne type_error
    # A failed bound on any argument keeps the whole predicate, including
    # earlier arguments. Recursive calls save their own accumulator.
    cmp ebp,PARAM_RANGES
    jne .Larg_term
    cmp r8,3
    jb .Larg_term
    ordinary_range rax,ecx
    jne .Larg_solver
    cmp r8,4
    je .Larg_i32
    cmp r8,3
    jne .Larg_solver
    cmp qword ptr [rax+LO],0
    jl .Larg_solver
    cmp qword ptr [rax+HI],255
    jle .Larg_term
    jmp .Larg_solver
.Larg_i32:
    cmp qword ptr [rax+LO],-2147483648
    jl .Larg_solver
    cmp qword ptr [rax+HI],2147483647
    jle .Larg_term
.Larg_solver:
    mov ebp,PARAM_SOLVER
.Larg_term:
    mov r8,[rax]
    cat r12,r12,space,r8
    call push_result
    inc r13
    cmp qword ptr [tok],44
    jne .Largs_done
    call next
    jmp .Larg
.Largs_done:
    cmp r13,[rbx+F_COUNT]
    jne arity
    want 41
    mov r14,[rbx]
    cmp qword ptr [rbx+F_RAW],0
    jne .Lnative_call
    cmp qword ptr [rbx+F_REQ],offset s_true
    je .Lnative_call
    # Checked runtime integers already fit i64. Mathematical arguments may not.
    cmp qword ptr [ghost],0
    jne 1f
    test ebp,ebp
    jz .Lnative_call
    cmp ebp,PARAM_RANGES
    jne 1f
    cmp qword ptr [raw_fn],0
    je .Lnative_call
1:  test r13,r13
    jz 2f
    cat rax,start_pred,r14,r12,shut
    jmp 3f
2:  cat rax,pred_,r14
3:
    mov edi,offset req_msg
    call prove
.Lnative_call:
    call remember_call
    cmp qword ptr [wasm_target],0
    je .Lnative_invoke
    web call
    jmp 1f
.Lnative_invoke:
    cmp qword ptr [arm_target],0
    je 3f
    call arm_call
    jmp 1f
3:
    # A checked unary callee can consume the evaluated argument directly.
    # Keep last_call at the original push boundary for tail replacement.
    cmp qword ptr [ghost],0
    jne 4f
    cmp qword ptr [rbx+F_REG],0
    je 4f
    dec qword ptr [code_end]
    emit 0xe8
    mov rax,[rbx+F_REG]
    sub rax,[code_end]
    sub eax,4
    call imm32
    jmp 1f
4:  emit 0xe8
    mov rax,[rbx+F_CODE]
    sub rax,[code_end]
    sub eax,4
    call imm32
    test r13,r13
    jz 1f
    emit 0x48,0x81,0xc4
    lea rax,[r13*8]
    call imm32
1:  cmp qword ptr [rbx+F_RAW],0
    je 2f
    call opaque
    done
2:  cat r15,start_fn,r14,r12,shut
    test r13,r13
    jnz 3f
    cat r15,fn_,r14
3:  cmp qword ptr [rbx+F_ABSTRACT],0
    je .Lpropagate
    cat rax,start_post,r14,r12,space,r15,shut
    jmp .Lfact
.Lpropagate:
    cmp qword ptr [rbx+F_FACTS],0
    je 4f
    test r13,r13
    jz 5f
    cat rax,start_facts,r14,r12,shut
    jmp .Lfact
5:  cat rax,facts_,r14
.Lfact:
    # A caller can use facts established by a nested fold only along the
    # path that reached it. Retain that path in the enclosing summary.
    mov r8,[guard]
    cat rax,implies_,r8,space,rax,shut
    smt assert_,rax,end1
    cmp qword ptr [summarize],0
    je 4f
    mov r8,[current]
    mov r9,[r8+F_FACTS]
    test r9,r9
    jz 6f
    cat rax,s_and,r9,space,rax,shut
6:  mov [r8+F_FACTS],rax
4:  mov rax,r15
    mov rdx,[rbx+F_RET]
    call value
    cmp qword ptr [ghost],0
    jne 1f
    mov [last_value],rax
    mov rcx,[code_end]
    mov [last_end],rcx
    # Only checked runtime calls reach this point. Preconditions have
    # already been discharged. Main keeps its original signature slots.
    cmp rbx,[entry]
    je 1f
    mov rcx,[rbx+F_RESULT_TAG]
    test rcx,rcx
    jz 1f
    mov [rax+KNOWN],rcx
    mov rcx,[rbx+F_RESULT_LO]
    mov [rax+LO],rcx
    mov rcx,[rbx+F_RESULT_HI]
    mov [rax+HI],rcx
1:  done
arity:
    error "E23 argument count mismatch"
str implies_, "(=> "
str start_eq, "(= "
str arg_bool, "(v_out Bool)"

declaration:
    cmp qword ptr [tok],ENUM
    je enum_decl
    save
    mov rax,[here]
    mov [map_decl],rax
    mov rbx,[current]
    call declaration_room
    mov qword ptr [bind_end],offset bindings
    mov qword ptr [framesize],0
    mov qword ptr [guard],offset s_true
    mov qword ptr [ghost],1
    mov qword ptr [raw_fn],0
    cmp qword ptr [tok],RAW
    jne 1f
    cmp qword ptr [allow_raw],0
    je raw_error
    mov qword ptr [has_raw],1
    mov qword ptr [raw_fn],1
    mov qword ptr [rbx+F_RAW],1
    call next
    cmp qword ptr [tok],FN
    jne raw_error
1:  mov r12,[tok]
    cmp r12,ID
    jne .Ldecl_kind
    call premise_declaration
.Ldecl_kind:
    cmp r12,FN
    jb bad_decl
    cmp r12,DEF
    ja bad_decl
    cmp qword ptr [laws_only],0
    je 2f
    cmp r12,LAW
    je 2f
    cmp r12,NEVER
    jne bad_decl
2:  mov [rbx+F_KIND],r12
    call next
    call name
    mov r13,rax
    mov [rbx],rax
    mov rdi,rax
    prepare_name f_root,rbx,F_INDEX
    mov rax,[heap]
    mov [decl_heap],rax
    call scope_open
    smt topush
    call parameters
    xor r15d,r15d
    cmp qword ptr [rbx+F_AXIOM],0
    je 6f
    mov qword ptr [rbx+F_RET],1
    mov qword ptr [premise_context],1
    jmp .Lbody
6:  cmp r12,LAW
    je 3f
    cmp r12,NEVER
    je 3f
    call read_type
    call scalar_sort
    mov [rbx+F_RET],rax
    test eax,eax
    jz 3f
    cmp qword ptr [raw_fn],0
    jne raw_error
3:  cmp qword ptr [tok],ID
    jne .Lordinary_req
    call premise_clause
    jmp .Lread_req
.Lordinary_req:
    cmp qword ptr [tok],REQ
    jne 4f
.Lread_req:
    cmp qword ptr [raw_fn],0
    jne raw_error
    mov qword ptr [rbx+F_NARROW],PARAM_SOLVER
    call next
    cmp r12,FN
    jne .Lmath_req
    sub rsp,GUARD_SIZE
    mov r15,rsp
    push rbx
    mov rbx,r15
    call capture_condition
    pop rbx
    jmp 1f
.Lmath_req:
    call expr
    call is_bool
1:  cmp qword ptr [premise_context],0
    je 6f
    mov qword ptr [premise_context],0
    cmp qword ptr [rbx+F_DIRECT],0
    je premise_empty
6:  mov r8,[rax]
    smt assert_,r8,end1
    mov r9,[rbx+F_REQ]
    cat rax,s_and,r9,space,r8,shut
    mov [rbx+F_REQ],rax
    call consistent
4:  cmp qword ptr [tok],ENS
    jne .Lbody
    cmp r12,FN
    jne bad_decl
    cmp qword ptr [raw_fn],0
    jne raw_error
    call next
    mov rax,[rbx+F_RET]
    call sort_name
    smt declare_,out_name,space,rax,end1
    mov rdi,[rbx+F_RET]
    cmp rdi,ENUM_BASE
    jb 1f
    mov esi,offset out_name
    call enum_domain
    mov [guard],rax
1:
    mov rax,offset out_name
    mov rdx,[rbx+F_RET]
    call value
    mov rsi,rax
    mov edi,offset out_name
    xor ecx,ecx
    call bind
    call expr
    call is_bool
    mov rax,[rax]
    mov [rbx+F_ENS],rax
    mov qword ptr [guard],offset s_true
    mov rdi,[bind_end]
    sub rdi,B_SIZE
    call unwind
.Lbody:
    want 61
    mov rdi,r13
    mov esi,offset main_name
    call streq
    jne .Lstart
    call word_entry
    jne bad_main
    mov [entry],rbx
.Lstart:
    cmp r12,FN
    jne .Lpure
    call begin_frame
    mov qword ptr [rbx+F_REG],0
    mov qword ptr [ghost],0
    mov rax,[map_base]
    test rax,rax
    jz 1f
    mov rax,[rax+40]
    mov [run_before],rax
1:  mov rdx,[map_decl]
    call map_line
    mov rax,[code_end]
    cmp qword ptr [wasm_target],0
    je .Lnative_enter
    call wasm_begin
    jmp 2f
.Lnative_enter:
    mov [rbx+F_CODE],rax
    dual ENTER,0x55,0x48,0x89,0xe5,0x48,0x81,0xec
    mov rbp,[code_end]
    xor eax,eax
    call imm32
    cmp qword ptr [arm_target],0
    je 2f
    arm FRAME
2:
    cmp qword ptr [tok],FOLD
    jne .Lpure
    mov esi,offset fold
    jmp .Lparse_body
.Lpure:
    mov qword ptr [summarize],1
    mov esi,offset expr
.Lparse_body:
    test r15,r15
    jz 1f
    # Runtime calls already prove the requirement. Refine only the
    # checked body, restoring parameter descriptors before export.
    push rbx
    mov rbx,r15
    mov edi,1
    call guarded_parse
    pop rbx
    jmp 2f
1:  call rsi
2:  mov qword ptr [summarize],0
.Lreturn:
    test r15,r15
    jz 1f
    add rsp,GUARD_SIZE
1:  mov r14,rax
    cmp r12,LAW
    je .Llaw
    cmp r12,NEVER
    je .Llaw
    mov rax,[rbx+F_RET]
    cmp [r14+SORT],rax
    jne type_error
    cmp qword ptr [rbx+F_AXIOM],0
    je 6f
    # Demand a witness under the parameter domains, then pop this scope.
    mov qword ptr [premise_context],0
    mov r8,[r14]
    smt assert_,r8,end1
    call consistent
    jmp .Lexport
6:  cmp r12,FN
    jne .Lexport
    call finish_frame
    cmp qword ptr [wasm_target],0
    je .Lnative_return
    web finish
    jmp 2f
.Lnative_return:
    cmp qword ptr [rbx+F_REG],0
    jne 2f
    mov rax,[framesize]
    mov [rbp],eax
    cmp qword ptr [arm_target],0
    je 2f
    shl dword ptr [rbp],2
    or dword ptr [rbp],0xd2800002
2:  mov qword ptr [ghost],1
    cmp qword ptr [rbx+F_ENS],0
    je .Lexport
    mov r8,[r14]
    smt assert_,start_eq,out_name,space,r8,end2
    mov rax,[rbx+F_ENS]
    mov edi,offset ens_msg
    call prove
.Lexport:
    smt topop
    call scope_close
    cmp qword ptr [raw_fn],0
    jne .Lfinish_fn
    mov r8,[rbx+F_ARGS]
    mov r9,[rbx+F_REQ]
    export_term pred_,end_space,s_bool
    cmp qword ptr [rbx+F_ABSTRACT],0
    jne .Labstract
    mov rax,[rbx+F_RET]
    call sort_name
    mov r9,[r14]
    export_term fn_,end_space,rax
    mov r9,[rbx+F_FACTS]
    test r9,r9
    jz .Lfinish_fn
    export_term facts_,end_space,s_bool
    jmp .Lfinish_fn
.Labstract:
    mov r9,[rbx+F_ENS]
    export_term post_,arg_out,end_space,s_bool
    mov r9,[rbx+F_SIG]
    smt declare_fn,fn_,r13,op_space,r9,end_space,s_int,end1
    jmp .Lfinish_fn
.Llaw:
    mov rax,r14
    call is_bool
    cmp qword ptr [strict_mode],0
    jne .Lrefute
    cmp qword ptr [mode],2
    je .Lrefute
    cmp qword ptr [rax+KNOWN],0
    je .Lrefute
    xor ecx,ecx
    cmp r12,LAW
    sete cl
    cmp [rax+LO],rcx
    je .Lcertified
.Lrefute:
    mov rax,[rax]
    mov edi,offset law_msg
    cmp r12,NEVER
    jne 1f
    cat rax,s_not,rax,shut
    mov edi,offset never_msg
1:  call prove
    cmp qword ptr [strict_mode],0
    je .Lcertified
    cmp qword ptr [laws_only],0
    je .Lcertified
    call challenge
.Lcertified:
    smt topop
    call scope_close
.Lfinish_fn:
    call symbol_function
    mov edi,offset bindings
    call unwind
    mov rcx,[rbx+F_COUNT]
    lea rax,[rbx+F_TYPES+rcx*8]
    call publish_function
    call release_terms
    cmp qword ptr [tok],59
    jne 1f
    call next
1:  done
# ZF if any tuple of host i64 values is valid. Both main and named
# Wasm exports must exclude refinements, explicit req and non-word types.
word_entry:
    cmp qword ptr [rbx+F_KIND],FN
    jne 2f
    mov rcx,[rbx+F_RET]
    or rcx,[rbx+F_NARROW]
    jne 2f
    mov rcx,[rbx+F_COUNT]
    test rcx,rcx
    jz 2f
1:  dec rcx
    cmp qword ptr [rbx+F_TYPES+rcx*8],0
    jne 2f
    test rcx,rcx
    jnz 1b
2:  ret
bad_main:
    error "E24 main requires unrestricted i64 parameters and an i64 result"
bad_decl:
    error "E25 expected fn, law, never, def, axiom, list, table, query, icon, solid, path, layout, enum, nat, seq or task"

# Booleans already occupy a normalized word on both targets. Only the
# proof term and the static type change at this explicit conversion.
bool_integer:
    want 40
    call expr
    call is_bool
    mov r12,[rax]
    want 41
    cat rax,s_ite,r12,space,s_one,space,s_zero,shut
    call integer
    mov qword ptr [rax+KNOWN],1
    mov qword ptr [rax+LO],0
    mov qword ptr [rax+HI],1
    done

str clamp_name, "v_clamp"
str ordered_term, "(<= "
str clamp_msg, "E32 clamp requires lower <= upper"
# Compile min(max(value, lower), upper) without repeating an argument.
# Keep the original lower bound for the separate ordering obligation.
clamp_expr:
    mov ebx,1
    call extrema_args
    mov r14,r13
    call extrema_result
    mov r12,rax
    mov r15,[code_end]
    call push_result
    want 44
    call expr
    call is_int
    mov r13,rax
    want 41
    cmp qword ptr [r14+KNOWN],0
    je 1f
    cmp qword ptr [r13+KNOWN],0
    je 1f
    mov rcx,[r14+HI]
    cmp rcx,[r13+LO]
    jle 2f
1:  mov r8,[r14]
    mov r9,[r13]
    cat rax,ordered_term,r8,space,r9,shut
    mov edi,offset clamp_msg
    call prove
2:  xor ebx,ebx
    call extrema_result
    done

str min_name, "v_min"
str max_name, "v_max"
str min_term, "(k_min "
str max_term, "(k_max "
# Both extrema are monotone in both inputs. Evaluate each argument once.
extremum:
    call extrema_args
    want 41
    call extrema_result
    done

extrema_args:
    want 40
    call expr
    call is_int
    mov r12,rax
    mov r15,[code_end]
    call push_result
    want 44
    call expr
    call is_int
    mov r13,rax
    ret

extrema_result:
    web extrema
    call extrema_pair
    test ebx,ebx
    jnz 1f
    dual MIN,0x48,0x0f,0x4f,0xc1
    mov r8,offset min_term
    jmp 2f
1:  dual MAX,0x48,0x0f,0x4c,0xc1
    mov r8,offset max_term
2:  mov r9,[r12]
    mov r10,[r13]
    cat rax,r8,r9,space,r10,shut
    call integer
    ordinary_range r12,ecx
    jne 5f
    ordinary_range r13,ecx
    jne 5f
    mov r8,[r12+LO]
    mov r9,[r12+HI]
    test ebx,ebx
    jnz 3f
    cmp r8,[r13+LO]
    cmovg r8,[r13+LO]
    cmp r9,[r13+HI]
    cmovg r9,[r13+HI]
    jmp 4f
3:  cmp r8,[r13+LO]
    cmovl r8,[r13+LO]
    cmp r9,[r13+HI]
    cmovl r9,[r13+HI]
4:  mov [rax+LO],r8
    mov [rax+HI],r9
    call selection_facts
    mov [rax+KNOWN],rcx
5:  ret

# A selection returns one operand unchanged. Only exclusions shared by
# all possible operands survive. Include facts implied by each interval.
selection_facts:
    mov rdi,r12
    call divisor_facts
    mov r8,rcx
    mov rdi,r13
    call divisor_facts
    and rcx,r8
    ret

# A saved accumulator and one complete frame read. Require a signed
# disp8 before redirecting the read. The conservative stack charge stays.
.macro selection_slot pos,miss
    cmp dword ptr [r15+\pos],0x858b4850
    jne \miss
    movsx eax,byte ptr [r15+\pos+4]
    cmp eax,[r15+\pos+4]
    jne \miss
.endm

# Optimized x86 task helpers only. R15 starts the complete push and
# right operand. A lone frame read can target RCX directly. For a
# compound operand, pop the left value into RCX instead. Both extrema
# are symmetric, including at equal values and the signed endpoints.
extrema_pair:
    cmp qword ptr [t_opt],0
    je 3f
    mov rax,[arm_target]
    or rax,[wasm_target]
    or rax,[ghost]
    jnz 3f
    lea rax,[r15+8]
    cmp rax,[code_end]
    jne 2f
    selection_slot 0,2f
    shl eax,24
    or eax,0x4d8b48                 # mov rcx,[rbp+disp8]
    mov [r15],eax
    lea rax,[r15+4]
    mov [code_end],rax
    jmp 1f
2:  emit 0x59                       # pop rcx
1:  emit 0x48,0x39,0xc8
    ret
3:  dual EXTREMA,0x48,0x89,0xc1,0x58,0x48,0x39,0xc8
    ret

str median_name, "v_median"
str median_term, "(k_median "
# Clamp rdx between the lesser and greater of rax and rcx. The same
# branchless body serves interval bounds, order evaluation and x86 code.
median_word:
    mov rsi,rax
    cmp rax,rcx
    cmovg rsi,rcx
    cmovl rax,rcx
    cmp rax,rdx
    cmovg rax,rdx
    cmp rax,rsi
    cmovl rax,rsi
median_word_end:
    ret

.macro median_bound field
    mov rax,[r12+\field]
    mov rcx,[r13+\field]
    mov rdx,[r14+\field]
    call median_word
    mov [rbx+\field],rax
.endm

# A three-argument median has the same opportunity twice. With two
# complete frame reads the first value stays in RAX. Supply the other
# two in RCX and RDX. Keep both original pushes charged to the budget.
median_inputs:
    cmp qword ptr [t_opt],0
    je 1f
    mov rax,[wasm_target]
    or rax,[ghost]
    jnz 1f
    lea rax,[r15+16]
    cmp rax,[code_end]
    jne 1f
    selection_slot 0,1f
    selection_slot 8,1f
    shl eax,24
    or eax,0x558b48
    movzx edx,byte ptr [r15+4]
    shl edx,24
    or edx,0x4d8b48
    mov [r15],edx
    mov [r15+4],eax
    lea rax,[r15+8]
    mov [code_end],rax
    ret
1:  emit 0x59,0x5a
    ret

.purgem selection_slot
median_expr:
    want 40
    call expr
    call is_int
    mov r12,rax
    mov r15,[code_end]
    call push_result
    want 44
    call expr
    call is_int
    mov r13,rax
    lea rax,[r15+8]
    cmp rax,[code_end]
    je 3f
    xor r15d,r15d                  # second argument had another shape
3:  call push_result
    want 44
    call expr
    call is_int
    mov r14,rax
    want 41
    cmp qword ptr [arm_target],0
    jne 1f
    web median
    # Either register order works because median is symmetric.
    call median_inputs
    mov esi,offset median_word
    mov ecx,median_word_end-median_word
    call append_code
    jmp 2f
1:  arm MEDIAN
2:  mov r8,[r12]
    mov r9,[r13]
    mov r10,[r14]
    cat rax,median_term,r8,space,r9,space,r10,shut
    call integer
    mov rbx,rax
    # Median is monotone in each of the three arguments.
    ordinary_range r12,ecx
    jne 3f
    ordinary_range r13,ecx
    jne 3f
    ordinary_range r14,ecx
    jne 3f
    median_bound LO
    median_bound HI
    call selection_facts
    mov r8,rcx
    mov rdi,r14
    call divisor_facts
    and rcx,r8
    mov [rbx+KNOWN],rcx
3:  mov rax,rbx
    done
