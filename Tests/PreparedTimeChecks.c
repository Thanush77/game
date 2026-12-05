#include "../jsnow/Windows/PreparedTime.h"
#include "../jsnow/Windows/PreparedDate.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "TimeOracle.h"
static size_t length(const uint16_t *s) { size_t n=0;while(s[n])n++;return n; }
static unsigned locale(const char *name) { unsigned row;assert(jn_date_locale(name,&row));return row; }
static unsigned checks;
static void check(unsigned row,uint32_t flags,const uint16_t f[8],const uint16_t *picture,const uint16_t *wanted) {
    size_t n=999,units=picture?length(picture):0;
    unsigned status=jn_time_format(row,flags,f,picture,units,(uint16_t *)(uintptr_t)1,0,&n);
    if(status||n!=length(wanted)+1)fprintf(stderr,"time case %u row=%u flags=%x status=%u needed=%zu expected=%zu\n",checks,row,flags,status,n,length(wanted)+1);
    assert(!status&&n==length(wanted)+1&&n<=5000);
    uint16_t out[5002];for(unsigned i=0;i<5002;i++)out[i]=0x55aa;
    if(n>1) { size_t unchanged=999;assert(jn_time_format(row,flags,f,picture,units,out+1,n-1,&unchanged)==122&&unchanged==999);
        for(unsigned i=0;i<5002;i++)assert(out[i]==0x55aa); }
    size_t got=999;assert(!jn_time_format(row,flags,f,picture,units,out+1,n,&got)&&got==n);
    assert(!memcmp(out+1,wanted,n*2)&&out[0]==0x55aa&&out[n+1]==0x55aa);checks++;
}
int main(void) {
    unsigned us=locale("en-US");uint16_t f[8]={65535,65535,65535,65535,8,56,13,22};
    /* Concrete retained Windows-reference cases; no live Windows execution. */
    struct reference { unsigned hour,minute,second;uint32_t flags;const uint16_t *picture,*wanted; } refs[]={
        {8,56,13,8,u"tt HH':'mm'@'ss",u"AM 08:56@13"},
        {8,56,13,0x80000001,NULL,u"8 AM"},{8,56,13,1,u"m1s2m3s4",u""},
        {8,56,13,0x80000002,NULL,u"8:56 AM"},{8,56,13,2,u"h:m:s tt",u"8:56 AM"},
        {8,56,13,2,u"h.@:m.@:s.@:tt",u"8.@:56AM"},{8,56,13,2,u"s1s2s3",u""},
        {8,56,13,0,u"t/tt",u"A/AM"},{13,56,13,0,u"t/tt",u"P/PM"},
        {13,56,13,4,u"h1t2tt3m",u"156"},{13,56,13,8,u"h:m:s tt",u"13:56:13 PM"},
        {13,56,13,8,u"h:m:s",u"13:56:13"},{14,5,3,0,u"h hh H HH m mm s ss t tt",u"2 02 14 14 5 05 3 03 P PM"},
        {0,5,3,0,u"h/H/hh/HH",u"12/0/12/00"},{0,5,3,0,u"h:m:s tt",u"12:5:3 AM"},
        {8,56,13,0,u"h:hh:hhh H:HH:HHH m:mm:mmm M:MM:MMM s:ss:sss S:SS:SSS",u"8:08:08 8:08:08 56:56:56 M:MM:MMM 13:13:13 S:SS:SSS"},
        {8,56,13,0,u"h 'h' H 'H' HH 'HH' m 'm' s 's' t 't' tt 'tt'",u"8 h 8 H 08 HH 56 m 13 s A t AM tt"},
        {8,56,13,0,u"'''",u"'"},{8,56,13,0,u"''''",u"'"},{8,56,13,0,u"''HHHHHH",u"08"},
        {8,56,13,0,u"'''HHHHHH'",u"'HHHHHH"},{8,56,13,0,u"'''HHHHHH",u"'HHHHHH"},
        {8,56,13,4,u"'123'tt",u""},{12,56,13,0,u"h:m:s",u"12:56:13"},
    };
    for(size_t i=0;i<sizeof(refs)/sizeof(*refs);i++) { f[4]=refs[i].hour;f[5]=refs[i].minute;f[6]=refs[i].second;
        check(us,refs[i].flags,f,refs[i].picture,refs[i].wanted); }
    unsigned reference_cases=checks;
    /* Python datetime.isoformat and independent 12-hour arithmetic for every
     * second of a day, not copies of the renderer's token algorithm. */
    for(size_t i=0;i<sizeof(time_oracle)/sizeof(*time_oracle);i++) {
        const struct time_case *c=time_oracle+i;f[4]=c->hour;f[5]=c->minute;f[6]=c->second;f[7]=999;
        check(us,0,f,u"HH:mm:ss",c->iso);check(us,0,f,u"hh:mm:ss tt",c->twelve);
    }
    for(size_t i=0;i<sizeof(marker_oracle)/sizeof(*marker_oracle);i++) {
        const struct marker_case *c=marker_oracle+i;
        f[4]=0;check(c->row,0,f,u"tt",c->am);f[4]=13;check(c->row,0,f,u"tt",c->pm);
    }
    f[4]=13;f[5]=5;f[6]=3;f[7]=22;
    check(locale("en-GB"),0,f,NULL,u"13:05:03");check(us,0,f,NULL,u"1:05:03 PM");
    check(locale("ja-JP"),0,f,u"t/tt",u"午/午後");check(locale("ar-SA"),0,f,u"tt",u"م");
    check(us,0,f,u"'abc''bar' 🎮 HH",u"abc'bar 🎮 13");check(us,0,f,u"",u"");
    check(us,0x40000000,f,u"HH",u"13");
    /* A final one-unit output after a much larger discarded prefix. */
    uint16_t long_picture[JN_TIME_MAX_PICTURE+2];for(unsigned i=0;i<JN_TIME_MAX_PICTURE-2;i++)long_picture[i]='z';
    long_picture[JN_TIME_MAX_PICTURE-2]='t';long_picture[JN_TIME_MAX_PICTURE-1]='t';long_picture[JN_TIME_MAX_PICTURE]=0;
    check(us,4,f,long_picture,u"");
    for(unsigned i=0;i<JN_TIME_MAX_PICTURE;i++)long_picture[i]='z';
    long_picture[JN_TIME_MAX_PICTURE]=0;check(us,0,f,long_picture,long_picture);
    uint16_t out[32];for(unsigned i=0;i<32;i++)out[i]=0x55aa;size_t got=999;
    assert(jn_time_format(us,0x10,f,NULL,0,out,32,&got)==1004&&got==999);
    assert(jn_time_format(us,0x80000000,f,u"",0,out,32,&got)==1004&&got==999);
    for(unsigned member=4;member<8;member++) { uint16_t saved=f[member];f[member]=(uint16_t)(member==4?24:member==7?1000:60);
        assert(jn_time_format(us,4,f,u"",0,out,32,&got)==87&&got==999);f[member]=saved; }
    uint16_t invalid[3]={'H',0,'H'};assert(jn_time_format(us,0,f,invalid,3,out,32,&got)==87&&got==999);
    assert(jn_time_format(us,0,NULL,NULL,0,out,32,&got)==87&&got==999);
    assert(jn_time_format(987,0,f,NULL,0,out,32,&got)==87&&got==999);
    assert(jn_time_format(us,0,f,NULL,1,out,32,&got)==87&&got==999);
    assert(jn_time_format(us,0,f,NULL,0,NULL,1,&got)==87&&got==999);
    assert(jn_time_format(us,0,f,NULL,0,out,32,NULL)==87);
    assert(jn_time_format(us,0,f,long_picture,JN_TIME_MAX_PICTURE+1,out,32,&got)==50&&got==999);
    for(unsigned i=0;i<32;i++)assert(out[i]==0x55aa);
    uint16_t alias[32]={'H','H',0};assert(jn_time_format(us,0,f,alias,2,alias,32,&got)==87&&got==999&&alias[0]=='H');
    memcpy(alias,f,16);assert(!jn_time_format(us,0,alias,u"HH:mm:ss",8,alias,32,&got)&&got==9&&!memcmp(alias,u"13:05:03",18));
    printf("{\"formatCases\":%u,\"windowsReferenceCases\":%u,\"independentAllSeconds\":%zu,\"allLocaleMarkerRows\":%zu,\"suppressedLongPrefixSafeAtExactCapacity\":true,\"rangesAndIgnoredDateFields\":true,\"errorOutputsUntouched\":true,\"windowsOracleExecuted\":false,\"gameplay\":false}\n",checks,reference_cases,sizeof(time_oracle)/sizeof(*time_oracle),sizeof(marker_oracle)/sizeof(*marker_oracle));
}
