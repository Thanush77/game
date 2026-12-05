// SPDX-License-Identifier: GPL-2.0-or-later
// Public producer-buffer calls plus an independent native ownership ledger.
// Captured diagnostics are observations, never GPU or original-title evidence.
#include <errno.h>
#include <inttypes.h>
#include <unistd.h>

// Reuse the established mock's separate allocation/reference/mapping ledger.
// Its original cases are linked but are not rerun by this focused executable.
#define access resource_guest_access
#define main resource_fixture_reference_main
#include "JitFreeMetalResourceTests.c"
#undef main
#undef access

#ifndef PC_JSNOW_NATIVE_MAIN
#error Build this diagnostic qualifier with PC_JSNOW_NATIVE_MAIN=1.
#endif
#ifndef PC_JF_METAL_GAME_TEXTURES
#error Build bridge and fixture with PC_JF_METAL_GAME_TEXTURES=1 for the public dependency case.
#endif

enum { LOG_BYTES = 65536 };
typedef struct { FILE *file;int saved;char text[LOG_BYTES];size_t bytes; } Capture;
static Capture *active_capture;
static unsigned observations;
static unsigned inventory_commit_failure;

// Preserve a useful failure message even if an inherited ledger check exits
// while stderr is redirected to the bounded diagnostic capture.
static void restore_capture_on_exit(void) {
    Capture *c=active_capture;if(!c)return;
    (void)fflush(stderr);
    (void)dup2(c->saved,STDERR_FILENO);(void)close(c->saved);
    if(!fseek(c->file,0,SEEK_SET)) {
        char part[1024];size_t n;
        while((n=fread(part,1,sizeof(part),c->file))) (void)fwrite(part,1,n,stderr);
    }
    (void)fclose(c->file);active_capture=NULL;
}
static void capture_begin(Capture *c) {
    memset(c,0,sizeof(*c));c->saved=-1;
    check(!active_capture,"captures never overlap");
    c->file=tmpfile();check(c->file!=NULL,"diagnostic capture opened");
    check(!fflush(stderr),"stderr flushed before capture");
    c->saved=dup(STDERR_FILENO);check(c->saved>=0,"stderr saved");
    check(dup2(fileno(c->file),STDERR_FILENO)>=0,"stderr captured");active_capture=c;
}
static void capture_end(Capture *c) {
    check(active_capture==c,"capture ownership unchanged");
    check(!fflush(stderr),"diagnostics flushed");
    check(dup2(c->saved,STDERR_FILENO)>=0,"stderr restored");
    check(!close(c->saved),"saved stderr closed");active_capture=NULL;
    check(!fseek(c->file,0,SEEK_SET),"diagnostic capture rewound");
    c->bytes=fread(c->text,1,sizeof(c->text)-1,c->file);c->text[c->bytes]=0;
    check(!ferror(c->file) && feof(c->file),"diagnostic capture stays bounded");
    check(!fclose(c->file),"capture closed");c->file=NULL;
}
static unsigned matching_lines(const char *text,const char *needle) {
    unsigned n=0;const char *p=text;
    while((p=strstr(p,needle))) { n++;p+=strlen(needle); }
    return n;
}

static int32_t inventory_provider(void *context,uint32_t code,void *arguments,size_t bytes) {
    Fixture *f=context;uint64_t *a=arguments;
    if(code==24) {
        check(bytes==24 && a[0]==native(1) && a[1]==70,"public linear alignment query has native device and format");
        a[2]=256;return 0;
    }
    if(code==22) {
        check(bytes==40,"original buffer-backed texture factory ABI");
        unsigned owner=index_of(a[0]);
        check(f->objects[owner].kind==18 && f->objects[owner].refs,"texture source is an owned native buffer");
        PCJitFreeMetalTextureInfo info;memcpy(&info,(const void *)(uintptr_t)a[1],sizeof(info));
        check(info.pixel_format==70 && info.width==16 && info.height==16 && info.layout==UINT32_C(0x05010102),
              "native receives the copied original texture descriptor");
        check(!a[2] && a[3]==256,"bounded buffer texture offset and row pitch preserved");
        unsigned index=f->next++;check(index<64,"independent texture ledger remains bounded");
        f->objects[index].refs=1;f->objects[index].kind=22;f->objects[index].owner=a[0];
        info.gpu_resource_id=UINT64_C(0x12340000)+index;
        memcpy((void *)(uintptr_t)a[1],&info,sizeof(info));a[4]=native(index);return 0;
    }
    if(code==12 && inventory_commit_failure) {
        inventory_commit_failure--;
        check(bytes==8 && f->objects[index_of(a[0])].kind==11,"only actual native command commit fails");
        return (int32_t)UINT32_C(0xc0000001);
    }
    return provider(context,code,arguments,bytes);
}
static void init_bounded_mode(Fixture *f,unsigned handles,size_t each,size_t total,int inventory) {
    memset(f,0,sizeof(*f));f->next=3;f->bytes=calloc(1,MEMORY_BYTES);
    check(f->bytes!=NULL,"bounded guest storage allocated");
    f->memory=(PCJitFreeMetalGuestMemory){f,resource_guest_access,read_memory,write_memory};
    PCJitFreeMetalProvider p={f,inventory ? inventory_provider : provider,NULL};
    f->bridge=pc_jf_metal_create(&p,PC_JF_METAL_MODULE_TOKEN,handles);
    check(f->bridge!=NULL,"fresh bridge allocated");
    PCJitFreeMetalSharedMemory m={f,map_shared,unmap_shared};
    check(pc_jf_metal_bind_shared_memory(f->bridge,&m),"owned mapping provider bound");
    check(pc_jf_metal_set_buffer_budget(f->bridge,each,total),"small explicit byte budget configured");
    check(pc_jf_metal_enable_producer_buffers(f->bridge),"producer enabled before guest calls");
    if(inventory)check(pc_jf_metal_enable_clear_rendering(f->bridge),"public command/texture factories enabled before calls");
    check(!call(f,4,0,0,SENTINEL,&f->array),"device array created");
    for(unsigned i=0;i<2;i++)
        check(!call(f,2,f->array,i,SENTINEL,&f->devices[i]),"device capability anchored");
}
static void init_bounded(Fixture *f,unsigned handles,size_t each,size_t total) {
    init_bounded_mode(f,handles,each,total,0);
}

static void rejected_create_with_hidden(Fixture *f,OriginalBuffer b,uint32_t expected,uint64_t hidden_bytes) {
    PCJitFreeMetalStats before,after;pc_jf_metal_stats(f->bridge,&before);
    uint64_t result=0;
    check(create(f,b,&result)==expected,"original failure status preserved");
    check(result==SENTINEL,"rejected call leaves guest handle output unchanged");
    check(!memcmp(f->bytes+DESC-BASE,&b,sizeof(b)),"rejected call leaves full guest descriptor unchanged");
    check(word(f->bytes+ARG-BASE)==f->devices[0] && word(f->bytes+ARG-BASE+8)==DESC,
          "rejected call leaves guest input frame unchanged");
    pc_jf_metal_stats(f->bridge,&after);
    check(after.buffer_data_bytes==before.buffer_data_bytes && after.live_handles==before.live_handles &&
          after.buffer_create_calls==before.buffer_create_calls,
          "rejected factory adds no live bytes, handle or successful factory");
    PCJitFreeMetalBufferState states[32];size_t n=0;
    check(!pc_jf_metal_buffer_states(f->bridge,states,32,&n),"public ownership inventory readable after rejection");
    uint64_t bytes=0;
    for(size_t i=0;i<n;i++) {
        check(states[i].length<=UINT64_MAX-bytes,"ownership sum bounded");bytes+=states[i].length;
        check(states[i].references || states[i].internal_references,"inventory contains only owned buffers");
    }
    check(bytes<=UINT64_MAX-hidden_bytes && bytes+hidden_bytes==after.buffer_data_bytes,
          "public inventory plus independently reached quarantine matches charged live bytes");
    observations++;
}
static void rejected_create(Fixture *f,OriginalBuffer b,uint32_t expected) {
    rejected_create_with_hidden(f,b,expected,0);
}

static uint64_t independent_native_references(const Fixture *f) {
    uint64_t total=0;for(unsigned i=0;i<64;i++)total+=f->objects[i].refs;return total;
}
static void verify_inventory(const Capture *c,const uint64_t expected[21]) {
    const char *prefix="[native-buffer-inventory]";
    check(matching_lines(c->text,prefix)==1,"exactly one bounded inventory accompanies first stage2 failure");
    const char *line=strstr(c->text,prefix);check(line!=NULL,"allocation inventory retained");
    unsigned long long actual[21]={0};int end=0;
    int fields=sscanf(line,"[native-buffer-inventory] buffers=%llu bytes=%llu guest=%llu guestBytes=%llu internalOnly=%llu internalOnlyBytes=%llu neither=%llu neitherBytes=%llu mapped=%llu sharedLeases=%llu small=%llu smallBytes=%llu guestRefs=%llu internalRefs=%llu pendingRefs=%llu bufferNativeRefs=%llu nativeRefs=%llu command0=%llu command1=%llu command2=%llu commandOther=%llu%n",
        &actual[0],&actual[1],&actual[2],&actual[3],&actual[4],&actual[5],&actual[6],&actual[7],
        &actual[8],&actual[9],&actual[10],&actual[11],&actual[12],&actual[13],&actual[14],&actual[15],
        &actual[16],&actual[17],&actual[18],&actual[19],&actual[20],&end);
    check(fields==21 && end>0 && (line[end]=='\n' || !line[end]),"inventory contains only the exact scalar schema");
    for(unsigned i=0;i<21;i++)check(actual[i]==expected[i],"inventory matches independent public-call ownership setup");
    check(actual[0]==actual[2]+actual[4]+actual[6] && actual[1]==actual[3]+actual[5]+actual[7],
          "mutually exclusive ownership categories cover every charged buffer");
    check(actual[15]==actual[12]+actual[13]+actual[14]+actual[9],"buffer reference sum distinguishes guest/internal/pending/shared leases");
}

static void verify_diagnostic(const Capture *c,unsigned stage,uint64_t requested,uint64_t rounded,
    uint64_t options,uint32_t status,uint64_t live,uint64_t each,uint64_t total,unsigned records) {
    const char *prefix="[native-buffer-failure]";char marker[80];
    check(snprintf(marker,sizeof(marker),"%s stage=%u ",prefix,stage)>0,"stage marker formatted");
    check(matching_lines(c->text,prefix)==records,"bounded failure record count matches actual stages");
    check(matching_lines(c->text,"[native-buffer-inventory]")==(stage==2 ? 1U : 0U),
          "only first total-budget failure emits an ownership inventory");
    check(matching_lines(c->text,marker)==1,"duplicate failures produce exactly one record for this stage");
    const char *line=strstr(c->text,marker);check(line!=NULL,"actual public call emitted its expected stage");
    unsigned observed_stage=0,observed_status=0,creates=0,uploads=0;char label[32]={0};
    unsigned long long r=0,q=0,o=0,l=0;size_t e=0,t=0;int end=0;
    int fields=sscanf(line,"[native-buffer-failure] stage=%u label=%31s status=%x requested=%llu rounded=%llu options=%llx live=%llu each=%zu total=%zu creates=%u uploads=%u%n",
        &observed_stage,label,&observed_status,&r,&q,&o,&l,&e,&t,&creates,&uploads,&end);
    check(fields==11 && end>0 && (line[end]=='\n' || line[end]==0),
          "diagnostic contains only the documented bounded scalar schema");
    const char *expected_label=stage==1 ? "length" : stage==2 ? "total-budget" :
        stage==3 ? "slot" : stage==4 ? "native" : stage==9 ? "mapping" :
        stage==11 ? "source-read" : stage==12 ? "publication" : "unknown";
    check(observed_stage==stage && !strcmp(label,expected_label),"stage and human-readable cause agree");
    check(observed_status==status && r==requested && q==rounded && o==options,
          "failure records exact original request, allocation rounding and original error");
    check(l==live && e==each && t==total,"failure records live byte charge and both admission limits");
    check(creates==(stage==2 ? 1U : 0U) && uploads==(stage==12 ? 1U : 0U),
          "failure records original successful factory and upload counters");
}

static void length_cases(void) {
    Fixture f;Capture c;init_bounded(&f,32,65536,65536);capture_begin(&c);
    OriginalBuffer b={65537,0x20,0,SENTINEL};
    rejected_create(&f,b,0xc000009aU);rejected_create(&f,b,0xc000009aU);
    b.size=0;rejected_create(&f,b,0xc000009aU);
    capture_end(&c);verify_diagnostic(&c,1,65537,0,0x20,0xc000009aU,0,65536,65536,1);
    check(!f.factories,"length failures never call native factory");finish(&f);
}
static void total_cases(void) {
    Fixture f;Capture c;uint64_t buffer;
    init_bounded(&f,32,65536,65536);
    OriginalBuffer first={65535,0,0,SENTINEL};
    check(!create(&f,first,&buffer),"rounded shared allocation consumes exactly64KiB");
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check(stats.buffer_data_bytes==65536 && f.factories==1,"actual first factory and rounded byte charge observed");
    capture_begin(&c);OriginalBuffer next={1,0,0,SENTINEL};
    rejected_create(&f,next,0xc000009aU);rejected_create(&f,next,0xc000009aU);
    capture_end(&c);verify_diagnostic(&c,2,1,16384,0,0xc000009aU,65536,65536,65536,1);
    const uint64_t expected_inventory[21]={1,65536,1,65536,0,0,0,0,1,1,0,0,1,0,0,2,5,0,0,0,0};
    verify_inventory(&c,expected_inventory);
    check(independent_native_references(&f)==5,"single mapped buffer native references independently known");
    check(f.factories==1,"live-byte admission failure never invokes a second factory");
    check(!call(&f,1,buffer,0,0,NULL),"original owned buffer releases normally");
    pc_jf_metal_stats(f.bridge,&stats);check(!stats.buffer_data_bytes,"release returns byte admission capacity");
    check(!create(&f,next,&buffer),"same request succeeds after genuine release");finish(&f);
}
static void slot_cases(void) {
    Fixture f;Capture c;init_bounded(&f,3,65536,65536);capture_begin(&c);
    OriginalBuffer b={16384,0x20,0,SENTINEL};
    rejected_create(&f,b,0xc000009aU);rejected_create(&f,b,0xc000009aU);
    capture_end(&c);verify_diagnostic(&c,3,16384,16384,0x20,0xc000009aU,0,65536,65536,1);
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check(stats.handle_capacity_failures==2 && !f.factories,"each real slot rejection remains counted");finish(&f);
}
static void provider_cases(void) {
    Fixture f;Capture c;init_bounded(&f,32,65536,65536);f.failed_factory=1;capture_begin(&c);
    OriginalBuffer b={16384,0,0,SENTINEL};
    rejected_create(&f,b,0xc0000001U);rejected_create(&f,b,0xc0000001U);
    capture_end(&c);verify_diagnostic(&c,4,16384,16384,0,0xc0000001U,0,65536,65536,1);
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check(f.factories==2 && stats.provider_failures==2,"native failures preserve attempts and provider counters");finish(&f);
}
static void map_cases(void) {
    Fixture f;Capture c;init_bounded(&f,32,65536,65536);f.map_failures=2;capture_begin(&c);
    OriginalBuffer b={16383,0,0,SENTINEL};
    rejected_create(&f,b,0xc000009aU);rejected_create(&f,b,0xc000009aU);
    capture_end(&c);verify_diagnostic(&c,9,16383,16384,0,0xc000009aU,16384,65536,65536,1);
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check(f.factories==2 && !stats.provider_failures && !f.maps_created,
          "mapping rejection differs from provider failure and leaves no mapping");finish(&f);
}
static void successful_case(void) {
    Fixture f;Capture c;uint64_t buffer;init_bounded(&f,32,65536,65536);capture_begin(&c);
    OriginalBuffer b={32767,0,0,SENTINEL};
    check(!create(&f,b,&buffer),"valid original buffer factory succeeds");
    check(buffer && buffer!=SENTINEL && buffer!=f.last_buffer,"valid handle is an opaque guest capability");
    check(word(f.bytes+DESC-BASE)==b.size && word(f.bytes+DESC-BASE+8)==b.flags,
          "valid factory preserves requested length and options");
    uint64_t mapping=word(f.bytes+DESC-BASE+16);
    check(mapping>=MAP_BASE && mapping!=(uint64_t)(uintptr_t)f.objects[index_of(f.last_buffer)].data,
          "published mapping never exposes native storage pointer");
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check(stats.buffer_create_calls==1 && stats.buffer_data_bytes==32768 && f.maps_created==1,
          "successful factory retains exact rounded ownership accounting");
    check(!call(&f,1,buffer,0,0,NULL),"valid buffer release succeeds");
    check(f.maps_removed==1,"normal release removes guest mapping before freeing storage");
    finish(&f);capture_end(&c);
    check(!matching_lines(c.text,"[native-buffer-failure]"),"successful factory and cleanup emit no failure record");
    check(!matching_lines(c.text,"[native-buffer-inventory]"),"successful factory and cleanup emit no inventory record");
    observations++;
}

static void independent_stage_cases(void) {
    Fixture f;Capture c;init_bounded(&f,32,65536,65536);capture_begin(&c);
    OriginalBuffer b={65537,0x20,0,SENTINEL};
    rejected_create(&f,b,0xc000009aU);rejected_create(&f,b,0xc000009aU);
    b=(OriginalBuffer){16383,0,0,SENTINEL};f.failed_factory=1;
    rejected_create(&f,b,0xc0000001U);rejected_create(&f,b,0xc0000001U);
    f.failed_factory=0;f.map_failures=2;
    rejected_create(&f,b,0xc000009aU);rejected_create(&f,b,0xc000009aU);
    capture_end(&c);
    verify_diagnostic(&c,1,65537,0,0x20,0xc000009aU,0,65536,65536,3);
    verify_diagnostic(&c,4,16383,16384,0,0xc0000001U,0,65536,65536,3);
    verify_diagnostic(&c,9,16383,16384,0,0xc000009aU,16384,65536,65536,3);
    finish(&f);
}

static void copy_failure_cases(void) {
    for(unsigned publication=0;publication<2;publication++) {
        Fixture f;Capture c;init_bounded(&f,32,65536,65536);capture_begin(&c);
        OriginalBuffer b={16384,0,DATA,SENTINEL};
        for(unsigned repeat=0;repeat<2;repeat++) {
            if(publication)f.fail_write=ARG+16;
            else f.fail_read=DATA;
            rejected_create(&f,b,COPY_ERROR);
        }
        capture_end(&c);
        verify_diagnostic(&c,publication ? 12 : 11,16384,16384,0,COPY_ERROR,16384,65536,65536,1);
        PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
        check(!stats.buffer_data_bytes && !stats.buffer_create_calls &&
              stats.buffer_upload_calls==(publication ? 2U : 0U),
              "copy failure keeps original transport error and rolls back ownership");
        finish(&f);
    }
}

static uint64_t inventory_texture(Fixture *f,uint64_t buffer) {
    PCJitFreeMetalTextureInfo info={.pixel_format=70,.width=16,.height=16,.depth=1,.array_length=1,
        .layout=UINT32_C(0x05010102)};
    memcpy(f->bytes+DESC-BASE,&info,sizeof(info));
    uint64_t frame[5]={buffer,DESC,0,256,SENTINEL};memcpy(f->bytes+ARG-BASE,frame,sizeof(frame));
    uint32_t status=0;
    check(!pc_jf_metal_call(f->bridge,PC_JF_METAL_MODULE_TOKEN,22,ARG,40,&f->memory,&status) && !status,
          "public buffer-backed texture establishes a genuine internal dependency");
    uint64_t result=word(f->bytes+ARG-BASE+32);check(result && result!=SENTINEL,"texture capability published");return result;
}
static void mixed_inventory_case(void) {
    Fixture f;Capture c,setup,repeat;uint64_t guest,internal,private_buffer,result;
    init_bounded_mode(&f,32,65536,65536,1);
    OriginalBuffer shared={16384,0,0,SENTINEL},private_desc={16384,0x20,0,SENTINEL};
    check(!create(&f,shared,&guest),"mapped guest-owned inventory buffer created");
    check(!create(&f,shared,&internal),"mapped dependency inventory buffer created");
    uint64_t texture=inventory_texture(&f,internal);
    check(!call(&f,1,internal,0,0,NULL),"guest releases buffer while its texture retains actual dependency");
    check(!create(&f,private_desc,&private_buffer),"private guest-owned inventory buffer created");
    // A failed output publication followed by a failed native release leaves
    // a real, unpublished quarantine owner. Never create it by editing Objects.
    f.fail_write=ARG+16;f.release_failures=1;f.expected_cleanup_failures=1;
    capture_begin(&setup);
    check(create(&f,private_desc,&result)==COPY_ERROR && result==SENTINEL,
          "publication error stays explicit when native rollback must be deferred");
    check(!memcmp(f.bytes+DESC-BASE,&private_desc,sizeof(private_desc)),"rollback failure still preserves original descriptor");
    capture_end(&setup);
    check(matching_lines(setup.text,"[native-buffer-failure] stage=12 ")==1,
          "unpublished quarantine arose through the actual publication-failure path");
    uint64_t command0=command(&f,0),command1=command(&f,0),command2=command(&f,0);
    (void)command0;
    check(!call(&f,12,command1,0,0,NULL),"one command really submitted");
    check(!call(&f,14,command1,SENTINEL,0,&result) && result==4,
          "completed native status does not redefine raw bridge commit state1");
    inventory_commit_failure=1;
    check(call(&f,12,command2,0,0,NULL)==UINT32_C(0xc0000001),"one native commit opportunity consumed with real provider failure");
    check(!inventory_commit_failure,"controlled commit failure consumed exactly once");
    PCJitFreeMetalStats stats;pc_jf_metal_stats(f.bridge,&stats);
    check(stats.buffer_data_bytes==65536 && stats.buffer_create_calls==3 && independent_native_references(&f)==16,
          "mixed setup owns exact charged bytes and independently counted native references");
    capture_begin(&c);OriginalBuffer next={1,0,0,SENTINEL};
    rejected_create_with_hidden(&f,next,UINT32_C(0xc000009a),16384);
    rejected_create_with_hidden(&f,next,UINT32_C(0xc000009a),16384);
    capture_end(&c);
    const uint64_t expected[21]={4,65536,2,32768,1,16384,1,16384,2,2,4,65536,2,1,1,6,16,1,1,1,0};
    verify_inventory(&c,expected);
    check(matching_lines(c.text,"[native-buffer-failure] stage=2 ")==1,"duplicate failures suppress both stage and inventory repeats");
    check(!call(&f,1,texture,0,0,NULL),"retiring texture genuinely releases internal-only buffer");
    pc_jf_metal_stats(f.bridge,&stats);check(stats.buffer_data_bytes==49152,"actual dependency retirement restores byte capacity");
    check(!create(&f,next,&result),"restored capacity admits actual new buffer without increasing policy limits");
    capture_begin(&repeat);
    rejected_create_with_hidden(&f,next,UINT32_C(0xc000009a),16384);
    capture_end(&repeat);
    check(!matching_lines(repeat.text,"[native-buffer-failure]") && !matching_lines(repeat.text,"[native-buffer-inventory]"),
          "first-failure bound persists after real ownership and allocation state changes");
    finish(&f);
}

int main(void) {
    check(!atexit(restore_capture_on_exit),"failure capture restoration registered");
    length_cases();total_cases();slot_cases();provider_cases();map_cases();successful_case();
    independent_stage_cases();copy_failure_cases();
    mixed_inventory_case();
    // Repeating on a new bridge must log again; suppression belongs to that
    // bridge's session rather than a process-global permanent disabled stage.
    length_cases();
    printf("{\"passed\":true,\"checks\":%u,\"observations\":%u,"
           "\"scope\":\"Public producer-buffer failures and bounded diagnostics with independent mock ownership\","
           "\"originalGameExecuted\":false,\"gpuExecuted\":false,\"phoneUsed\":false,"
           "\"fpsQualified\":false,\"phoneBudgetQualified\":false}\n",checks,observations);
    return 0;
}
