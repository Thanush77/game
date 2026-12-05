# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline iOS Metal shader candidates from a bounded initial DXBC profile."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import uuid

RECIPE = "dxbc-mov-rgba8unorm-ios18-metal31-v1"


def library_valid(data):
    from auto_baker import require
    require(88 <= len(data) <= 16*1024*1024, "Metal library size")
    h=struct.unpack_from("<4sHHHBBHH9Q",data)
    require(h[:8] == (b"MTLB",1,2,7,0,0x82,18,0) and h[8]==len(data), "iOS library platform/version/size")
    for offset,size in ((h[9],h[10]),(h[11],h[12]),(h[13],h[14]),(h[15],h[16])):
        require(offset>=88 and size>0 and offset+size<=len(data), "Metal library section bounds")
    require(data[h[15]:h[15]+4] in (b"BC\xc0\xde",b"\xde\xc0\x17\x0b"), "Metal library LLVM bitcode")


def reflection_valid(r):
    from auto_baker import require,integer
    require(isinstance(r,dict) and set(r)=={"version","target","profile","stage","entry","bytes","constantTable","constantCount","argumentTable","argumentCount","sampleMask","unormMask"}, "shader reflection fields")
    require(integer(r["version"],1,1) and r["target"]=="ios18.0-metal3.1" and r["profile"]=="mov-rgba8unorm-v1"
            and r["stage"] in ("vertex","pixel") and r["entry"]=="jsnow_baked_entry", "shader target/profile")
    require(integer(r["bytes"],88,16*1024*1024) and integer(r["constantCount"],0,0 if r["stage"]=="vertex" else 1)
            and integer(r["argumentCount"],0,0)
            and (integer(r["constantTable"],0,30) if r["constantCount"] else integer(r["constantTable"],0xffffffff,0xffffffff))
            and integer(r["argumentTable"],0xffffffff,0xffffffff) and integer(r["sampleMask"],0xffffffff,0xffffffff)
            and integer(r["unormMask"],0 if r["stage"]=="vertex" else 1,0 if r["stage"]=="vertex" else 1), "shader binding profile")


def bake_shader(work,source_root,cache_root,tool,owner,base):
    from auto_baker import require,sha,identity,read_json,bounded_blob,source_snapshot,integer
    require(work["bytes"]<=4*1024*1024,"shader exceeds converter input bound")
    tool=Path(tool).resolve(strict=True);tool_sha=sha(tool.read_bytes())
    key=identity([RECIPE,tool_sha,work["task"]["cacheKey"]]);cache=Path(cache_root)/str(owner)/key
    require(not Path(cache_root).is_symlink() and not cache.parent.is_symlink() and not cache.is_symlink(),"shader cache symlink")
    marker=cache/"artifact.json"
    if marker.is_file() and not marker.is_symlink():
        try:
            record,_=read_json(marker,65536)
            require(integer(record["version"],1,1) and integer(record["owner"],1,(1<<63)-1) and record["owner"]==owner
                    and record["recipe"]==RECIPE and record["toolSHA256"]==tool_sha
                    and record["taskCacheKey"]==work["task"]["cacheKey"] and record["sourceSHA256"]==work["sha256"]
                    and record["wholeGamePrepared"] is False and record["runtimeBindingQualified"] is False, "cached shader binding")
            reflection_valid(record["reflection"])
            output=record["output"]
            require(output["path"]=="shader.metallib" and integer(output["bytes"],88,16*1024*1024),"cached shader output fields")
            data=bounded_blob(cache/output["path"],16*1024*1024)
            require(len(data)==output["bytes"]==record["reflection"]["bytes"] and sha(data)==output["sha256"],"cached shader output hash")
            library_valid(data)
            return dict(base,status="shader-candidate-prepared",reused=True,artifact=str(marker))
        except (OSError,ValueError,KeyError,TypeError):pass
    source=source_snapshot(source_root,work)
    cache.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="shader-stage-",dir=cache.parent) as temporary:
        stage=Path(temporary);original=stage/"source.dxbc";original.write_bytes(source)
        command=[str(tool),str(original),str(stage/"shader.metallib")]
        with (stage/"compiler.stdout").open("w") as so,(stage/"compiler.stderr").open("w") as se:
            try:
                process=subprocess.run(command,stdout=so,stderr=se,timeout=30)
            except subprocess.TimeoutExpired:
                original.unlink()
                diagnostic=stage.with_name(key+".rejected-"+uuid.uuid4().hex)
                (stage/"failure.json").write_text(json.dumps(dict(base,status="shader-timeout",recipe=RECIPE,toolSHA256=tool_sha)))
                stage.rename(diagnostic)
                raise
        if process.returncode==3:
            original.unlink();diagnostic=stage.with_name(key+".unsupported-"+uuid.uuid4().hex)
            (stage/"failure.json").write_text(json.dumps(dict(base,status="unsupported-shader-profile",recipe=RECIPE,toolSHA256=tool_sha)))
            stage.rename(diagnostic)
            return dict(base,status="requires-format-or-game-recipe",operation=work["task"]["operation"],reason="shader-feature-or-pipeline-profile",diagnostic=str(diagnostic))
        if process.returncode:
            original.unlink();diagnostic=stage.with_name(key+".rejected-"+uuid.uuid4().hex)
            (stage/"failure.json").write_text(json.dumps(dict(base,status="shader-compiler-rejected",exitCode=process.returncode,recipe=RECIPE,toolSHA256=tool_sha)))
            stage.rename(diagnostic)
            raise ValueError("offline shader compiler rejected input ("+str(process.returncode)+"); diagnostic="+str(diagnostic))
        reflection,_=read_json(stage/"compiler.stdout",65536);reflection_valid(reflection)
        library=bounded_blob(stage/"shader.metallib",16*1024*1024);library_valid(library)
        require(len(library)==reflection["bytes"],"shader compiler byte count")
        record={"version":1,"owner":owner,"recipe":RECIPE,"toolSHA256":tool_sha,"taskCacheKey":work["task"]["cacheKey"],
                "sourceSHA256":work["sha256"],"reflection":reflection,
                "output":{"path":"shader.metallib","bytes":len(library),"sha256":sha(library)},
                "runtimeBindingQualified":False,"wholeGamePrepared":False}
        original.unlink()
        (stage/"artifact.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
        if cache.exists():cache.rename(cache.with_name(cache.name+".invalid-"+uuid.uuid4().hex))
        stage.rename(cache)
    return dict(base,status="shader-candidate-prepared",reused=False,artifact=str(marker))
