"""Halo wire protocol.

Three packet types share a 4-byte preamble so a receiver can demultiplex a
single UDP socket:  magic | type | flags | reserved.

Design rules that matter for latency:
  * Video frames are fragmented to fit one datagram inside a 1500-byte MTU.
    Nothing is buffered waiting for a "full" packet.
  * Input is a fixed-size state snapshot, not an event log: a lost input packet
    is superseded by the next one 4 ms later, so input is never retransmitted.
  * Capture timestamps use the host's monotonic clock. Comparing them with a
    different machine's uptime is not a valid end-to-end latency measurement.
"""
import struct

MAGIC = 0xA1
T_VIDEO, T_INPUT, T_CTRL, T_FEC = 0, 1, 2, 3
F_LAST = 1 << 0          # last fragment of this frame
F_KEY  = 1 << 1          # frame is an IDR / stream start

# magic, type, flags, reserved, frame_id, frag_idx, frag_count, capture_ns
VHDR = struct.Struct("!BBBBIHHQ")
# magic, type, flags, reserved, seq, client_ns, buttons, lx, ly, rx, ry
IHDR = struct.Struct("!BBBBIQIhhhh")
# magic, type, subtype, reserved
CHDR = struct.Struct("!BBBB")
# magic, type, flags, rsv, frame_id, group_idx, group_size, capture_ns, frame_len
FHDR = struct.Struct("!BBBBIHHQI")

C_HELLO, C_INTRA_REQ, C_STATS, C_BYE = 0, 1, 2, 3
# frames_ok, frames_lost, frames_late, jitter_us, client_ns
CSTATS = struct.Struct("!IIIIQ")

MTU_PAYLOAD = 1180       # data is 1200 B; parity is 1204 B, before IP/UDP headers
FEC_GROUP = 7            # data fragments protected by one parity packet (~14% overhead)
MAX_DATAGRAM = FHDR.size + MTU_PAYLOAD
MAX_FRAME_BYTES = 4 * 1024 * 1024
MAX_FRAGMENTS = (MAX_FRAME_BYTES + MTU_PAYLOAD - 1) // MTU_PAYLOAD
MAX_PENDING_FRAMES = 8


def frag_len(frame_len, idx, count):
    """Length of fragment `idx` — every fragment is full except the last."""
    return MTU_PAYLOAD if idx < count - 1 else frame_len - (count - 1) * MTU_PAYLOAD


def frag_count_for(frame_len):
    return max(1, (frame_len + MTU_PAYLOAD - 1) // MTU_PAYLOAD)


def fec_packets(frame_id, payloads, capture_ns, frame_len, group=FEC_GROUP):
    """XOR parity packets, one per group of `group` fragments.

    Why this exists: a 24 kB frame at 720p spans ~21 datagrams, so an
    independent 1% *packet* loss becomes ~19% *frame* loss (0.99^21 = 0.81),
    and every lost frame breaks the decoder's reference chain until the next
    refresh. Measured without FEC: 53.8% of frames displayed at 1% loss.

    One parity packet per 7 fragments recovers any single loss in that group,
    which takes per-group survival from 0.99^7 = 0.932 to 0.997, for 14% extra
    bandwidth. Two losses in one group are still unrecoverable — that is the
    trade XOR makes against Reed-Solomon, which costs far more CPU.
    """
    if not 1 <= group <= 64 or not 0 <= frame_len <= MAX_FRAME_BYTES:
        raise ValueError("invalid FEC geometry")
    count = frag_count_for(frame_len)
    if len(payloads) != count or any(len(p) != frag_len(frame_len, i, count) for i, p in enumerate(payloads)):
        raise ValueError("payload lengths do not match the frame")
    out = []
    for g0 in range(0, len(payloads), group):
        grp = payloads[g0:g0 + group]
        acc = 0
        for ch in grp:
            acc ^= int.from_bytes(ch.ljust(MTU_PAYLOAD, b"\x00"), "big")
        out.append(FHDR.pack(MAGIC, T_FEC, 0, 0, frame_id, g0 // group,
                             len(grp), capture_ns, frame_len)
                   + acc.to_bytes(MTU_PAYLOAD, "big"))
    return out


def fragment(frame_id, data, capture_ns, is_key, mtu_payload=MTU_PAYLOAD):
    """Split one encoded frame into MTU-safe datagrams."""
    if mtu_payload != MTU_PAYLOAD or len(data) > MAX_FRAME_BYTES:
        raise ValueError("unsupported fragment geometry or frame size")
    n = max(1, (len(data) + mtu_payload - 1) // mtu_payload)
    if n > 0xFFFF:
        raise ValueError(f"frame {frame_id} needs {n} fragments (>65535)")
    out = []
    for i in range(n):
        chunk = data[i * mtu_payload:(i + 1) * mtu_payload]
        flags = (F_LAST if i == n - 1 else 0) | (F_KEY if is_key else 0)
        out.append(VHDR.pack(MAGIC, T_VIDEO, flags, 0, frame_id, i, n, capture_ns) + chunk)
    return out


def pack_input(seq, client_ns, buttons, lx, ly, rx, ry):
    return IHDR.pack(MAGIC, T_INPUT, 0, 0, seq, client_ns, buttons, lx, ly, rx, ry)


def unpack_input(buf):
    if len(buf) != IHDR.size:
        raise ValueError("invalid input packet size")
    m, t, _f, _r, seq, ns, btn, lx, ly, rx, ry = IHDR.unpack_from(buf)
    if m != MAGIC or t != T_INPUT or _f or _r:
        raise ValueError("not an input packet")
    return seq, ns, btn, lx, ly, rx, ry


def pack_ctrl(subtype, payload=b""):
    return CHDR.pack(MAGIC, T_CTRL, subtype, 0) + payload


def peek_type(buf):
    if len(buf) < 4 or buf[0] != MAGIC:
        return None
    return buf[1]


def serial_after(a, b):
    """UInt32 serial order, including rollover (distances below half a cycle)."""
    return 0 < ((a - b) & 0xFFFFFFFF) < 0x80000000


class Reassembler:
    """Bounded unordered data/parity assembly. One XOR repair per group only.

    The byte layout remains the supplied format. Invalid/conflicting packets
    are refused before allocation. No clocks from different hosts are compared.
    """
    def __init__(self, lookahead=2, group=FEC_GROUP, max_pending=MAX_PENDING_FRAMES):
        if not 0 <= lookahead <= 64 or not 1 <= group <= 64 or not 1 <= max_pending <= MAX_PENDING_FRAMES:
            raise ValueError("invalid assembly limits")
        self.parts, self.meta, self.parity = {}, {}, {}
        self.order = []
        self.group, self.lookahead, self.max_pending = group, lookahead, max_pending
        self.newest_done = None
        self.ok = self.lost = self.late = self.repaired = self.parity_unused = self.invalid = 0

    def add(self, buf):
        if len(buf) < 4 or buf[0] != MAGIC:
            self.invalid += 1
            return None
        if buf[1] == T_VIDEO:
            return self._add_data(buf)
        if buf[1] == T_FEC:
            return self._add_parity(buf)
        return None

    def _reject(self):
        self.invalid += 1
        return None

    def _stale(self, fid):
        return self.newest_done is not None and not serial_after(fid, self.newest_done)

    def _drop(self, fid, lost=False):
        self.parts.pop(fid, None)
        self.meta.pop(fid, None)
        self.parity.pop(fid, None)
        self.order.remove(fid)
        if lost:
            self.lost += 1

    def _create(self, fid, cnt, cap):
        if fid not in self.meta:
            if len(self.order) >= self.max_pending:
                self._drop(self.order[0], lost=True)
            self.order.append(fid)
            self.meta[fid] = [cnt, cap, None, None]
            self.parts[fid] = {}
            self.parity[fid] = {}
        return self.meta[fid]

    def _add_data(self, buf):
        if not VHDR.size <= len(buf) <= VHDR.size + MTU_PAYLOAD:
            return self._reject()
        _m, _t, flags, reserved, fid, idx, cnt, cap = VHDR.unpack_from(buf)
        size = len(buf) - VHDR.size
        if (reserved or flags & ~(F_LAST | F_KEY) or not 1 <= cnt <= MAX_FRAGMENTS or idx >= cnt
                or bool(flags & F_LAST) != (idx == cnt - 1)
                or (idx < cnt - 1 and size != MTU_PAYLOAD)
                or (size == 0 and cnt != 1)):
            return self._reject()
        if self._stale(fid):
            self.late += 1
            return None
        key = bool(flags & F_KEY)
        flen = (cnt - 1) * MTU_PAYLOAD + size if idx == cnt - 1 else None
        if flen is not None and flen > MAX_FRAME_BYTES:
            return self._reject()
        previous = self.meta.get(fid)
        if previous and (previous[0] != cnt or previous[1] != cap
                         or (previous[2] is not None and previous[2] != key)
                         or (previous[3] is not None and (size != frag_len(previous[3], idx, cnt)
                             or (flen is not None and previous[3] != flen)))):
            return self._reject()
        payload = buf[VHDR.size:]
        old = self.parts.get(fid, {}).get(idx)
        if old is not None and old != payload:
            return self._reject()
        meta = self._create(fid, cnt, cap)
        meta[2] = key
        if flen is not None:
            meta[3] = flen
        self.parts[fid][idx] = payload
        # Critical: early parity must be retried when later data leaves one hole.
        self._repair(fid, idx // self.group)
        return self._maybe_complete(fid)

    def _add_parity(self, buf):
        if len(buf) != MAX_DATAGRAM:
            return self._reject()
        _m, _t, flags, reserved, fid, gidx, gsize, cap, flen = FHDR.unpack_from(buf)
        cnt = frag_count_for(flen)
        start = gidx * self.group
        if (reserved or flags or flen > MAX_FRAME_BYTES or start >= cnt
                or gsize != min(self.group, cnt - start)):
            return self._reject()
        if self._stale(fid):
            self.parity_unused += 1
            return None
        previous = self.meta.get(fid)
        if previous and (previous[0] != cnt or previous[1] != cap or (previous[3] is not None and previous[3] != flen)):
            return self._reject()
        if any(len(data) != frag_len(flen, idx, cnt) for idx, data in self.parts.get(fid, {}).items()):
            return self._reject()
        value = (gsize, buf[FHDR.size:])
        old = self.parity.get(fid, {}).get(gidx)
        if old is not None and old != value:
            return self._reject()
        meta = self._create(fid, cnt, cap)
        meta[3] = flen
        self.parity[fid][gidx] = value
        self._repair(fid, gidx)
        return self._maybe_complete(fid)

    def _repair(self, fid, gidx):
        cnt, _cap, _key, flen = self.meta[fid]
        item = self.parity[fid].get(gidx)
        if flen is None or item is None:
            return
        gsize, parity = item
        indexes = range(gidx * self.group, gidx * self.group + gsize)
        have = self.parts[fid]
        missing = [i for i in indexes if i not in have]
        if len(missing) != 1:
            return                      # XOR cannot infer two unknown fragments.
        acc = int.from_bytes(parity, "big")
        for i in indexes:
            if i != missing[0]:
                acc ^= int.from_bytes(have[i].ljust(MTU_PAYLOAD, b"\x00"), "big")
        have[missing[0]] = acc.to_bytes(MTU_PAYLOAD, "big")[:frag_len(flen, missing[0], cnt)]
        self.repaired += 1

    def _maybe_complete(self, fid):
        cnt, cap, key, flen = self.meta[fid]
        got = self.parts[fid]
        if len(got) != cnt:
            return None
        data = b"".join(got[i] for i in range(cnt))
        if len(data) > MAX_FRAME_BYTES or (flen is not None and len(data) != flen):
            self._drop(fid, lost=True)
            return self._reject()
        self._drop(fid)
        self.newest_done = fid
        self.ok += 1
        for old in list(self.order):
            age = (fid - old) & 0xFFFFFFFF
            if self.lookahead < age < 0x80000000:
                self._drop(old, lost=True)
        return fid, data, cap, bool(key)

    @property
    def stats(self):
        buffered = sum(len(v) for chunks in self.parts.values() for v in chunks.values())
        buffered += sum(len(v[1]) for groups in self.parity.values() for v in groups.values())
        return {"frames_ok": self.ok, "frames_lost": self.lost, "fragments_late": self.late,
                "fragments_repaired": self.repaired, "parity_unused": self.parity_unused,
                "packets_invalid": self.invalid, "buffered_frames": len(self.meta), "buffered_bytes": buffered}
