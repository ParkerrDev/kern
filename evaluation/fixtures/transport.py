"""Public, loopback-only transport setup. Never modify the host's link policy."""
from contextlib import contextmanager
import json
import shutil
import socket
import subprocess

from common import Unavailable


def isolated():
    if {name for _, name in socket.if_nameindex()} != {"lo"}:
        raise Unavailable("requires a separate evaluator network namespace with only loopback")


def check_delay(ms):
    if ms:
        isolated()
    if not shutil.which("tc"):
        raise Unavailable("tc required to check the loopback qdisc")
    data = subprocess.check_output(["tc", "-j", "qdisc", "show", "dev", "lo"])
    rows = [r for r in json.loads(data) if r.get("root")]
    if len(rows) == 1 and not ms and rows[0]["kind"] == "noqueue":
        return
    if len(rows) == 1 and rows[0]["kind"] == "netem":
        options = rows[0]["options"]
        delay = options.get("delay", {})
        if (isinstance(delay, dict) and delay.get("delay") == ms / 2000
                and set(delay) <= {"delay"} and set(options) <= {"delay", "limit"}):
            return
    raise Unavailable(f"requires an isolated loopback netem qdisc with {ms / 2:g} ms each way")


@contextmanager
def connect_timeout(args):
    """One waiting connection on a local zero-backlog listener. Check setup first."""
    with socket.socket() as server, socket.socket() as held, socket.socket() as probe:
        server.bind(("127.0.0.1", 0))
        server.listen(0)
        addr = server.getsockname()
        held.settimeout(1)
        held.connect(addr)
        probe.settimeout(0.1)
        try:
            probe.connect(addr)
        except TimeoutError:
            yield [arg.replace(":PORT/", f":{addr[1]}/") for arg in args], []
            return
        raise Unavailable("kernel permits more queued connections than the fixture expects")


@contextmanager
def refusal(args):
    isolated()
    # The evaluator must provide an authoritative negative answer for the reserved name.
    try:
        socket.getaddrinfo("kern-fixture.invalid", 80)
    except socket.gaierror as exc:
        if exc.errno == socket.EAI_NONAME:
            yield args, []
            return
    raise Unavailable("isolated resolver must return EAI_NONAME for kern-fixture.invalid")
