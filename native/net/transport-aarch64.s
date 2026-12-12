// Linux AArch64, little endian, LP64. All state belongs to a single caller.
// net_transport(op, buffer, capacity, a, b) returns a count or a negative status.
// x19 addresses the state block. x20..x23 hold buffer, a, b and op.
.equ FD,          0
.equ READY,       4
.equ CTX,         8
.equ TLS,        16
.equ SPAN,       24
.equ TOTAL,      32
.equ UNTIL,      40
.equ PENDING,    48
.equ REQUEST,    56       // glibc gaicb, 56 bytes
.equ LIST,      112       // gaicb *[1]
.equ HINTS,     120       // glibc addrinfo, 48 bytes
.equ HOST,      168       // 254 bytes plus NUL
.equ CAFILE,    424       // PATH_MAX bytes including NUL

.bss
.p2align 4
.Lstate:
    .skip CAFILE + 4096

.text
.p2align 2
.global net_transport
.type net_transport,%function
net_transport:
    stp x29,x30,[sp,#-144]!
    mov x29,sp
    stp x19,x20,[sp,#16]
    stp x21,x22,[sp,#32]
    stp x23,x24,[sp,#48]
    stp x25,x26,[sp,#64]
    stp x27,x28,[sp,#80]
    adrp x19,.Lstate
    add x19,x19,:lo12:.Lstate
    mov x20,x1
    mov x21,x3
    mov x22,x4
    mov x23,x0
    cbz x23,.Lconfigure
    cmp x23,#10
    b.eq .Lprofile
    cmp x23,#5
    b.hi .Lusage
    b.eq .Ldisconnect
    tbnz x21,#63,.Lusage
    cmp x21,x2
    b.hi .Lusage
    adds x9,x20,x2
    b.cs .Lusage
    cbz x20,.Lusage
    cmp x23,#1
    b.eq .Ltrust
    ldr w9,[x19,#READY]
    cbz w9,.Lusage
    ldr w9,[x19,#FD]
    cmp x23,#2
    b.eq .Lconnect
    tbnz w9,#31,.Lusage
    cbnz x22,.Lusage
    cmp x23,#3
    b.ne .Ltransfer
    cbz x21,.Lusage
    b .Ltransfer

// Op 10 returns a negotiated TLS field, never a library pointer.
.Lprofile:
    cbz x20,.Lusage
    cbnz x22,.Lusage
    adds x9,x20,x2
    b.cs .Lusage
    mov x24,x2
    ldr x0,[x19,#TLS]
    cbz x0,.Lusage
    cmp x21,#4
    b.hi .Lusage
    b.eq .Lprofile_type
    cmp x21,#3
    b.eq .Lprofile_hash
    cmp x21,#2
    b.eq .Lprofile_group
    cbnz x21,.Lprofile_cipher
    bl SSL_get_version
    b .Lprofile_copy
.Lprofile_cipher:
    bl SSL_get_current_cipher
    cbz x0,.Lok
    bl SSL_CIPHER_get_name
    b .Lprofile_copy
.Lprofile_group:
    mov w1,#134
    mov x2,xzr
    mov x3,xzr
    bl SSL_ctrl
    cmp w0,#0
    b.le .Lok
    mov w1,w0
    ldr x0,[x19,#TLS]
    bl SSL_group_to_name
    b .Lprofile_copy
.Lprofile_type:
    add x1,sp,#96
    bl SSL_get_peer_signature_type_nid
    b .Lprofile_nid
.Lprofile_hash:
    mov w1,#108
    mov x2,xzr
    add x3,sp,#96
    bl SSL_ctrl
.Lprofile_nid:
    cmp w0,#1
    b.ne .Lok
    ldr w0,[sp,#96]
    cmp w0,#0
    b.le .Lok
    bl OBJ_nid2sn
.Lprofile_copy:
    cbz x0,.Lok
    mov x1,x0
    mov x0,xzr
1:  ldrb w9,[x1,x0]
    cbz w9,2f
    cmp x0,x24
    b.hs .Llimit
    cmp w9,#33
    b.lo .Lok
    cmp w9,#126
    b.hi .Lok
    add x0,x0,#1
    b 1b
2:  mov x9,xzr
3:  cmp x9,x0
    b.eq .Lout
    ldrb w10,[x1,x9]
    strb w10,[x20,x9]
    add x9,x9,#1
    b 3b

.Lconfigure:
    cbz x21,.Lusage
    cbz x22,.Lusage
    orr x9,x21,x22
    lsr x9,x9,#31
    cbnz x9,.Lusage
    ldr w9,[x19,#READY]
    cbz w9,.Lsetup
    ldr w9,[x19,#FD]
    tbz w9,#31,.Lusage
.Lsetup:
    str wzr,[x19,#READY]
    mov w9,#-1
    str w9,[x19,#FD]
    bl .Lclock
    tbnz x0,#63,.Lout
    mov x9,#1000
    mul x10,x21,x9
    madd x11,x22,x9,x0
    str x10,[x19,#SPAN]
    str x11,[x19,#TOTAL]
    str x11,[x19,#UNTIL]
    mov w9,#1
    str w9,[x19,#READY]
    b .Lok

.Ltrust:
    ldr w9,[x19,#READY]
    cbz w9,.Lset_ca
    ldr w9,[x19,#FD]
    tbz w9,#31,.Lusage
.Lset_ca:
    cbnz x22,.Lusage
    cbz x21,.Lusage
    cmp x21,#4095
    b.hi .Llimit
    mov x0,x20
    mov w1,wzr
    mov x2,x21
    bl memchr
    cbnz x0,.Lusage
    add x0,x19,#CAFILE
    mov x1,x20
    mov x2,x21
    bl memcpy
    strb wzr,[x0,x21]
    b .Lok

.Lconnect:
    tbz w9,#31,.Lusage
    cbz x21,.Lusage
    cmp x21,#254
    b.hi .Llimit
    lsr x10,x22,#17
    cbnz x10,.Lusage
    uxth w28,w22
    cbz w28,.Lusage
    rev16 w28,w28
    // A cancelled libc request may still own HOST and REQUEST.
    bl .Lreap
    cbnz x0,.Lout
    bl .Lclock
    tbnz x0,#63,.Lout
    ldr x9,[x19,#SPAN]
    add x9,x9,x0
    ldr x10,[x19,#TOTAL]
    cmp x9,x10
    csel x9,x9,x10,lo
    str x9,[x19,#UNTIL]
    cmp x9,x0
    b.ls .Ltimeout
    mov x0,x20
    mov w1,wzr
    mov x2,x21
    bl memchr
    cbnz x0,.Lusage
    add x0,x19,#HOST
    mov x1,x20
    mov x2,x21
    bl memcpy
    strb wzr,[x0,x21]
    // Numeric literals use a sockaddr on the stack, directly from
    // inet_pton. The original address bytes also bind the TLS identity.
    stp xzr,xzr,[sp,#96]
    stp xzr,xzr,[sp,#112]
    strh w28,[sp,#98]
    mov w0,#2
    add x1,x19,#HOST
    add x2,sp,#100
    bl inet_pton
    cmp w0,#1
    b.eq .Lipv4
    mov w0,#10
    add x1,x19,#HOST
    add x2,sp,#104
    bl inet_pton
    cmp w0,#1
    b.eq .Lipv6
    // Exclude numeric shorthand, octal and hex forms resolved by libc
    // which would otherwise undergo a DNS-name certificate check.
    add x0,x19,#HOST
    add x1,sp,#128
    bl inet_aton
    cbnz w0,.Lusage
    bl .Ldns_name
    cbnz x0,.Lout
    mov x26,xzr
    bl .Lresolve
    tbnz x0,#63,.Lout
    mov x24,x0
    mov x25,x0
.Laddress:
    ldr w0,[x25,#4]
    cmp w0,#2
    b.eq .Laddress4
    cmp w0,#10
    b.ne .Lnext_address
    mov w10,#28
    b .Laddress_size
.Laddress4:
    mov w10,#16
.Laddress_size:
    ldr w2,[x25,#16]
    cmp w2,w10
    b.ne .Lnext_address
    ldr x1,[x25,#24]
    cbz x1,.Lnext_address
    strh w28,[x1,#2]
    bl .Ldial
    cmn x0,#7
    b.ne .Lfree_list
.Lnext_address:
    ldr x25,[x25,#40]
    cbnz x25,.Laddress
    mov x0,#-7
.Lfree_list:
    mov x27,x0
    mov x0,x24
    bl freeaddrinfo
    cbnz x27,.Labort
    b .Lconnected

.Lipv4:
    mov w0,#2
    mov w2,#16
    mov w26,#4
    b .Lnumeric
.Lipv6:
    mov w0,#10
    mov w2,#28
    mov w26,#16
.Lnumeric:
    strh w0,[sp,#96]
    add x1,sp,#96
    bl .Ldial
    mov x27,x0
    cbnz x27,.Labort
.Lconnected:
    bl .Lremaining
    tbnz x0,#63,.Ltimeout
    tbz x22,#16,.Lcheck_time
    b .Lsecure

.Ldisconnect:
    orr x9,x21,x22
    cbnz x9,.Lusage
    bl .Lrelease
    b .Lout

.Labort:
    bl .Lrelease
    mov x0,x27
    b .Lout
.Llimit:
    mov x0,#-63
    b .Lout
.Lusage:
    mov x0,#-2
    b .Lout
.Lok:
    mov x0,xzr
.Lout:
    ldp x19,x20,[sp,#16]
    ldp x21,x22,[sp,#32]
    ldp x23,x24,[sp,#48]
    ldp x25,x26,[sp,#64]
    ldp x27,x28,[sp,#80]
    ldp x29,x30,[sp],#144
    ret

// Every successful connection owns a fresh SSL_CTX. No session or
// verification settings cross origins, even after a redirect.
.Lsecure:
    bl ERR_clear_error
    bl TLS_client_method
    cbz x0,.Lhandshake_error
    bl SSL_CTX_new
    cbz x0,.Lhandshake_error
    str x0,[x19,#CTX]
    mov w1,#123                   // SSL_CTRL_SET_MIN_PROTO_VERSION
    mov x2,#0x303                 // TLS 1.2
    mov x3,xzr
    bl SSL_CTX_ctrl
    cmp x0,#1
    b.ne .Lhandshake_error
    ldr x0,[x19,#CTX]
    mov w1,#1                     // SSL_VERIFY_PEER, default callback
    mov x2,xzr
    bl SSL_CTX_set_verify
    ldr x0,[x19,#CTX]
    mov x1,#128                   // clear SSL_OP_IGNORE_UNEXPECTED_EOF
    bl SSL_CTX_clear_options
    tbnz x0,#7,.Lhandshake_error
    ldr x0,[x19,#CTX]
    mov x1,#0x40000000            // SSL_OP_NO_RENEGOTIATION
    bl SSL_CTX_set_options
    tbz x0,#30,.Lhandshake_error
    ldr x0,[x19,#CTX]
    ldrb w9,[x19,#CAFILE]
    cbz w9,.Ldefault_ca
    add x1,x19,#CAFILE
    mov x2,xzr
    bl SSL_CTX_load_verify_locations
    b .Lca_loaded
.Ldefault_ca:
    bl SSL_CTX_set_default_verify_paths
.Lca_loaded:
    cmp w0,#1
    b.ne .Lidentity_error
    ldr x0,[x19,#CTX]
    bl SSL_new
    cbz x0,.Lhandshake_error
    str x0,[x19,#TLS]
    ldr w1,[x19,#FD]
    bl SSL_set_fd
    cmp w0,#1
    b.ne .Lhandshake_error
    ldr x0,[x19,#TLS]
    cbnz w26,.Lip_identity
    mov w1,#0x24                  // SAN only, no partial wildcards
    bl SSL_set_hostflags
    // Preserve an absolute name during DNS resolution. Strip its root
    // dot only after the resolver has completed and released the name.
    add x1,x19,#HOST
    sub x9,x21,#1
    ldrb w10,[x1,x9]
    cmp w10,#46
    b.ne .Ldns_identity
    strb wzr,[x1,x9]
.Ldns_identity:
    ldr x0,[x19,#TLS]
    bl SSL_set1_host
    cmp w0,#1
    b.ne .Lidentity_error
    ldr x0,[x19,#TLS]
    mov w1,#55                    // SSL_CTRL_SET_TLSEXT_HOSTNAME
    mov x2,xzr
    add x3,x19,#HOST
    bl SSL_ctrl
    cmp x0,#1
    b.ne .Lhandshake_error
    b .Lhandshake
.Lip_identity:
    bl SSL_get0_param
    cbz x0,.Lidentity_error
    add x1,sp,#100
    add x9,sp,#104
    cmp w26,#4
    csel x1,x1,x9,eq
    mov x2,x26
    bl X509_VERIFY_PARAM_set1_ip
    cmp w0,#1
    b.ne .Lidentity_error
.Lhandshake:
    bl .Lremaining
    tbnz x0,#63,.Ltimeout
    bl ERR_clear_error
    ldr x0,[x19,#TLS]
    bl SSL_connect
    cmp w0,#1
    b.eq .Lauthenticate
    mov w1,w0
    ldr x0,[x19,#TLS]
    bl SSL_get_error
    cmp w0,#2
    b.eq .Lhandshake_wait
    cmp w0,#3
    b.ne .Lhandshake_failed
.Lhandshake_wait:
    bl .Lssl_wait
    cbz x0,.Lhandshake
    cmn x0,#28
    b.eq .Ltimeout
.Lhandshake_failed:
    ldr x0,[x19,#TLS]
    bl SSL_get_verify_result
    cbnz x0,.Lidentity_error
.Lhandshake_error:
    mov x27,#-35
    b .Labort
.Lidentity_error:
    mov x27,#-60
    b .Labort
.Ltimeout:
    mov x27,#-28
    b .Labort
.Lauthenticate:
    ldr x0,[x19,#TLS]
    bl SSL_get0_peer_certificate
    cbz x0,.Lidentity_error
    ldr x0,[x19,#TLS]
    bl SSL_get_verify_result
    cbnz x0,.Lidentity_error
.Lcheck_time:
    bl .Lremaining
    tbnz x0,#63,.Ltimeout
    ldr x9,[x19,#TOTAL]
    str x9,[x19,#UNTIL]
    b .Lok

// Each transfer attempts nonblocking I/O before poll. OpenSSL may
// already have plaintext buffered. A retry preserves its exact slice.
.Ltransfer:
    bl .Lremaining
    tbnz x0,#63,.Ltimeout
    cbz x21,.Lok
    ldr x9,[x19,#TLS]
    cbnz x9,.Lssl_transfer
    ldr w0,[x19,#FD]
    mov x1,x20
    mov x2,x21
    cmp x23,#3
    b.eq .Lreceive
    mov w3,#0x4000                // MSG_NOSIGNAL
    bl send
    b .Lplain_result
.Lreceive:
    mov w3,wzr
    bl recv
.Lplain_result:
    tbz x0,#63,.Ltransferred
    bl __errno_location
    ldr w9,[x0]
    cmp w9,#4
    b.eq .Ltransfer
    cmp w9,#110
    b.eq .Ltimeout
    cmp w9,#11
    b.ne .Linterrupted
    cmp x23,#3
    mov w0,#1
    mov w9,#4
    csel w0,w0,w9,eq
    bl .Lwait
    cbz x0,.Ltransfer
    b .Ltransfer_error

.Lssl_transfer:
    bl ERR_clear_error
    ldr x0,[x19,#TLS]
    mov x1,x20
    mov x2,#16384
    cmp x21,x2
    csel x2,x21,x2,lo
    add x3,sp,#136
    cmp x23,#3
    b.eq .Lssl_receive
    bl SSL_write_ex
    b .Lssl_result
.Lssl_receive:
    bl SSL_read_ex
.Lssl_result:
    cmp w0,#1
    b.ne .Lssl_failed
    ldr x0,[sp,#136]
    cbz x0,.Linterrupted
    b .Ltransferred
.Lssl_failed:
    mov w1,w0
    ldr x0,[x19,#TLS]
    bl SSL_get_error
    cmp w0,#2
    b.eq .Lssl_retry
    cmp w0,#3
    b.eq .Lssl_retry
    cmp w0,#6                     // SSL_ERROR_ZERO_RETURN, close_notify
    b.ne .Linterrupted
    mov x0,xzr
    b .Ltransferred
.Lssl_retry:
    bl .Lssl_wait
    cbz x0,.Ltransfer
    b .Ltransfer_error
.Ltransferred:
    cmp x0,x21
    b.hi .Linterrupted
    cmp x23,#3
    b.eq .Lread_done
    cbz x0,.Linterrupted
    add x20,x20,x0
    sub x21,x21,x0
    b .Ltransfer
.Lread_done:
    mov x24,x0
    bl .Lremaining
    tbnz x0,#63,.Ltimeout
    mov x0,x24
    b .Lout
.Linterrupted:
    mov x0,#-18
.Ltransfer_error:
    mov x27,x0
    b .Labort
.size net_transport,.-net_transport

// Never perform more TLS I/O on a fatal or expired connection. SSL_set_fd
// does not transfer fd ownership. Consume a descriptor on one close call.
.Lrelease:
    ldr w9,[x19,#READY]
    cbnz w9,.Lrelease_active
    mov x0,xzr
    ret
.Lrelease_active:
    stp x29,x30,[sp,#-16]!
    ldr x0,[x19,#TLS]
    cbz x0,.Lfree_ctx
    str xzr,[x19,#TLS]
    bl SSL_free
.Lfree_ctx:
    ldr x0,[x19,#CTX]
    cbz x0,.Lclose
    str xzr,[x19,#CTX]
    bl SSL_CTX_free
.Lclose:
    ldr w0,[x19,#FD]
    tbnz w0,#31,.Lreleased
    mov w9,#-1
    str w9,[x19,#FD]
    bl close
    cbz w0,.Lreleased
    mov x0,#-18
    b .Lrelease_out
.Lreleased:
    mov x0,xzr
.Lrelease_out:
    ldp x29,x30,[sp],#16
    ret

// Absolute monotonic milliseconds. Only configure resets TOTAL.
.Lclock:
    stp x29,x30,[sp,#-32]!
    mov w0,#1
    add x1,sp,#16
    bl clock_gettime
    cbnz w0,.Lclock_bad
    ldp x9,x10,[sp,#16]
    mov w11,#0x4240
    movk w11,#0xf,lsl #16
    udiv x10,x10,x11
    mov x11,#1000
    madd x0,x9,x11,x10
    b .Lclock_out
.Lclock_bad:
    mov x0,#-28
.Lclock_out:
    ldp x29,x30,[sp],#32
    ret

.Lremaining:
    stp x29,x30,[sp,#-16]!
    bl .Lclock
    ldp x29,x30,[sp],#16
    ldr x9,[x19,#UNTIL]
    subs x0,x9,x0
    b.ls .Lexpired
    mov x9,#0x7fffffff
    cmp x0,x9
    csel x0,x0,x9,lo
    ret
.Lexpired:
    mov x0,#-28
    ret

.Lssl_wait:
    cmp w0,#2
    mov w0,#1
    mov w9,#4
    csel w0,w0,w9,eq
.Lwait:
    stp x29,x30,[sp,#-32]!
    ldr w9,[x19,#FD]
    str w9,[sp,#16]
    strh w0,[sp,#20]
.Lpoll:
    bl .Lremaining
    tbnz x0,#63,.Lwait_out
    mov w2,w0
    add x0,sp,#16
    mov x1,#1
    bl poll
    cbz w0,.Lpoll
    tbz w0,#31,.Lpoll_ready
    bl __errno_location
    ldr w9,[x0]
    cmp w9,#4
    b.eq .Lpoll
    mov x0,#-18
    b .Lwait_out
.Lpoll_ready:
    // Let recv or SO_ERROR disambiguate readable EOF and poll errors.
    mov x0,xzr
.Lwait_out:
    ldp x29,x30,[sp],#32
    ret

// w0=family, x1=sockaddr, w2=length. Share a single connect deadline
// across all candidate addresses including DNS and TLS negotiation.
.Ldial:
    stp x29,x30,[sp,#-48]!
    stp x0,x1,[sp,#16]
    str w2,[sp,#32]
    bl .Lremaining
    tbnz x0,#63,.Ldial_out
    ldr w0,[sp,#16]
    mov w1,#0x801
    movk w1,#8,lsl #16            // STREAM | NONBLOCK | CLOEXEC
    mov w2,#6
    bl socket
    tbnz w0,#31,.Lrefused
    str w0,[x19,#FD]
    ldr x1,[sp,#24]
    ldr w2,[sp,#32]
    bl connect
    cbz w0,.Ldial_ok
    bl __errno_location
    ldr w9,[x0]
    cmp w9,#110
    b.eq .Ldial_timeout
    cmp w9,#115
    b.eq .Lpending
    cmp w9,#4
    b.ne .Lretry_address
.Lpending:
    mov w0,#4
    bl .Lwait
    cmn x0,#28
    b.eq .Ldial_timeout
    cbnz x0,.Lretry_address
    ldr w0,[x19,#FD]
    mov w1,#1
    mov w2,#4
    add x3,sp,#36
    mov w9,#4
    str w9,[sp,#40]
    add x4,sp,#40
    bl getsockopt
    cbnz w0,.Lretry_address
    ldr w9,[sp,#36]
    cbz w9,.Ldial_ok
    cmp w9,#110
    b.eq .Ldial_timeout
.Lretry_address:
    bl .Lrelease
    cbnz x0,.Ldial_out
.Lrefused:
    mov x0,#-7
    b .Ldial_out
.Ldial_timeout:
    mov x0,#-28
    b .Ldial_out
.Ldial_ok:
    mov x0,xzr
.Ldial_out:
    ldp x29,x30,[sp],#48
    ret

// Reject empty labels, leading dots, wildcards, non-ASCII name bytes
// and labels that begin or end in a hyphen. Optional final root dot.
.Ldns_name:
    add x9,x19,#HOST
    sub x10,x21,#1
    ldrb w11,[x9,x10]
    cmp w11,#46
    csel x10,x10,x21,eq
    cmp x10,#253
    b.hi .Lname_limit
    mov x11,xzr
    mov x12,xzr
    mov w13,wzr
.Llabel:
    cmp x11,x10
    b.eq .Llast_label
    ldrb w14,[x9,x11]
    add x11,x11,#1
    cmp w14,#46
    b.eq .Lseparator
    cmp w14,#45
    b.ne .Lalnum
    cbz x12,.Lbad_name
    b .Lnext_byte
.Lalnum:
    sub w15,w14,#48
    cmp w15,#9
    b.ls .Lnext_byte
    orr w15,w14,#32
    sub w15,w15,#97
    cmp w15,#25
    b.hi .Lbad_name
.Lnext_byte:
    add x12,x12,#1
    cmp x12,#63
    b.hi .Lbad_name
    mov w13,w14
    b .Llabel
.Lseparator:
    cbz x12,.Lbad_name
    cmp w13,#45
    b.eq .Lbad_name
    mov x12,xzr
    b .Llabel
.Llast_label:
    cbz x12,.Lbad_name
    cmp w13,#45
    b.eq .Lbad_name
    mov x0,xzr
    ret
.Lbad_name:
    mov x0,#-2
    ret
.Lname_limit:
    mov x0,#-63
    ret

// glibc can finish an already running request after gai_cancel returns.
// PENDING keeps its pointers and gaicb alive across timeouts. Do not
// recycle these slots until gai_error confirms the worker has finished.
.Lreap:
    ldr w9,[x19,#PENDING]
    cbnz w9,.Lhave_job
    mov x0,xzr
    ret
.Lhave_job:
    stp x29,x30,[sp,#-16]!
    add x0,x19,#REQUEST
    bl gai_error
    cmn w0,#100
    b.eq .Lstill_running
    cbnz w0,.Lreaped
    ldr x0,[x19,#REQUEST+24]
    cbz x0,.Lreaped
    bl freeaddrinfo
.Lreaped:
    str wzr,[x19,#PENDING]
    mov x0,xzr
    b .Lreap_out
.Lstill_running:
    mov x0,#-28
.Lreap_out:
    ldp x29,x30,[sp],#16
    ret

.Lresolve:
    stp x29,x30,[sp,#-32]!
    add x9,x19,#HOST
    add x10,x19,#HINTS
    mov w11,#1
    str w11,[x10,#8]              // SOCK_STREAM
    mov w11,#6
    str w11,[x10,#12]             // IPPROTO_TCP
    add x11,x19,#REQUEST
    stp x9,xzr,[x11]
    stp x10,xzr,[x11,#16]
    stp xzr,xzr,[x11,#32]
    str xzr,[x11,#48]
    str x11,[x19,#LIST]
    mov w0,#1                     // GAI_NOWAIT
    add x1,x19,#LIST
    mov w2,#1
    mov x3,xzr
    bl getaddrinfo_a
    cbnz w0,.Ldns_error
    mov w9,#1
    str w9,[x19,#PENDING]
.Lresolve_wait:
    add x0,x19,#REQUEST
    bl gai_error
    cmn w0,#100                   // EAI_INPROGRESS
    b.ne .Lresolved
    bl .Lremaining
    tbnz x0,#63,.Lcancel
    mov x9,#1000
    udiv x10,x0,x9
    msub x11,x10,x9,x0
    mul x11,x11,x9
    mul x11,x11,x9
    stp x10,x11,[sp,#16]
    add x0,x19,#LIST
    mov w1,#1
    add x2,sp,#16
    bl gai_suspend
    // Completion, interruption, timeout and completion-before-wait all
    // recheck the actual request state against the absolute deadline.
    cbz w0,.Lresolve_wait
    cmn w0,#104
    b.eq .Lresolve_wait
    cmn w0,#103
    b.eq .Lresolve_wait
    cmn w0,#3
    b.eq .Lresolve_wait
    add x0,x19,#REQUEST
    bl gai_cancel
    bl .Lreap
    b .Ldns_error
.Lresolved:
    str wzr,[x19,#PENDING]
    cbnz w0,.Ldns_error
    ldr x0,[x19,#REQUEST+24]
    cbnz x0,.Lresolve_out
.Ldns_error:
    bl .Lremaining
    tbnz x0,#63,.Lresolve_out
    mov x0,#-6
    b .Lresolve_out
.Lcancel:
    add x0,x19,#REQUEST
    bl gai_cancel
    bl .Lreap
    mov x0,#-28
.Lresolve_out:
    ldp x29,x30,[sp],#32
    ret

.section .note.GNU-stack,"",%progbits

// Optional standalone caller for test_transport.py. Absent from the
// production object. Input and output descriptors are regular files.
.ifdef TRANSPORT_PROBE
.bss
.p2align 4
.Lprobe:
    .skip 40                       // op, capacity, a, b, input length
    .skip 8                        // signed result
    .skip 65536                    // request or response
.text
.global _start
.type _start,%function
_start:
    mov x0,#13
    mov x1,#1
    bl signal
    cmn x0,#1
    b.eq .Lprobe_fail
    mov x28,sp
    adrp x19,.Lprobe
    add x19,x19,:lo12:.Lprobe
    add x20,x19,#48
.Lprobe_next:
    mov x0,xzr
    mov x1,x19
    mov x2,#40
    mov x8,#63
    svc #0
    cbz x0,.Lprobe_exit
    cmp x0,#40
    b.ne .Lprobe_fail
    ldr x2,[x19,#32]
    cmp x2,#16,lsl #12
    b.hi .Lprobe_fail
    mov x0,xzr
    mov x1,x20
    mov x8,#63
    svc #0
    cmp x0,x2
    b.ne .Lprobe_fail
    ldp x0,x2,[x19]
    cmp x2,#16,lsl #12
    b.hi .Lprobe_fail
    mov x1,x20
    ldp x3,x4,[x19,#16]
    bl net_transport
    cmp sp,x28
    b.ne .Lprobe_fail
    add x1,x19,#40
    str x0,[x1]
    mov x2,#8
    ldr x9,[x19]
    cmp x9,#3
    b.ne .Lprobe_write
    cmp x0,#0
    b.le .Lprobe_write
    ldr x9,[x19,#8]
    cmp x0,x9
    b.hi .Lprobe_fail
    add x2,x2,x0
.Lprobe_write:
    mov x0,#1
    mov x8,#64
    svc #0
    cmp x0,x2
    b.eq .Lprobe_next
.Lprobe_fail:
    mov x0,#1
.Lprobe_exit:
    mov x8,#94
    svc #0
    brk #0
.size _start,.-_start
.endif
