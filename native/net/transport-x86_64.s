.intel_syntax noprefix

# Private state for a single, sequential lfetch invocation. The resolver may
# still own its request after timeout, so its storage has process lifetime.
.bss
.balign 16
.Lnet_total:       .skip 8
.Lnet_duration:    .skip 8
.Lnet_limit:       .skip 8
.Lnet_ssl:         .skip 8
.Lnet_ctx:         .skip 8
.Lnet_socket:      .skip 4       # fd plus one
.Lnet_numeric:     .skip 4       # address byte count, zero for DNS
.Lnet_ip:          .skip 16
.Lnet_ca:          .skip 4096
.Lnet_host:        .skip 256
.Lnet_pending:     .skip 8
.Lnet_list:        .skip 8
.Lnet_req:         .skip 56      # glibc gaicb
.Lnet_hints:       .skip 48      # glibc addrinfo
.Lnet_literal:     .skip 48      # one local address record
.Lnet_address_buf: .skip 32      # sockaddr_in or sockaddr_in6

.text
.global net_transport
.type net_transport, @function
net_transport:
    push rbx
    push r12
    push r13
    push r14
    push r15
    mov r15, rdi
    mov r12, rsi
    mov r13, rcx
    mov r14, r8
    cmp rdi, 10
    je .Lprofile
    cmp rdi, 5
    ja .Lnet_usage
    je .Lnet_disconnect
    test rdi, rdi
    jz .Lnet_configure
    test rcx, rcx
    js .Lnet_usage
    cmp rcx, rdx
    ja .Lnet_usage
    test rsi, rsi
    jz .Lnet_usage
    add rdx, rsi
    jc .Lnet_usage
    cmp rdi, 2
    jbe .Lnet_string
    test r14, r14
    jnz .Lnet_usage
    cmp dword ptr [rip+.Lnet_socket], 0
    je .Lnet_usage
    test r13, r13
    jnz .Lnet_transfer
    cmp r15, 4
    jne .Lnet_usage
    jmp .Lnet_transfer

# Op 10 returns a negotiated TLS field, never a library pointer.
# r12 = buffer, rdx = capacity, r13 = selector, r14 = reserved.
.Lprofile:
    test r12,r12
    jz .Lnet_usage
    test r14,r14
    jnz .Lnet_usage
    mov r15,rdx
    add rdx,r12
    jc .Lnet_usage
    mov rbx,[rip+.Lnet_ssl]
    test rbx,rbx
    jz .Lnet_usage
    mov rdi,rbx
    cmp r13,4
    ja .Lnet_usage
    je .Lprofile_type
    cmp r13,3
    je .Lprofile_hash
    cmp r13,2
    je .Lprofile_group
    test r13,r13
    jnz .Lprofile_cipher
    call SSL_get_version@PLT
    jmp .Lprofile_copy
.Lprofile_cipher:
    call SSL_get_current_cipher@PLT
    test rax,rax
    jz .Lprofile_empty
    mov rdi,rax
    call SSL_CIPHER_get_name@PLT
    jmp .Lprofile_copy
.Lprofile_group:
    mov esi,134                       # SSL_CTRL_GET_NEGOTIATED_GROUP
    xor edx,edx
    xor ecx,ecx
    call SSL_ctrl@PLT
    test eax,eax
    jle .Lprofile_empty
    mov esi,eax
    mov rdi,rbx
    call SSL_group_to_name@PLT
    jmp .Lprofile_copy
.Lprofile_type:
    sub rsp,16
    mov rsi,rsp
    call SSL_get_peer_signature_type_nid@PLT
    jmp .Lprofile_nid
.Lprofile_hash:
    sub rsp,16
    mov esi,108                       # SSL_CTRL_GET_PEER_SIGNATURE_NID
    xor edx,edx
    mov rcx,rsp
    call SSL_ctrl@PLT
.Lprofile_nid:
    mov edi,[rsp]
    add rsp,16
    cmp eax,1
    jne .Lprofile_empty
    test edi,edi
    jle .Lprofile_empty
    call OBJ_nid2sn@PLT
.Lprofile_copy:
    test rax,rax
    jz .Lprofile_empty
    mov rsi,rax
    xor eax,eax
1:  mov dl,[rsi+rax]
    test dl,dl
    jz 2f
    cmp rax,r15
    jae .Lnet_size
    cmp dl,33
    jb .Lprofile_empty
    cmp dl,126
    ja .Lprofile_empty
    inc rax
    jmp 1b
2:  mov rcx,rax
    mov rdi,r12
    rep movsb
    jmp .Lnet_return
.Lprofile_empty:
    xor eax,eax
    jmp .Lnet_return

.Lnet_disconnect:
    or r13, r14
    jnz .Lnet_usage
    xor ebx, ebx
    jmp .Lnet_release

.Lnet_configure:
    cmp dword ptr [rip+.Lnet_socket], 0
    jne .Lnet_usage
    test r13, r13
    jle .Lnet_usage
    cmp r13, 0x7fffffff
    ja .Lnet_usage
    test r14, r14
    jle .Lnet_usage
    cmp r14, 0x7fffffff
    ja .Lnet_usage
    call .Lnet_now
    test rax, rax
    js .Lnet_timeout
    imul r13, r13, 1000000000
    imul r14, r14, 1000000000
    add r14, rax
    jo .Lnet_usage
    mov [rip+.Lnet_duration], r13
    mov [rip+.Lnet_total], r14
    jmp .Lnet_ok

# Check the entire input before replacing a previous CA file or host.
.Lnet_string:
    cmp dword ptr [rip+.Lnet_socket], 0
    jne .Lnet_usage
    test r13, r13
    jz .Lnet_usage
    cmp r13, 4095
    ja .Lnet_size
    mov rdi, r12
    xor eax, eax
    repne scasb
    je .Lnet_usage
    mov rcx, r13
    mov rsi, r12
    cmp r15, 2
    je .Lnet_dial
    test r14, r14
    jnz .Lnet_usage
    lea rdi, [rip+.Lnet_ca]
    rep movsb
    mov byte ptr [rdi], 0
    jmp .Lnet_ok

.Lnet_dial:
    cmp r13, 254
    ja .Lnet_size
    cmp r14, 0x1ffff
    ja .Lnet_usage
    test r14w, r14w
    jz .Lnet_usage
    cmp qword ptr [rip+.Lnet_total], 0
    je .Lnet_usage
    cmp qword ptr [rip+.Lnet_pending], 0
    je .Lnet_request_available
    lea rdi, [rip+.Lnet_req]
    call gai_error@PLT
    cmp eax, -100
    je .Lnet_timeout
    mov qword ptr [rip+.Lnet_pending], 0
    test eax, eax
    jnz .Lnet_request_available
    mov rdi, [rip+.Lnet_req+24]
    test rdi, rdi
    jz .Lnet_request_available
    call freeaddrinfo@PLT
    mov qword ptr [rip+.Lnet_req+24], 0
.Lnet_request_available:
    mov rcx, r13
    mov rsi, r12
    lea rdi, [rip+.Lnet_host]
    mov r12, rdi
    rep movsb
    mov byte ptr [rdi], 0
    call .Lnet_now
    test rax, rax
    js .Lnet_timeout
    add rax, [rip+.Lnet_duration]
    jo .Lnet_timeout
    cmp rax, [rip+.Lnet_total]
    cmova rax, [rip+.Lnet_total]
    mov [rip+.Lnet_limit], rax
    call .Lnet_remaining
    test rax, rax
    js .Lnet_timeout

# Parse literal addresses strictly before considering DNS. In particular,
# inet_aton accepts abbreviated and octal forms that inet_pton rejects.
    mov edi, 2
    mov rsi, r12
    lea rdx, [rip+.Lnet_ip]
    call inet_pton@PLT
    cmp eax, 1
    je .Lnet_v4
    mov edi, 10
    mov rsi, r12
    lea rdx, [rip+.Lnet_ip]
    call inet_pton@PLT
    cmp eax, 1
    je .Lnet_v6
    mov rdi, r12
    lea rsi, [rip+.Lnet_ip]
    call inet_aton@PLT
    test eax, eax
    jnz .Lnet_usage
    cmp byte ptr [r12+r13-1], '.'
    jne .Lnet_dns_length
    dec r13
    jz .Lnet_usage
.Lnet_dns_length:
    cmp r13, 253
    ja .Lnet_size
    xor ecx, ecx
    xor edx, edx
.Lnet_label:
    movzx eax, byte ptr [r12+rcx]
    cmp al, '.'
    je .Lnet_dot
    cmp al, '-'
    je .Lnet_hyphen
    sub al, '0'
    cmp al, 9
    jbe .Lnet_letter
    add al, '0'
    or al, 32
    sub al, 'a'
    cmp al, 25
    ja .Lnet_usage
    jmp .Lnet_letter
.Lnet_hyphen:
    test edx, edx
    jz .Lnet_usage
.Lnet_letter:
    inc edx
    cmp edx, 63
    ja .Lnet_usage
    jmp .Lnet_char
.Lnet_dot:
    test edx, edx
    jz .Lnet_usage
    cmp byte ptr [r12+rcx-1], '-'
    je .Lnet_usage
    xor edx, edx
.Lnet_char:
    inc rcx
    cmp rcx, r13
    jb .Lnet_label
    test edx, edx
    jz .Lnet_usage
    cmp byte ptr [r12+r13-1], '-'
    je .Lnet_usage
    mov dword ptr [rip+.Lnet_numeric], 0
    lea rdx, [rip+.Lnet_hints]
    mov dword ptr [rdx+8], 1    # SOCK_STREAM
    mov dword ptr [rdx+12], 6   # IPPROTO_TCP
    lea rax, [rip+.Lnet_req]
    mov [rax], r12
    mov [rax+16], rdx
    mov qword ptr [rax+24], 0
    mov qword ptr [rax+32], 0
    mov qword ptr [rax+40], 0
    mov qword ptr [rax+48], 0
    lea rsi, [rip+.Lnet_list]
    mov [rsi], rax
    mov edi, 1                  # GAI_NOWAIT
    mov edx, 1
    xor ecx, ecx
    call getaddrinfo_a@PLT
    test eax, eax
    jnz .Lnet_dns_error
    mov qword ptr [rip+.Lnet_pending], 1
.Lnet_resolving:
    lea rdi, [rip+.Lnet_req]
    call gai_error@PLT
    cmp eax, -100               # EAI_INPROGRESS
    jne .Lnet_resolved
    call .Lnet_remaining
    test rax, rax
    js .Lnet_timeout
    xor edx, edx
    mov ecx, 1000000000
    div rcx
    sub rsp, 16
    mov [rsp], rax
    mov [rsp+8], rdx
    lea rdi, [rip+.Lnet_list]
    mov esi, 1
    mov rdx, rsp
    call gai_suspend@PLT
    add rsp, 16
    test eax, eax
    jz .Lnet_resolving
    cmp eax, -103               # EAI_ALLDONE
    je .Lnet_resolving
    cmp eax, -104               # EAI_INTR
    je .Lnet_resolving
    cmp eax, -3                 # EAI_AGAIN
    je .Lnet_timeout
    jmp .Lnet_dns_error
.Lnet_resolved:
    mov qword ptr [rip+.Lnet_pending], 0
    test eax, eax
    jnz .Lnet_dns_error
    mov rbx, [rip+.Lnet_req+24]
    test rbx, rbx
    jz .Lnet_dns_error
    mov byte ptr [r12+r13], 0   # omit the optional DNS root dot for TLS
    mov r12, rbx
    jmp .Lnet_address

# Literal addresses never start a resolver thread. Use a single private
# sockaddr and a local addrinfo-shaped record, with no linked successor.
.Lnet_v4:
    mov dword ptr [rip+.Lnet_numeric], 4
    mov edi, 2
    mov edx, 16
    lea rsi, [rip+.Lnet_address_buf]
    mov eax, [rip+.Lnet_ip]
    mov [rsi+4], eax
    mov qword ptr [rsi+8], 0
    jmp .Lnet_set_address
.Lnet_v6:
    mov dword ptr [rip+.Lnet_numeric], 16
    mov edi, 10
    mov edx, 28
    lea rsi, [rip+.Lnet_address_buf]
    mov dword ptr [rsi+4], 0
    mov rax, [rip+.Lnet_ip]
    mov [rsi+8], rax
    mov rax, [rip+.Lnet_ip+8]
    mov [rsi+16], rax
    mov dword ptr [rsi+24], 0
.Lnet_set_address:
    mov [rsi], di
    lea r12, [rip+.Lnet_literal]
    mov [r12+4], edi
    mov [r12+16], edx
    mov [r12+24], rsi
    xor ebx, ebx

# Each candidate address shares the original DNS and connection deadline.
.Lnet_address:
    call .Lnet_remaining
    test rax, rax
    js .Lnet_address_timeout
    mov edi, [r12+4]
    mov edx, 16
    cmp edi, 2
    je .Lnet_socket_new
    mov edx, 28
    cmp edi, 10
    jne .Lnet_next
.Lnet_socket_new:
    cmp [r12+16], edx
    jne .Lnet_next
    cmp qword ptr [r12+24], 0
    je .Lnet_next
    mov esi, 0x80801             # SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC
    mov edx, 6
    mov eax, 41
    syscall
    test rax, rax
    js .Lnet_next
    mov edi, eax
    inc eax
    mov [rip+.Lnet_socket], eax
    mov rsi, [r12+24]
    mov edx, [r12+16]
    mov eax, r14d
    rol ax, 8
    mov [rsi+2], ax
    mov eax, 42
    syscall
    test rax, rax
    jz .Lnet_connected
    cmp rax, -115               # EINPROGRESS
    je .Lnet_connecting
    cmp rax, -4
    jne .Lnet_close_next
.Lnet_connecting:
    mov edi, 4
    call .Lnet_wait
    cmp rax, -28
    je .Lnet_address_timeout
    test rax, rax
    js .Lnet_close_next
    sub rsp, 16
    mov dword ptr [rsp], 0
    mov dword ptr [rsp+8], 4
    mov edi, [rip+.Lnet_socket]
    dec edi
    mov esi, 1                  # SOL_SOCKET
    mov edx, 4                  # SO_ERROR
    mov r10, rsp
    lea r8, [rsp+8]
    mov eax, 55
    syscall
    mov ecx, [rsp]
    add rsp, 16
    or eax, ecx
    jz .Lnet_connected
.Lnet_close_next:
    call .Lnet_close
.Lnet_next:
    mov r12, [r12+40]
    test r12, r12
    jnz .Lnet_address
    mov r13, -7
    jmp .Lnet_address_done
.Lnet_address_timeout:
    mov r13, -28
    jmp .Lnet_address_done
.Lnet_connected:
    xor r13d, r13d
.Lnet_address_done:
    test rbx, rbx
    jz .Lnet_released_addresses
    mov rdi, rbx
    call freeaddrinfo@PLT
    mov qword ptr [rip+.Lnet_req+24], 0
.Lnet_released_addresses:
    test r13, r13
    js .Lnet_address_error
    call .Lnet_remaining
    test rax, rax
    js .Lnet_timeout
    test r14d, 0x10000
    jz .Lnet_established

# Never reuse an SSL object or a trust store across a change of origin.
    call ERR_clear_error@PLT
    call TLS_client_method@PLT
    test rax, rax
    jz .Lnet_tls_error
    mov rdi, rax
    call SSL_CTX_new@PLT
    test rax, rax
    jz .Lnet_tls_error
    mov [rip+.Lnet_ctx], rax
    mov rdi, rax
    mov esi, 123                 # SSL_CTRL_SET_MIN_PROTO_VERSION
    mov edx, 0x303               # TLS 1.2
    xor ecx, ecx
    call SSL_CTX_ctrl@PLT
    cmp rax, 1
    jne .Lnet_tls_error
    mov rdi, [rip+.Lnet_ctx]
    mov esi, 1                   # SSL_VERIFY_PEER with the default callback
    xor edx, edx
    call SSL_CTX_set_verify@PLT
    mov rdi, [rip+.Lnet_ctx]
    lea rsi, [rip+.Lnet_ca]
    cmp byte ptr [rsi], 0
    je .Lnet_default_ca
    xor edx, edx
    call SSL_CTX_load_verify_locations@PLT
    jmp .Lnet_loaded
.Lnet_default_ca:
    call SSL_CTX_set_default_verify_paths@PLT
.Lnet_loaded:
    cmp eax, 1
    jne .Lnet_identity
    mov rdi, [rip+.Lnet_ctx]
    call SSL_new@PLT
    test rax, rax
    jz .Lnet_tls_error
    mov [rip+.Lnet_ssl], rax
    mov rbx, rax
    mov rdi, rbx
    mov esi, 128                 # SSL_OP_IGNORE_UNEXPECTED_EOF must be off
    call SSL_clear_options@PLT
    test al, 128
    jnz .Lnet_tls_error
    mov rdi, rbx
    mov esi, 0x40000000          # SSL_OP_NO_RENEGOTIATION
    call SSL_set_options@PLT
    test eax, 0x40000000
    jz .Lnet_tls_error
    mov rdi, rbx
    mov esi, [rip+.Lnet_socket]
    dec esi
    call SSL_set_fd@PLT
    cmp eax, 1
    jne .Lnet_tls_error
    mov rdi, rbx
    mov esi, 0x24                # NO_PARTIAL_WILDCARDS | NEVER_CHECK_SUBJECT
    call SSL_set_hostflags@PLT
    mov rdi, rbx
    call SSL_get0_param@PLT
    test rax, rax
    jz .Lnet_identity
    mov rdi, rax
    mov edx, [rip+.Lnet_numeric]
    test edx, edx
    jz .Lnet_dns_name
    lea rsi, [rip+.Lnet_ip]
    call X509_VERIFY_PARAM_set1_ip@PLT
    cmp eax, 1
    jne .Lnet_identity
    jmp .Lnet_handshake
.Lnet_dns_name:
    lea rsi, [rip+.Lnet_host]
    call X509_VERIFY_PARAM_set1_host@PLT
    cmp eax, 1
    jne .Lnet_identity
    mov rdi, rbx
    mov esi, 55                  # SSL_CTRL_SET_TLSEXT_HOSTNAME
    xor edx, edx
    lea rcx, [rip+.Lnet_host]
    call SSL_ctrl@PLT
    cmp rax, 1
    jne .Lnet_tls_error
.Lnet_handshake:
    call .Lnet_remaining
    test rax, rax
    js .Lnet_timeout
    call ERR_clear_error@PLT
    mov rdi, rbx
    call SSL_connect@PLT
    cmp eax, 1
    je .Lnet_verify
    mov esi, eax
    mov rdi, rbx
    call SSL_get_error@PLT
    cmp eax, 2
    je .Lnet_want_read
    cmp eax, 3
    je .Lnet_want_write
    mov rdi, rbx
    call SSL_get_verify_result@PLT
    test rax, rax
    jnz .Lnet_identity
    jmp .Lnet_tls_error
.Lnet_verify:
    mov rdi, rbx
    call SSL_get_verify_result@PLT
    test rax, rax
    jnz .Lnet_identity
    mov rdi, rbx
    call SSL_get0_peer_certificate@PLT
    test rax, rax
    jz .Lnet_identity
.Lnet_established:
    call .Lnet_remaining
    test rax, rax
    js .Lnet_timeout
    mov rax, [rip+.Lnet_total]
    mov [rip+.Lnet_limit], rax
    jmp .Lnet_ok

# Reuse the exact SSL buffer and length after WANT_READ or WANT_WRITE.
.Lnet_transfer:
    call .Lnet_remaining
    test rax, rax
    js .Lnet_timeout
    test r13, r13
    jz .Lnet_ok
    mov rbx, [rip+.Lnet_ssl]
    test rbx, rbx
    jz .Lnet_plain
    call ERR_clear_error@PLT
    mov rdi, rbx
    mov rsi, r12
    mov edx, 16384
    cmp r13, rdx
    cmovb rdx, r13
    cmp r15, 3
    je .Lnet_tls_read
    call SSL_write@PLT
    jmp .Lnet_tls_count
.Lnet_tls_read:
    call SSL_read@PLT
.Lnet_tls_count:
    movsxd rax, eax
    test eax, eax
    jg .Lnet_progress
    mov esi, eax
    mov rdi, rbx
    call SSL_get_error@PLT
    cmp eax, 2
    je .Lnet_want_read
    cmp eax, 3
    je .Lnet_want_write
    cmp eax, 6                   # SSL_ERROR_ZERO_RETURN, peer close_notify
    jne .Lnet_interrupted
    cmp r15, 3
    jne .Lnet_interrupted
    xor eax, eax
    jmp .Lnet_progress
.Lnet_plain:
    mov edi, [rip+.Lnet_socket]
    dec edi
    mov rsi, r12
    mov rdx, r13
    mov eax, r15d
    sub eax, 3                   # read=0, write=1
    syscall
    test rax, rax
    jns .Lnet_progress
    cmp rax, -4
    je .Lnet_transfer
    cmp rax, -110
    je .Lnet_timeout
    cmp rax, -11
    jne .Lnet_interrupted
    cmp r15, 3
    je .Lnet_want_read
.Lnet_want_write:
    mov edi, 4
    jmp .Lnet_wait_io
.Lnet_want_read:
    mov edi, 1
.Lnet_wait_io:
    call .Lnet_wait
    cmp rax, -28
    je .Lnet_timeout
    cmp r15, 2
    jne .Lnet_wait_data
    test rax, rax
    js .Lnet_tls_error
    jmp .Lnet_handshake
.Lnet_wait_data:
    test rax, rax
    js .Lnet_interrupted
    jmp .Lnet_transfer
.Lnet_progress:
    cmp r15, 3
    je .Lnet_return
    test rax, rax
    jz .Lnet_interrupted
    add r12, rax
    sub r13, rax
    jnz .Lnet_transfer
.Lnet_ok:
    xor eax, eax
    jmp .Lnet_return
.Lnet_address_error:
    mov rbx, r13
    jmp .Lnet_release
.Lnet_timeout:
    cmp qword ptr [rip+.Lnet_pending], 0
    je .Lnet_timeout_status
    lea rdi, [rip+.Lnet_req]
    call gai_cancel@PLT
.Lnet_timeout_status:
    mov rbx, -28
    jmp .Lnet_release
.Lnet_interrupted:
    mov rbx, -18
    jmp .Lnet_release
.Lnet_tls_error:
    mov rbx, -35
    jmp .Lnet_release
.Lnet_identity:
    mov rbx, -60
.Lnet_release:
    xor edi, edi
    xchg rdi, [rip+.Lnet_ssl]
    test rdi, rdi
    jz .Lnet_release_ctx
    call SSL_free@PLT
.Lnet_release_ctx:
    xor edi, edi
    xchg rdi, [rip+.Lnet_ctx]
    test rdi, rdi
    jz .Lnet_release_socket
    call SSL_CTX_free@PLT
.Lnet_release_socket:
    call .Lnet_close
    test rbx, rbx
    jnz .Lnet_release_status
    test rax, rax
    js .Lnet_close_error
.Lnet_release_status:
    mov rax, rbx
    jmp .Lnet_return
.Lnet_close_error:
    mov rax, -18
    jmp .Lnet_return
.Lnet_usage:
    mov rax, -2
    jmp .Lnet_return
.Lnet_dns_error:
    call .Lnet_remaining
    test rax, rax
    js .Lnet_timeout
    mov rax, -6
    jmp .Lnet_return
.Lnet_size:
    mov rax, -63
.Lnet_return:
    pop r15
    pop r14
    pop r13
    pop r12
    pop rbx
    ret
.size net_transport, .-net_transport

.Lnet_close:
    xor eax, eax
    xor edi, edi
    xchg edi, [rip+.Lnet_socket]
    test edi, edi
    jz .Lnet_closed
    dec edi
    mov eax, 3
    syscall
.Lnet_closed:
    ret

# CLOCK_MONOTONIC, nanoseconds. Both helpers return a negative value on error.
.Lnet_remaining:
    sub rsp, 8
    call .Lnet_now
    add rsp, 8
    test rax, rax
    js .Lnet_expired
    mov rdx, [rip+.Lnet_limit]
    sub rdx, rax
    jle .Lnet_expired
    mov rax, rdx
    ret
.Lnet_expired:
    mov rax, -28
    ret
.Lnet_now:
    sub rsp, 16
    mov rsi, rsp
    mov edi, 1
    mov eax, 228
    syscall
    test rax, rax
    js .Lnet_clock_done
    imul rax, [rsp], 1000000000
    add rax, [rsp+8]
.Lnet_clock_done:
    add rsp, 16
    ret

# ppoll one nonblocking socket. Recompute the budget on signal interruption.
.Lnet_wait:
    sub rsp, 24
    mov [rsp+4], edi
    mov eax, [rip+.Lnet_socket]
    dec eax
    mov [rsp], eax
.Lnet_poll:
    call .Lnet_remaining
    test rax, rax
    js .Lnet_wait_done
    xor edx, edx
    mov ecx, 1000000000
    div rcx
    mov [rsp+8], rax
    mov [rsp+16], rdx
    mov rdi, rsp
    mov esi, 1
    lea rdx, [rsp+8]
    xor r10d, r10d
    mov r8d, 8
    mov eax, 271
    syscall
    cmp rax, -4
    je .Lnet_poll
    test rax, rax
    jg .Lnet_wait_done
    mov rax, -28
    jz .Lnet_wait_done
    mov rax, -18
.Lnet_wait_done:
    add rsp, 24
    ret

.section .note.GNU-stack,"",@progbits
