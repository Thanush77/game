#!/usr/bin/env python3
"""Correctness tests for the Halo engine. No device, no network needed.

    python test_halo.py            # all tests
    python test_halo.py -v

These assert behaviour, not just "it ran": byte-exact reassembly, the
zero-added-latency property of the encoder, and that the reassembler abandons
frames instead of stalling.
"""
import sys, unittest, random
sys.path.insert(0, ".")
import numpy as np
from halo_stream import protocol as P
from halo_stream.codec import LowLatencyEncoder, LowLatencyDecoder
from halo_stream.scene import DrivingScene
from halo_stream import transport


class TestFragmentation(unittest.TestCase):
    def _roundtrip(self, payload):
        r = P.Reassembler()
        out = None
        for pkt in P.fragment(7, payload, 123456789, True):
            got = r.add(pkt)
            if got:
                out = got
        self.assertIsNotNone(out, "frame never completed")
        fid, data, cap, key = out
        self.assertEqual(fid, 7)
        self.assertEqual(cap, 123456789)
        self.assertTrue(key)
        self.assertEqual(data, payload, "reassembled bytes differ from input")

    def test_sizes(self):
        for n in (1, 2, P.MTU_PAYLOAD - 1, P.MTU_PAYLOAD, P.MTU_PAYLOAD + 1,
                  P.MTU_PAYLOAD * 3, P.MTU_PAYLOAD * 7 + 13, 250_000):
            with self.subTest(n=n):
                self._roundtrip(bytes(random.getrandbits(8) for _ in range(min(n, 4096))) * max(1, n // 4096)
                                if n > 4096 else bytes(random.getrandbits(8) for _ in range(n)))

    def test_mtu_bound(self):
        pkts = P.fragment(1, b"x" * 100_000, 0, False)
        self.assertTrue(all(len(p) <= 1200 for p in pkts),
                        "a datagram exceeded 1200 bytes and may be IP-fragmented")

    def test_out_of_order(self):
        payload = bytes(random.getrandbits(8) for _ in range(P.MTU_PAYLOAD * 5 + 7))
        pkts = P.fragment(3, payload, 42, False)
        random.Random(0).shuffle(pkts)
        r = P.Reassembler()
        done = [r.add(p) for p in pkts]
        done = [d for d in done if d]
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0][1], payload, "out-of-order reassembly corrupted the frame")

    def test_incomplete_frame_is_abandoned_not_stalled(self):
        r = P.Reassembler(lookahead=2)
        partial = P.fragment(10, b"y" * (P.MTU_PAYLOAD * 4), 0, False)
        for p in partial[:-1]:          # frame 10 is permanently incomplete
            self.assertIsNone(r.add(p))
        for fid in (11, 12, 13, 14):    # later frames must still get through
            for p in P.fragment(fid, b"z" * 50, 0, False):
                r.add(p)
        self.assertGreaterEqual(r.lost, 1, "abandoned frame was not counted as lost")
        self.assertEqual(r.ok, 4, "later frames were blocked by the incomplete one")


class TestFEC(unittest.TestCase):
    """Parity must repair exactly the losses XOR can repair, and no more."""

    def _send(self, payload, drop_idx=(), group=7):
        pkts = P.fragment(5, payload, 99, False)
        payloads = [p[P.VHDR.size:] for p in pkts]
        par = P.fec_packets(5, payloads, 99, len(payload), group)
        r = P.Reassembler(group=group)
        out = None
        for i, pk in enumerate(pkts):
            if i in drop_idx:
                continue
            got = r.add(pk)
            out = got or out
        for pk in par:
            got = r.add(pk)
            out = got or out
        return r, out

    def test_repairs_one_loss_per_group(self):
        payload = bytes(random.getrandbits(8) for _ in range(P.MTU_PAYLOAD * 10 + 55))
        r, out = self._send(payload, drop_idx={0, 8})   # one loss in each group
        self.assertIsNotNone(out, "FEC failed to recover a single-loss group")
        self.assertEqual(out[1], payload, "repaired frame differs from the original")
        self.assertEqual(r.repaired, 2)

    def test_cannot_repair_two_losses_in_one_group(self):
        payload = bytes(random.getrandbits(8) for _ in range(P.MTU_PAYLOAD * 6))
        r, out = self._send(payload, drop_idx={1, 3})   # both in group 0
        self.assertIsNone(out, "claimed a repair XOR cannot actually make")
        self.assertEqual(r.repaired, 0)

    def test_parity_overhead_is_bounded(self):
        payload = b"q" * (P.MTU_PAYLOAD * 21)
        pkts = P.fragment(1, payload, 0, False)
        par = P.fec_packets(1, [p[P.VHDR.size:] for p in pkts], 0, len(payload))
        self.assertEqual(len(par), 3)
        overhead = sum(len(p) for p in par) / sum(len(p) for p in pkts)
        self.assertLess(overhead, 0.20, f"FEC overhead {overhead:.0%} too high")

    def test_frag_len_math(self):
        for flen in (1, P.MTU_PAYLOAD, P.MTU_PAYLOAD + 1, 24_500):
            cnt = P.frag_count_for(flen)
            total = sum(P.frag_len(flen, i, cnt) for i in range(cnt))
            self.assertEqual(total, flen, f"fragment lengths do not sum to {flen}")


class TestInputProtocol(unittest.TestCase):
    def test_roundtrip(self):
        for vals in [(1, 2**63 - 1, 0xDEADBEEF, -32768, 32767, 0, -1),
                     (4294967295, 0, 0, 0, 0, 0, 0)]:
            pkt = P.pack_input(*vals)
            self.assertEqual(len(pkt), 28, "input packet size changed; update Swift")
            self.assertEqual(P.unpack_input(pkt), vals)

    def test_rejects_wrong_type(self):
        with self.assertRaises(ValueError):
            P.unpack_input(P.pack_ctrl(P.C_HELLO) + bytes(24))


class TestCodec(unittest.TestCase):
    W, H = 320, 192

    def test_no_added_frame_latency(self):
        """Each encode() must emit that frame — no lookahead, no reorder buffer.
        This is the single most important property for interactive streaming."""
        enc = LowLatencyEncoder(self.W, self.H, 60, 2_000_000)
        sc = DrivingScene(self.W, self.H, seed=3)
        counts = [len(enc.encode(sc.render(i))) for i in range(20)]
        self.assertTrue(all(c == 1 for c in counts),
                        f"encoder buffered frames: packets per frame = {counts}")

    def test_decode_matches_source(self):
        enc = LowLatencyEncoder(self.W, self.H, 60, 8_000_000)
        dec = LowLatencyDecoder("h264")
        sc = DrivingScene(self.W, self.H, seed=3)
        psnrs = []
        for i in range(12):
            src = sc.render(i)
            for data, _ in enc.encode(src):
                for img in dec.decode(data):
                    mse = np.mean((img.astype(np.float64) - src.astype(np.float64)) ** 2)
                    psnrs.append(10 * np.log10(255.0 ** 2 / max(mse, 1e-9)))
        self.assertGreaterEqual(len(psnrs), 10, "decoder produced too few frames")
        self.assertGreater(float(np.mean(psnrs)), 25.0,
                           f"decoded quality too low: mean PSNR {np.mean(psnrs):.1f} dB")


class TestTransport(unittest.TestCase):
    def test_pair_delivers(self):
        a, b = transport.local_pair()
        self.addCleanup(a.close); self.addCleanup(b.close)
        a.send(b"hello")
        self.assertEqual(b.recv(), b"hello")
        self.assertIsNone(b.recv(), "recv should be non-blocking and return None")

    def test_simulated_loss_is_counted(self):
        a, b = transport.local_pair(loss=0.5, seed=5)
        self.addCleanup(a.close); self.addCleanup(b.close)
        for _ in range(200):
            a.send(b"x" * 100)
        got = 0
        while b.recv() is not None:
            got += 1
        self.assertEqual(got + a.dropped, 200, "packets vanished unaccounted for")
        self.assertGreater(a.dropped, 50)


if __name__ == "__main__":
    unittest.main(verbosity=2)
