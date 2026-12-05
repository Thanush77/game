/* Original bounded Gregorian formatter. Immutable locale metadata is generated
 * from the pinned existing Wine pack; see ThirdParty/licenses/jsnow-date/NOTICE.md.
 * No host locale/time/files/registry access and no borrowed guest pointers. */
#include "PreparedDate.h"
#include <string.h>
struct jnd_locale_record {
    uint16_t calendar,layout;
    uint32_t pictures[4],days[7],abbreviated_days[7],months[13],abbreviated_months[13];
    uint32_t genitive_months[13],abbreviated_genitive_months[13],era,abbreviated_era;
};
#include "PreparedDateData.inc"
#define JND_COUNT(a) (sizeof(a)/sizeof((a)[0]))
JN_DATE_API int jn_date_locale(const char *name,unsigned *row) {
    if(!name || !row)return 0;
    char key[85];size_t n;
    for(n=0;name[n];n++) {
        if(n==84)return 0;unsigned char c=(unsigned char)name[n];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_'))return 0;
        key[n]=c=='_'?'-':c>='A'&&c<='Z'?(char)(c+32):(char)c;
    }
    key[n]=0;size_t a=0,b=JND_COUNT(jnd_locale_names);
    while(a<b) { size_t m=a+(b-a)/2;int c=strcmp(key,jnd_locale_names[m].name);
        if(!c) { *row=jnd_locale_names[m].row;return 1; }if(c<0)b=m;else a=m+1;
    }return 0;
}
JN_DATE_API unsigned jn_date_weekday(const uint16_t f[8],unsigned *day) {
    if(!f || !day)return 87;
    unsigned y=f[0],m=f[1],d=f[3];
    static const unsigned lengths[12]={31,28,31,30,31,30,31,31,30,31,30,31};
    static const unsigned before[12]={0,31,59,90,120,151,181,212,243,273,304,334};
    if(y<1601 || y>30827 || m<1 || m>12)return 87;
    unsigned leap=!(y%4)&&((y%100)||!(y%400));
    if(!d || d>lengths[m-1]+(m==2&&leap))return 87;
    unsigned p=y-1,days=p*365+p/4-p/100+p/400+before[m-1]+(m>2&&leap)+d-1;
    *day=(days+1)%7;return 0;
}
struct jnd_writer { uint16_t *out;size_t count;unsigned error; };
static void jnd_put(struct jnd_writer *w,uint16_t c) {
    if(w->error)return;
    if(w->count>=JN_DATE_MAX_OUTPUT-1) { w->error=50;return; }
    if(w->out)w->out[w->count]=c;w->count++;
}
static void jnd_text(struct jnd_writer *w,uint32_t offset) {
    const uint16_t *s=jnd_text_pool+offset;while(*s)jnd_put(w,*s++);
}
static void jnd_number(struct jnd_writer *w,unsigned n,unsigned minimum) {
    uint16_t buffer[10];unsigned count=0;
    do { buffer[count++]=(uint16_t)('0'+n%10);n/=10; }while(n);
    while(count<minimum)buffer[count++]='0';while(count)jnd_put(w,buffer[--count]);
}
/* Quoted literals, with doubled apostrophes inside a quoted region. The same
 * parser drives both passes. Unterminated quotation emits its remaining literal. */
static size_t jnd_quote(const uint16_t *s,size_t n,size_t at,struct jnd_writer *w) {
    size_t i=at+1;
    while(i<n) {
        uint16_t c=s[i++];
        if(c=='\'') { if(i<n&&s[i]=='\'')i++;else break; }
        if(w)jnd_put(w,c);
    }return i;
}
static unsigned jnd_render(const struct jnd_locale_record *r,const uint16_t f[8],unsigned weekday,
                            const uint16_t *s,size_t n,struct jnd_writer *w) {
    int numeric_day=0;
    for(size_t i=0;i<n;) {
        uint16_t c=s[i];if(!c)return 87;
        if(c=='\'') { i=jnd_quote(s,n,i,NULL);continue; }
        size_t end=i+1;while(end<n&&s[end]==c)end++;
        if(c=='d'&&end-i<=2)numeric_day=1;i=end;
    }
    for(size_t i=0;i<n;) {
        uint16_t c=s[i];if(c=='\'') { i=jnd_quote(s,n,i,w);continue; }
        size_t end=i+1;while(end<n&&s[end]==c)end++;
        size_t count=end-i;
        if(c=='y') {
            /* The two Microsoft descriptions disagree about unquoted single-y.
             * Retain an explicit subset stop rather than assume an answer. */
            if(count==1)return 50;
            jnd_number(w,count==2?f[0]%100:f[0],count==2?2:4);
        }else if(c=='M') {
            if(count<=2)jnd_number(w,f[1],(unsigned)count);
            else { const uint32_t *names=count==3?(numeric_day?r->abbreviated_genitive_months:r->abbreviated_months):
                                                       (numeric_day?r->genitive_months:r->months);
                jnd_text(w,names[f[1]-1]); }
        }else if(c=='d') {
            if(count<=2)jnd_number(w,f[3],(unsigned)count);
            else jnd_text(w,(count==3?r->abbreviated_days:r->days)[(weekday+6)%7]);
        }else if(c=='g')return 50; /* Era/calendar presentation not yet qualified. */
        else for(size_t j=i;j<end;j++)jnd_put(w,s[j]);
        if(w->error)return w->error;i=end;
    }return w->error;
}
JN_DATE_API unsigned jn_date_format(unsigned row,uint32_t flags,const uint16_t f[8],
    const uint16_t *picture,size_t units,uint16_t *output,size_t capacity,size_t *required) {
    if(row>=JND_COUNT(jnd_locale_records) || !required || !f || (capacity&&!output) || (!picture&&units))return 87;
    uint32_t select=flags&(JN_DATE_SHORTDATE|JN_DATE_LONGDATE|JN_DATE_YEARMONTH|JN_DATE_MONTHDAY);
    uint32_t layout=flags&(JN_DATE_LTRREADING|JN_DATE_RTLREADING|JN_DATE_AUTOLAYOUT);
    if((flags&~JN_DATE_FLAGS) || (select&&(select&(select-1))) ||
       ((layout&JN_DATE_AUTOLAYOUT)&&(layout&(JN_DATE_LTRREADING|JN_DATE_RTLREADING))) ||
       (layout&(JN_DATE_LTRREADING|JN_DATE_RTLREADING))==(JN_DATE_LTRREADING|JN_DATE_RTLREADING))return 1004;
    if(picture && (select || (flags&0x80000000U)))return 1004;
    if((flags&4U)||layout)return 50;
    const struct jnd_locale_record *r=jnd_locale_records+row;
    if(r->calendar!=1)return 50;
    unsigned weekday,error=jn_date_weekday(f,&weekday);if(error)return error;
    if(!picture) {
        unsigned index=select==JN_DATE_LONGDATE?1:select==JN_DATE_YEARMONTH?2:select==JN_DATE_MONTHDAY?3:0;
        picture=jnd_text_pool+r->pictures[index];units=0;while(picture[units])units++;
    }
    if(units>JN_DATE_MAX_PICTURE)return 50;
    for(size_t i=0;i<units;i++)if(!picture[i])return 87;
    if(output&&capacity) {
        uintptr_t a=(uintptr_t)picture,b=(uintptr_t)output;
        size_t bytes=capacity>JN_DATE_MAX_OUTPUT?JN_DATE_MAX_OUTPUT*2:capacity*2;
        if(a>=b?a-b<bytes:b-a<units*2)return 87;
    }
    struct jnd_writer w={NULL,0,0};error=jnd_render(r,f,weekday,picture,units,&w);if(error)return error;
    size_t size=w.count+1;
    if(capacity&&capacity<size)return 122;
    if(capacity) { w.out=output;w.count=0;error=jnd_render(r,f,weekday,picture,units,&w);
        if(error)return error;output[w.count]=0; }
    *required=size;return 0;
}
#undef JND_COUNT
