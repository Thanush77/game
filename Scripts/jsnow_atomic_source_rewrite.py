"""Bounded-memory, atomic replacement of selected generated-source regions."""
import hashlib
import os
from pathlib import Path
import shutil
import stat

CHUNK=1048576


def file_sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb')as f:
        for data in iter(lambda:f.read(CHUNK),b''):h.update(data)
    return h.hexdigest()


def replace_regions(path,text,patches):
    """Leave unchanged files untouched; a failed write retains the old file."""
    path=Path(path)
    if not patches:return False
    cursor=0
    for lo,hi,replacement in patches:
        if not 0<=cursor<=lo<=hi<=len(text)or not isinstance(replacement,str):
            raise ValueError('Invalid or overlapping source patch')
        cursor=hi
    before=path.stat()
    expected=hashlib.sha256();original_bytes=0
    for at in range(0,len(text),CHUNK):
        data=text[at:at+CHUNK].encode('utf-8');expected.update(data);original_bytes+=len(data)
    if before.st_size!=original_bytes or file_sha(path)!=expected.hexdigest():
        raise ValueError('Generated source changed before rewrite')
    output_bytes=original_bytes+sum(len(value.encode('utf-8'))-len(text[lo:hi].encode('utf-8'))for lo,hi,value in patches)
    if shutil.disk_usage(path.parent).free<output_bytes+16777216:
        raise OSError(28,'Insufficient temporary source space')
    temporary=path.with_name(path.name+'.rewrite')
    created=False
    try:
        with temporary.open('x',encoding='utf-8',newline='')as stream:
            created=True;written=hashlib.sha256()
            def emit(value):
                for at in range(0,len(value),CHUNK):
                    part=value[at:at+CHUNK];stream.write(part);written.update(part.encode('utf-8'))
            cursor=0
            for lo,hi,value in patches:
                for at in range(cursor,lo,CHUNK):emit(text[at:min(lo,at+CHUNK)])
                emit(value);cursor=hi
            for at in range(cursor,len(text),CHUNK):emit(text[at:at+CHUNK])
        assert temporary.stat().st_size==output_bytes and file_sha(temporary)==written.hexdigest()
        assert file_sha(path)==expected.hexdigest()
        os.chmod(temporary,stat.S_IMODE(before.st_mode))
        after=temporary.stat();assert (after.st_uid,after.st_gid)==(before.st_uid,before.st_gid)
        os.replace(temporary,path)
    finally:
        if created and temporary.exists():temporary.unlink()
    return True
