/* Original bounded time renderer, no host locale/clock/files or guest pointers.
 * Fixed input model and reference cases are recorded in jsnow-time NOTICE. */
#include "PreparedTime.h"
#include <string.h>
struct jnt_locale_record { uint32_t picture,am,pm; };
#include "PreparedTimeData.inc"
JN_TIME_API unsigned jn_time_valid(const uint16_t f[8]) {
    return !f||f[4]>23||f[5]>59||f[6]>59||f[7]>999?87:0;
}
struct jnt_writer { uint16_t *out;size_t count,capacity;unsigned error; };
static void jnt_put(struct jnt_writer *w,uint16_t c) {
    if(w->error)return;
    if(w->count>=JN_TIME_MAX_OUTPUT-1) { w->error=50;return; }
    /* Suppression may rewind an intermediate prefix longer than the final
     * result. Count it, but never write beyond the final validated capacity. */
    if(w->out&&w->count<w->capacity)w->out[w->count]=c;
    w->count++;
}
static size_t jnt_quote(const uint16_t *s,size_t n,size_t at,struct jnt_writer *w,int suppress) {
    size_t i=at+1;
    while(i<n) {
        uint16_t c=s[i++];
        if(c=='\'') { if(i<n&&s[i]=='\'')i++;else break; }
        if(!suppress)jnt_put(w,c);
    }return i;
}
static void jnt_number(struct jnt_writer *w,unsigned value,int padded) {
    if(value>=10||padded)jnt_put(w,(uint16_t)('0'+value/10));
    jnt_put(w,(uint16_t)('0'+value%10));
}
static unsigned jnt_render(const struct jnt_locale_record *r,uint32_t flags,const uint16_t f[8],
                             const uint16_t *s,size_t units,struct jnt_writer *w) {
    size_t last_number=0;int suppress=0;
    for(size_t i=0;i<units;) {
        uint16_t c=s[i];
        if(c=='\'') { i=jnt_quote(s,units,i,w,suppress);if(w->error)return w->error;continue; }
        int token=c=='h'||c=='H'||c=='m'||c=='s'||c=='t';size_t end=i+1;
        if(token)while(end<units&&s[end]==c)end++;
        if(!token) { if(!suppress||c==' ')jnt_put(w,c);i=end;if(w->error)return w->error;continue; }
        int remove=(c=='m'&&(flags&JN_TIME_NOMINUTESORSECONDS))||
                   (c=='s'&&(flags&(JN_TIME_NOMINUTESORSECONDS|JN_TIME_NOSECONDS)))||
                   (c=='t'&&(flags&JN_TIME_NOTIMEMARKER));
        if(remove) { w->count=last_number;suppress=1;i=end;continue; }
        if(c=='t') {
            const uint16_t *marker=jnt_pool+(f[4]<12?r->am:r->pm);
            if(end-i==1)jnt_put(w,*marker);
            else while(*marker)jnt_put(w,*marker++);
        }else {
            unsigned v=c=='m'?f[5]:c=='s'?f[6]:f[4];
            if(c=='h'&&!(flags&JN_TIME_FORCE24HOURFORMAT)) { v%=12;if(!v)v=12; }
            jnt_number(w,v,end-i>1);last_number=w->count;
        }
        suppress=0;i=end;if(w->error)return w->error;
    }return w->error;
}
JN_TIME_API unsigned jn_time_format(unsigned row,uint32_t flags,const uint16_t f[8],
    const uint16_t *picture,size_t units,uint16_t *output,size_t capacity,size_t *required) {
    if(row>=sizeof(jnt_records)/sizeof(*jnt_records)||!required||!f||(capacity&&!output)||(!picture&&units))return 87;
    if((flags&~JN_TIME_FLAGS)||(picture&&(flags&UINT32_C(0x80000000))))return 1004;
    uint16_t fields[8];memcpy(fields,f,sizeof(fields));
    unsigned error=jn_time_valid(fields);if(error)return error;
    const struct jnt_locale_record *r=jnt_records+row;
    if(!picture) { picture=jnt_pool+r->picture;units=0;while(picture[units])units++; }
    if(units>JN_TIME_MAX_PICTURE)return 50;
    for(size_t i=0;i<units;i++)if(!picture[i])return 87;
    if(output&&capacity) {
        uintptr_t a=(uintptr_t)picture,b=(uintptr_t)output;
        size_t bytes=capacity>JN_TIME_MAX_OUTPUT?JN_TIME_MAX_OUTPUT*2:capacity*2;
        if(a>=b?a-b<bytes:b-a<units*2)return 87;
    }
    struct jnt_writer w={NULL,0,0,0};error=jnt_render(r,flags,fields,picture,units,&w);if(error)return error;
    size_t count=w.count+1;if(capacity&&capacity<count)return 122;
    if(capacity) { w.out=output;w.capacity=count-1;w.count=0;
        error=jnt_render(r,flags,fields,picture,units,&w);if(error)return error;output[w.count]=0; }
    *required=count;return 0;
}
