# The arena, read, write and the byte adapter used by copyrows all
# need the byte extent of record storage.
# Declaration caps bound each factor by 2^29 before multiplication.
t_extent:
    mov rax,[rbx+F_COUNT]
    cmp qword ptr [rbx+T_KIND],T_RECORD
    jne 1f
    mov rcx,[rbx+T_SORT]
    imul rax,[rcx+L_SIZE]
1:  ret

# rbx storage, return selector in r12 and static displacement in r14.
t_field:
    want 93
    want 46
    push rbx
    mov rbx,[rbx+T_SORT]
    call layout_path
    pop rbx
    mov r12,[rax+LF_KIND]
    cmp r12,8
    jae .Lwhole_record
    mov r14,[rbx+F_CODE]
    add r14,rdx
    ret
.Lwhole_record:
    error "E28 select an integer field of the nested layout"

# Index in RCX or X1. Compare as unsigned before forming any address.
# On success the displacement including the field is below 512 MiB.
# RAX or X0 retains the value on the store path.
t_field_address:
    mov rax,[rbx+F_COUNT]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x81,0xf9             # cmp rcx,count
    call imm32
    emit 0x0f,0x83
    call t_reject
    emit 0x48,0x69,0xc9             # imul rcx,rcx,stride
    mov rax,[rbx+T_SORT]
    mov rax,[rax+L_SIZE]
    call imm32
    emit 0x49,0x8d,0x94,0x0f        # lea rdx,[r15+rcx+disp32]
    mov rax,r14
    jmp imm32
1:  mov ecx,0xd2800003
    call arm_immediate
    arm TWRITE
    call t_reject
    mov rax,r14
    mov ecx,0xd2800002
    call arm_immediate
    arm TBASE
    mov rax,[rbx+T_SORT]
    mov rax,[rax+L_SIZE]
    mov ecx,0xd2800003
    call arm_immediate
    mov eax,0x9b030822              # madd x2,x1,x3,x2
    jmp imm32

.section .rodata
.balign 4
# Unsigned then signed for each increasing width. The final pair has
# identical machine bits but distinct expression sorts.
field_arm_load:
    .long 0x39400040,0x39800040,0x79400040,0x79800040
    .long 0xb9400040,0xb9800040,0xf9400040,0xf9400040
field_arm_extend:
    .long 0x53001c03,0x93401c03,0x53003c03,0x93403c03,0x2a0003e3,0x93407c03
field_arm_store:
    .long 0x39000040,0x79000040,0xb9000040,0xf9000040
# Each x86 row starts with the instruction length.
field_x_load:
    .byte 3,0x0f,0xb6,0x02,0, 4,0x48,0x0f,0xbe,0x02
    .byte 3,0x0f,0xb7,0x02,0, 4,0x48,0x0f,0xbf,0x02
    .byte 2,0x8b,0x02,0,0,    3,0x48,0x63,0x02,0
    .byte 3,0x48,0x8b,0x02,0, 3,0x48,0x8b,0x02,0
field_x_extend:
    .byte 3,0x0f,0xb6,0xc8,0, 4,0x48,0x0f,0xbe,0xc8
    .byte 3,0x0f,0xb7,0xc8,0, 4,0x48,0x0f,0xbf,0xc8
    .byte 2,0x89,0xc1,0,0,    3,0x48,0x63,0xc8,0
field_x_store:
    .byte 2,0x88,0x02,0,0, 3,0x66,0x89,0x02,0
    .byte 2,0x89,0x02,0,0, 3,0x48,0x89,0x02,0
.text
.macro field_op action
    cmp qword ptr [arm_target],0
    jne .Larm_field\@
    imul rsi,r12,5
    add rsi,offset field_x_\action
    movzx ecx,byte ptr [rsi]
    inc rsi
    call append_code
    jmp .Lfield_end\@
.Larm_field\@:
    mov eax,[field_arm_\action+r12*4]
    call imm32
.Lfield_end\@:
.endm
t_field_sort:
    xor eax,eax
    cmp r12,6
    sete al
    shl eax,1
    ret

t_record_read:
    save
    call t_access_read
    want 91
    call t_int
    call t_field
    cmp qword ptr [wasm_target],0
    je 4f
    web task_field_read
    call t_field_sort
    done
4:
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x89,0xc1             # mov rcx,rax
    jmp 2f
1:  mov eax,0xaa0003e1              # mov x1,x0
    call imm32
2:  call t_field_address
    field_op load
    call t_field_sort
    done

t_record_write:
    save
    want 91
    call t_int
    call push_result
    call t_field
    want 61
    call t_expr
    mov r13,rax
    call t_field_sort
    cmp rax,r13
    jne type_error
    cmp qword ptr [wasm_target],0
    je 4f
    web task_field_write
    done
4:
    dual TPOP1,0x59
    call t_field_address
    # A narrow store is valid exactly when extending the low bits
    # gives back the complete signed input. Check before changing bytes.
    cmp r12,6
    jae 2f
    field_op extend
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x39,0xc1,0x0f,0x85   # cmp rcx,rax / jne
    jmp 3f
1:  mov eax,0xeb00007f              # cmp x3,x0
    call imm32
    mov eax,0x54000040              # b.eq .+8
    call imm32
3:  call t_reject
2:  shr r12,1
    field_op store
    done

# copyrows(dst,offset,src,start,count) preserves nested fields and padding.
# Both bindings must name the same layout, including through a borrow.
t_copy_rows:
    save
    call next
    want 40
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_RECORD
    jne .Lbad_rows
    mov r12,[rbx+T_SORT]
    call t_access_write
    call t_buf_args
    want 44
    call t_row_count
    want 44
    call t_lookup
    mov rbx,rax
    cmp qword ptr [rbx+T_KIND],T_RECORD
    jne .Lbad_rows
    cmp r12,[rbx+T_SORT]
    jne .Lbad_rows
    call t_access_read
    call t_buf_args
    want 44
    call t_row_count
    want 44
    call t_row_count
    want 41
    mov edi,T_COPYROWS             # check both spans before moving
    mov esi,7
    xor edx,edx
    call t_adapter
    done
.Lbad_rows:
    error "E74 copyrows requires two buffers of the same record layout"

# Bound each operand before scaling so multiplication cannot wrap.
# Allow one past the last row for an empty span. The allocation cap
# guarantees count + 1 and stride * count both fit a signed 32-bit word.
t_row_count:
    call t_int
    web task_row_count
    mov rax,[rbx+F_COUNT]
    cmp qword ptr [arm_target],0
    jne 1f
    emit 0x48,0x3d                 # cmp rax,count
    call imm32
    emit 0x0f,0x87                 # ja reject
    call t_reject
    mov rax,[r12+L_SIZE]
    cmp eax,1
    je push_result
    cmp eax,128
    jae 2f
    shl eax,24
    or eax,0xc06b48                 # imul rax,rax,imm8
    jmp 3f
2:  emit 0x48,0x69,0xc0            # imul rax,rax,imm32
3:  call imm32
    jmp push_result
1:  call t_arm_row_limit
    call t_reject
    mov rax,[r12+L_SIZE]
    cmp eax,1
    je push_result
    lea ecx,[rax-1]
    test eax,ecx
    jz 2f
    mov ecx,0xd2800003
    call arm_immediate
    mov eax,0x9b037c00              # mul x0,x0,x3
    jmp 3f
2:  bsf ecx,eax
    mov eax,64
    sub eax,ecx
    lea edx,[rax-1]
    shl eax,16
    shl edx,10
    or eax,edx
    or eax,0xd3400000              # lsl x0,x0,#log2(stride)
3:  call imm32
    jmp push_result

# AArch64 compares against a 12-bit immediate, optionally shifted by 12.
# Larger irregular capacities use the exclusive test against count + 1.
t_arm_row_limit:
    cmp eax,4095
    jbe 1f
    test eax,0xff000fff
    jnz 2f
    shr eax,12
    or eax,4096
1:  shl eax,10
    or eax,0xf100001f              # cmp x0,#count
    call imm32
    mov eax,0x54000049             # b.ls .+8
    jmp imm32
2:  inc rax
    mov ecx,0xd2800003
    call arm_immediate
    arm TREAD
    ret
