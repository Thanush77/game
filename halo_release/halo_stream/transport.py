"""Datagram endpoints.

The engine only ever calls send()/recv() on an Endpoint, so the same code path
runs over two different carriers:

  * production  — a *connected* UDP socket (AF_INET, SOCK_DGRAM + connect()).
    Connecting a UDP socket is what a game streamer wants anyway: the kernel
    fixes the peer, so every send is one syscall with no address lookup, and
    stray packets from other hosts are rejected before userspace sees them.

  * measurement — socketpair(AF_UNIX, SOCK_DGRAM). Identical datagram
    semantics (message boundaries, unreliable under buffer pressure, no stream
    framing) with no IP stack. This isolates the engine's own latency from
    network RTT, which is the number you actually want to optimise: RTT is a
    property of where you put the host, not of the code.

`loss` and `reorder` model a lossy path deterministically so the reassembler's
recovery behaviour is testable without waiting for a bad Wi-Fi day.
"""
import socket, random, collections


class Endpoint:
    def __init__(self, sock, loss=0.0, reorder=0.0, seed=0, rcvbuf=1 << 21):
        self.sock = sock
        self.sock.setblocking(False)
        for opt in (socket.SO_RCVBUF, socket.SO_SNDBUF):
            try:
                self.sock.setsockopt(socket.SOL_SOCKET, opt, rcvbuf)
            except OSError:
                pass
        self.loss, self.reorder = loss, reorder
        self.rng = random.Random(seed)
        self._delayed = collections.deque()
        self.sent = self.dropped = self.blocked = 0

    def fileno(self):
        return self.sock.fileno()

    def send(self, data):
        if self.loss and self.rng.random() < self.loss:
            self.dropped += 1
            return
        if self.reorder and self._delayed and self.rng.random() < 0.5:
            self._flush_one()
        if self.reorder and self.rng.random() < self.reorder:
            self._delayed.append(data)       # hold it back one send slot
            return
        self._raw(data)

    def _flush_one(self):
        if self._delayed:
            self._raw(self._delayed.popleft())

    def _raw(self, data):
        try:
            self.sock.send(data)
            self.sent += 1
        except (BlockingIOError, OSError):
            self.blocked += 1                # buffer full == congested link

    def flush(self):
        while self._delayed:
            self._flush_one()

    def recv(self, n=2048):
        try:
            return self.sock.recv(n)
        except (BlockingIOError, OSError):
            return None

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    @property
    def stats(self):
        return {"sent": self.sent, "dropped_by_sim": self.dropped,
                "send_blocked": self.blocked}


def local_pair(loss=0.0, reorder=0.0, seed=0):
    """Two connected datagram endpoints for in-machine measurement."""
    a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    return Endpoint(a, loss=loss, reorder=reorder, seed=seed), Endpoint(b, seed=seed + 1)


def udp_endpoint(bind_addr, peer_addr, loss=0.0, seed=0):
    """Production carrier: a connected UDP socket."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(bind_addr)
    s.connect(peer_addr)
    return Endpoint(s, loss=loss, seed=seed)


def udp_listen(bind_addr, loss=0.0, seed=0, timeout=120.0):
    """Production server side: bind, wait for the client's HELLO, then connect.

    Connecting after the handshake means every later send is a single syscall to
    a fixed peer and packets from anywhere else are dropped by the kernel.
    Returns (endpoint, client_addr).
    """
    import time as _t
    from . import protocol as _P
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(bind_addr)
    s.settimeout(1.0)
    t0 = _t.monotonic()
    while _t.monotonic() - t0 < timeout:
        try:
            buf, addr = s.recvfrom(2048)
        except socket.timeout:
            continue
        if _P.peek_type(buf) == _P.T_CTRL and buf[2] == _P.C_HELLO:
            s.connect(addr)
            return Endpoint(s, loss=loss, seed=seed), addr
    raise TimeoutError("no client HELLO within %.0fs" % timeout)
