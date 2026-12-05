/* A bounded, version-pinned Unicode classification subset, not a host locale
 * shortcut. Unknown types/characters stop before any output publication. */
#include "PreparedCharacterTypeData.inc"
static int type1_word(uint16_t word,uint16_t *flags) {
    size_t low=0,high=sizeof(jn_type1_words)/sizeof(jn_type1_words[0]);
    while(low<high) {
        size_t middle=low+(high-low)/2;
        if(jn_type1_words[middle].word<word)low=middle+1;
        else high=middle;
    }
    if(low==sizeof(jn_type1_words)/sizeof(jn_type1_words[0]) || jn_type1_words[low].word!=word)return 0;
    *flags=jn_type1_words[low].flags;return 1;
}
static int type1_query(JNPreparedCPU *cpu) {
    uint32_t type=(uint32_t)cpu->reg[1];
    uint64_t source=cpu->reg[2],output=cpu->reg[9];
    int32_t length=(int32_t)(uint32_t)cpu->reg[8];
    if(type!=1 || !length || length>4096)return 0;
    if(!source || output==source)return win32_error_result(cpu,0,87);
    uint16_t snapshot[4096];size_t count=0;int terminated=0;
    while(count<sizeof(snapshot)/sizeof(snapshot[0])) {
        if(source>UINT64_MAX-count*2 || source+count*2==UINT64_MAX)return 0;
        const uint8_t *cell=jn_prepared_memory(cpu,source+count*2,2,0);if(!cell)return 0;
        uint16_t word;memcpy(&word,cell,2);
        if(!type1_word(word,&snapshot[count]))return 0;
        count++;if(!word)terminated=1;
        if((length<0 && !word) || (length>0 && count==(size_t)length))break;
    }
    if(length<0 && !terminated)return 0;
    size_t bytes=count*2;
    if(!output || output>UINT64_MAX-(bytes-1))return 0;
    if(output>=source ? output-source<bytes:source-output<bytes)return 0;
    uint8_t *destination=jn_prepared_memory(cpu,output,bytes,1);if(!destination)return 0;
    memcpy(destination,snapshot,bytes);cpu->reg[0]=1;return 1;
}
