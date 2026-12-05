#!/usr/bin/env python3
"""Compile saved x86 blocks into signed-app native C, never runtime code.

This is an extended compiler component, not a completed Windows runtime or a
performance qualification. The decoder independently reads original bytes.
Generated functions use checked borrowed data views and publish exact prefixes.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("aot_replay", ROOT / "Scripts/generate_aot_block_replay.py")
legacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
C = legacy.constant

HELPERS64 = r'''
static inline __attribute__((unused,always_inline)) uint32_t flags64(uint32_t f,uint64_t z,unsigned cf,unsigned of,unsigned af) {
    return (f&~0x8d5U)|cf|((!__builtin_parity((unsigned)(z&255)))<<2)|(af<<4)|
        ((z==0)<<6)|((uint32_t)(z>>63)<<7)|(of<<11);
}
static inline __attribute__((unused,always_inline)) uint64_t alu64(PCAotReplayState *s,unsigned op,uint64_t x,uint64_t y) {
    uint64_t z=0;unsigned cf=0,of=0,af=0;__uint128_t wide;
    switch(op) {
    case 0:case 2:wide=(__uint128_t)x+y+(op==2 && (s->flags&1));z=(uint64_t)wide;
        cf=(unsigned)(wide>>64);of=(unsigned)(((z^x)&(z^y))>>63);af=(unsigned)((x^y^z)>>4)&1;break;
    case 3:case 5:case 7:wide=(__uint128_t)y+(op==3 && (s->flags&1));z=x-(uint64_t)wide;
        cf=(__uint128_t)x<wide;of=(unsigned)(((x^y)&(x^z))>>63);af=(unsigned)((x^y^z)>>4)&1;break;
    case 1:z=x|y;break;case 4:z=x&y;break;case 6:z=x^y;break;
    }
    s->flags=flags64(s->flags,z,cf,of,af);return z;
}
static inline __attribute__((unused,always_inline)) uint64_t shift64(PCAotReplayState *s,unsigned op,uint64_t x,unsigned n) {
    n&=63;if(!n)return x;
    uint64_t z;unsigned cf,of;
    if(op==5) { cf=(unsigned)(x>>(n-1))&1;z=x>>n;of=(unsigned)(((z<<1)^z)>>63); }
    else if(op==7) { cf=(unsigned)(x>>(n-1))&1;z=(x>>n)|((x>>63) ? (UINT64_MAX<<(64-n)) : 0);of=0; }
    else { cf=(unsigned)(x>>(64-n))&1;z=x<<n;of=(unsigned)(z>>63)^cf; }
    s->flags=flags64(s->flags,z,cf,of,0);return z;
}
'''


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_branch(o):
    code = o["opcode"]
    return code in (0xe9, 0xeb) or 0x70 <= code <= 0x7f or 0x180 <= code <= 0x18f


def destination(o):
    k, code = o["kind"], o["opcode"]
    to_reg = (k == 1 and code == 0x8b) or (k == 3 and code & 2) or k in (12, 13, 14)
    no_store = k == 5 or k == 3 and (code >> 3) & 7 == 7 or k == 4 and o["alu"] == 7
    return to_reg, no_store, o["reg"] if to_reg else o["rm"]


def address(o, offset):
    terms = [C(o["displacement"])]
    if o["ripRelative"]:
        terms += [f"start+{offset + o['length']}"]
    elif o["base"] >= 0:
        terms += [f"s->reg[{o['base']}]"]
    if o["index"] >= 0:
        terms += [f"(s->reg[{o['index']}]<<{o['scale']})"]
    return "+".join(terms)


def fixed_memory(ops):
    """Only addresses invariant for this whole block and repeated self loops.

    Preflight does not read guest bytes or publish guest effects. If any access
    cannot be preflighted, the existing instruction-by-instruction checked
    routine runs instead. No speculative store, skipped fault or unchecked EA.
    """
    written, accesses, offset = set(), [], 0
    for i, o in enumerate(ops):
        if o["kind"] == 15:
            offset += o["length"]
            continue
        if not is_branch(o):
            to_reg, no_store, dest = destination(o)
            if o["kind"] == 11:
                to_reg, no_store, dest = False, False, o["rm"]
            if not no_store and (to_reg or o["registerOperand"]):
                written.add(dest)
            if o["kind"] not in (12, 13) and not o["registerOperand"]:
                accesses.append((i, o, offset, int(not to_reg and not no_store)))
        offset += o["length"]
    for _, o, _, _ in accesses:
        if any(r >= 0 and r in written for r in (o["base"], o["index"])):
            return []
    return accesses


def compile_block(block, index, minimum_operations=2):
    ops, code = block["operations"], bytes.fromhex(block["code"])
    if minimum_operations not in (1, 2) or not minimum_operations <= len(ops) <= 64 or sum(o["length"] for o in ops) != len(code):
        raise ValueError("Incomplete bounded block")
    changed, flags, offset, lines, needs_publish = set(), False, 0, [], False
    memory_guards = set()
    for i, o in enumerate(ops):
        k, op, width = o["kind"], o["opcode"], o["width"]
        if not o["allowed"]:
            raise ValueError("Unsupported prefix/address mode")
        lines += [f"    s->ip=start+{offset};"]
        if k == 15:
            pass
        elif is_branch(o):
            target = f"start+{offset + o['length']}+{C(o['displacement'])}"
            condition = "1" if op in (0xe9, 0xeb) else f"condition(s->flags,{op & 15})"
            if i != len(ops) - 1:
                needs_publish = True
                lines += [f"    if({condition}) {{ s->ip={target};s->completed={i+1};goto publish; }}"]
            else:
                lines += [f"    next=({condition}) ? {target} : start+{offset+o['length']};"]
        else:
            if k not in (1, 2, 3, 4, 5, 6, 11, 12, 13, 14) or width not in (4, 8):
                raise ValueError("Instruction outside native compiler subset")
            to_reg, no_store, dest = destination(o)
            if k == 11:
                to_reg, no_store, dest = False, False, o["rm"]
            # RSP/RBP here are guest register values, never host stack pointers.
            # The optional adapter borrows actual operand pages and memory()
            # checks EVERY effective address after prior register changes. A
            # changed pointer leaving those views publishes an exact prefix;
            # the checked CPU then performs the original access or fault.
            if not no_store and (to_reg or o["registerOperand"]):
                changed.add(dest)
            if k not in (1, 2, 12, 13, 14):
                flags = True
            if k not in (12, 13) and not o["registerOperand"]:
                needs_publish = True
                write = int(not to_reg and not no_store)
                memory_guards.update((len(lines), len(lines)+1))
                lines += [f"    uint8_t *mem_{i}=memory(s,{address(o,offset)},{width},{write});",
                          f"    if(!mem_{i})goto publish;"]
            operand = f"s->reg[{o['rm']}]" if o["registerOperand"] else f"read{width*8}(mem_{i})"
            def store(value):
                if width == 4:
                    value = f"(uint32_t)({value})"
                return f"s->reg[{dest}]={value};" if to_reg or o["registerOperand"] else f"write{width*8}(mem_{i},{value});"
            if k == 12:
                lines += ["    " + store(address(o, offset))]
            elif k == 13:
                lines += ["    " + store(C(o["immediate"]))]
            elif k == 14:
                lines += ["    " + store(f"condition(s->flags,{op & 15}) ? ({operand}) : s->reg[{dest}]")]
            elif k in (1, 2):
                value = C(o["immediate"]) if k == 2 else operand if to_reg else f"s->reg[{o['reg']}]"
                lines += ["    " + store(value)]
            else:
                x = f"s->reg[{o['reg']}]" if to_reg else operand
                y = C(o["immediate"]) if k in (4, 6) else operand if to_reg else f"s->reg[{o['reg']}]"
                alu = 4 if k == 5 else (op >> 3) & 7 if k == 3 else o["alu"]
                if k == 6:
                    if alu not in (4, 5, 6, 7):
                        raise ValueError("Unsupported shift")
                    y = "1" if op == 0xd1 else "s->reg[1]" if op == 0xd3 else y
                if k == 11:
                    alu, y = 5 if o["alu"] else 0, "1"
                    lines += [f"    uint32_t saved_cf_{i}=s->flags&1;"]
                cast = f"uint{width*8}_t"
                expression = f"{'shift' if k == 6 else 'alu'}{width*8}(s,{alu},({cast})({x}),({cast})({y}))"
                lines += [f"    (void){expression};" if no_store else "    " + store(expression)]
                if k == 11:
                    lines += [f"    s->flags=(s->flags&~1U)|saved_cf_{i};"]
        lines += [f"    s->completed={i+1};"]
        offset += o["length"]
    header = [f"static inline __attribute__((always_inline)) int block_{index}(PCAotReplayState *out) {{",
              "    if(!out)return 0;out->completed=0;",
              "    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||",
              "       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;",
              f"    PCAotReplayState local=*out,*s=&local;uint64_t start=s->ip,next=start+{len(code)};int accepted=0;"]
    publish = [f"    out->reg[{r}]=s->reg[{r}];" for r in sorted(changed)]
    if flags:
        publish += ["    out->flags=s->flags;"]
    body = header + lines + ["    s->ip=next;accepted=1;"] + (["publish:"] if needs_publish else []) + publish + ["    out->ip=s->ip;out->completed=s->completed;return accepted;", "}"]
    count = len(ops)
    fixed = fixed_memory(ops)
    if fixed:
        pointers = ",".join(f"uint8_t *mem_{i}" for i, _, _, _ in fixed)
        # Only this batch owns the checked views. Constant effective addresses
        # cannot change with guest data writes; mapping/protection/callback
        # changes cannot run concurrently while the adapter borrows them.
        body += [f"static inline __attribute__((always_inline)) int fixed_{index}(PCAotReplayState *s,{pointers}) {{",
                 f"    uint64_t start=s->ip,next=start+{len(code)};"]
        body += [line for n, line in enumerate(lines) if n not in memory_guards]
        body += ["    s->ip=next;return 1;"]
        if any(is_branch(o) for o in ops[:-1]):
            body += ["publish:", "    return 0;"]
        body += ["}"]
    body += [f"static unsigned batch_{index}(PCAotReplayState *out,unsigned budget,unsigned *blocks) {{",
             "    if(!out || !blocks)return 0;*blocks=0;out->completed=0;",
             "    if(out->data_bytes>4096 || out->aux_bytes>4096 || (out->data_bytes && !out->data) || (out->aux_bytes && !out->aux) ||",
             "       !separate_view(out,out->data,out->data_bytes) || !separate_view(out,out->aux,out->aux_bytes))return 0;",
             f"    if(budget<{count})return 0;PCAotReplayState local=*out;uint64_t start=local.ip;unsigned total=0,full=0;"]
    if fixed:
        for i, o, offset, write in fixed:
            ea = address(o, offset).replace("s->", "local.")
            body += [f"    uint8_t *mem_{i}=memory(&local,{ea},{o['width']},{write});"]
        condition = " && ".join(f"mem_{i}!=NULL" for i, _, _, _ in fixed)
        arguments = ",".join(f"mem_{i}" for i, _, _, _ in fixed)
        body += [f"    int fixed_ok={condition};"]
        execute = f"fixed_ok ? fixed_{index}(&local,{arguments}) : block_{index}(&local)"
    else:
        execute = f"block_{index}(&local)"
    body += ["    do {", f"        int accepted={execute};total+=local.completed;if(accepted)full++;",
             "        if(!accepted || !local.completed || local.ip!=start)break;",
             f"    }} while({count}<=budget-total);"]
    body += [line.replace("s->", "local.") for line in publish]
    body += ["    out->ip=local.ip;out->completed=total;*blocks=full;return total;", "}"]
    return "\n".join(body)


def emitted_effects(source):
    """Use the emitted constant-index accesses, including partial publication.

    Written registers are also inputs: an early memory exit must publish their
    unchanged values. Keep RBP in the conservative historical import contract.
    No captured register value or old replay-eligibility assertion is trusted.
    """
    accessed = {int(n) for n in re.findall(r"(?:s->|local\.)reg\[(\d+)\]", source)}
    written = {int(n) for n in re.findall(r"out->reg\[(\d+)\]\s*=", source)}
    accessed |= written | {5}
    if any(n < 0 or n >= 16 for n in accessed):
        raise ValueError("Generated register access outside architectural state")
    return {"accessedRegisters": sum(1 << n for n in accessed),
            "writtenRegisters": sum(1 << n for n in written),
            "writesFlags": bool(re.search(r"out->flags\s*=", source))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", type=Path, action="append", required=True)
    p.add_argument("--decoder", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--maximum-blocks", type=int, default=128)
    p.add_argument("--legacy-replayable-only", action="store_true",
                   help="Reproduce the older profile filter; normally re-decode every recorded block")
    args = p.parse_args()
    if not 1 <= args.maximum_blocks <= 256 or args.output.exists():
        raise ValueError("Fresh output and at most256 native blocks required")
    original = {}
    for path in args.profile:
        for process in json.loads(path.read_text()).get("processes", []):
            for b in (process.get("profile") or {}).get("blocks", []):
                if args.legacy_replayable_only and not b.get("replayable"):
                    continue
                key = b["code"]
                if key not in original or b["sampleEstimate"] > original[key]["sampleEstimate"]:
                    original[key] = dict(b, processID=process["processID"])
    selected, rejected, sources, records, effects = [], [], [], [], []
    for candidate in sorted(original.values(), key=lambda b: max(0,b["sampleEstimate"]-b["sampleError"])*len(b["operations"]), reverse=True):
        block = dict(candidate)
        r = subprocess.run([str(args.decoder.resolve()), block["code"]], capture_output=True, text=True, timeout=10)
        if r.returncode:
            rejected.append({"address": block["address"], "reason": "Independent decode failed"})
            continue
        block["operations"] = json.loads(r.stdout)["operations"]
        try:
            fn = compile_block(block, len(selected))
        except ValueError as e:
            rejected.append({"address": block["address"], "reason": str(e)})
            continue
        effect = emitted_effects(fn)
        block["emittedEffects"] = effect
        selected.append(block)
        effects.append("{%d,%d,%d}" % (effect["accessedRegisters"],
                       effect["writtenRegisters"], effect["writesFlags"]))
        i = len(selected)-1
        code = bytes.fromhex(block["code"])
        # Execution uses live, checked state supplied by the adapter. Captured
        # stack/register samples have no place in a distributable CPU registry.
        sources += [legacy.array(f"code_{i}", code), fn]
        records += ["{" + ",".join([C(block["address"]), "{0}", "0",
            C(max(0,block["sampleEstimate"]-block["sampleError"])), "0", str(len(block["operations"])),
            str(len(code)), "0", f"code_{i}", "NULL", f"block_{i}",
            "0", "0", "0", "NULL", "{0}", "{0}", "{0}", f"batch_{i}"]) + "}"]
        if len(selected) >= args.maximum_blocks:
            break
    if not selected:
        raise ValueError("No blocks qualify")
    args.output.mkdir(parents=True)
    generated = args.output / "SignedBlocks.c"
    helpers = legacy.HELPERS.replace("static inline ", "static inline __attribute__((unused)) ")
    generated.write_text("// SPDX-License-Identifier: GPL-2.0-or-later\n" + helpers + HELPERS64 + "\n" + "\n".join(sources) +
        "\nconst PCAotReplayBlock pc_jsnow_signed_blocks[]={" + ",\n".join(records) + "};\n" +
        "const PCAotReplayEffects pc_jsnow_signed_effects[]={" + ",\n".join(effects) + "};\n" +
        f"const size_t pc_jsnow_signed_block_count={len(records)};\n")
    report = {"scope": "Build-time native block compiler output; unverified component, not gameplay or speed evidence",
              "selectedBlocks": selected, "rejectedBlocks": rejected,
              "profileSHA256": {str(path): sha(path) for path in args.profile},
              "compilerSHA256": sha(Path(__file__)), "decoderSHA256": sha(args.decoder),
              "legacyGeneratorSHA256": sha(ROOT / "Scripts/generate_aot_block_replay.py"),
              "generatedSourceSHA256": sha(generated), "runtimeCodeGeneration": False,
              "dynamicExecutableDownload": False, "gameFilesModified": False,
              "runtimeRegistryContainsCapturedState": False,
              "legacyReplayableFilter": args.legacy_replayable_only,
              "registerEffectsFromEmittedSource": True,
              "invariantMemoryBatches": sum(bool(fixed_memory(b["operations"])) for b in selected),
              "admittedFromPreviouslyIneligibleProfiles": sum(not b.get("replayable", False) for b in selected),
              "semanticValidationRun": False, "performanceMeasured": False,
              "gameplayQualified": False, "fpsQualified": False}
    (args.output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"compiledBlocks": len(selected), "rejectedBlocks": len(rejected),
                      "semanticValidationRun": False, "performanceMeasured": False}))


if __name__ == "__main__":
    main()
