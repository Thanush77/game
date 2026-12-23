"""Keep native compiler functions bounded as the discovered PE grows."""
import re


def partition_dispatch(body,operations,base,chunk_size=512):
    addresses=sorted(operations)
    if len(addresses)<=chunk_size:
        return body,1
    first=body.index(f"prepared_{addresses[0]:x}: {{")
    end=body.index("prepared_indirect:") if "prepared_indirect:" in body else len(body)-1
    sections={}
    current=None
    for line in body[first:end]:
        label=re.fullmatch(r"prepared_([0-9a-f]+): \{",line)
        if label:
            current=int(label.group(1),16);sections[current]=[]
        if current is None:
            raise ValueError("Invalid native instruction section")
        sections[current].append(line)
    if set(sections)!=set(addresses):
        raise ValueError("Native dispatch partition lost an instruction")
    result=[]
    count=(len(addresses)+chunk_size-1)//chunk_size
    for group in range(count):
        members=addresses[group*chunk_size:(group+1)*chunk_size]
        owned=set(members)
        result += [f"static int prepared_group_{group}(JNPreparedCPU *cpu) {{"]
        if any("goto prepared_dispatch;" in line or "goto prepared_indirect;" in line for member in members for line in sections[member]):
            result += ["prepared_dispatch:"]
        result += ["    if(jn_prepared_has_exited(cpu))return 1;",
                   "    switch(cpu->ip) {"]
        result += [f"    case UINT64_C({base+address}):goto prepared_{address:x};" for address in members]
        result += ["    default:return 2;","    }"]
        for address in members:
            for line in sections[address]:
                line=line.replace("goto prepared_indirect;","goto prepared_dispatch;")
                def transfer(match):
                    return match.group(0) if int(match.group(1),16) in owned else "return 2;"
                result.append(re.sub(r"goto prepared_([0-9a-f]+);",transfer,line))
        result += ["}"]
    result += ["int jn_prepared_execute(JNPreparedCPU *cpu) {","    for(;;) {",
               "        if(jn_prepared_has_exited(cpu))return 1;",
               "        if(jn_prepared_dispatch_transfer(cpu))return 2;",
               "        if(cpu->ip==UINT64_C(0x7ffd00000000) || cpu->ip==UINT64_C(0x7ffd00000008) || cpu->ip==UINT64_C(0x7ffd00000010) || cpu->ip==UINT64_C(0x7ffd00000018)) {",
               "            if(!jn_prepared_finish_gate(cpu))return 0;continue;","        }",
               "        size_t low=0,high=jn_prepared_code_target_count;",
               "        while(low<high) { size_t middle=low+(high-low)/2;",
               "            if(jn_prepared_code_targets[middle]<cpu->ip)low=middle+1;else high=middle; }",
               "        if(low==jn_prepared_code_target_count || jn_prepared_code_targets[low]!=cpu->ip)",
               "            return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);",
               "        int result=0;",f"        switch(low/{chunk_size}) {{"]
    result += [f"        case {group}:result=prepared_group_{group}(cpu);break;" for group in range(count)]
    result += ["        default:return jn_prepared_stop(cpu,JN_PREPARED_CONTROL,cpu->ip);","        }",
               "        if(result!=2)return result;","    }","}"]
    return result,count
