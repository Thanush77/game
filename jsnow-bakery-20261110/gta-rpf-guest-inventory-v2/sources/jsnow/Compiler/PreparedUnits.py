"""Independent native translation units for memory-bounded sequential builds."""
import re


def translation_units(declarations,body,metadata,operations,groups,chunk_size=512):
    if groups==1:
        return {}
    addresses=sorted(operations)
    common=[];helpers={}
    for declaration in declarations:
        match=re.search(r"\bblock_prepared_([0-9a-f]+)\(",declaration)
        if match:
            helpers[int(match.group(1),16)]=declaration
        else:
            common.append(declaration)
    wrapper=body.index("int jn_prepared_execute(JNPreparedCPU *cpu) {")
    units={}
    for group in range(groups):
        start=body.index(f"static int prepared_group_{group}(JNPreparedCPU *cpu) {{")
        end=body.index(f"static int prepared_group_{group+1}(JNPreparedCPU *cpu) {{") if group+1<groups else wrapper
        lines=body[start:end].copy();lines[0]=lines[0].removeprefix("static ")
        members=addresses[group*chunk_size:(group+1)*chunk_size]
        contents="\n".join(common+[helpers[a] for a in members if a in helpers]+lines)+"\n"
        if contents.count("separate_view(")==1:
            contents=contents.replace("static inline int separate_view(","static inline __attribute__((unused)) int separate_view(")
        units[f"PreparedGroup-{group}.c"]=contents
    prototypes=[f"int prepared_group_{group}(JNPreparedCPU *cpu);" for group in range(groups)]
    units["PreparedEntry.c"]="\n".join(['#include "PreparedPE.h"',*prototypes,*body[wrapper:],*metadata])+"\n"
    return units
