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


def constant_delay(options, ms):
    # Recent iproute2 explicitly serializes inactive jitter, ECN and gap.
    delay = options.get("delay")
    if not isinstance(delay, dict) or delay.get("delay") != ms / 2000:
        return False
    if set(delay) - {"delay", "jitter", "correlation"}:
        return False
    if delay.get("jitter", 0) != 0 or delay.get("correlation", 0) != 0:
        return False
    if set(options) - {"delay", "limit", "seed", "ecn", "gap"}:
        return False
    return (options.get("limit", 1000) == 1000 and options.get("seed", 5003) == 5003
            and options.get("ecn", False) is False and options.get("gap", 0) == 0)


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
        if constant_delay(rows[0]["options"], ms):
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
