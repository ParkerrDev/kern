"""One Linux process per trial, with an optional timed section inside the process."""
from contextlib import ExitStack
import fcntl
import os
import signal
import time

from . import digest
from ..contract import require


def timeout(*_):
    raise TimeoutError("CPU comparison exceeded 30 seconds")


def transfer(fd, marker):
    if os.read(fd, 1) != marker:
        raise ValueError("wrong timing marker")


def launch(path, op, descriptors, timed):
    # Use fresh anonymous files for all three standard streams. Duplicate
    # every source above fd 4 before redirecting any child descriptors.
    with ExitStack() as stack:
        child = stack.enter_context(ExitStack())
        if timed:
            rx, go = os.pipe()
            ready, tx = os.pipe()
            for fd in (go, ready):
                stack.callback(os.close, fd)
            for fd in (rx, tx):
                child.callback(os.close, fd)
            descriptors = [*descriptors,rx,tx]
        actions = []
        for index, fd in enumerate(descriptors):
            saved = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 5)
            child.callback(os.close, saved)
            actions.append((os.POSIX_SPAWN_DUP2,saved,index))
        stack.callback(signal.signal, signal.SIGALRM, signal.signal(signal.SIGALRM,timeout))
        signal.alarm(30)
        try:
            start = time.monotonic_ns()
            pid = os.posix_spawn(path,["program",op],{"LC_ALL":"C"},file_actions=actions)
            try:
                prepared = None
                if timed:
                    child.close()
                    transfer(ready,b"R")
                    begin = time.monotonic_ns()
                    require(os.write(go,b"G") == 1, "missing start")
                    transfer(ready,b"D")
                    prepared = time.monotonic_ns() - begin
                    require(os.write(go,b"G") == 1, "missing acknowledgement")
                _, status, usage = os.wait4(pid,0)
            except BaseException:
                try:
                    os.kill(pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                os.waitpid(pid,0)
                raise
            wall = time.monotonic_ns() - start
        finally:
            signal.alarm(0)
        require(os.waitstatus_to_exitcode(status)==0, "CPU program failed")
        return dict(wall_ns=wall,prepared_ns=prepared,exit=0,
                    user_us=round(usage.ru_utime*1e6),system_us=round(usage.ru_stime*1e6),
                    maxrss_kib=usage.ru_maxrss)


def trial(image, vector, expected, prepared):
    with ExitStack() as stack:
        files = []
        for name in ("input","output","errors"):
            fd = os.memfd_create(name)
            stack.callback(os.close, fd)
            files.append(fd)
        source, sink, errors = files
        require(os.write(source,vector.packet) == len(vector.packet), "short input")
        os.lseek(source,0,os.SEEK_SET)
        info = launch(image, vector.operation, files, prepared)
        require(os.fstat(errors).st_size==0 and os.fstat(sink).st_size==len(expected), "bad streams")
        data = os.pread(sink,len(expected),0)
        require(data==expected, "wrong reply for " + vector.operation + "/" + vector.label)
        return dict(**info,output=digest(data))
