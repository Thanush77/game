#!/usr/bin/env python3
"""Private educational NG/resource intake of unchanged owned GTA archives.

No Telegram acknowledgements, jobs, device actions or Play status are invented.
External encrypted format data is explicit; plaintext material exists only in
memory and oracle stdin, never in files, logs, output or app bundles.
"""
import argparse
from dataclasses import replace, asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jsnow/Bakery"))
from rpf_ng import primary_fingerprints, material_from_owned_executable, NGMaterial, _aes_ecb_decode, _LegacyRandom
from rpf_archive import Archive, Resource, Entry, OPEN, NG, UnsupportedRPF
from rpf_texture import textures
import dds_texture
from check_jsnow_rpf_archive import fixture, job
from auto_baker import bake

EXE_SHA = "e5db0e8a1f8f6d743c09fcf95973197b9b49645dfd95b4ed15d8c7a7ba9de3f7"
DLC_SHA = "120bcc4132d8ce9f5236899070d501dfd7561d5a2e8bf1d1f690d0d6c1887a53"
WRAPPER_SHA = "dc35981f822e892ced3aa81d31e7a96927d573ee28f67417592b5afeaf330832"


def sha(data): return hashlib.sha256(data).hexdigest()
def stamp(): return datetime.now(timezone.utc).isoformat()


def owned_texture(fmt=0x31545844, block_bytes=8):
    """Independent byte-layout fixture: 8x8 with four standard BC mip levels."""
    body = bytearray(16384)
    struct.pack_into("<QHH", body, 32, 0x500000F0, 1, 1)
    struct.pack_into("<QHH", body, 48, 0x50000100, 1, 1)
    struct.pack_into("<I", body, 240, 0x12345678)
    struct.pack_into("<Q", body, 256, 0x50000040)
    struct.pack_into("<Q", body, 64 + 40, 0x50000110)
    struct.pack_into("<HHHHI", body, 64 + 80, 8, 8, 1, block_bytes // 2, fmt)
    body[64 + 93] = 4
    struct.pack_into("<Q", body, 64 + 112, 0x60000000)
    body[272:278] = b"owned\0"
    blocks = bytes(range(block_bytes * 7))  # four blocks then one for each smaller mip
    body[8192:8192 + len(blocks)] = blocks
    entry = Entry(1, "owned.ytd", "resource", output_bytes=16384,
                  system_flags=0x00020000, graphics_flags=0xD0020000)
    return Resource(entry, bytes(body)), blocks


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("originals", "format-reference", "ng-reference", "output", "tool", "decoder"):
        p.add_argument("--" + name, required=True, type=Path)
    args = p.parse_args(); out = args.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    source_names = ["jsnow/Bakery/rpf_ng.py", "jsnow/Bakery/rpf_archive.py", "jsnow/Bakery/rpf_texture.py",
                    "jsnow/Bakery/dds_texture.py", "Tests/RpfNGReference.c", "Scripts/check_jsnow_rpf_ng.py",
                    "Scripts/check_jsnow_rpf_archive.py", "jsnow/Bakery/auto_baker.py", "jsnow/Bakery/RPF-NG-NOTICE.txt"]
    sources = {name: sha((ROOT / name).read_bytes()) for name in source_names}
    receipt = {"status": "INCOMPLETE", "startedUTC": stamp(), "sourceSHA256": sources,
               "pdfSHA256": sha((ROOT / "Experiments/JSNOW Engine — Invention Plan.pdf").read_bytes()),
               "encryptedNGReferenceDownloaded": True, "plaintextGameKeysDownloaded": False,
               "plaintextMaterialWritten": False, "researchOnly": True, "appBundled": False,
               "commercialDistributionQualified": False, "phoneUsed": False, "liveTelegram": False,
               "gameExecuted": False, "wholeGamePrepared": False, "gameplayQualified": False,
               "fps120Qualified": False, "phone10PercentQualified": False, "fiveHourHeatQualified": False,
               "commands": []}
    controls = []
    def check(ok, name):
        if not ok: raise AssertionError(name)
        controls.append(name)
    def reject(fn, name, reason=None):
        try: fn()
        except (ValueError, KeyError, TypeError, OSError) as error:
            if reason and reason not in str(error): raise AssertionError(name + ": " + str(error)) from error
            controls.append(name)
        else: raise AssertionError(name)
    def archive(data, name, profile=None):
        return Archive(lambda o, n: data[o:o+n], len(data), ng_material=profile, name=name).inspect()
    try:
        exe_path = args.originals / "GTA5.exe"
        dlc_path = args.originals / "update/x64/dlcpacks/mpchristmas3_g9ec/dlc.rpf"
        exe, dlc = exe_path.read_bytes(), dlc_path.read_bytes()
        check(sha(exe) == EXE_SHA and sha(dlc) == DLC_SHA, "owned executable and original DLC exact SHA256")
        facts_raw = (args.format_reference / "GTAKeys.cs").read_bytes()
        facts = primary_fingerprints(facts_raw)
        wrapper = (args.ng_reference / "magic.dat").read_bytes()
        def load(e=exe, e_sha=EXE_SHA, aes=31632176, lut=28626736, w=wrapper, w_sha=WRAPPER_SHA):
            return material_from_owned_executable(e, e_sha, aes, lut, w, w_sha, facts)
        profile = load()
        receipt["materialProvenance"] = profile.provenance
        check(profile.provenance["researchOnly"] and not profile.provenance["appBundled"], "explicit research provenance retained")
        # Constructor already checks all 101 key, 272 table (including aliases),
        # and one lookup fingerprints. Preserve only these public counts.
        receipt["matchedPublicFingerprints"] = {"expandedKeys": 101, "decodeTables": 272, "lookup": 1}
        reject(lambda: primary_fingerprints(facts_raw + b"x"), "wrong public reference rejected")
        reject(lambda: load(e_sha="0"*64), "wrong executable identity rejected")
        reject(lambda: load(aes=31632177), "wrong AES location rejected")
        reject(lambda: load(lut=-1), "out of range lookup rejected")
        reject(lambda: load(w_sha="0"*64), "wrong external reference identity rejected")
        corrupt = b"\0" * len(wrapper)
        reject(lambda: load(w=corrupt, w_sha=sha(corrupt)), "corrupt wrapper cannot yield guessed material")
        reject(lambda: NGMaterial(bytes(101*272), bytes(17*16*1024), bytes(256), facts), "wrong material fingerprint rejected")
        changed_facts = dict(facts, PC_LUT_HASH=bytes(20))
        reject(lambda: NGMaterial(bytes(101*272), bytes(17*16*1024), bytes(256), changed_facts), "caller cannot relabel another profile")
        for name in ("", "a/b", "a\\b", "a\0b", "a"*256):
            reject(lambda n=name: profile.decrypt(b"", n, 1), "invalid NG basename " + repr(name))
        for length in (-1, 1 << 32, True):
            reject(lambda n=length: profile.decrypt(b"", "dlc.rpf", n), "invalid NG length " + repr(length))
        reject(lambda: profile.decrypt(bytes(2097153), "dlc.rpf", 1), "NG transform output bounded")
        # NIST SP800-38A F.1.6 AES256 ECB first block; untouched partial tail.
        key = bytes.fromhex("603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4")
        cipher = bytes.fromhex("f3eed1bdb5d2a03c064b5a7e3db181f8")
        clear = bytes.fromhex("6bc1bee22e409f96e93d7e117393172a")
        check(_aes_ecb_decode(cipher+b"tail", key) == clear+b"tail", "independent NIST AES256 vector and partial tail")
        random = _LegacyRandom(0)
        check(bytes(random.next_byte() for _ in range(10)).hex() == "1a0c466f5d75e4d8ad67", "seeded Framework Random known vector")
        reject(lambda: archive(dlc, "dlc.rpf"), "default reader still explicitly declines NG", "directory-ng")
        root = archive(dlc, "dlc.rpf", profile)
        check(len(root.entries) == 9 and root.entries[1].name == "content.xml" and root.entries[2].name == "setup2.xml",
              "actual NG directory has expected nine entries and original XML names")
        vectors = [("dlc.rpf", len(dlc), dlc[16:160]), ("dlc.rpf", len(dlc), dlc[160:272])]
        # Independent C round/name/key-index implementation. Caller material
        # goes only through the anonymous subprocess stdin pipe, never a file.
        for i in range(48):
            n = (0,1,15,16,17,31,32,63,64,255,512,1025)[i % 12]
            data = b"".join(hashlib.sha256(struct.pack("<II",i,j)).digest() for j in range((n+31)//32))[:n]
            vectors.append((("GTA_" if i%2 else "gta_") + str(i)+".rpf", (i*123456789)&0xFFFFFFFF, data))
        xml_expected = {"content.xml": "7edf0a219052dab7f634ca0665134d0e81a8fb13595cbb630e4eae6ef15b6de8",
                        "setup2.xml": "c2eca851f9e7c83ece60172517892c688170b05d1cc73c059fc5e7ef89ebab51"}
        entries = []; unique_dds = {}; texture_bindings = []; total_resource_bytes = 0
        for entry in root.entries:
            if entry.kind != "binary": continue
            decoded = root.binary(entry)
            row = {"archive": "dlc.rpf", "entry": asdict(entry), "decodedBytes": len(decoded), "decodedSHA256": sha(decoded)}
            if entry.name in xml_expected:
                import xml.etree.ElementTree as ET
                check(sha(decoded) == xml_expected[entry.name], "original " + entry.name + " exact decoded bytes")
                row["xmlRoot"] = ET.fromstring(decoded).tag
                (out/entry.name).write_bytes(decoded)
                vectors.append((entry.name, entry.output_bytes, root.read(entry.offset, entry.stored_bytes)))
            if entry.name.endswith(".rpf"):
                child = archive(decoded, entry.name, profile)
                row["childEntries"] = len(child.entries)
                vectors.extend([(entry.name, len(decoded), decoded[16:16+len(child.entries)*16])])
                for item in child.entries:
                    item_row = {"archive": entry.path, "entry": asdict(item)}
                    if item.kind == "resource":
                        res = child.resource(item)
                        total_resource_bytes += len(res.body)
                        check(len(res.body) == item.output_bytes, "actual resource envelope " + entry.name + "/" + item.name)
                        item_row.update(version=res.version, decodedBytes=len(res.body), decodedSHA256=sha(res.body),
                                        derivedRSC7SHA256=sha(res.rsc7()))
                        if item.name.endswith(".ytd"):
                            texs = textures(res)
                            item_row["textures"] = len(texs)
                            for tex in texs:
                                dds = tex.dds(); meta = dds_texture.parse(dds); digest = sha(dds)
                                check(meta["width"] == tex.width and meta["height"] == tex.height, "original YTD to DDS " + item.name)
                                unique_dds[digest] = dds
                                texture_bindings.append({"archive": entry.path, "resource": item.path, "texture": tex.name,
                                                         "nameHash": tex.name_hash, "format": tex.format, "width": tex.width,
                                                         "height": tex.height, "mips": tex.mip_count, "ddsSHA256": digest,
                                                         "blocksSHA256": sha(tex.blocks)})
                    elif item.kind == "binary":
                        raw = child.binary(item); item_row.update(decodedBytes=len(raw), decodedSHA256=sha(raw))
                    entries.append(item_row)
            entries.append(row)
        receipt["actualResourceBytes"] = total_resource_bytes
        receipt["actualEntries"] = entries; receipt["textureBindings"] = texture_bindings
        check(len(texture_bindings) == 45 and len(unique_dds) == 1
              and all(t["texture"] == "blank" and (t["width"],t["height"],t["mips"]) == (4,4,1) for t in texture_bindings),
              "actual sample has 45 identical 4x4 blank textures, not a scene texture set")
        key_bytes = b"".join(struct.pack("<68I", *key) for key in profile._keys)
        material = key_bytes + struct.pack("<69632I", *profile._tables) + profile._lookup
        wire = b"RPFNGO1\0" + material + struct.pack("<I",len(vectors))
        for name, length, data in vectors:
            raw = name.encode("latin-1")
            wire += struct.pack("<III",len(raw),length,len(data)) + raw + data
        for level in (1,3):
            binary = out / ("oracle-o" + str(level))
            cmd = ["clang", "-std=c11", "-O"+str(level), "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                   "-Wall", "-Wextra", "-Werror", str(ROOT/"Tests/RpfNGReference.c"), "-o", str(binary)]
            receipt["commands"].append(cmd)
            build = subprocess.run(cmd,capture_output=True,timeout=90)
            (out/(binary.name+".build.stderr")).write_bytes(build.stderr)
            check(build.returncode == 0, binary.name + " sanitized build")
            run = subprocess.run([str(binary)],input=wire,capture_output=True,timeout=60)
            (out/(binary.name+".stderr")).write_bytes(run.stderr)
            check(run.returncode == 0, binary.name + " sanitized independent reference run")
            position = 0
            for i,(name,length,data) in enumerate(vectors):
                h,k,n = struct.unpack_from("<III",run.stdout,position); position += 12
                plain = run.stdout[position:position+n];position += n
                check(h == profile.name_hash(name) and k == profile.key_index(name,length)
                      and n == len(data) and plain == profile.decrypt(data,name,length), binary.name + " reference vector " + str(i))
            check(position == len(run.stdout), binary.name + " complete output coverage")
            check(subprocess.run([str(binary)],input=b"bad",capture_output=True,timeout=10).returncode != 0,
                  binary.name + " truncated wire rejected")
            receipt.setdefault("oracleBinaries",{})[binary.name] = sha(binary.read_bytes())
        # Small explicit fixtures cover non-placeholder pixels/mips and rejects.
        for fmt,block_bytes in ((0x31545844,8),(0x33545844,16),(0x35545844,16)):
            resource, blocks = owned_texture(fmt,block_bytes)
            tex = textures(resource)[0]; dds = tex.dds(); parsed = dds_texture.parse(dds)
            check(tex.blocks == blocks and dds[128:] == blocks and parsed["mipCount"] == 4,
                  "owned BC/mips exact block preservation " + str(fmt))
        good, _ = owned_texture()
        for offset,value,form,label in ((48,0x60000100,"<Q","system list cannot read graphics"),
                (256,0x50001fff,"<Q","texture body cannot cross allocation"),
                (64+40,0x70000000,"<Q","bad name address"),
                (64+112,0x60002000,"<Q","graphics end pointer cannot read"),
                (64+86,1,"<H","noncanonical stride"),
                (64+84,6,"<H","volume is unsupported"),
                (64+88,0x20374342,"<I","BC7 semantics not guessed"),
                (64+93,20,"<B","mip count bounded"),
                (42,0,"<H","dictionary capacity checked")):
            changed = bytearray(good.body);struct.pack_into(form,changed,offset,value)
            reject(lambda d=bytes(changed): textures(Resource(good.entry,d)), "owned " + label)
        reject(lambda: textures(Resource(replace(good.entry,graphics_flags=0x50020000),good.body)), "Gen9 texture cannot use legacy layout")
        reject(lambda: textures(Resource(good.entry,good.body[:-1])), "truncated decoded resource rejected")
        res_body = bytes(range(256))*2
        encoder = zlib.compressobj(wbits=-15); compressed = encoder.compress(res_body)+encoder.flush()
        # Prefix intentionally non-RSC7 like retail data; strict stream and page
        # bounds still apply. Standalone RSC7 is a derived artifact only.
        resource_archive = fixture([("owned.ydr",b"retailheader1234"+compressed,"resource")])
        a = archive(resource_archive,"owned.rpf")
        check(a.resource(a.entries[1]).body == res_body, "opaque retail prefix with exact bounded resource expansion")
        reject(lambda: a.resource(a.entries[1],511), "resource expansion respects caller budget")
        wrong = bytearray(resource_archive);wrong[512+16] = 255
        reject(lambda: archive(bytes(wrong),"owned.rpf").resource(a.entries[1]), "invalid resource stream rejected")
        for content,label in ((b"retailheader1234"+compressed[:-1],"truncated stream"),
                              (b"retailheader1234"+compressed+b"x","trailing stream data"),
                              (bytes(16),"header only")):
            bad = archive(fixture([("owned.ydr",content,"resource")]),"owned.rpf")
            reject(lambda x=bad: x.resource(x.entries[1]), "resource " + label)
        script = archive(fixture([("owned.ysc",b"retailheader1234"+compressed,"resource")]),"owned.rpf")
        reject(lambda: script.resource(script.entries[1]), "script resource remains explicit unsupported")
        # Production dispatch with explicitly OWNED test content. The account
        # and queue fixture does not claim a new live Telegram acknowledgement.
        encoder = zlib.compressobj(wbits=-15);packed = encoder.compress(good.body)+encoder.flush()
        owned_archive = bytearray(fixture([("owned.ytd",b"retailheader1234"+packed,"resource"),
                                           ("unsupported.ytd",b"retailheader1234"+packed,"resource")]))
        struct.pack_into("<II",owned_archive,40,0x20000,0xD0020000)
        struct.pack_into("<II",owned_archive,56,0x20000,0x50020000)
        owned_archive = bytes(owned_archive)
        owned_dir = out/"owned-pipeline";owned_dir.mkdir()
        (owned_dir/"owned.rpf").write_bytes(owned_archive)
        work,index,raw = job("owned.rpf",owned_archive)
        def pipeline(owner=42):
            return bake(work,index,raw,owned_dir,out/"owned-cache",args.tool,owner,args.decoder)
        connected = pipeline(); marker = Path(connected["artifact"])
        derived = json.loads((marker.parent/"index.json").read_text())
        check(connected["extractedInputs"] == 1 and len(connected["candidates"]) == 1
              and connected["candidates"][0]["status"] == "texture-candidates-prepared",
              "production archive dispatcher automatically prepares YTD ASTC candidates")
        child = connected["candidates"][0]; texture = child["derivedFrom"]["texture"]
        check(texture == {"index":0,"name":"owned","nameHash":0x12345678,"resourceSHA256":sha(good.body)}
              and child["derivedFrom"]["archiveSHA256"] == sha(owned_archive),
              "production derived identity binds archive, original resource, texture index/name/hash")
        actual_dds = marker.parent/derived["inputs"][0]["path"]
        check(actual_dds.read_bytes() == textures(good)[0].dds(), "production derived DDS preserves all owned BC mip bytes")
        candidate = json.loads(Path(child["artifact"]).read_text())
        check(len(candidate["outputs"]) == 8 and candidate["dds"]["mipCount"] == 4
              and not candidate["materialProfileBindingQualified"] and not connected["canPlay"],
              "all four mips have both ASTC candidates without Play/material qualification")
        check(any(r["reason"] == "ytd-version-recipe" for r in derived["requirements"])
              and any(r["reason"] == "rpf7-ytd-material-binding" for r in derived["requirements"]),
              "unsupported Gen9 sibling and material binding stay explicit requirements")
        reject(lambda:pipeline(99), "resource pipeline retains Telegram owner validation")
        again = pipeline()
        check(again["reused"] and again["candidates"][0]["reused"], "resource extraction and ASTC candidates reuse checked outputs")
        actual_dds.write_bytes(b"damaged")
        restored = pipeline()
        check(not restored["reused"] and actual_dds.read_bytes() == textures(good)[0].dds()
              and any(marker.parent.parent.glob(marker.parent.name+".invalid-*")),
              "damaged derived texture is rebuilt from original and failed cache retained")
        (out/"owned-production-pipeline.json").write_text(json.dumps(connected,indent=2)+"\n")
        receipt["productionPipelineOwnedFixture"] = True
        # Bake actual deduplicated original BC blocks with the existing tools,
        # without inventing account IDs or Telegram queue acknowledgements.
        for digest,dds in unique_dds.items():
            stage = out/"actual-texture"/digest;stage.mkdir(parents=True)
            (stage/"source.dds").write_bytes(dds);info = dds_texture.parse(dds)
            mip = info["levels"][0];blocks = dds[mip["offset"]:mip["offset"]+mip["bytes"]]
            (stage/"source.blocks").write_bytes(blocks)
            cmd = [str(args.decoder.resolve()),info["format"],str(info["width"]),str(info["height"]),str(stage/"source.blocks"),str(stage/"source.rgba")]
            receipt["commands"].append(cmd);subprocess.run(cmd,capture_output=True,timeout=30,check=True)
            rgba = (stage/"source.rgba").read_bytes()
            check(rgba == b"\xff"*64, "actual blank texture decodes to uniform opaque white")
            (stage/"source.png").write_bytes(dds_texture.rgba_png(rgba,4,4))
            outputs = []
            for color,mode in (("linear","-cl"),("srgb","-cs")):
                target = stage/(color+".astc")
                cmd = [str(args.tool.resolve()),mode,str(stage/"source.png"),str(target),"4x4","-thorough","-j","1"]
                receipt["commands"].append(cmd);r = subprocess.run(cmd,capture_output=True,timeout=60,check=True)
                (stage/(color+".stderr")).write_bytes(r.stderr)
                encoded = target.read_bytes()
                check(encoded[:4] == bytes.fromhex("13aba15c") and encoded[4:7] == b"\x04\x04\x01" and len(encoded) == 32,
                      "actual original BC texture becomes bounded ASTC " + color + " candidate")
                outputs.append({"path":str(target.relative_to(out)),"sha256":sha(encoded),"bytes":len(encoded),"profile":color})
            receipt["actualTextureCandidate"] = {"ddsSHA256":digest,"decoderSHA256":sha(args.decoder.read_bytes()),
                "toolSHA256":sha(args.tool.read_bytes()),"outputs":outputs,"materialProfileBindingQualified":False}
        check(sha(exe_path.read_bytes()) == EXE_SHA and sha(dlc_path.read_bytes()) == DLC_SHA,
              "original executable/archive unchanged after intake")
        check(all(sha((ROOT/name).read_bytes())==digest for name,digest in sources.items()), "source freeze retained")
        receipt["status"] = "ORIGINAL_GTA_NG_RESOURCES_AND_PLACEHOLDER_ASTC_VERIFIED_RESEARCH_ONLY"
    finally:
        receipt["controls"] = controls;receipt["controlCount"] = len(controls);receipt["finishedUTC"] = stamp()
        (out/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:receipt[k] for k in ("status","controlCount","actualResourceBytes","wholeGamePrepared")},indent=2))


if __name__ == "__main__": main()
