// SPDX-License-Identifier: GPL-2.0-or-later
#include "JitFreeProcessEnvironment.h"
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
#include <sys/sysctl.h>
#include <mach/mach.h>

#define PAGE 4096ULL
#define PEB 0x73000000ULL
#define PROCESS_BYTES 0x60000ULL
#define LDR (PEB+0x1000)
#define PARAMS (PEB+0x2000)
#define FAST_LOCK (PEB+0x3000)
#define NLS_BASE 0x74000000ULL
#define NLS_LIMIT (32*1024*1024ULL)
#define INITIAL_PARAMS_BASE 0x77000000ULL
#define API_SET_BASE 0x77e00000ULL
#define API_SET_LIMIT (1024*1024ULL)
#define GDI_BASE 0x7b000000ULL
#define GDI_BYTES ((PC_JF_GDI_TABLE_BYTES+PC_JF_GDI_OBJECT_LIMIT*PC_JF_GDI_SLOT_BYTES+PAGE-1)&~(PAGE-1))
#define INVALID_PARAMETER 0xc000000dU
#define ACCESS_VIOLATION 0xc0000005U
#define INVALID_HANDLE 0xc0000008U
#define LENGTH_MISMATCH 0xc0000004U
#define NAME_NOT_FOUND 0xc0000034U

// One validated processor description answers every count, affinity mask and
// SystemLogicalProcessorInformation query, so they can never disagree. It is
// included here so the many build scripts compiling this file need no new
// source entry. One processor stays the default; PC_JF_CPU_TOPOLOGY_HOST
// describes the device's real performance levels instead. Either way the
// cooperative guest scheduler is unchanged: this describes the machine only.
#include "JitFreeCpuTopology.c"
#include <pthread.h>
static PCJitFreeCpuTopology environment_topology;
static pthread_once_t environment_topology_once=PTHREAD_ONCE_INIT;
static void environment_topology_select(void) {
    uint32_t refused=1;
#ifdef PC_JF_CPU_TOPOLOGY_HOST
    refused=pc_jf_cpu_topology_host(&environment_topology);
#endif
    if(refused)(void)pc_jf_cpu_topology_single(&environment_topology);
#ifdef PC_JF_NT_TRACE
    const PCJitFreeCpuTopology *t=&environment_topology;
    fprintf(stderr,"[cpu-topology] source=%s refused=%x processors=%u cores=%u packages=%u caches=%u\n",
        refused ? "single" : "host",refused==1 ? 0 : refused,t->processors,t->core_count,t->package_count,t->cache_count);
#endif
}
static const PCJitFreeCpuTopology *environment_cpu(void) {
    pthread_once(&environment_topology_once,environment_topology_select);
    return &environment_topology;
}
// Largest SystemLogicalProcessorInformation(Ex) answer: every record at its widest.
#define LOGICAL_INFORMATION_BYTES (RECORD_CAPACITY*EX_GROUP_BYTES)

struct PCJitFreeProcessEnvironment {
    uc_engine *uc;
    uint32_t locale;
    uint32_t process_id,parent_process_id;
    uint8_t image_information[64];
    int image_information_available;
    uint16_t image_path[1024];
    size_t image_path_chars;
    size_t initial_parameters_bytes;
    size_t api_set_mapped;
    size_t gdi_mapped;
    size_t count;
    struct { uint32_t type, id; uint64_t address, length, mapped; } nls[16];
};
static int range(uint64_t address, size_t bytes, uint64_t base, uint64_t length) {
    return address>=base && bytes<=length && address-base<=length-bytes;
}
static int text_valid(const uint16_t *text, size_t chars) {
    if (!text || !chars || chars>1023) return 0;
    for (size_t i=0;i<chars;i++) if (!text[i]) return 0;
    return 1;
}
static int name_valid(const char *name, size_t *length) {
    if (!name) return 0;
    size_t n=0;
    for (;n<255 && name[n];n++) {
        unsigned char c=(unsigned char)name[n];
        if (!((c>='a' && c<='z') || (c>='A' && c<='Z') ||
              (c>='0' && c<='9') || c=='.' || c=='_' || c=='-')) return 0;
    }
    if (!n || n==255 || name[0]=='.' || name[n-1]=='.') return 0;
    *length=n; return 1;
}
static uc_err put(uc_engine *uc, uint64_t address, uint64_t value, size_t bytes) {
    return uc_mem_write(uc,address,&value,bytes);
}
typedef struct {
    uint64_t idle_time, read_bytes, write_bytes, other_bytes;
    uint32_t counters[70];
} JFSystemPerformance;
_Static_assert(sizeof(JFSystemPerformance)==312,"AMD64 SYSTEM_PERFORMANCE_INFORMATION");
static uint32_t environment_performance(JFSystemPerformance *info) {
    // Match the pinned Wine host-statistics path, expressed in the guest's
    // 4 KiB pages. These are system totals, not the app's allocation allowance.
    memset(info,0,sizeof(*info));uint64_t total=0;size_t size=sizeof(total);
    if(sysctlbyname("hw.memsize",&total,&size,NULL,0) || size!=sizeof(total) || !total)
        return 0xc0000002U;
    host_t host=mach_host_self();vm_size_t host_page=0;
    vm_statistics64_data_t vm={0};mach_msg_type_number_t count=HOST_VM_INFO64_COUNT;
    kern_return_t pages=host_page_size(host,&host_page);
    kern_return_t stats=host_statistics64(host,HOST_VM_INFO64,(host_info64_t)&vm,&count);
    host_cpu_load_info_data_t cpu={0};count=HOST_CPU_LOAD_INFO_COUNT;
    if(host_statistics(host,HOST_CPU_LOAD_INFO,(host_info_t)&cpu,&count)==KERN_SUCCESS)
        info->idle_time=(uint64_t)cpu.cpu_ticks[CPU_STATE_IDLE]*100000;
    (void)mach_port_deallocate(mach_task_self(),host);
    if(pages!=KERN_SUCCESS || stats!=KERN_SUCCESS || !host_page)return 0xc0000002U;
    uint64_t free_bytes=((uint64_t)vm.free_count+vm.inactive_count)*host_page;
    if(free_bytes>total)free_bytes=total;
    uint64_t swap_total=0,swap_free=0;struct xsw_usage swap={0};size=sizeof(swap);
    if(!sysctlbyname("vm.swapusage",&swap,&size,NULL,0) && size==sizeof(swap) && swap.xsu_avail<=swap.xsu_total) {
        swap_total=swap.xsu_total;swap_free=swap.xsu_avail;
    }
    if(swap_total>UINT64_MAX-total)return 0xc0000002U;
    uint64_t values[3]={free_bytes/PAGE,((total-free_bytes)+(swap_total-swap_free))/PAGE,(total+swap_total)/PAGE};
    for(unsigned i=0;i<3;i++)info->counters[3+i]=(uint32_t)(values[i]>UINT32_MAX ? UINT32_MAX : values[i]);
    return 0;
}
static uc_err unicode(uc_engine *uc, uint64_t descriptor, uint64_t buffer,
                      const uint16_t *text, size_t chars) {
    uc_err error=put(uc,descriptor,chars*2,2);
    if (!error) error=put(uc,descriptor+2,chars*2+2,2);
    if (!error) error=put(uc,descriptor+8,buffer,8);
    if (!error && chars) error=uc_mem_write(uc,buffer,text,chars*2);
    return error;
}
static uint16_t read16(const uint8_t *p) { uint16_t v;memcpy(&v,p,2);return v; }
static uint32_t read32(const uint8_t *p) { uint32_t v;memcpy(&v,p,4);return v; }
static uint64_t read64(const uint8_t *p) { uint64_t v;memcpy(&v,p,8);return v; }
static int schema_span(uint32_t size,uint32_t offset,uint64_t bytes,unsigned alignment) {
    return offset>=28 && !(offset&(alignment-1)) && offset<=size && bytes<=size-offset;
}
static int schema_string(const uint8_t *schema,uint32_t size,uint32_t offset,uint32_t bytes,int empty) {
    if (!bytes) return empty && (!offset || (offset>=28 && !(offset&1) && offset<=size));
    // Wine stores returned target lengths in a USHORT UNICODE_STRING.Length.
    if (bytes>65534 || (bytes&1) || !schema_span(size,offset,bytes,2)) return 0;
    for (uint32_t i=0;i<bytes;i+=2) {
        uint16_t ch=read16(schema+offset+i);
        if (!ch) return 0;
        if (ch>=0xd800 && ch<=0xdbff) {
            if (i+2>=bytes) return 0;
            ch=read16(schema+offset+(i+=2));
            if (ch<0xdc00 || ch>0xdfff) return 0;
        } else if (ch>=0xdc00 && ch<=0xdfff) return 0;
    }
    return 1;
}
// Check the original version-6 namespace before publishing it to Wine. The
// loader performs unchecked offset reads and binary-searches the hash table;
// no replacement aliases or target names are generated here.
static uint32_t api_set_size(const uint8_t *schema,size_t bytes) {
    if (!schema || bytes<28 || bytes>API_SET_LIMIT || read32(schema)!=6) return 0;
    uint32_t size=read32(schema+4),count=read32(schema+12),entries=read32(schema+16);
    uint32_t hashes=read32(schema+20),factor=read32(schema+24);
    if (size<28 || size>bytes || !count || count>32768 || !factor ||
        !schema_span(size,entries,(uint64_t)count*24,4) ||
        !schema_span(size,hashes,(uint64_t)count*8,4)) return 0;
    // A fixed bitset bounds stack use and proves each entry has one hash row.
    uint8_t seen[32768/8]={0};
    uint32_t previous=0;
    uint64_t total_values=0,total_text=0;
    for (uint32_t i=0;i<count;i++) {
        const uint8_t *row=schema+hashes+(size_t)i*8;
        uint32_t hash=read32(row),index=read32(row+4);
        if ((i && hash<previous) || index>=count || (seen[index/8]&(1U<<(index%8)))) return 0;
        previous=hash;seen[index/8]|=(uint8_t)(1U<<(index%8));
        const uint8_t *entry=schema+entries+(size_t)index*24;
        uint32_t name=read32(entry+4),length=read32(entry+8),hashed=read32(entry+12);
        uint32_t values=read32(entry+16),value_count=read32(entry+20);
        if ((total_text+=length)>4*API_SET_LIMIT ||
            !schema_string(schema,size,name,length,0) || !hashed || (hashed&1) || hashed>length ||
            !schema_span(size,values,(uint64_t)value_count*20,4) ||
            (total_values+=value_count)>API_SET_LIMIT/20) return 0;
        uint32_t expected=0,last_dash=0;
        for (uint32_t j=0;j<length;j+=2) {
            uint16_t ch=read16(schema+name+j);
            if (ch=='.') break;
            if (ch=='-') last_dash=j;
        }
        if (hashed!=last_dash) return 0;
        for (uint32_t j=0;j<hashed;j+=2) {
            uint16_t ch=read16(schema+name+j);
            expected=expected*factor+(ch>='A' && ch<='Z' ? ch+32 : ch);
        }
        if (expected!=hash) return 0;
        for (uint32_t j=0;j<value_count;j++) {
            const uint8_t *value=schema+values+(size_t)j*20;
            if ((total_text+=(uint64_t)read32(value+8)+read32(value+16))>4*API_SET_LIMIT) return 0;
            if (!schema_string(schema,size,read32(value+4),read32(value+8),1) ||
                !schema_string(schema,size,read32(value+12),read32(value+16),1)) return 0;
        }
    }
    return size;
}
// Mirror Wine's pe_image_info -> SECTION_IMAGE_INFORMATION conversion. The
// mapped headers retain the preferred image base. Raw file size is supplied
// separately because COFF symbols and overlays are absent from a mapped image.
static int main_image_information(const PCJitFreeModule *module,uint32_t file_size,uint8_t info[64]) {
    if (!module->image || module->length<64 || module->is_dll || !file_size) return 0;
    const uint8_t *image=module->image;
    uint32_t pe=read32(image+0x3c);
    if (image[0]!='M' || image[1]!='Z' || pe<64 || pe>module->length-24) return 0;
    const uint8_t *nt=image+pe;
    uint16_t optional_size=read16(nt+20),sections=read16(nt+6),characteristics=read16(nt+22);
    if (memcmp(nt,"PE\0\0",4) || read16(nt+4)!=0x8664 || !sections || sections>96 ||
        !(characteristics&2) || (characteristics&0x2000) || optional_size<112 ||
        optional_size>module->length-pe-24 ||
        (uint64_t)pe+24+optional_size+(uint64_t)sections*40>module->length) return 0;
    const uint8_t *optional=nt+24;
    uint32_t directories=read32(optional+108),entry=read32(optional+16),headers=read32(optional+60);
    uint32_t declared=read32(optional+56);
    uint64_t preferred=read64(optional+24);
    // The PE reader preserves SizeOfImage but allocates its page ceiling.
    // Validate that precise relationship instead of requiring a producer to
    // page-align the unchanged header itself.
    if (read16(optional)!=0x20b || !declared || declared>256*1024*1024U ||
        ((uint64_t)declared+4095U)/4096U*4096U!=module->length ||
        entry!=module->entry_rva || entry>=declared || preferred>UINT64_MAX-entry ||
        !headers || headers>declared || headers>file_size ||
        (uint64_t)pe+24+optional_size+(uint64_t)sections*40>headers ||
        directories>16 || 112+(uint64_t)directories*8>optional_size) return 0;
    // The interpreter currently accepts only unmanaged AMD64 processes.
    if (directories>14 && (read32(optional+112+14*8) || read32(optional+116+14*8))) return 0;
    uint64_t transfer=preferred+entry;
    uint32_t subsystem=read16(optional+68),alignment=read32(optional+32);
    uint16_t dll_characteristics=read16(optional+70);
    int has_relocations=directories>5 && read32(optional+112+5*8) &&
        read32(optional+116+5*8) && !(characteristics&1);
    memset(info,0,64);
    memcpy(info,&transfer,8);
    memcpy(info+16,optional+72,8);memcpy(info+24,optional+80,8);
    memcpy(info+32,&subsystem,4);
    memcpy(info+36,optional+50,2);memcpy(info+38,optional+48,2);
    memcpy(info+40,optional+40,2);memcpy(info+42,optional+42,2);
    memcpy(info+44,&characteristics,2);memcpy(info+46,&dll_characteristics,2);
    memcpy(info+48,nt+4,2);
    info[50]=!!(read32(optional+4) || entry || (alignment&0xfff));
    info[51]=(alignment&0xfff) ? 8 :
        ((dll_characteristics&0x40) && (has_relocations || info[50]) ? 4 : 0);
    memcpy(info+56,&file_size,4);memcpy(info+60,optional+64,4);
    return 1;
}
// Wine's init_user_process_params copies every string and the environment into
// its heap, switches PEB.ProcessParameters, then releases the complete original
// virtual reservation. Keep all initial bytes together, outside the static PEB.
static uc_err initial_parameters(PCJitFreeProcessEnvironment *env,const PCJitFreeProcessConfig *config) {
    static const char path[]="C:\\windows\\system32;C:\\";
    // A caller-supplied DllPath becomes Wine's complete default_load_path.
    // Include the executable's own directory, as Wine get_dll_load_path does;
    // otherwise application-local dependencies cannot be found outside C:\.
    // This directory comes from ImagePathName, not a mutable working directory.
    uint16_t dll_path[1024+sizeof(path)+1]={0};
    size_t parent_chars=0;
    for(size_t i=0;i<config->image_path_chars;i++)
        if(config->image_path[i]=='\\' || config->image_path[i]=='/')parent_chars=i+1;
    if(parent_chars>3)parent_chars--;
    size_t dll_chars=parent_chars;
    if(parent_chars) {
        memcpy(dll_path,config->image_path,parent_chars*sizeof(uint16_t));
        dll_path[dll_chars++]=';';
    }
    for(size_t i=0;i<sizeof(path)-1;i++)dll_path[dll_chars++]=(unsigned char)path[i];
    const uint64_t params=INITIAL_PARAMS_BASE;
    // Match Wine's current-directory capacity so later SetCurrentDirectory can
    // grow the initial path; preserve the bridge's existing longer-path bound.
    size_t directory_bytes=(config->current_directory_chars+1)*2;
    if (directory_bytes<260*2) directory_bytes=260*2;
    uint64_t directory=params+0x410;
    uint64_t dll=directory+directory_bytes;
    uint64_t image=dll+(dll_chars+1)*sizeof(uint16_t);
    uint64_t command=image+(config->image_path_chars+1)*2;
    uint64_t environment=command+(config->command_line_chars+1)*2;
    size_t length=(size_t)((environment+config->environment_chars*2-params+PAGE-1)&~(PAGE-1));
    uc_engine *uc=env->uc;
    uc_err error=uc_mem_map(uc,params,length,UC_PROT_READ|UC_PROT_WRITE);
    if (error) return error;
    env->initial_parameters_bytes=length;
#define WRITE(call) do { error=(call);if(error)return error; } while(0)
    WRITE(put(uc,params,length,4));WRITE(put(uc,params+4,length,4));
    WRITE(put(uc,params+8,1,4));
    WRITE(unicode(uc,params+0x38,directory,config->current_directory,config->current_directory_chars));
    WRITE(put(uc,params+0x3a,directory_bytes,2));
    WRITE(unicode(uc,params+0x50,dll,dll_path,dll_chars));
    WRITE(unicode(uc,params+0x60,image,config->image_path,config->image_path_chars));
    WRITE(unicode(uc,params+0x70,command,config->command_line,config->command_line_chars));
    WRITE(put(uc,params+0x80,environment,8));
    WRITE(put(uc,params+0x3f0,config->environment_chars*2,8));
    WRITE(uc_mem_write(uc,environment,config->environment,config->environment_chars*2));
#undef WRITE
    return UC_ERR_OK;
}
uc_err pc_jf_environment_create(uc_engine *uc, const PCJitFreeProcessConfig *config,
                               const PCJitFreeModule *modules, size_t count,
                               size_t main_index, uint64_t teb,
                               PCJitFreeProcessEnvironment **output) {
    if (!output) return UC_ERR_ARG;
    *output=NULL;
    if (!uc || !config || !modules || !count || count>256 || main_index>=count ||
        !text_valid(config->image_path,config->image_path_chars) ||
        !text_valid(config->command_line,config->command_line_chars) ||
        !text_valid(config->current_directory,config->current_directory_chars) ||
        !config->environment || config->environment_chars<2 || config->environment_chars>2048 ||
        config->environment[config->environment_chars-1] || config->environment[config->environment_chars-2] ||
        !config->module_names || config->module_name_count!=count || config->nls_count>16 ||
        (config->nls_count && !config->nls) || !config->locale_id) return UC_ERR_ARG;
    uint32_t schema_size=0;
    if (config->api_set_schema || config->api_set_schema_bytes) {
        schema_size=api_set_size(config->api_set_schema,config->api_set_schema_bytes);
        if (!schema_size) return UC_ERR_ARG;
    }
    size_t names[256]={0};
    for (size_t i=0;i<count;i++) if (!name_valid(config->module_names[i],&names[i])) return UC_ERR_ARG;
    uint64_t total=0;
    for (size_t i=0;i<config->nls_count;i++) {
        const PCJitFreeNlsData *data=&config->nls[i];
        if (!data->bytes || !data->length || data->length>16*1024*1024ULL) return UC_ERR_ARG;
        for (size_t j=0;j<i;j++)
            if (config->nls[j].type==data->type && config->nls[j].id==data->id) return UC_ERR_ARG;
        uint64_t length=(data->length+PAGE-1)&~(PAGE-1);
        if (length>NLS_LIMIT-total) return UC_ERR_ARG;
        total+=length;
    }
    PCJitFreeProcessEnvironment *env=calloc(1,sizeof(*env));
    if (!env) return UC_ERR_NOMEM;
    env->uc=uc; env->locale=config->locale_id;
    env->image_path_chars=config->image_path_chars;
    memcpy(env->image_path,config->image_path,config->image_path_chars*2);
    if (config->wine_loader_entry) {
        if (!main_image_information(&modules[main_index],config->wine_main_file_size,env->image_information)) {
            free(env);return UC_ERR_ARG;
        }
        env->image_information_available=1;
    }
    uc_err error=uc_mem_map(uc,PEB,PROCESS_BYTES,UC_PROT_READ|UC_PROT_WRITE);
#define TRY(call) do { error=(call); if (error) goto failed; } while(0)
    if (error) goto failed;
    TRY(pc_jf_environment_initialize_thread(env,teb));
    // Real RTL_BITMAP descriptors shared by Wine's original TlsAlloc/TlsFree.
    TRY(put(uc,PEB+0x78,PEB+0x3100,8));
    TRY(put(uc,PEB+0x80,0x10001,4)); // Wine reserves TLS slot 0 and slot 16 (_errno).
    TRY(put(uc,PEB+0x3100,64,4)); TRY(put(uc,PEB+0x3108,PEB+0x80,8));
    TRY(put(uc,PEB+0x238,PEB+0x3120,8));
    TRY(put(uc,PEB+0x3120,1024,4)); TRY(put(uc,PEB+0x3128,PEB+0x240,8));
    TRY(put(uc,PEB+0x10,modules[main_index].base,8));
    TRY(put(uc,PEB+0x18,LDR,8));
    TRY(put(uc,PEB+0x20,config->wine_loader_entry ? INITIAL_PARAMS_BASE : PARAMS,8));
    TRY(put(uc,PEB+0x38,FAST_LOCK,8)); TRY(put(uc,PEB+0xb8,environment_cpu()->processors,4));
    TRY(put(uc,PEB+0x118,10,4)); TRY(put(uc,PEB+0x120,19045,4));
    TRY(put(uc,PEB+0x124,2,4)); TRY(put(uc,PEB+0x138,pc_jf_cpu_all_mask(environment_cpu()->processors),8));
    TRY(put(uc,FAST_LOCK+8,0xffffffffU,4));
    if (config->wine_loader_entry) {
        TRY(initial_parameters(env,config));
    } else {
        TRY(put(uc,PARAMS,0x410,4)); TRY(put(uc,PARAMS+4,0x410,4));
        TRY(put(uc,PARAMS+8,1,4));
        TRY(unicode(uc,PARAMS+0x38,PEB+0x6000,config->current_directory,config->current_directory_chars));
        TRY(unicode(uc,PARAMS+0x60,PEB+0x5000,config->image_path,config->image_path_chars));
        TRY(unicode(uc,PARAMS+0x70,PEB+0x4000,config->command_line,config->command_line_chars));
        TRY(put(uc,PARAMS+0x80,PEB+0x7000,8));
        TRY(put(uc,PARAMS+0x3f0,config->environment_chars*2,8));
        TRY(uc_mem_write(uc,PEB+0x7000,config->environment,config->environment_chars*2));
    }
    TRY(put(uc,LDR,0x58,4)); TRY(put(uc,LDR+4,1,1));
    // Load/memory lists put the executable first, DLL initialization order
    // retains the supplied dependency order. Links are circular and guest-only.
    for (size_t list=0;list<3;list++) {
        const uint64_t head=LDR+0x10+list*16;
        uint64_t previous=head;
        for (size_t order=0;order<count;order++) {
            size_t i=order;
            if (list!=2) i=order==0 ? main_index : (order<=main_index ? order-1 : order);
            uint64_t entry=PEB+0x10000+i*0x400+list*16;
            TRY(put(uc,previous,entry,8)); TRY(put(uc,entry+8,previous,8));
            previous=entry;
        }
        TRY(put(uc,previous,head,8)); TRY(put(uc,head+8,previous,8));
    }
    for (size_t i=0;i<count;i++) {
        uint64_t entry=PEB+0x10000+i*0x400, buffer=entry+0x180;
        uint16_t name[255]={0};
        for (size_t j=0;j<names[i];j++) name[j]=(unsigned char)config->module_names[i][j];
        TRY(put(uc,entry+0x30,modules[i].base,8));
        TRY(put(uc,entry+0x38,modules[i].base+modules[i].entry_rva,8));
        TRY(put(uc,entry+0x40,modules[i].length,4));
        TRY(unicode(uc,entry+0x48,buffer,name,names[i]));
        TRY(unicode(uc,entry+0x58,buffer,name,names[i]));
        TRY(put(uc,entry+0x68,modules[i].is_dll ? 4 : 0,4));
        TRY(put(uc,entry+0x6c,0xffff,2));
        TRY(put(uc,entry+0x6e,modules[i].tls ? modules[i].tls->slot_index : 0,2));
    }
    uint64_t next=NLS_BASE;
    for (size_t i=0;i<config->nls_count;i++) {
        const PCJitFreeNlsData *data=&config->nls[i];
        uint64_t mapped=(data->length+PAGE-1)&~(PAGE-1);
        TRY(uc_mem_map(uc,next,mapped,UC_PROT_READ|UC_PROT_WRITE));
        TRY(uc_mem_write(uc,next,data->bytes,data->length));
        TRY(uc_mem_protect(uc,next,mapped,UC_PROT_READ));
        env->nls[i].type=data->type; env->nls[i].id=data->id;
        env->nls[i].address=next; env->nls[i].length=data->length; env->nls[i].mapped=mapped;
        if (data->type==11 && data->id==1252) TRY(put(uc,PEB+0xa0,next,8));
        if (data->type==11 && data->id==437) TRY(put(uc,PEB+0xa8,next,8));
        if (data->type==10 && data->id==0) TRY(put(uc,PEB+0xb0,next,8));
        env->count++; next+=mapped;
    }
    if (schema_size) {
        env->api_set_mapped=(schema_size+PAGE-1)&~(PAGE-1);
        TRY(uc_mem_map(uc,API_SET_BASE,env->api_set_mapped,UC_PROT_READ|UC_PROT_WRITE));
        TRY(uc_mem_write(uc,API_SET_BASE,config->api_set_schema,schema_size));
        TRY(uc_mem_protect(uc,API_SET_BASE,env->api_set_mapped,UC_PROT_READ));
        TRY(put(uc,PEB+0x68,API_SET_BASE,8));
    }
    *output=env; return UC_ERR_OK;
failed:
    free(env); return error; // Caller closes the engine, including partial maps.
#undef TRY
}
uc_err pc_jf_environment_initialize_thread(PCJitFreeProcessEnvironment *env, uint64_t teb) {
    if (!env || !teb) return UC_ERR_ARG;
    uc_engine *uc=env->uc; uc_err error;
#define PUT(address,value,bytes) do { error=put(uc,address,value,bytes); if(error) return error; } while(0)
    PUT(teb+0x60,PEB,8);
    uint64_t activation=teb+0x290,cache=activation+8,thread_id=0;
    error=uc_mem_read(uc,teb+0x48,&thread_id,8);if(error)return error;
    PUT(activation,0,8); PUT(cache,cache,8); PUT(cache+8,cache,8);
    PUT(activation+0x18,0,4); PUT(activation+0x1c,1,4);
    PUT(activation+0x20,thread_id,8); PUT(teb+0x2c8,activation,8);
    // Original kernelbase's ANSI filename APIs use this per-thread buffer
    // without allocating it. Match Wine's init_teb, including the terminator.
    PUT(teb+0x1258,0,2); PUT(teb+0x125a,261*2,2);
    PUT(teb+0x1260,teb+0x1268,8); PUT(teb+0x1268,0,2);
#undef PUT
    return UC_ERR_OK;
}
int pc_jf_environment_initial_parameters(const PCJitFreeProcessEnvironment *env,uint64_t *base,size_t *length) {
    if (base) *base=0;
    if (length) *length=0;
    if (!env || !env->initial_parameters_bytes || !base || !length) return 0;
    *base=INITIAL_PARAMS_BASE;*length=env->initial_parameters_bytes;return 1;
}
void pc_jf_environment_destroy(PCJitFreeProcessEnvironment *env) { free(env); }
uc_err pc_jf_environment_create_gdi_table(PCJitFreeProcessEnvironment *env,uint64_t *base) {
    if(!env || !base)return UC_ERR_ARG;
    *base=0;
    if(env->gdi_mapped) { *base=GDI_BASE;return UC_ERR_OK; }
    uc_err error=uc_mem_map(env->uc,GDI_BASE,GDI_BYTES,UC_PROT_READ|UC_PROT_WRITE);
    if(error)return error;
    error=put(env->uc,PEB+0xf8,GDI_BASE,8);
    if(error) { uc_mem_unmap(env->uc,GDI_BASE,GDI_BYTES);return error; }
    env->gdi_mapped=GDI_BYTES;*base=GDI_BASE;return UC_ERR_OK;
}
int pc_jf_environment_set_identity(PCJitFreeProcessEnvironment *env,uint32_t pid,uint32_t parent_pid) {
    if(!env || !pid || pid==parent_pid)return 0;
    env->process_id=pid;env->parent_process_id=parent_pid;return 1;
}
int pc_jf_environment_image_information(const PCJitFreeProcessEnvironment *env,uint8_t info[64]) {
    if(!env || !info || !env->image_information_available)return 0;
    memcpy(info,env->image_information,64);return 1;
}
int pc_jf_environment_access(const PCJitFreeProcessEnvironment *env,
                             uint64_t address,size_t bytes,uint32_t permissions) {
    if (!env || (permissions&UC_PROT_EXEC)) return 0;
    if (range(address,bytes,PEB,PROCESS_BYTES)) return 1;
    if (env->gdi_mapped && permissions && !(permissions&~(UC_PROT_READ|UC_PROT_WRITE)) &&
        range(address,bytes,GDI_BASE,env->gdi_mapped)) return 1;
    if (permissions!=UC_PROT_READ) return 0;
    if (env->api_set_mapped && range(address,bytes,API_SET_BASE,env->api_set_mapped)) return 1;
    for (size_t i=0;i<env->count;i++)
        if (range(address,bytes,env->nls[i].address,env->nls[i].mapped)) return 1;
    return 0;
}
int pc_jf_environment_query_region(const PCJitFreeProcessEnvironment *env,uint64_t address,
    uint64_t *allocation_base,uint64_t *allocation_bytes,uint32_t *protection,uint64_t *next_base) {
    const uint64_t limit=UINT64_C(0x00007fffffff0000);
    if(!env || address>=limit || !allocation_base || !allocation_bytes || !protection || !next_base)return -1;
    uint64_t page=address&~(PAGE-1),base=0,bytes=0,next=limit;uint32_t protect=0;
    const uint64_t starts[]={PEB,API_SET_BASE,GDI_BASE};
    const uint64_t sizes[]={PROCESS_BYTES,env->api_set_mapped,env->gdi_mapped};
    for(unsigned i=0;i<3;i++)if(sizes[i]) {
        if(starts[i]>page && starts[i]<next)next=starts[i];
        if(range(page,1,starts[i],sizes[i])) { base=starts[i];bytes=sizes[i];protect=i==1 ? 2 : 4; }
    }
    for(size_t i=0;i<env->count;i++) {
        if(env->nls[i].address>page && env->nls[i].address<next)next=env->nls[i].address;
        if(range(page,1,env->nls[i].address,env->nls[i].mapped)) {
            base=env->nls[i].address;bytes=env->nls[i].mapped;protect=2;
        }
    }
    *allocation_base=base;*allocation_bytes=bytes;*protection=protect;*next_base=next;return bytes!=0;
}
int pc_jf_environment_query_process(const PCJitFreeProcessEnvironment *env,uc_engine *caller,
    const uint64_t a[6],PCJitFreeGuestAccess access,void *context,uint32_t *status,uc_err *error) {
    if(!env || !caller || !a || !access || !status || !error)return 0;
    *error=UC_ERR_OK;*status=ACCESS_VIOLATION;
    if (a[0]!=UINT64_MAX) { *status=INVALID_HANDLE; return 1; }
    uint32_t kind=(uint32_t)a[1];
    if(kind==27 || kind==43) {
        // Retain actual guest identity when Wine frees its initial process
        // parameters; no host pathname or invented executable is returned.
        int prefix=kind==27 && !(env->image_path_chars>=4 && env->image_path[0]=='\\' &&
            env->image_path[1]=='?' && env->image_path[2]=='?' && env->image_path[3]=='\\');
        size_t chars=env->image_path_chars+(prefix ? 4 : 0),length=16+(chars+1)*2;
        if(a[4] && !access(context,a[4],4,UC_PROT_WRITE))return 1;
        if((uint32_t)a[3]<length) {
            if(a[4])*error=put(caller,a[4],length,4);
            *status=LENGTH_MISMATCH;return 1;
        }
        if(!access(context,a[2],length,UC_PROT_WRITE))return 1;
        if(a[4] && a[4]<a[2]+length && a[2]<a[4]+4) { *status=INVALID_PARAMETER;return 1; }
        uint8_t info[16+2056]={0};uint16_t bytes=(uint16_t)(chars*2),maximum=bytes+2;
        uint64_t buffer=a[2]+16;
        memcpy(info,&bytes,2);memcpy(info+2,&maximum,2);memcpy(info+8,&buffer,8);
        const uint16_t nt_prefix[]={'\\','?','?','\\'};
        if(prefix)memcpy(info+16,nt_prefix,8);
        memcpy(info+16+(prefix ? 8 : 0),env->image_path,env->image_path_chars*2);
        *error=uc_mem_write(caller,a[2],info,length);
        if(!*error && a[4])*error=put(caller,a[4],length,4);
        *status=0;return 1;
    }
    if (kind!=0 && kind!=7 && kind!=21 && kind!=26 && !(kind==37 && env->image_information_available)) {
        *status=0xc0000002U; return 0;
    }
    size_t length=kind==37 ? 64 : kind==0 ? 48 : 8;
    if (a[4] && !access(context,a[4],4,UC_PROT_WRITE)) return 1;
    if ((uint32_t)a[3]!=length) {
        if (a[4]) *error=put(caller,a[4],length,4);
        *status=LENGTH_MISMATCH; return 1;
    }
    if (!access(context,a[2],length,UC_PROT_WRITE)) return 1;
    uint64_t info[8]={0};
    if (!kind) {
        info[0]=0x103;info[1]=PEB;info[2]=1;info[3]=8;
        info[4]=env->process_id ? env->process_id : 1;info[5]=env->parent_process_id;
    }
    if (kind==37) memcpy(info,env->image_information,sizeof(env->image_information));
    // ProcessAffinityMask: the process may run on every described processor.
    if (kind==21) { uint64_t system=0;(void)pc_jf_cpu_affinity(environment_cpu(),&info[0],&system); }
    // This guest has no attached Windows debugger and no WOW64 process.
    // ProcessDebugPort and ProcessWow64Information therefore return zero.
    *error=uc_mem_write(caller,a[2],info,length);
    if (!*error && a[4]) *error=put(caller,a[4],length,4);
    *status=0; return 1;
}
int pc_jf_environment_nt_call(PCJitFreeProcessEnvironment *env,uint32_t number,
                              const uint64_t a[6],PCJitFreeGuestAccess access,
                              void *context,uint32_t *status,uc_err *error) {
    if (!env || !a || !access || !status || !error) return 0;
    if (number!=0x9e && number!=0x9b && number!=0x15 && number!=0x19 && number!=0x36 && number!=0xcb) return 0;
    *error=UC_ERR_OK; *status=ACCESS_VIOLATION;
    if(number==0xcb) {
        // NtQuerySystemInformationEx: only SystemLogicalProcessorInformationEx.
        // As pinned Wine, whole matching entries are copied while they fit and
        // the full length is reported whatever the status.
        if((uint32_t)a[0]!=107) { *status=0xc0000002U;return 0; }
        if(a[5] && !access(context,a[5],4,UC_PROT_WRITE))return 1;
        uint32_t required=0,relationship=0,used=0;
        if(!a[1] || (uint32_t)a[2]<4) *status=INVALID_PARAMETER;
        else {
            if(!access(context,a[1],4,UC_PROT_READ))return 1;
            *error=uc_mem_read(env->uc,a[1],&relationship,4);if(*error)return 1;
            uint8_t info[LOGICAL_INFORMATION_BYTES]={0};
            uint32_t length=(uint32_t)a[4]<sizeof(info) ? (uint32_t)a[4] : (uint32_t)sizeof(info);
            *status=pc_jf_cpu_logical_information_ex(environment_cpu(),relationship,info,length,&required);
            // Each written entry records its own size; the zeroed tail ends the prefix.
            for(uint32_t size=0;used+8<=length;used+=size) { memcpy(&size,info+used+4,4);if(!size)break; }
            if(used) {
                if(!access(context,a[3],used,UC_PROT_WRITE)) { *status=ACCESS_VIOLATION;return 1; }
                if(a[5] && a[5]<a[3]+used && a[3]<a[5]+4) { *status=INVALID_PARAMETER;return 1; }
                *error=uc_mem_write(env->uc,a[3],info,used);
            }
        }
        if(!*error && a[5])*error=put(env->uc,a[5],required,4);
        return 1;
    }
    if(number==0x36) {
        if((uint32_t)a[0]==23) {
            // Match pinned Wine unix/system.c: SystemInterruptInformation is
            // filled with secure random bytes for cryptbase.SystemFunction036.
            // This is the real random service, not synthetic CPU counters.
            uint32_t bytes=24U*environment_cpu()->processors;
            if(a[3] && !access(context,a[3],4,UC_PROT_WRITE))return 1;
            if((uint32_t)a[2]<bytes) {
                if(a[3])*error=put(env->uc,a[3],bytes,4);
                *status=LENGTH_MISMATCH;return 1;
            }
            if(!access(context,a[1],bytes,UC_PROT_WRITE))return 1;
            if(a[3] && a[3]<a[1]+bytes && a[1]<a[3]+4) { *status=INVALID_PARAMETER;return 1; }
            uint8_t info[24U*PC_JF_CPU_MAX_PROCESSORS];
            arc4random_buf(info,bytes);
            *error=uc_mem_write(env->uc,a[1],info,bytes);
            memset(info,0,sizeof(info));
            if(!*error && a[3])*error=put(env->uc,a[3],bytes,4);
            *status=0;return 1;
        }
        if((uint32_t)a[0]==2) {
            const size_t bytes=sizeof(JFSystemPerformance);
            if(a[3] && !access(context,a[3],4,UC_PROT_WRITE))return 1;
            if((uint32_t)a[2]<bytes) {
                if(a[3])*error=put(env->uc,a[3],bytes,4);
                *status=LENGTH_MISMATCH;return 1;
            }
            if(!access(context,a[1],bytes,UC_PROT_WRITE))return 1;
            if(a[3] && a[3]<a[1]+bytes && a[1]<a[3]+4) { *status=INVALID_PARAMETER;return 1; }
            JFSystemPerformance info;*status=environment_performance(&info);if(*status)return 1;
            *error=uc_mem_write(env->uc,a[1],&info,bytes);
            if(!*error && a[3])*error=put(env->uc,a[3],bytes,4);
            return 1;
        }
        if((uint32_t)a[0]==1) {
            // Original AMD64 Wine SYSTEM_CPU_INFORMATION. Describe the
            // virtual x64 CPU and one cooperative processor, never ARM host
            // CPUID or an invented Intel model. Pinned Blink's family/revision
            // CPUID is zero. Only baseline implemented feature bits are set;
            // MMX, CLFLUSH, XSAVE/AVX are deliberately not advertised here.
            if(a[3] && !access(context,a[3],4,UC_PROT_WRITE))return 1;
            if((uint32_t)a[2]<12) {
                if(a[3])*error=put(env->uc,a[3],12,4);
                *status=LENGTH_MISMATCH;return 1;
            }
            if(!access(context,a[1],12,UC_PROT_WRITE))return 1;
            if(a[3] && a[3]<a[1]+12 && a[1]<a[3]+4) { *status=INVALID_PARAMETER;return 1; }
            const uint16_t fields[]={9,0,0,(uint16_t)environment_cpu()->processors};uint8_t info[12]={0};
            memcpy(info,fields,sizeof(fields));uint32_t features=UINT32_C(0x2011288a);
            memcpy(info+8,&features,4);
            *error=uc_mem_write(env->uc,a[1],info,sizeof(info));
            if(!*error && a[3])*error=put(env->uc,a[3],12,4);
            *status=0;return 1;
        }
        if((uint32_t)a[0]==73) {
            // SystemLogicalProcessorInformation, as pinned Wine: the full length
            // is reported whatever the status and nothing is written unless all fits.
            if(a[3] && !access(context,a[3],4,UC_PROT_WRITE))return 1;
            uint8_t info[LOGICAL_INFORMATION_BYTES];uint32_t required=0;
            uint32_t length=(uint32_t)a[2]<sizeof(info) ? (uint32_t)a[2] : (uint32_t)sizeof(info);
            *status=pc_jf_cpu_logical_information(environment_cpu(),info,length,&required);
            if(!*status) {
                if(!access(context,a[1],required,UC_PROT_WRITE)) { *status=ACCESS_VIOLATION;return 1; }
                if(a[3] && a[3]<a[1]+required && a[1]<a[3]+4) { *status=INVALID_PARAMETER;return 1; }
                *error=uc_mem_write(env->uc,a[1],info,required);
            }
            if(!*error && a[3])*error=put(env->uc,a[3],required,4);
            return 1;
        }
        // Pinned AMD64 Wine SYSTEM_BASIC_INFORMATION is 64 bytes. Kernel32
        // queries this during attach and uses PageSize to advance memory probes.
        // These are guest VM properties (4 KiB pages, 64 KiB allocation units),
        // not the ARM host page size. The processor count and active mask come
        // from the same topology as PEB.NumberOfProcessors.
        if((uint32_t)a[0]!=0 && (uint32_t)a[0]!=114) { *status=0xc0000002U;return 0; }
        if(a[3]&&!access(context,a[3],4,UC_PROT_WRITE))return 1;
        if((uint32_t)a[2]!=64) {
            if(a[3])*error=put(env->uc,a[3],64,4);
            *status=LENGTH_MISMATCH;return 1;
        }
        if(!access(context,a[1],64,UC_PROT_WRITE))return 1;
        uint8_t info[64]={0};
        uint64_t value=PAGE;memcpy(info+8,&value,4);
        // Match Wine's macOS physical-page source, with a conservative fallback
        // if the public host query is unavailable. This is not a heap guarantee.
        uint64_t memory_bytes=0;size_t memory_size=sizeof(memory_bytes);
        uint64_t highest=0x7fffffffULL/PAGE;
        if(!sysctlbyname("hw.memsize",&memory_bytes,&memory_size,NULL,0) && memory_size==8 && memory_bytes>=2*PAGE)
            highest=memory_bytes/PAGE;
        if(highest>UINT32_MAX)highest=UINT32_MAX;
        value=highest-1;memcpy(info+12,&value,4);
        value=1;memcpy(info+16,&value,4);
        value=pc_jf_cpu_all_mask(environment_cpu()->processors);memcpy(info+48,&value,8);
        info[56]=(uint8_t)environment_cpu()->processors;
        value=highest;memcpy(info+20,&value,4);
        value=65536;memcpy(info+24,&value,8);memcpy(info+32,&value,8);
        value=0x00007fffffff0000ULL-1;memcpy(info+40,&value,8);
        *error=uc_mem_write(env->uc,a[1],info,sizeof(info));
        if(!*error&&a[3])*error=put(env->uc,a[3],64,4);
        *status=0;return 1;
    }
    if (number==0x15) {
        if (!access(context,a[1],4,UC_PROT_WRITE)) return 1;
        *error=put(env->uc,a[1],env->locale,4); *status=0; return 1;
    }
    if(number==0x19)return pc_jf_environment_query_process(env,env->uc,a,access,context,status,error);
    uint32_t type=number==0x9e ? 0 : (uint32_t)a[0];
    uint32_t id=number==0x9e ? 0 : (uint32_t)a[1];
    uint64_t pointer=number==0x9e ? a[0] : a[3];
    uint64_t size=number==0x9e ? a[2] : a[4];
    if (number==0x9b && a[2]) { *status=INVALID_PARAMETER; return 1; }
    if (!access(context,pointer,8,UC_PROT_WRITE) || !access(context,size,8,UC_PROT_WRITE) ||
        (number==0x9e && !access(context,a[1],4,UC_PROT_WRITE))) return 1;
    for (size_t i=0;i<env->count;i++) {
        if (env->nls[i].type!=type || env->nls[i].id!=id) continue;
        *error=put(env->uc,pointer,env->nls[i].address,8);
        if (!*error) *error=put(env->uc,size,env->nls[i].length,8);
        if (!*error && number==0x9e) *error=put(env->uc,a[1],env->locale,4);
        *status=0; return 1;
    }
    *status=NAME_NOT_FOUND; return 1;
}
