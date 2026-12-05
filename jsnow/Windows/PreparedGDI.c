#include "PreparedGDI.h"
#include "PreparedAddressSpace.h"
#include "PreparedCallbacks.h"
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
#include <time.h>
#include <errno.h>

#define WINDOW_HANDLE UINT64_C(0x76000003)
#define WINDOW_DC UINT64_C(0x76000004)
#define CURSOR_HANDLE UINT64_C(0x76000002)
#define STOCK_BITMAP UINT64_C(0x76000001)
#define MAX_BITMAP_BYTES (16U*1024U*1024U)
typedef struct {
    uint64_t handle,selected;
    unsigned type,width,height;
    uint32_t color,text_color;
    int background_mode;
    uint8_t *pixels;
} GDIObject;
typedef struct { uint32_t message;uint64_t parameter; } WindowMessage;
struct JNPreparedGDI {
    GDIObject objects[128],window_dc,window_bitmap,stock_bitmap;
    uint8_t stock_pixel[4];
    uint64_t next_handle,window_proc,timer_id,timer_due,user_data,capture;
    unsigned width,height,timer_period,frames;
    int registered,created,invalid,painting,quit,class_wide,visible,destroying;
    uint32_t quit_code;
    char class_name[128];
    uint16_t wide_class_name[128];
    JNPreparedGDIHooks hooks;
    pthread_mutex_t input_lock;
    WindowMessage messages[128];
    unsigned message_head,message_count;
};
static uint64_t clock_ms(JNPreparedGDI *state) {
    if(state->hooks.clock)return state->hooks.clock(state->hooks.context);
    struct timespec current;if(clock_gettime(CLOCK_MONOTONIC,&current))return 0;
    return (uint64_t)current.tv_sec*1000+(uint64_t)current.tv_nsec/1000000;
}
static GDIObject *object(JNPreparedGDI *state,uint64_t handle,unsigned type) {
    if(handle==WINDOW_DC && type==1)return &state->window_dc;
    if(handle==STOCK_BITMAP && type==2)return &state->stock_bitmap;
    for(size_t index=0;index<128;index++)if(state->objects[index].handle==handle && state->objects[index].type==type)return state->objects+index;
    return NULL;
}
static GDIObject *make_object(JNPreparedGDI *state,unsigned type) {
    for(size_t index=0;index<128;index++)if(!state->objects[index].type) {
        GDIObject *created=state->objects+index;memset(created,0,sizeof(*created));
        created->type=type;created->handle=++state->next_handle;return created;
    }
    return NULL;
}
static GDIObject *bitmap_for(JNPreparedGDI *state,GDIObject *dc) {
    if(!dc)return NULL;
    if(dc==&state->window_dc)return &state->window_bitmap;
    return object(state,dc->selected,2);
}
static int argument(JNPreparedCPU *cpu,unsigned index,uint64_t *value) {
    if(index<4) { const unsigned registers[]={1,2,8,9};*value=cpu->reg[registers[index]];return 1; }
    uint8_t *slot=jn_prepared_memory(cpu,cpu->reg[4]+40+(index-4)*8,8,0);
    if(!slot)return 0;memcpy(value,slot,8);return 1;
}
static int guest_string(JNPreparedCPU *cpu,uint64_t address,char *value,size_t capacity) {
    for(size_t index=0;index<capacity;index++) {
        uint8_t *source=jn_prepared_memory(cpu,address+index,1,0);if(!source)return 0;
        value[index]=(char)*source;if(!value[index])return 1;
    }
    return 0;
}
static int guest_wstring(JNPreparedCPU *cpu,uint64_t address,uint16_t *value,size_t capacity) {
    for(size_t index=0;index<capacity;index++) {
        uint8_t *source=jn_prepared_memory(cpu,address+index*2,2,0);if(!source)return 0;
        memcpy(value+index,source,2);if(!value[index])return 1;
    }
    return 0;
}
static int enqueue(JNPreparedGDI *state,unsigned message,uint64_t parameter) {
    int accepted=0;pthread_mutex_lock(&state->input_lock);
    if(state->message_count<128) {
        unsigned index=(state->message_head+state->message_count)%128;
        state->messages[index].message=message;state->messages[index].parameter=parameter;
        state->message_count++;accepted=1;
    }
    pthread_mutex_unlock(&state->input_lock);return accepted;
}
int jn_prepared_gdi_key(JNPreparedGDI *state,unsigned key) { return state && key<=255 && enqueue(state,0x100,key); }
int jn_prepared_gdi_key_state(JNPreparedGDI *state,unsigned key,int down) {
    return state && key<=255 && (down==0 || down==1) && enqueue(state,down ? 0x100 : 0x101,key);
}
int jn_prepared_gdi_close(JNPreparedGDI *state) { return state && enqueue(state,0x10,0); }
static int peek(JNPreparedGDI *state,WindowMessage *message,int remove) {
    int found=0;pthread_mutex_lock(&state->input_lock);
    if(state->message_count) {
        *message=state->messages[state->message_head];found=1;
        if(remove) { state->message_head=(state->message_head+1)%128;state->message_count--; }
    }
    pthread_mutex_unlock(&state->input_lock);return found;
}
int jn_prepared_gdi_accepts(const JNPreparedImport *entry) {
    if(!entry)return 0;
    const char *user[]={"LoadCursorA","LoadCursorW","LoadImageW","RegisterClassA","RegisterClassExW","AdjustWindowRect","CreateWindowExA","CreateWindowExW","SetTimer","PeekMessageA","PeekMessageW",
        "TranslateMessage","DispatchMessageA","DispatchMessageW","DefWindowProcA","DefWindowProcW","GetWindowLongPtrW","SetWindowLongPtrW","ShowWindow","UpdateWindow","UnregisterClassW","SetCapture","ReleaseCapture",
        "InvalidateRect","PostQuitMessage","BeginPaint","EndPaint","FillRect",NULL};
    const char *gdi[]={"CreateCompatibleDC","DeleteDC","CreateCompatibleBitmap","SelectObject","DeleteObject","CreateSolidBrush",
        "SetBkMode","SetTextColor","TextOutA","BitBlt",NULL};
    const char **names=!strcmp(entry->library,"user32.dll") ? user : !strcmp(entry->library,"gdi32.dll") ? gdi : NULL;
    if(names)for(size_t index=0;names[index];index++)if(!strcmp(entry->name,names[index]))return 1;
    return !strcmp(entry->library,"kernel32.dll") && !strcmp(entry->name,"Sleep");
}
int jn_prepared_gdi_invoke(JNPreparedGDI *state,JNPreparedCPU *cpu,const JNPreparedImport *entry) {
    if(!state || !entry || !jn_prepared_gdi_accepts(entry))return 0;
    const char *name=entry->name;uint64_t first=cpu->reg[1],second=cpu->reg[2],third=cpu->reg[8],fourth=cpu->reg[9];
    if(!strcmp(name,"Sleep")) {
        unsigned milliseconds=(uint32_t)first;if(milliseconds>1000)return 0;
        if(state->hooks.sleep)state->hooks.sleep(state->hooks.context,milliseconds);
        else { struct timespec remaining={milliseconds/1000,(milliseconds%1000)*1000000L};while(nanosleep(&remaining,&remaining) && errno==EINTR){} }
        return 1;
    }
    if(!strcmp(name,"LoadCursorA") || !strcmp(name,"LoadCursorW")) { if(first || second!=32512)return 0;cpu->reg[0]=CURSOR_HANDLE;return 1; }
    if(!strcmp(name,"LoadImageW")) {
        uint64_t height=0,flags=0;
        if(!argument(cpu,4,&height) || !argument(cpu,5,&flags))return 0;
        height=(uint32_t)height;fourth=(uint32_t)fourth;
        if(first!=jn_prepared_base || !second || second>65535 || (uint32_t)third!=1 ||
           !fourth || fourth>256 || !height || height>256 || (uint32_t)flags)return 0;
        const JNPreparedResource *group=NULL,*image=NULL;
        for(size_t i=0;i<jn_prepared_resource_count;i++)if(jn_prepared_resources[i].type==14 && jn_prepared_resources[i].identifier==second)group=jn_prepared_resources+i;
        if(!group || group->bytes<6)return 0;
        uint8_t *data=jn_prepared_memory(cpu,jn_prepared_base+group->rva,group->bytes,0);if(!data)return 0;
        uint16_t reserved=0,type=0,count=0;memcpy(&reserved,data,2);memcpy(&type,data+2,2);memcpy(&count,data+4,2);
        if(reserved || type!=1 || !count || count>256 || group->bytes!=6U+14U*count)return 0;
        for(unsigned i=0;i<count;i++) {
            uint8_t *entry_data=data+6+i*14;
            unsigned width=entry_data[0] ? entry_data[0] : 256,rows=entry_data[1] ? entry_data[1] : 256;
            if(width!=fourth || rows!=height)continue;
            uint16_t identifier=0;uint32_t bytes=0;memcpy(&identifier,entry_data+12,2);memcpy(&bytes,entry_data+8,4);
            for(size_t j=0;j<jn_prepared_resource_count;j++)if(jn_prepared_resources[j].type==3 && jn_prepared_resources[j].identifier==identifier &&
                jn_prepared_resources[j].language==group->language && jn_prepared_resources[j].bytes==bytes)image=jn_prepared_resources+j;
            break;
        }
        if(!image || !jn_prepared_memory(cpu,jn_prepared_base+image->rva,image->bytes,0))return 0;
        GDIObject *icon=make_object(state,4);if(!icon)return 0;
        icon->width=(unsigned)fourth;icon->height=(unsigned)height;cpu->reg[0]=icon->handle;return 1;
    }
    if(!strcmp(name,"RegisterClassA") || !strcmp(name,"RegisterClassExW")) {
        int wide=!strcmp(name,"RegisterClassExW");
        uint8_t *record=jn_prepared_memory(cpu,first,wide ? 80 : 72,0);if(!record || state->registered)return 0;
        uint32_t bytes=0;memcpy(&bytes,record,4);if(wide && bytes!=80)return 0;
        uint64_t class_name=0;memcpy(&state->window_proc,record+8,8);memcpy(&class_name,record+64,8);
        memset(state->wide_class_name,0,sizeof(state->wide_class_name));memset(state->class_name,0,sizeof(state->class_name));
        if(!state->window_proc || (wide ? !guest_wstring(cpu,class_name,state->wide_class_name,128) : !guest_string(cpu,class_name,state->class_name,sizeof(state->class_name))))return 0;
        state->class_wide=wide;
        state->registered=1;cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"AdjustWindowRect")) {
        uint8_t *rectangle=jn_prepared_memory(cpu,first,16,1);if(!rectangle || third || ((uint32_t)second!=0xcf0000 && (uint32_t)second!=0xca0000))return 0;
        int32_t edges[4];memcpy(edges,rectangle,16);
        if(edges[0]<-10000 || edges[1]<-10000 || edges[2]>10000 || edges[3]>10000)return 0;
        edges[0]-=8;edges[1]-=31;edges[2]+=8;edges[3]+=8;memcpy(rectangle,edges,16);cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"CreateWindowExA") || !strcmp(name,"CreateWindowExW")) {
        int wide=!strcmp(name,"CreateWindowExW");
        char class_name[128],title[256];uint64_t arguments[12]={0};
        uint16_t wide_class[128]={0},wide_title[256]={0};
        for(unsigned index=0;index<12;index++)if(!argument(cpu,index,arguments+index))return 0;
        uint32_t style=(uint32_t)fourth & ~UINT32_C(0x10000000);
        if(!state->registered || state->created || first || wide!=state->class_wide || arguments[8] || arguments[9] ||
           (style!=0xcf0000 && style!=0xca0000))return 0;
        if(wide) {
            if(arguments[10]!=jn_prepared_base || !guest_wstring(cpu,second,wide_class,128) || memcmp(wide_class,state->wide_class_name,sizeof(wide_class)) || !guest_wstring(cpu,third,wide_title,256))return 0;
        } else if(!guest_string(cpu,second,class_name,sizeof(class_name)) || strcmp(class_name,state->class_name) || !guest_string(cpu,third,title,sizeof(title)))return 0;
        int64_t width=(int32_t)arguments[6]-16,height=(int32_t)arguments[7]-39;
        if(width<=0 || height<=0 || width>2048 || height>2048 || width*height*4>MAX_BITMAP_BYTES)return 0;
        state->width=(unsigned)width;state->height=(unsigned)height;
        state->window_bitmap.width=state->width;state->window_bitmap.height=state->height;
        state->window_bitmap.pixels=calloc((size_t)width*height,4);if(!state->window_bitmap.pixels)return 0;
        state->window_dc.background_mode=1;state->created=1;state->invalid=1;
        state->visible=!!((uint32_t)fourth&0x10000000);
        uint64_t create_address=JN_PREPARED_HEAP_BASE+2048;uint8_t *create=jn_prepared_memory(cpu,create_address,80,1);if(!create)return 0;
        memset(create,0,80);memcpy(create,&arguments[11],8);memcpy(create+8,&arguments[10],8);
        memcpy(create+32,&arguments[7],4);memcpy(create+36,&arguments[6],4);memcpy(create+40,&arguments[5],4);
        memcpy(create+44,&arguments[4],4);memcpy(create+48,&fourth,4);memcpy(create+56,&third,8);memcpy(create+64,&second,8);
        JNPreparedCallback callbacks[2]={{state->window_proc,{WINDOW_HANDLE,0x81,0,create_address}},
                                      {state->window_proc,{WINDOW_HANDLE,1,0,create_address}}};
        cpu->reg[0]=WINDOW_HANDLE;return jn_prepared_queue_callbacks(cpu,callbacks,2,2);
    }
    if(!strcmp(name,"DefWindowProcA") || !strcmp(name,"DefWindowProcW")) {
        if(first!=WINDOW_HANDLE)return 0;
        cpu->reg[0]=(uint32_t)second==0x81 ? 1 : 0;
        if((uint32_t)second==0xf)state->invalid=0;
        if((uint32_t)second==0x10 && state->created && !state->destroying) {
            state->destroying=1;
            JNPreparedCallback callbacks[2]={{state->window_proc,{WINDOW_HANDLE,2,0,0}},
                                           {state->window_proc,{WINDOW_HANDLE,0x82,0,0}}};
            return jn_prepared_queue_callbacks(cpu,callbacks,2,0);
        }
        if((uint32_t)second==0x82) { state->created=0;state->visible=0;state->capture=0;state->user_data=0;state->destroying=0; }
        return 1;
    }
    if(!strcmp(name,"GetWindowLongPtrW") || !strcmp(name,"SetWindowLongPtrW")) {
        if(first!=WINDOW_HANDLE || !state->created)return 0;
        int32_t index=(int32_t)second;uint64_t *value=index==-21 ? &state->user_data : index==-4 ? &state->window_proc : NULL;
        if(!value)return 0;
        uint64_t previous=*value;
        if(!strcmp(name,"SetWindowLongPtrW")) {
            if(index==-4 && !jn_prepared_retarget_window_callbacks(cpu,WINDOW_HANDLE,previous,third))return 0;
            *value=third;
        }
        cpu->reg[0]=previous;return 1;
    }
    if(!strcmp(name,"ShowWindow")) {
        if(first!=WINDOW_HANDLE || !state->created || ((uint32_t)second!=0 && (uint32_t)second!=5 && (uint32_t)second!=10))return 0;
        cpu->reg[0]=(unsigned)state->visible;state->visible=(uint32_t)second!=0;return 1;
    }
    if(!strcmp(name,"UpdateWindow")) {
        if(first!=WINDOW_HANDLE || !state->created)return 0;
        cpu->reg[0]=1;if(!state->invalid)return 1;
        JNPreparedCallback callback={state->window_proc,{WINDOW_HANDLE,0xf,0,0}};
        return jn_prepared_queue_callbacks(cpu,&callback,1,0);
    }
    if(!strcmp(name,"UnregisterClassW")) {
        uint16_t name_value[128]={0};
        if(!state->registered || !state->class_wide || second!=jn_prepared_base || !guest_wstring(cpu,first,name_value,128) || memcmp(name_value,state->wide_class_name,sizeof(name_value)))return 0;
        cpu->reg[0]=!state->created;if(!state->created)state->registered=0;return 1;
    }
    if(!strcmp(name,"SetCapture")) { if(first!=WINDOW_HANDLE || !state->created)return 0;cpu->reg[0]=state->capture;state->capture=first;return 1; }
    if(!strcmp(name,"ReleaseCapture")) { cpu->reg[0]=!!state->capture;state->capture=0;return 1; }
    if(!strcmp(name,"SetTimer")) {
        if(first!=WINDOW_HANDLE || !second || fourth || third>UINT32_MAX)return 0;
        state->timer_id=second;state->timer_period=(uint32_t)third<10 ? 10 : (uint32_t)third;
        state->timer_due=clock_ms(state)+state->timer_period;cpu->reg[0]=second;return 1;
    }
    if(!strcmp(name,"PostQuitMessage")) { state->quit=1;state->quit_code=(uint32_t)first;return 1; }
    if(!strcmp(name,"PeekMessageA") || !strcmp(name,"PeekMessageW")) {
        uint64_t remove=0;if(!argument(cpu,4,&remove) || second || third || fourth)return 0;
        remove=(uint32_t)remove;if(remove>1)return 0;
        uint8_t *record=jn_prepared_memory(cpu,first,48,1);if(!record)return 0;
        WindowMessage message={0};int found=1;
        if(state->quit) { message.message=0x12;message.parameter=state->quit_code;if(remove)state->quit=0; }
        else if(peek(state,&message,(int)remove)){}
        else if(state->invalid) { message.message=0xf; }
        else if(state->timer_period && clock_ms(state)>=state->timer_due) {
            message.message=0x113;message.parameter=state->timer_id;
            if(remove)state->timer_due=clock_ms(state)+state->timer_period;
        } else found=0;
        cpu->reg[0]=(unsigned)found;if(!found)return 1;
        memset(record,0,48);uint64_t window=message.message==0x12 ? 0 : WINDOW_HANDLE;
        memcpy(record,&window,8);memcpy(record+8,&message.message,4);memcpy(record+16,&message.parameter,8);
        uint32_t current=(uint32_t)clock_ms(state);memcpy(record+32,&current,4);return 1;
    }
    if(!strcmp(name,"TranslateMessage") || !strcmp(name,"DispatchMessageA") || !strcmp(name,"DispatchMessageW")) {
        uint8_t *record=jn_prepared_memory(cpu,first,48,0);if(!record)return 0;
        uint64_t window=0,parameter=0,long_parameter=0;uint32_t message=0;
        memcpy(&window,record,8);memcpy(&message,record+8,4);memcpy(&parameter,record+16,8);memcpy(&long_parameter,record+24,8);
        if(!strcmp(name,"TranslateMessage")) { cpu->reg[0]=0;return 1; }
        if(!window && message==0x12) { cpu->reg[0]=0;return 1; }
        if(window!=WINDOW_HANDLE)return 0;
        JNPreparedCallback callback={state->window_proc,{window,message,parameter,long_parameter}};
        cpu->reg[0]=0;return jn_prepared_queue_callbacks(cpu,&callback,1,3);
    }
    if(!strcmp(name,"InvalidateRect")) { if(first!=WINDOW_HANDLE || second || third)return 0;state->invalid=1;cpu->reg[0]=1;return 1; }
    if(!strcmp(name,"BeginPaint")) {
        uint8_t *paint=jn_prepared_memory(cpu,second,72,1);if(first!=WINDOW_HANDLE || !paint || state->painting)return 0;
        memset(paint,0,72);uint64_t dc=WINDOW_DC;memcpy(paint,&dc,8);
        int32_t right=(int32_t)state->width,bottom=(int32_t)state->height;
        memcpy(paint+20,&right,4);memcpy(paint+24,&bottom,4);state->painting=1;state->invalid=0;cpu->reg[0]=dc;return 1;
    }
    if(!strcmp(name,"EndPaint")) {
        if(first!=WINDOW_HANDLE || !state->painting || !jn_prepared_memory(cpu,second,72,0))return 0;
        state->painting=0;state->frames++;
        if(state->hooks.present)state->hooks.present(state->hooks.context,state->window_bitmap.pixels,state->width,state->height);
        cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"CreateCompatibleDC")) {
        if(first && !object(state,first,1))return 0;
        GDIObject *created=make_object(state,1);if(!created)return 0;
        created->selected=STOCK_BITMAP;created->background_mode=1;cpu->reg[0]=created->handle;return 1;
    }
    if(!strcmp(name,"CreateCompatibleBitmap")) {
        if(!object(state,first,1) || !second || !third || second>2048 || third>2048 || second*third*4>MAX_BITMAP_BYTES)return 0;
        GDIObject *created=make_object(state,2);if(!created)return 0;
        created->width=(unsigned)second;created->height=(unsigned)third;created->pixels=calloc((size_t)second*third,4);
        if(!created->pixels) { memset(created,0,sizeof(*created));return 0; }
        cpu->reg[0]=created->handle;return 1;
    }
    if(!strcmp(name,"SelectObject")) {
        GDIObject *dc=object(state,first,1),*bitmap=object(state,second,2);if(!dc || dc==&state->window_dc || !bitmap)return 0;
        for(size_t index=0;index<128;index++)if(state->objects[index].type==1 && state->objects+index!=dc && state->objects[index].selected==second && second!=STOCK_BITMAP)return 0;
        cpu->reg[0]=dc->selected;dc->selected=second;return 1;
    }
    if(!strcmp(name,"DeleteDC") || !strcmp(name,"DeleteObject")) {
        GDIObject *removed=object(state,first,!strcmp(name,"DeleteDC") ? 1 : 2);
        if(!removed && strcmp(name,"DeleteDC"))removed=object(state,first,3);
        if(!removed || removed==&state->window_dc || removed==&state->window_bitmap || removed==&state->stock_bitmap)return 0;
        for(size_t index=0;index<128;index++)if(state->objects[index].type==1 && state->objects[index].selected==first)return 0;
        free(removed->pixels);memset(removed,0,sizeof(*removed));cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"CreateSolidBrush")) {
        GDIObject *brush=make_object(state,3);if(!brush)return 0;brush->color=(uint32_t)first;cpu->reg[0]=brush->handle;return 1;
    }
    if(!strcmp(name,"FillRect")) {
        GDIObject *bitmap=bitmap_for(state,object(state,first,1)),*brush=object(state,third,3);
        uint8_t *record=jn_prepared_memory(cpu,second,16,0);if(!bitmap || !brush || !record)return 0;
        int32_t edges[4];memcpy(edges,record,16);
        int left=edges[0]<0 ? 0 : edges[0],top=edges[1]<0 ? 0 : edges[1];
        int right=edges[2]>(int)bitmap->width ? (int)bitmap->width : edges[2],bottom=edges[3]>(int)bitmap->height ? (int)bitmap->height : edges[3];
        for(int y=top;y<bottom;y++)for(int x=left;x<right;x++) {
            uint8_t *pixel=bitmap->pixels+((size_t)y*bitmap->width+(unsigned)x)*4;
            pixel[0]=(uint8_t)brush->color;pixel[1]=(uint8_t)(brush->color>>8);pixel[2]=(uint8_t)(brush->color>>16);pixel[3]=255;
        }
        cpu->reg[0]=1;return 1;
    }
    if(!strcmp(name,"SetBkMode") || !strcmp(name,"SetTextColor")) {
        GDIObject *dc=object(state,first,1);if(!dc)return 0;
        if(!strcmp(name,"SetBkMode")) { if(second!=1 && second!=2)return 0;cpu->reg[0]=(unsigned)dc->background_mode;dc->background_mode=(int)second; }
        else { cpu->reg[0]=dc->text_color;dc->text_color=(uint32_t)second; }
        return 1;
    }
    if(!strcmp(name,"TextOutA")) {
        uint64_t length=0;if(!argument(cpu,4,&length))return 0;
        length=(uint32_t)length;if(length>4096)return 0;
        GDIObject *dc=object(state,first,1),*bitmap=bitmap_for(state,dc);
        uint8_t *text=jn_prepared_memory(cpu,fourth,(size_t)length,0);if(!bitmap || !text)return 0;
        int result=jn_prepared_gdi_draw_text(bitmap->pixels,bitmap->width,bitmap->height,(int32_t)second,(int32_t)third,(const char *)text,(size_t)length,dc->text_color,dc->background_mode);
        cpu->reg[0]=(unsigned)result;return result;
    }
    if(!strcmp(name,"BitBlt")) {
        uint64_t args[9];for(unsigned index=0;index<9;index++)if(!argument(cpu,index,args+index))return 0;
        GDIObject *destination=bitmap_for(state,object(state,args[0],1)),*source=bitmap_for(state,object(state,args[5],1));
        if(!destination || !source || (uint32_t)args[8]!=0xcc0020)return 0;
        int64_t x=(int32_t)args[1],y=(int32_t)args[2],width=(int32_t)args[3],height=(int32_t)args[4];
        int64_t sx=(int32_t)args[6],sy=(int32_t)args[7];
        if(width<0 || height<0 || width>2048 || height>2048 || sx<0 || sy<0 || sx+width>source->width || sy+height>source->height || x<0 || y<0 || x+width>destination->width || y+height>destination->height)return 0;
        if(source==destination)return 0;
        for(int64_t row=0;row<height;row++)memcpy(destination->pixels+((size_t)(y+row)*destination->width+(size_t)x)*4,source->pixels+((size_t)(sy+row)*source->width+(size_t)sx)*4,(size_t)width*4);
        cpu->reg[0]=1;return 1;
    }
    return 0;
}
JNPreparedGDI *jn_prepared_gdi_create(void) {
    JNPreparedGDI *state=calloc(1,sizeof(*state));if(!state)return NULL;
    if(pthread_mutex_init(&state->input_lock,NULL)) { free(state);return NULL; }
    state->stock_bitmap.width=1;state->stock_bitmap.height=1;state->stock_bitmap.pixels=state->stock_pixel;
    state->next_handle=UINT64_C(0x75000000);return state;
}
void jn_prepared_gdi_destroy(JNPreparedGDI *state) {
    if(!state)return;
    for(size_t index=0;index<128;index++)free(state->objects[index].pixels);
    free(state->window_bitmap.pixels);pthread_mutex_destroy(&state->input_lock);free(state);
}
void jn_prepared_gdi_hooks(JNPreparedGDI *state,const JNPreparedGDIHooks *hooks) { if(state) { if(hooks)state->hooks=*hooks;else memset(&state->hooks,0,sizeof(state->hooks)); } }
unsigned jn_prepared_gdi_frames(const JNPreparedGDI *state) { return state ? state->frames : 0; }
