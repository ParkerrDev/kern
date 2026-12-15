# JSON values to and from record buffers: json, jsonmap and jsonwrite.
# The routines are compiled from native/task/json.c and copied once into
# a program behind a jump. Each call emits a schema of its record layout
# behind another jump and passes the address of its pushed operands.
# See native/task/json.md for the schema and docs/tasks.md for the rules.
.equ JS_LIMIT,65536
.equ JS_LAYOUTS,256
.equ JS_TEXT,8
.equ JS_RAW,9
.equ JS_RECORD,10
.equ JS_PRESENT,11
.bss
.balign 8
t_json: .quad 0
t_json_layout: .quad 0
t_json_text: .quad 0
json_count: .quad 0
json_size: .quad 0
json_layouts: .skip JS_LAYOUTS*8
json_starts: .skip JS_LAYOUTS*8
json_buf: .skip JS_LIMIT
.section .rodata
json_present: .asciz "v_present"
json_start: .asciz "v_start"
json_length: .asciz "v_length"
json_kind_name: .asciz "v_kind"
.text

# r12 is the token. AArch64 has no copy of the routines yet.
t_json_init:
    cmp qword ptr [arm_target],0
    jne json_target
    cmp qword ptr [stream_mode],0
    jne stream_policy
    mov qword ptr [t_json_layout],0
    mov qword ptr [t_json_text],-1
    cmp qword ptr [t_json],0
    jne 1f
    emit 0xe9
    call t_hole
    push rax
    mov rax,[code_end]
    mov [t_json],rax
    mov esi,offset json_code_begin
    mov ecx,json_code_end-json_code_begin
    call append_code
    pop rdi
    call patch
1:  ret

# rbx is the operand storage and r15d its signature letter. A record
# operand selects the schema. The text arena and the bytes it is filled
# from, or the output and the text it copies, must be distinct storage.
t_json_operand:
    cmp r15d,'q'
    je 1f
    cmp r15d,'p'
    je 1f
    cmp r15d,'b'
    je 3f
    cmp r15d,'r'
    je 4f
    ret
1:  cmp qword ptr [rbx+T_KIND],T_RECORD
    jne json_record
    mov rax,[rbx+T_SORT]
    mov [t_json_layout],rax
    cmp r12,50
    jne 2f
    lea rsi,[rax+L_FIELDS]
    call json_kind
    cmp eax,JS_TEXT
    jne json_members
2:  ret
3:  mov rax,[rbx+T_STORAGE]
    mov [t_json_text],rax
    ret
4:  mov rax,[rbx+T_STORAGE]
    cmp rax,[t_json_text]
    je json_overlap
    ret

# rsi is a layout field. Return its schema kind in eax: the integer
# selector, a u64 field named present, text { start: i64, length: i64 },
# a value that adds kind: u8, or any other nested record.
json_kind:
    mov rax,[rsi+LF_KIND]
    cmp rax,8
    jae 2f
    cmp eax,6
    jne 1f
    push rax
    push rsi
    mov rdi,[rsi+LF_NAME]
    mov esi,offset json_present
    call streq
    pop rsi
    pop rax
    jne 1f
    mov eax,JS_PRESENT
1:  ret
2:  mov rdx,rax
    mov eax,JS_RECORD
    mov rcx,[rdx+L_COUNT]
    cmp rcx,2
    jb 1b
    cmp rcx,3
    ja 1b
    cmp qword ptr [rdx+L_FIELDS+LF_KIND],7
    jne 1b
    cmp qword ptr [rdx+L_FIELDS+LF_SIZE+LF_KIND],7
    jne 1b
    cmp rcx,2
    je 3f
    cmp qword ptr [rdx+L_FIELDS+2*LF_SIZE+LF_KIND],0
    jne 1b
3:  push rsi
    mov rdi,[rdx+L_FIELDS+LF_NAME]
    mov esi,offset json_start
    call streq
    jne 4f
    mov rdi,[rdx+L_FIELDS+LF_SIZE+LF_NAME]
    mov esi,offset json_length
    call streq
    jne 4f
    mov eax,JS_TEXT
    cmp qword ptr [rdx+L_COUNT],2
    je 5f
    mov rdi,[rdx+L_FIELDS+2*LF_SIZE+LF_NAME]
    mov esi,offset json_kind_name
    call streq
    jne 4f
    mov eax,JS_RAW
    jmp 5f
4:  mov eax,JS_RECORD
5:  pop rsi
    ret

# rdi descriptor -> rax index among the layouts of this schema.
json_layout:
    xor eax,eax
1:  cmp rax,[json_count]
    jae 2f
    cmp rdi,[json_layouts+rax*8]
    je 3f
    inc rax
    jmp 1b
2:  cmp rax,JS_LAYOUTS
    jae json_large
    mov [json_layouts+rax*8],rdi
    inc qword ptr [json_count]
3:  ret

# Reserve rcx bytes at the end of the schema. Return their address in rdi.
json_room:
    mov rdi,[json_size]
    lea rax,[rdi+rcx]
    cmp rax,JS_LIMIT
    ja json_large
    mov [json_size],rax
    add rdi,offset json_buf
    ret

# Build the schema of descriptor rdi in json_buf, each layout once. A
# header holds size, field count and the present offset or -1. Entries
# of 16 bytes hold the name offset, kind << 16 | name length, the field
# offset and, for records, the nested schema relative to this one.
json_schema:
    save
    mov [json_layouts],rdi
    mov qword ptr [json_count],1
    mov qword ptr [json_size],0
    xor r12d,r12d
.Ljs_layout:
    cmp r12,[json_count]
    jae .Ljs_link
    mov rbx,[json_layouts+r12*8]
    mov r13,[json_size]
    mov [json_starts+r12*8],r13
    mov r14,[rbx+L_COUNT]
    mov rcx,r14
    shl rcx,4
    add rcx,12
    call json_room
    mov eax,[rbx+L_SIZE]
    mov [rdi],eax
    mov [rdi+4],r14d
    mov dword ptr [rdi+8],-1
    xor r15d,r15d
.Ljs_field:
    cmp r15,r14
    jae .Ljs_next
    imul rsi,r15,LF_SIZE
    lea rsi,[rbx+L_FIELDS+rsi]
    call json_kind
    mov ebp,eax
    lea rdi,[json_buf+r13]
    mov rdx,r15
    shl rdx,4
    lea rdx,[rdi+rdx+12]
    mov rax,[rsi+LF_OFF]
    mov [rdx+8],eax
    mov dword ptr [rdx+12],0
    cmp ebp,JS_PRESENT
    jne 1f
    mov [rdi+8],eax
1:  cmp ebp,JS_RECORD
    jne 2f
    push rdx
    push rsi
    mov rdi,[rsi+LF_KIND]
    call json_layout
    pop rsi
    pop rdx
    mov [rdx+12],eax
2:  mov rax,[json_size]
    sub rax,r13
    mov [rdx],eax
    mov r8,[rsi+LF_NAME]
    add r8,2
    xor ecx,ecx
3:  cmp byte ptr [r8+rcx],0
    je 4f
    inc ecx
    cmp ecx,255
    ja json_name
    jmp 3b
4:  shl ebp,16
    or ebp,ecx
    mov [rdx+4],ebp
    push rcx
    call json_room
    pop rcx
    mov rsi,r8
    rep movsb
    inc r15
    jmp .Ljs_field
.Ljs_next:
    inc r12
    jmp .Ljs_layout
# Replace each nested layout index by its schema offset.
.Ljs_link:
    xor r12d,r12d
1:  cmp r12,[json_count]
    jae 4f
    mov r13,[json_starts+r12*8]
    lea rdi,[json_buf+r13]
    mov r14d,[rdi+4]
    add rdi,12
2:  test r14,r14
    jz 3f
    mov eax,[rdi+4]
    shr eax,16
    cmp eax,JS_RECORD
    jne 5f
    mov eax,[rdi+12]
    mov rax,[json_starts+rax*8]
    sub rax,r13
    mov [rdi+12],eax
5:  add rdi,16
    dec r14
    jmp 2b
3:  inc r12
    jmp 1b
4:  done

# r12 is 49 for json, 50 for jsonmap and 51 for jsonwrite. The operands
# are on the stack: ten for the decoders and eight for the encoder.
t_json_call:
    push rbx
    call t_clobber
    mov rdi,[t_json_layout]
    call json_schema
    emit 0xe9
    call t_hole
    push rax
    mov rbx,[code_end]
    mov esi,offset json_buf
    mov rcx,[json_size]
    call append_code
    pop rdi
    call patch
    emit 0x48,0x89,0xe7             # mov rdi,rsp
    emit 0x48,0x8d,0x35             # lea rsi,[rip+schema]
    mov rax,rbx
    sub rax,[code_end]
    sub eax,4
    call imm32
    mov ecx,r12d
    sub ecx,49
    mov eax,[json_code_begin+rcx*4]
    add rax,[t_json]
    call t_direct_call
    cmp r12,51
    je 1f
    emit 0x48,0x83,0xc4,80          # add rsp,80
    jmp 2f
1:  emit 0x48,0x83,0xc4,64          # add rsp,64
2:  add qword ptr [stack_budget],JS_STACK
    cmp qword ptr [stack_budget],1048576
    ja large
    pop rbx
    ret

json_target:
    error "E09 JSON record layouts require x86-64, use the words form on aarch64"
json_record:
    error "E74 expected a JSON record buffer or signed words"
json_overlap:
    error "E74 JSON text and source or output buffers must be distinct"
json_members:
    error "E26 jsonmap needs a layout whose first field is text"
json_name:
    error "E26 JSON field names are limited to 255 bytes"
json_large:
    error "E26 the JSON schema for this layout exceeds 65536 bytes"

.include "native/task/json-x86_64.s"
.include "native/task/json-spans-x86_64.s"
.include "native/task/json-compact-x86_64.s"
