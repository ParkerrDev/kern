"""Keep a Kern controller alive while an application draws from a cached animation."""

import subprocess
import time

from . import protocol as wire


class Player:
    """Open one controller per view. The source cache can be shared by many views."""

    def __init__(self, cache, command):
        if cache is not None and len(cache.ids) != len(cache.ends):
            raise ValueError("interactive playback requires every frame in the cache")
        self.cache = cache
        self.command = command
        self._child = None

    def __enter__(self):
        if self._child is not None:
            raise RuntimeError("player already open")
        self._child = subprocess.Popen(
            self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        )
        try:
            self._send(self.cache.ends if self.cache is not None else (), ())
        except BaseException:
            self.close()
            raise
        return self

    def close(self):
        if self._child is not None:
            child, self._child = self._child, None
            with child:
                try:
                    child.communicate(timeout=3)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.communicate()
            if child.returncode:
                raise RuntimeError(
                    f"playback controller exited with status {child.returncode}"
                )

    def __exit__(self, *exc):
        self.close()

    def _send(self, ends, events):
        child = self._child
        if child is None:
            raise RuntimeError("player is closed")
        payload = wire.request(ends, events)
        child.stdin.write(wire.framed(payload))
        child.stdin.flush()
        prefix = child.stdout.read(wire.LENGTH.size)
        expected = wire.REPLY.size + len(events) * wire.SNAP.size
        if prefix != wire.LENGTH.pack(expected):
            raise ValueError("missing or invalid transaction length")
        timeline = ends or (() if self.cache is None else self.cache.ends)
        return wire.snapshots(child.stdout.read(expected), timeline, len(events))

    def attach(self, cache):
        if self.cache is not None:
            raise ValueError("a timeline is already attached")
        if len(cache.ids) != len(cache.ends):
            raise ValueError("interactive playback requires every frame in the cache")
        self._send(cache.ends, ())
        self.cache = cache

    def batch(self, events):
        if self.cache is None and any(e.action == "paint" for e in events):
            raise ValueError("attach a cache before painting")
        return self._send((), events)

    def update(self, action, value=None, *, wall_ns=None):
        wall = time.monotonic_ns() if wall_ns is None else wall_ns
        return self.batch([wire.Event(action, wall, value)])[0]

    def paint(self, now, *, wall_ns=None):
        state = self.update("paint", now, wall_ns=wall_ns)
        return state, self.cache.texture(state.frame)
