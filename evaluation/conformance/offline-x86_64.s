# Development only. The normal host checks bearer authority before I/O.
.include "native/net/host-x86_64.s"
.text
# These fixtures set no deadline and leave no output file to clean up.
signal:
cancel_output:
    xor eax,eax
    ret
# Reaching any transport, output adapter or timer is a failed control.
net_transport:
net_output:
alarm:
timeout_cancel:
    mov edi,125
    mov eax,231
    syscall
    ud2
