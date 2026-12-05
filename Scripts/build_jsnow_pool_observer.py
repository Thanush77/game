#!/usr/bin/env python3
"""Derive a checked two-stage host observer; leave historical/runtime sources intact."""
from pathlib import Path

def derive(source):
    def replace(old,new):
        nonlocal source
        assert source.count(old)==1,old[:120]
        source=source.replace(old,new)
    replace('#include "PreparedStartupObserverExpanded.h"','#include "PreparedStartupObserverExpanded.h"\n#include "PreparedStartupStages.h"')
    replace('if(argc!=3 && argc!=4 && argc!=5 && argc!=7)return 2;','if(argc!=8)return 2;')
    # The eighth argument is an explicit second observation RVA, not a guest input.
    source=source.replace('if(argc==7)', 'if(argc>=7)')
    source=source.replace('if(argc==7 &&', 'if(argc>=7 &&')
    replace('    uint64_t watch_rva=0;', '''    char *anchor_end=NULL;errno=0;
    uint64_t anchor_rva=strtoull(argv[7],&anchor_end,10);
    if(errno || anchor_end==argv[7] || *anchor_end || anchor_rva>=jn_prepared_image_size)return 2;
    uint64_t watch_rva=0;''')
    replace('    int timed_out=0,target_hit=0;uint64_t target_instructions=0;', '''    int timed_out=0,target_hit=0;uint64_t target_instructions=0;
    JNStartupStages stages={0};
    if(!jn_startup_stages_begin(&stages,jn_prepared_base+stop_rva,jn_prepared_base+anchor_rva,parsed,followup))return 2;''')
    replace('''        uint64_t remaining=parsed-previous;unsigned quota=remaining<1024 ? (unsigned)remaining:1024;
        if(target_hit && followup && target_instructions+followup-previous<quota)quota=(unsigned)(target_instructions+followup-previous);''', '''        unsigned quota=jn_startup_stages_quota(&stages,previous,1024);if(!quota)break;''')
    replace('''            target_hit=1;target_instructions=previous;
            if(followup)jn_startup_observer_stop_at(0);else break;''', '''            if(!jn_startup_stages_trap(&stages,previous,last.ip,status))return 15;
            target_hit=(int)stages.anchor_hit;target_instructions=stages.anchor_units;''')
    replace('target_hit && samples[index].instructions>=target_instructions',
            'stages.prefix_hit && samples[index].instructions>=stages.prefix_units')
    marker='    printf(",\\\"virtualMemoryAtStop\\\":{\\\"observedAllocations\\\":[");'
    extra=r'''    {
        JNTerminalImageObservation object[4];int valid[4];
        for(unsigned i=0;i<4;i++)valid[i]=jn_terminal_image_capture(observer->cpu,
            UINT64_C(0x141f1f520)+4096U*i,4096,&object[i]);
        printf(",\"secondPoolObjectAtStop\":{\"windows\":[");
        for(unsigned i=0;i<4;i++) {
            printf("%s{\"requestAdmitted\":%s,\"window\":",i ? ",":"",valid[i] ? "true":"false");
            jn_terminal_image_print(&object[i]);putchar('}');
        }
        printf("]}");
        uint64_t address=0;
        const uint8_t *slot=jn_prepared_memory(observer->cpu,UINT64_C(0x141f23318),8,0);
        if(slot)memcpy(&address,slot,8);
        const size_t count=32767U*13U;
        const uint8_t *bytes=address ? jn_prepared_memory(observer->cpu,address,count,0):NULL;
        printf(",\"secondAllocationMetadataAtStop\":{\"pointerSlot\":\"0x141f23318\",\"pointerReadable\":%s,\"address\":\"0x%llx\",\"recordCount\":32767,\"recordBytes\":13,\"bytes\":%zu,\"readable\":%s,\"hex\":\"",
            slot ? "true":"false",(unsigned long long)address,count,bytes ? "true":"false");
        if(bytes)for(size_t i=0;i<count;i++)printf("%02x",bytes[i]);printf("\"}");
    }
'''
    replace(marker,extra+marker)
    end='    printf(",\\\"observationTargetReached\\\":%s'
    start=source.index(end)
    source=source[:start]+r'''    printf(",\"prefixTargetReached\":%s,\"prefixTargetInstructions\":%llu,\"followupAnchorRVA\":\"0x%llx\",\"orderedObservationStages\":true",
        stages.prefix_hit ? "true":"false",(unsigned long long)stages.prefix_units,(unsigned long long)anchor_rva);
'''+source[start:]
    return source
