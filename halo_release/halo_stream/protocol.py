"""Halo wire protocol.

Three packet types share a 4-byte preamble so a receiver can demultiplex a
single UDP socket:  magic | type | flags | reserved.

Design rules that matter for latency:
  * Video frames are fragmented to fit one datagram inside a 1500-byte MTU.
    Nothing is buffered waiting for a "full" packet.
  * Input is a fixed-size state snapshot, not an event log: a lost input packet
    is superseded by the next one 4 ms later, so input is never retransmitted.
  * Every video fragment carries the capture timestamp, so the client can
    measure true end-to-end latency without a clock handshake on each frame.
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

MTU_PAYLOAD = 1180       # 1180 + 20 header = 1200 B datagram, safe on any path
FEC_GROUP = 7            # data fragments protected by one parity packet (~14% overhead)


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
    m, t, _f, _r, seq, ns, btn, lx, ly, rx, ry = IHDR.unpack_from(buf)
    if m != MAGIC or t != T_INPUT:
        raise ValueError("not an input packet")
    return seq, ns, btn, lx, ly, rx, ry


def pack_ctrl(subtype, payload=b""):
    return CHDR.pack(MAGIC, T_CTRL, subtype, 0) + payload


def peek_type(buf):
    if len(buf) < 4 or buf[0] != MAGIC:
        return None
    return buf[1]


class Reassembler:
    """Rebuilds frames from fragments, repairs single losses per group with XOR
    parity, and abandons frames that can no longer arrive in time.

    A frame is abandoned once `lookahead` newer frames have completed. That is
    the correct trade for interactive video: a late frame has no value, and
    waiting for it would add a permanent frame of latency to everything after.
    """

    def __init__(self, lookahead=2, group=FEC_GROUP):
        self.parts = {}          # frame_id -> {idx: chunk}
        self.meta = {}           # frame_id -> [count, capture_ns, is_key, frame_len]
        self.parity = {}         # frame_id -> {group_idx: (size, parity)}
        self.group = group
        self.newest_done = -1
        self.lookahead = lookahead
        self.ok = self.lost = self.late = self.repaired = 0
        self.parity_unused = 0

    def add(self, buf):
        """Feed one datagram. Returns (frame_id, data, capture_ns, is_key) or None."""
        t = peek_type(buf)
        if t == T_VIDEO:
            return self._add_data(buf)
        if t == T_FEC:
            return self._add_parity(buf)
        return None

    def _add_data(self, buf):
        m, t, flags, _r, fid, idx, cnt, cap = VHDR.unpack_from(buf)
        if fid <= self.newest_done:
            self.late += 1
            return None
        self.parts.setdefault(fid, {})[idx] = buf[VHDR.size:]
        e = self.meta.setdefault(fid, [cnt, cap, False, None])
        e[0], e[1] = cnt, cap
        e[2] = e[2] or bool(flags & F_KEY)
        return self._maybe_complete(fid)

    def _add_parity(self, buf):
        m, t, _f, _r, fid, gidx, gsize, cap, flen = FHDR.unpack_from(buf)
        if fid <= self.newest_done:
            # Parity for a frame that already arrived intact. On a clean link
            # this is every parity packet sent — it is the cost of insurance,
            # not a late fragment.
            self.parity_unused += 1
            return None
        self.parity.setdefault(fid, {})[gidx] = (gsize, buf[FHDR.size:])
        e = self.meta.setdefault(fid, [frag_count_for(flen), cap, False, flen])
        e[1], e[3] = cap, flen
        e[0] = frag_count_for(flen)
        self._repair(fid)
        return self._maybe_complete(fid)

    def _repair(self, fid):
        """Rebuild any group that is missing exactly one fragment."""
        meta = self.meta.get(fid)
        if not meta or meta[3] is None:
            return                       # frame length unknown until parity lands
        cnt, _cap, _key, flen = meta
        have = self.parts.setdefault(fid, {})
        for gidx, (gsize, par) in self.parity.get(fid, {}).items():
            idxs = [gidx * self.group + k for k in range(gsize)]
            missing = [i for i in idxs if i not in have]
            if len(missing) != 1:
                continue                 # 0 = nothing to do, 2+ = XOR cannot help
            acc = int.from_bytes(par, "big")
            for i in idxs:
                if i != missing[0]:
                    acc ^= int.from_bytes(have[i].ljust(MTU_PAYLOAD, b"\x00"), "big")
            rebuilt = acc.to_bytes(MTU_PAYLOAD, "big")
            have[missing[0]] = rebuilt[:frag_len(flen, missing[0], cnt)]
            self.repaired += 1

    def _maybe_complete(self, fid):
        meta = self.meta.get(fid)
        got = self.parts.get(fid)
        if not meta or not got:
            return None
        cnt = meta[0]
        if len(got) != cnt or any(i not in got for i in range(cnt)):
            return None
        data = b"".join(got[i] for i in range(cnt))
        self.parts.pop(fid, None)
        self.parity.pop(fid, None)
        _cnt, cap, key, _flen = self.meta.pop(fid)
        self.newest_done = fid
        self.ok += 1
        self._evict()
        return fid, data, cap, key

    def _evict(self):
        dead = [f for f in self.parts if f < self.newest_done - self.lookahead]
        dead += [f for f in self.parity if f < self.newest_done - self.lookahead
                 and f not in self.parts]
        for f in set(dead):
            self.parts.pop(f, None)
            self.meta.pop(f, None)
            self.parity.pop(f, None)
            self.lost += 1

    @property
    def stats(self):
        return {"frames_ok": self.ok, "frames_lost": self.lost,
                "fragments_late": self.late, "fragments_repaired": self.repaired,
                "parity_unused": self.parity_unused}
