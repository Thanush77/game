"""Additional hostile/reordered wire controls; no game or account access."""
import random
import unittest
from halo_stream import protocol as P

class ProtocolRecoveryTests(unittest.TestCase):
    @staticmethod
    def packets(length=24500,fid=9):
        raw=bytes((i*31)%256 for i in range(length));data=P.fragment(fid,raw,77,False)
        return raw,data,P.fec_packets(fid,[v[P.VHDR.size:] for v in data],77,len(raw))
    def test_early_parity_and_reordered_one_loss_per_group(self):
        for length in (0,1,500,1180,1181,5907,11855,24500):
            raw,data,parity=self.packets(length)
            for seed in range(10):
                packets=[v for i,v in enumerate(data) if i%7!=0]+parity
                random.Random(seed).shuffle(packets);r=P.Reassembler();done=[]
                for packet in packets:
                    got=r.add(packet)
                    if got:done.append(got)
                self.assertEqual(len(done),1,(length,seed));self.assertEqual(done[0][1],raw)
    def test_two_losses_are_not_repaired(self):
        raw,data,parity=self.packets(7080);r=P.Reassembler()
        for packet in parity+[v for i,v in enumerate(data) if i not in (1,3)]:self.assertIsNone(r.add(packet))
        self.assertEqual(r.repaired,0)
    def test_different_timestamp_and_conflicting_duplicate_are_rejected(self):
        raw,data,parity=self.packets(2361);r=P.Reassembler();r.add(data[0])
        bad=bytearray(data[1]);bad[19]^=1;r.add(bad)
        bad=bytearray(data[0]);bad[20]^=1;r.add(bad)
        self.assertEqual(r.invalid,2);r.add(data[1]);self.assertEqual(r.add(data[2])[1],raw)
    def test_pending_frames_remain_bounded(self):
        r=P.Reassembler()
        for fid in range(120):
            _,data,_=self.packets(2360,fid);r.add(data[0])
            self.assertLessEqual(r.stats['buffered_frames'],8)
        self.assertEqual(r.lost,112)
    def test_uint32_rollover(self):
        r=P.Reassembler()
        for fid in (0xFFFFFFFE,0xFFFFFFFF,0,1):self.assertIsNotNone(r.add(P.fragment(fid,b'x',77,False)[0]))
        self.assertIsNone(r.add(P.fragment(0xFFFFFFFF,b'x',77,False)[0]));self.assertEqual(r.ok,4)
    def test_malformed_packet_storm_is_bounded(self):
        rng=random.Random(817);r=P.Reassembler()
        for _ in range(5000):
            length=rng.randrange(0,1300);packet=bytearray(rng.randbytes(length))
            if length>=4:packet[:2]=bytes([P.MAGIC,rng.choice([P.T_VIDEO,P.T_FEC])])
            r.add(packet)
            self.assertLessEqual(r.stats['buffered_frames'],8)
        self.assertEqual(r.ok,0);self.assertGreater(r.invalid,4900)
    def test_fec_geometry_and_input_lengths_are_validated(self):
        for length in (0,1,27,29,200):
            with self.assertRaises(ValueError):P.unpack_input(bytes(length))
        with self.assertRaises(ValueError):P.fec_packets(1,[b'x'],77,1180)
        with self.assertRaises(ValueError):P.fragment(1,b'x',77,False,mtu_payload=500)
    def test_late_parity_is_unused_not_data_loss(self):
        raw,data,parity=self.packets();r=P.Reassembler()
        for packet in data+parity:r.add(packet)
        self.assertEqual(r.parity_unused,3);self.assertEqual(r.late,0);self.assertEqual(r.ok,1)

class KeyframeRecoveryTests(unittest.TestCase):
    def test_default_encoder_honors_refresh_with_a_real_keyframe(self):
        from halo_stream.codec import LowLatencyEncoder
        from halo_stream.scene import DrivingScene
        encoder=LowLatencyEncoder(320,192,60,2_000_000);scene=DrivingScene(320,192,seed=3)
        encoder.encode(scene.render(0));encoder.encode(scene.render(1));encoder.force_keyframe()
        packets=encoder.encode(scene.render(2))
        self.assertFalse(encoder.intra_refresh)
        self.assertEqual(len(packets),1);self.assertTrue(packets[0][1])

if __name__=='__main__':unittest.main(verbosity=2)
