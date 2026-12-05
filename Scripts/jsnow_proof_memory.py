"""Losslessly park trusted comparison inputs while the native tools run.

Only standard data and local Path values are accepted. The archive stays in
this process's memory; it is never loaded from a game, network, or disk file.
Source/artifact verification and the actual comparison remain unchanged.
"""
import gc
import hashlib
import io
from pathlib import Path,PosixPath,PurePath,PurePosixPath
import pickle
import sys
import zlib

MAX_PICKLE_BYTES=1024*1024*1024


def _check_data(value,seen=None):
    if seen is None:seen=set()
    if id(value)in seen:return
    seen.add(id(value));kind=type(value)
    if kind in (type(None),bool,int,float,str,bytes,bytearray,Path,PosixPath,PurePath,PurePosixPath):return
    if kind is dict:
        for key,item in value.items():_check_data(key,seen);_check_data(item,seen)
    elif kind in (list,tuple,set,frozenset):
        for item in value:_check_data(item,seen)
    else:raise TypeError('Non-data proof input: '+kind.__module__+'.'+kind.__qualname__)


class _ProofUnpickler(pickle.Unpickler):
    def find_class(self,module,name):
        allowed={(kind.__module__,kind.__name__):kind for kind in (Path,PosixPath,PurePath,PurePosixPath)}
        try:return allowed[(module,name)]
        except KeyError:raise pickle.UnpicklingError('Non-data proof global rejected')from None


def pack(value):
    _check_data(value)
    raw=pickle.dumps(value,protocol=5)
    if len(raw)>MAX_PICKLE_BYTES:raise ValueError('Proof archive exceeds the memory bound')
    payload=zlib.compress(raw,1)
    return dict(version=1,payload=payload,payloadSHA256=hashlib.sha256(payload).hexdigest(),rawBytes=len(raw))


def unpack(archive):
    if archive['version']!=1:raise ValueError('Unknown proof archive version')
    n=archive['rawBytes'];payload=archive['payload']
    if type(n)is not int or not 0<n<=MAX_PICKLE_BYTES or type(payload)is not bytes:raise ValueError('Invalid proof archive bounds')
    if hashlib.sha256(payload).hexdigest()!=archive['payloadSHA256']:raise ValueError('Proof archive hash mismatch')
    inflater=zlib.decompressobj();raw=inflater.decompress(payload,n+1)
    if len(raw)!=n or not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:raise ValueError('Invalid proof archive length or stream')
    stream=io.BytesIO(raw);value=_ProofUnpickler(stream).load()
    if stream.read(1):raise ValueError('Trailing proof data rejected')
    _check_data(value);return value


def clear_comparison_caches():
    cleared=[]
    for name,module in list(sys.modules.items()):
        if name.startswith(('compare_jsnow_','reconcile_jsnow_','check_jsnow_')):
            fn=getattr(module,'load_inputs',None);clear=getattr(fn,'cache_clear',None)
            if clear is not None:clear();cleared.append(name)
    gc.collect();return sorted(cleared)
