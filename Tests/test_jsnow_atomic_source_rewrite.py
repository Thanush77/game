import errno
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Scripts'))
from jsnow_atomic_source_rewrite import replace_regions


class AtomicSourceRewrite(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'generated.c'
        self.text='A'*1100000+'old'+'B'*1100000
        self.path.write_text(self.text)

    def test_unchanged_file_keeps_inode_and_time(self):
        before=self.path.stat()
        self.assertFalse(replace_regions(self.path,self.text,[]))
        after=self.path.stat()
        self.assertEqual((before.st_ino,before.st_mtime_ns),(after.st_ino,after.st_mtime_ns))

    def test_large_replacement_matches_and_preserves_mode(self):
        self.path.chmod(0o640)
        self.assertTrue(replace_regions(self.path,self.text,[(1100000,1100003,'new-value')]))
        self.assertEqual(self.path.read_text(),self.text[:1100000]+'new-value'+self.text[1100003:])
        self.assertEqual(self.path.stat().st_mode&0o777,0o640)

    def test_full_disk_keeps_original_and_removes_partial_temporary(self):
        original=self.path.read_bytes();open_path=Path.open;triggered=[]
        class Full:
            def __init__(self,stream):self.stream=stream
            def __enter__(self):self.stream.__enter__();return self
            def __exit__(self,*args):return self.stream.__exit__(*args)
            def write(self,text):
                self.stream.write(text[:5]);triggered.append(True)
                raise OSError(errno.ENOSPC,'injected full disk')
        def opened(path,*args,**kwargs):
            stream=open_path(path,*args,**kwargs)
            return Full(stream)if path.name.endswith('.rewrite')and args and args[0]=='x'else stream
        with patch.object(Path,'open',opened):
            with self.assertRaises(OSError)as raised:replace_regions(self.path,self.text,[(1,2,'changed')])
        self.assertEqual(raised.exception.errno,errno.ENOSPC)
        self.assertTrue(triggered)
        self.assertEqual(self.path.read_bytes(),original)
        self.assertFalse(self.path.with_name('generated.c.rewrite').exists())

    def test_existing_temporary_is_preserved(self):
        temporary=self.path.with_name('generated.c.rewrite');temporary.write_text('keep me')
        with self.assertRaises(FileExistsError):replace_regions(self.path,self.text,[(1,2,'changed')])
        self.assertEqual(temporary.read_text(),'keep me')
        self.assertEqual(self.path.read_text(),self.text)

    def test_overlapping_regions_reject(self):
        with self.assertRaises(ValueError):replace_regions(self.path,self.text,[(1,4,'x'),(3,5,'y')])
        self.assertEqual(self.path.read_text(),self.text)

    def test_changed_input_is_preserved(self):
        self.path.write_text('newer content')
        with self.assertRaises(ValueError):replace_regions(self.path,self.text,[(1,2,'x')])
        self.assertEqual(self.path.read_text(),'newer content')


if __name__=='__main__':unittest.main()
