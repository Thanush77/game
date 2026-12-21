import json
from pathlib import Path
import stat
import os
import signal
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from jsnow.Bakery import area_sources as S
from jsnow.Bakery.area_sources import stage_source, SourceError


class SourceTests(unittest.TestCase):
    def test_symlink_swap_after_inventory_cannot_read_outside(self):
        for swap_parent in (False,True):
            with self.subTest(parent=swap_parent), tempfile.TemporaryDirectory() as d:
                p=Path(d); src=p/'src'; src.mkdir(); (src/'nested').mkdir()
                (src/'nested'/'area.obj').write_bytes(b'owned')
                outside=p/'outside'; outside.mkdir(); (outside/'area.obj').write_bytes(b'private')
                real_inventory=S.inventory
                def swapping(root,*args):
                    result=real_inventory(root,*args)
                    if root==src:
                        (src/'nested'/'area.obj').unlink()
                        if swap_parent:
                            (src/'nested').rmdir(); (src/'nested').symlink_to(outside,target_is_directory=True)
                        else: (src/'nested'/'area.obj').symlink_to(outside/'area.obj')
                    return result
                with patch.object(S,'inventory',swapping), self.assertRaises(SourceError):
                    stage_source(src,p/'out')
                self.assertFalse((p/'out').exists())

    def test_interrupted_exporter_is_reaped(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); src=p/'file.protected'; src.write_bytes(b'data'); cfg=p/'adapter.json'
            cfg.write_text(json.dumps(dict(executable=sys.executable,arguments=['-c','import time; time.sleep(60)','{output}'])))
            real_popen=subprocess.Popen; started=[]
            def interrupted(*args,**kwargs):
                proc=real_popen(*args,**kwargs); started.append(proc); real_wait=proc.wait; calls=0
                def wait(*a,**kw):
                    nonlocal calls
                    calls+=1
                    if calls==1: raise KeyboardInterrupt()
                    return real_wait(*a,**kw)
                proc.wait=wait; return proc
            try:
                with patch.object(S.subprocess,'Popen',interrupted), self.assertRaises(KeyboardInterrupt):
                    stage_source(src,p/'out',exporter=cfg)
                self.assertIsNotNone(started[0].poll(),'Detached exporter survived interruption')
            finally:
                for proc in started:
                    if proc.poll() is None: os.killpg(proc.pid,signal.SIGKILL); proc.wait()
    def test_directory_copies_and_hashes_without_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); s=p/'src'; s.mkdir(); (s/'area.obj').write_bytes(b'geometry')
            r=stage_source(s,p/'out')
            self.assertEqual((r['root']/'area.obj').read_bytes(),b'geometry')
            self.assertEqual(len(r['files'][0]['sha256']),64)
            self.assertEqual((s/'area.obj').read_bytes(),b'geometry')

    def test_zip_rejects_traversal_links_duplicates_and_limits(self):
        for names in (['../escape'],['/escape'],['a','A'],['a','a/b'],['a\\b'],['C:/escape']):
            with self.subTest(names=names), tempfile.TemporaryDirectory() as d:
                p=Path(d); z=p/'test.zip'
                with zipfile.ZipFile(z,'w') as f:
                    for n in names: f.writestr(n,b'123')
                with self.assertRaises(SourceError): stage_source(z,p/'out')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); z=p/'test.zip'
            with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f: f.writestr('large.obj',b'x'*100)
            with self.assertRaises(SourceError): stage_source(z,p/'out',max_bytes=50)
            with zipfile.ZipFile(z,'w') as f:
                i=zipfile.ZipInfo('link'); i.create_system=3; i.external_attr=(stat.S_IFLNK|0o777)<<16
                f.writestr(i,'outside')
            with self.assertRaises(SourceError): stage_source(z,p/'out2')

    def test_zip_extracts_and_directory_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); z=p/'test.zip'
            with zipfile.ZipFile(z,'w') as f: f.writestr('export/area.obj','v 1 2 3')
            r=stage_source(z,p/'out'); self.assertEqual((r['root']/'export/area.obj').read_text(),'v 1 2 3')
            s=p/'src'; s.mkdir(); (s/'link').symlink_to(z)
            with self.assertRaises(SourceError): stage_source(s,p/'out2')

    def test_explicit_tool_and_failed_tool(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); s=p/'game.protected'; s.write_bytes(b'untouched')
            with self.assertRaises(SourceError): stage_source(s,p/'out')
            config=p/'adapter.json'
            config.write_text(json.dumps(dict(executable=sys.executable, arguments=['-c',"from pathlib import Path; import sys; Path(sys.argv[1],'area.obj').write_text('v 1 2 3')",'{output}'])))
            r=stage_source(s,p/'export',exporter=config)
            self.assertEqual((r['root']/'area.obj').read_text(),'v 1 2 3')
            self.assertEqual(s.read_bytes(),b'untouched')
            config.write_text(json.dumps(dict(executable=sys.executable, arguments=['-c',"raise RuntimeError('private credential')",'{input}','{output}'])))
            with self.assertRaises(SourceError) as e: stage_source(s,p/'failed',exporter=config)
            self.assertNotIn('private credential',str(e.exception))

    def test_existing_destination_and_bad_limits_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); s=p/'src'; s.mkdir(); (s/'area.ply').write_bytes(b'data')
            out=p/'out'; out.mkdir(); (out/'keep').write_bytes(b'keep')
            with self.assertRaises(SourceError): stage_source(s,out)
            self.assertEqual((out/'keep').read_bytes(),b'keep')
            with self.assertRaises(SourceError): stage_source(s,p/'bad',max_bytes=0)


if __name__=='__main__': unittest.main()
