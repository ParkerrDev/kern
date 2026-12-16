# Opt-in source expansion. Walk complete lines before map_input,
# session_capture and lexing so all three see the same immutable bytes.
# The independent contract always goes through the ordinary reader.
str include_flag, "--include"
.section .rodata
.balign 8
include_how:
    .quad 0x80900                 # O_CLOEXEC | O_NONBLOCK | O_NOCTTY
    .quad 0
    .quad 12                      # RESOLVE_BENEATH | RESOLVE_NO_SYMLINKS
.bss
.balign 8
include_root: .quad 0
include_fd: .quad 0
include_end: .quad 0
include_output: .quad 0
include_depth: .quad 0
include_count: .quad 0
include_stack: .skip 32*16
include_path: .skip 1025
include_pool: .skip SOURCE_LIMIT+1
# Line map: each run of consecutive lines from one file starts a segment
# of three words (first expanded line, name number, first source line).
# Name 0 is the entry file. Names 1 and up are root-relative paths.
.equ INCLUDE_SEGMENTS,4096
include_entry: .quad 0
include_mapped: .quad 0
include_names: .quad 0
include_name: .quad 0
include_at_name: .quad 0
include_at_line: .quad 0
include_last_name: .quad 0
include_last_line: .quad 0
include_count_segments: .quad 0
include_segment: .skip INCLUDE_SEGMENTS*24
include_name_at: .skip 1025*8
include_name_pool: .skip 1025*1025
include_shown: .skip 4096+1025
.text
include_error:
    error "E02 invalid include directive or source"
include_cycle:
    error "E02 source inclusion cycle"

# rdi is the original source fd. The expanded end is returned in rsi.
include_source:
    push rdi
    mov rax,[filename]
    mov [include_entry],rax
    mov qword ptr [include_name],0
    mov qword ptr [include_last_line],0
    mov qword ptr [include_at_name],0
    mov qword ptr [include_at_line],1
    mov eax,2
    mov rdi,[include_root]
    mov esi,0x90000               # O_DIRECTORY | O_CLOEXEC
    xor edx,edx
    syscall
    test rax,rax
    js io_error
    mov [include_fd],rax
    mov qword ptr [include_end],offset include_pool
    mov qword ptr [include_output],offset source
    pop rdi
    call include_file
    mov eax,3
    mov rdi,[include_fd]
    syscall
    mov rsi,[include_output]
    mov qword ptr [here],1
    mov qword ptr [include_mapped],1
    ret

# rdi is an open input. Track device and inode on the active path.
# r12 scans this file, r13 is its end, r14 the start of the next line.
include_file:
    save
    mov rbp,[include_name]
    mov r15d,1
    inc qword ptr [include_count]
    cmp qword ptr [include_count],1024
    ja large
    cmp qword ptr [include_depth],32
    jae large
    mov eax,5
    mov esi,offset input_info
    syscall
    test rax,rax
    js io_error
    mov eax,[input_info+24]
    and eax,0xf000
    cmp eax,0x8000
    jne io_error
    mov rax,[input_info]
    mov rdx,[input_info+8]
    mov rcx,[include_depth]
    shl rcx,4
    xor esi,esi
1:  cmp rsi,rcx
    je 3f
    cmp [include_stack+rsi],rax
    jne 2f
    cmp [include_stack+rsi+8],rdx
    je include_cycle
2:  add esi,16
    jmp 1b
3:  mov [include_stack+rsi],rax
    mov [include_stack+rsi+8],rdx
    inc qword ptr [include_depth]
    call protect_source
    mov r12,[include_end]
    mov rsi,r12
4:  mov edx,offset include_pool+SOURCE_LIMIT+1
    sub rdx,rsi
    xor eax,eax
    syscall
    test rax,rax
    js io_error
    jz 5f
    add rsi,rax
    cmp rsi,offset include_pool+SOURCE_LIMIT
    ja large
    jmp 4b
5:  mov eax,3
    syscall
    mov [include_end],rsi
    mov r13,rsi
    cmp r12,r13
    je include_error
.Linc_line:
    mov [include_at_name],rbp
    mov [include_at_line],r15
    mov rdi,r12
    mov rcx,r13
    sub rcx,rdi
    mov al,10
    repne scasb
    mov r14,rdi
    mov rbx,rdi
    jne 1f
    dec rbx                       # exclusive line end before LF
1:  mov rsi,r12
    call include_spaces
    lea rax,[rsi+8]
    cmp rax,rbx
    ja .Linc_copy
    mov rax,[rsi]
    shl rax,8
    mov rdx,0x6564756c636e6900      # include
    cmp rax,rdx
    jne .Linc_copy
    add rsi,7
    mov al,[rsi]
    cmp al,32
    je 2f
    cmp al,9
    jne .Linc_copy
2:  call include_spaces
    cmp rsi,rbx
    jae .Linc_copy
    cmp byte ptr [rsi],34
    jne .Linc_copy
    inc rsi
    call include_open
    call include_named
    call include_file
    jmp .Linc_next
.Linc_copy:
    call include_segment_mark
    mov rcx,r14
    sub rcx,r12
    mov rdi,[include_output]
    lea rax,[rdi+rcx]
    cmp rax,offset source+SOURCE_LIMIT
    ja large
    mov rsi,r12
    rep movsb
    # Terminate even a final comment in a file lacking a newline.
    cmp byte ptr [rdi-1],10
    je 1f
    cmp rdi,offset source+SOURCE_LIMIT
    jae large
    mov al,10
    stosb
1:  mov [include_output],rdi
    inc qword ptr [here]
.Linc_next:
    inc r15
    mov r12,r14
    cmp r12,r13
    jb .Linc_line
    dec qword ptr [include_depth]
    done

include_spaces:
    cmp rsi,rbx
    jae 2f
    mov al,[rsi]
    cmp al,32
    je 1f
    cmp al,9
    je 1f
    cmp al,13
    jne 2f
1:  inc rsi
    jmp include_spaces
2:  ret

# Root-relative ASCII names with a .kn suffix. Reject empty and hidden
# components. openat2 also checks confinement during the actual lookup.
include_open:
    mov edi,offset include_path
    mov ecx,1
1:  cmp rsi,rbx
    jae include_error
    lodsb
    cmp al,34
    je 5f
    cmp rdi,offset include_path+1024
    jae large
    cmp al,47
    jne 2f
    test ecx,ecx
    jnz include_error
    inc ecx
    jmp 4f
2:  cmp al,46
    jne 3f
    test ecx,ecx
    jnz include_error
    jmp 4f
3:  xor ecx,ecx
    cmp al,95
    je 4f
    cmp al,45
    je 4f
    mov dl,al
    sub dl,48
    cmp dl,9
    jbe 4f
    mov dl,al
    or dl,32
    sub dl,97
    cmp dl,25
    ja include_error
4:  stosb
    jmp 1b
5:  cmp edi,offset include_path+4
    jb include_error
    mov byte ptr [rdi],0
    cmp dword ptr [rdi-3],0x006e6b2e
    jne include_error
    call include_spaces
    cmp rsi,rbx
    jne include_error
    mov eax,437
    mov rdi,[include_fd]
    mov esi,offset include_path
    mov edx,offset include_how
    mov r10d,24
    syscall
    test rax,rax
    js io_error
    mov rdi,rax
    ret

# rdi is the opened include. Keep its root-relative name for diagnostics.
include_named:
    mov rax,[include_names]
    cmp rax,1024
    jae large
    inc rax
    mov [include_names],rax
    mov [include_name],rax
    imul rdx,rax,1025
    add rdx,offset include_name_pool
    mov [include_name_at+rax*8],rdx
    mov esi,offset include_path
1:  mov cl,[rsi]
    mov [rdx],cl
    inc rsi
    inc rdx
    test cl,cl
    jnz 1b
    ret

# Before copying line r15 of name rbp, start a segment where the
# previous copied line was not its predecessor in the same file.
include_segment_mark:
    cmp rbp,[include_last_name]
    jne 1f
    cmp r15,[include_last_line]
    je 2f
1:  mov rax,[include_count_segments]
    cmp rax,INCLUDE_SEGMENTS
    jae large
    inc qword ptr [include_count_segments]
    lea rax,[rax+rax*2]
    mov rcx,[here]
    mov [include_segment+rax*8],rcx
    mov [include_segment+rax*8+8],rbp
    mov [include_segment+rax*8+16],r15
    mov [include_last_name],rbp
2:  lea rax,[r15+1]
    mov [include_last_line],rax
    ret

# fail calls this first. A location in the expanded entry file becomes
# the file and line where that text was written. Preserves rdi.
include_locate:
    mov rax,[filename]
    test rax,rax
    jz 9f
    cmp rax,[include_entry]
    jne 9f
    cmp qword ptr [include_mapped],0
    jne 1f
    mov rax,[include_at_name]
    mov rcx,[include_at_line]
    jmp 4f
1:  mov rdx,[here]
    mov rsi,[include_count_segments]
2:  test rsi,rsi
    jz 9f
    dec rsi
    lea r8,[rsi+rsi*2]
    cmp rdx,[include_segment+r8*8]
    jb 2b
    mov rax,[include_segment+r8*8+8]
    mov rcx,[include_segment+r8*8+16]
    add rcx,rdx
    sub rcx,[include_segment+r8*8]
4:  mov [here],rcx
    test rax,rax
    jz 9f
    push rdi
    mov r9,rax
    mov rsi,[include_root]
    mov rdi,offset include_shown
    mov rdx,offset include_shown+4095
5:  lodsb
    test al,al
    jz 6f
    cmp rdi,rdx
    jb 3f
    mov rdi,offset include_shown  # an overlong root shows the name alone
    jmp 7f
3:  stosb
    jmp 5b
6:  cmp rdi,offset include_shown
    je 7f
    cmp byte ptr [rdi-1],47
    je 7f
    mov al,47
    stosb
7:  mov rsi,[include_name_at+r9*8]
    mov ecx,1025
    rep movsb
    mov qword ptr [filename],offset include_shown
    pop rdi
9:  ret
