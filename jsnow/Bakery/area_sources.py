"""Bounded preparation inputs. No implicit tools, network fetches or protection bypass."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import signal
import stat
import subprocess
import tempfile
import unicodedata
import zipfile


class SourceError(ValueError):
    pass


MODELS = {'.gltf', '.glb', '.obj', '.ply', '.fbx'}


def safe_name(name):
    if not isinstance(name,str) or not name or '\\' in name or '\x00' in name or ':' in name:
        raise SourceError('Invalid resource path')
    p=PurePosixPath(name)
    if p.is_absolute() or any(x in ('..','.') for x in name.split('/')):
        raise SourceError('Resource path escapes its root')
    return p


def inventory(root, max_bytes, max_files):
    """Validate before copy; never follow links or special files."""
    total=0; entries=[]; names=set()
    for folder, dirs, files in os.walk(root, followlinks=False):
        for name in sorted(dirs+files):
            p=Path(folder)/name; rel=p.relative_to(root).as_posix(); safe_name(rel)
            key=unicodedata.normalize('NFC',rel).casefold()
            if key in names: raise SourceError('Case-conflicting resource names')
            names.add(key)
            mode=p.lstat().st_mode
            if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise SourceError('Links and special files are unsupported')
            if stat.S_ISREG(mode):
                size=p.stat().st_size; total+=size; entries.append((p,rel,size))
                if len(entries)>max_files or total>max_bytes:
                    raise SourceError('Source exceeds file or byte limit')
    return sorted(entries,key=lambda x:x[1])


def copy_inventory(root, destination, max_bytes, max_files):
    """Pin the source root and open every component without following links."""
    root_fd=None
    try:
        root_fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        entries=inventory(root,max_bytes,max_files)
        actual=0
        for _,rel,expected in entries:
            fd=os.dup(root_fd)
            try:
                components=PurePosixPath(rel).parts
                for component in components[:-1]:
                    next_fd=os.open(component,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                    os.close(fd); fd=next_fd
                data_fd=os.open(components[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
                with os.fdopen(data_fd,'rb') as src:
                    before=os.fstat(src.fileno())
                    if not stat.S_ISREG(before.st_mode) or before.st_size!=expected:
                        raise SourceError('Source changed during staging')
                    target=destination/rel; target.parent.mkdir(parents=True,exist_ok=True)
                    written=0
                    with target.open('xb') as dst:
                        while block:=src.read(min(65536,max_bytes-actual+1)):
                            actual+=len(block); written+=len(block)
                            if actual>max_bytes or written>expected:
                                raise SourceError('Source exceeds actual copied-byte limit')
                            dst.write(block)
                    after=os.fstat(src.fileno())
                    if written!=expected or (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                        raise SourceError('Source changed during staging')
            finally: os.close(fd)
        return entries
    except OSError:
        raise SourceError('Source unavailable or changed during staging') from None
    finally:
        if root_fd is not None: os.close(root_fd)


def run_adapter(config, source, output):
    """Only a caller-selected trusted command; tool diagnostics never leak secrets."""
    try:
        if Path(config).stat().st_size>65536: raise SourceError('Adapter configuration too large')
        cfg=json.loads(Path(config).read_text())
        exe=Path(cfg['executable'])
        args=cfg['arguments']; timeout=cfg.get('timeoutSeconds',120)
        if not exe.is_absolute() or not exe.is_file() or not os.access(exe,os.X_OK):
            raise SourceError('Adapter executable must be an available absolute path')
        if not isinstance(args,list) or not args or len(args)>256 or not all(isinstance(a,str) and len(a)<16384 and '\x00' not in a for a in args):
            raise SourceError('Adapter arguments must be bounded text tokens')
        if not any('{output}' in a for a in args): raise SourceError('Adapter needs {output}')
        if isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not 0<timeout<=600:
            raise SourceError('Adapter timeout must be in (0,600] seconds')
        argv=[str(exe)]+[a.replace('{input}',str(source.resolve())).replace('{output}',str(output.resolve())) for a in args]
        with subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True) as proc:
            try: code=proc.wait(timeout=timeout)
            except BaseException as error:
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                proc.wait()
                if isinstance(error,subprocess.TimeoutExpired):
                    raise SourceError('Export tool timed out') from None
                raise
        if code: raise SourceError('Export tool failed; no output accepted')
        return {'kind':'explicit-export-tool','configurationSha256':hashlib.sha256(Path(config).read_bytes()).hexdigest()}
    except SourceError: raise
    except (OSError,ValueError,KeyError,TypeError): raise SourceError('Invalid or unavailable export adapter') from None


def stage_source(source: Path, destination: Path, *, password: bytes|None=None,
                 exporter: Path|None=None, max_bytes=268435456, max_files=20000):
    source=Path(source).absolute(); destination=Path(destination).absolute()
    if any(isinstance(x,bool) or not isinstance(x,int) or x<=0 for x in (max_bytes,max_files)):
        raise SourceError('Limits must be positive integers')
    if destination.exists() or destination.is_symlink(): raise SourceError('Destination must be fresh')
    if not source.exists() or source.is_symlink(): raise SourceError('Source must be a regular file or directory')
    root=source if source.is_dir() else source.parent
    if destination.resolve().is_relative_to(root.resolve()) and exporter is None and source.suffix.lower()!='.zip':
        raise SourceError('Stage directory must be outside the export root')
    if source.is_file() and source.stat().st_size>max_bytes: raise SourceError('Source exceeds byte limit')
    destination.mkdir(mode=0o700,parents=True)
    try:
        mode='directory' if source.is_dir() else source.suffix.lower().lstrip('.')
        adapter=None; selected=None
        if exporter is not None:
            with tempfile.TemporaryDirectory(prefix='hallow-export-') as t:
                toolout=Path(t)/'export'; toolout.mkdir(mode=0o700)
                adapter=run_adapter(exporter,source,toolout)
                entries=copy_inventory(toolout,destination,max_bytes,max_files)
                if not entries: raise SourceError('Export tool returned no regular files')
        elif source.is_file() and source.suffix.lower()=='.zip':
            try:
                with zipfile.ZipFile(source) as z:
                    infos=z.infolist()
                    if len(infos)>max_files: raise SourceError('Archive exceeds entry limit')
                    used=set(); files=set(); total=0
                    for info in infos:
                        name=info.filename.rstrip('/') if info.is_dir() else info.filename
                        rel=safe_name(name); key=unicodedata.normalize('NFC',str(rel)).casefold()
                        if key in used: raise SourceError('Duplicate or case-conflicting archive entries')
                        used.add(key)
                        if any(parent in files for parent in [str(x).casefold() for x in rel.parents if str(x)!='.']):
                            raise SourceError('Conflicting archive file paths')
                        typ=stat.S_IFMT(info.external_attr>>16)
                        if typ not in (0,stat.S_IFDIR if info.is_dir() else stat.S_IFREG):
                            raise SourceError('Archive links/special files unsupported')
                        if not info.is_dir(): files.add(key)
                        if info.file_size<0: raise SourceError('Invalid archive member size')
                        total+=info.file_size
                        if total>max_bytes: raise SourceError('Expanded archive exceeds byte limit')
                    ordered=sorted(used)
                    if any(a in files and b.startswith(a+'/') for a,b in zip(ordered,ordered[1:])):
                        raise SourceError('Conflicting archive file paths')
                    actual=0
                    for info in infos:
                        target=destination/info.filename
                        if info.is_dir(): target.mkdir(parents=True,exist_ok=True); continue
                        target.parent.mkdir(parents=True,exist_ok=True)
                        with z.open(info,pwd=password) as src, target.open('xb') as dst:
                            written=0
                            while block:=src.read(min(65536,max_bytes-actual+1)):
                                actual+=len(block); written+=len(block)
                                if actual>max_bytes or written>info.file_size: raise SourceError('Expanded archive exceeds byte limit')
                                dst.write(block)
                            if written!=info.file_size: raise SourceError('Archive member size mismatch')
            except SourceError: raise
            except (RuntimeError,NotImplementedError,zipfile.BadZipFile,OSError,ValueError):
                raise SourceError('Archive unreadable: supply the correct password or an authorized export tool') from None
        elif source.is_dir() or source.suffix.lower() in MODELS:
            copy_inventory(root,destination,max_bytes,max_files)
            if source.is_file(): selected=source.name
        else:
            raise SourceError('Unsupported/protected source: select an authorized export tool or provide standard exports')
        files=[]
        for p,rel,size in inventory(destination,max_bytes,max_files):
            files.append({'path':rel,'bytes':size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
        if not files: raise SourceError('Source contains no regular files')
        return {'root':destination,'selected':selected,'kind':mode,'adapter':adapter,'files':files}
    except BaseException:
        shutil.rmtree(destination,ignore_errors=True)
        raise
