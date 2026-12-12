// Development only. Use the production host's initial bearer authority.
.include "native/net/host-aarch64.s"
.text
// No pending output or signal actions are needed on the denial path.
signal:
cancel_output:
    mov x0,#0
    ret
net_transport:
net_output:
alarm:
timeout_cancel:
    mov x0,#125
    mov x8,#94
    svc #0
    brk #0
