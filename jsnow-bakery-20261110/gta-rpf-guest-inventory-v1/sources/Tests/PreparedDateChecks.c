#include "../jsnow/Windows/PreparedDate.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "DateOracle.h"
static size_t length(const uint16_t *s) { size_t n=0;while(s[n])n++;return n; }
static unsigned locale(const char *name) { unsigned row=UINT32_MAX;assert(jn_date_locale(name,&row));return row; }
static unsigned cases;
static void check(const char *name,uint32_t flags,const uint16_t f[8],const uint16_t *p,const uint16_t *expected) {
    size_t units=p?length(p):0,n=919;
    assert(!jn_date_format(locale(name),flags,f,p,units,(uint16_t *)(uintptr_t)1,0,&n));
    if(n!=length(expected)+1||n>=5000)fprintf(stderr,"date case %u locale=%s flags=%x needed=%zu expected=%zu\n",cases,name,flags,n,length(expected)+1);
    assert(n==length(expected)+1&&n<5000);
    uint16_t out[5002];for(size_t i=0;i<5002;i++)out[i]=0x55aa;
    size_t got=919;
    if(n>1) { assert(jn_date_format(locale(name),flags,f,p,units,out+1,n-1,&got)==122&&got==919);
        for(size_t i=0;i<5002;i++)assert(out[i]==0x55aa); }
    assert(!jn_date_format(locale(name),flags,f,p,units,out+1,n,&got)&&got==n);
    assert(!memcmp(out+1,expected,n*2)&&out[0]==0x55aa&&out[n+1]==0x55aa);cases++;
}
int main(void) {
    uint16_t f[8]={2002,10,45612,23,65432,34512,65535,12345};
    check("en-US",0,f,u"dddd d MMMM yyyy",u"Wednesday 23 October 2002");
    uint16_t start[8]={1601,1,65535,1,65535,65535,65535,65535};
    check("en-US",0,start,u"dddd d MMMM yyyy",u"Monday 1 January 1601");
    uint16_t japanese[8]={2002,5,0,4,0,0,0,0};check("ja-JP",0,japanese,u"d日",u"4日");
    check("en-US",0,f,NULL,u"10/23/2002");check("en-GB",0,f,NULL,u"23/10/2002");
    check("",0,f,NULL,u"10/23/2002");check("EN_gb",0,f,NULL,u"23/10/2002");
    check("en-US",0x80000002,f,NULL,u"Wednesday, October 23, 2002");
    check("en-US",JN_DATE_YEARMONTH,f,NULL,u"October 2002");check("en-US",JN_DATE_MONTHDAY,f,NULL,u"October 23");
    check("ru-RU",0,f,u"d MMMM yyyy",u"23 октября 2002");
    check("ru-RU",0,f,u"MMMM",u"октябрь");check("ru-RU",0,f,u"MMMM d",u"октября 23");
    check("en-US",0,f,u"MMMM ''''yy",u"October '02");
    check("en-US",0,f,u"'abc''bar' yyyy",u"abc'bar 2002");
    check("en-US",0,f,u"'yyyy' MM",u"yyyy 10");check("en-US",0,f,u"''",u"");
    check("en-US",0,f,u"'literal",u"literal");check("en-US",0,f,u"",u"");
    check("en-US",0,f,u"ddddd MMMMM yyy",u"Wednesday October 2002");
    check("en-US",0,f,u"🎮 d",u"🎮 23");
    check("en-US",0x40000000,f,u"yyyy-MM-dd",u"2002-10-23");
    unsigned weekday_cases=0;
    for(size_t i=0;i<sizeof(date_oracle)/sizeof(*date_oracle);i++) {
        const struct date_oracle_case *o=date_oracle+i;
        uint16_t d[8]={o->year,o->month,65535,o->day,65535,65535,65535,65535};
        unsigned got=919,error=jn_date_weekday(d,&got);
        assert(error==o->error);if(error)assert(got==919);else {
            assert(got==o->weekday);
            check("en-US",0,d,u"yyyy-MM-dd",o->formatted);
        }weekday_cases++;
    }
    uint16_t out[32];for(size_t i=0;i<32;i++)out[i]=0x55aa;
    struct { const char *name;uint32_t flags;const uint16_t *picture;unsigned error; } rejected[]={
        {"en-US",0x100,NULL,1004},{"en-US",3,NULL,1004},{"en-US",0x50,NULL,1004},
        {"en-US",0x30,NULL,1004},{"en-US",2,u"",1004},{"en-US",0x80000000,u"",1004},
        {"en-US",4,NULL,50},{"en-US",0x10,NULL,50},{"en-US",JN_DATE_AUTOLAYOUT,NULL,50},
        {"th-TH",0,NULL,50},{"fa-IR",0,NULL,50},{"en-US",0,u"y",50},{"en-US",0,u"gg",50},
    };
    for(size_t i=0;i<sizeof(rejected)/sizeof(*rejected);i++) {
        size_t got=919;const uint16_t *p=rejected[i].picture;
        assert(jn_date_format(locale(rejected[i].name),rejected[i].flags,f,p,p?length(p):0,out,32,&got)==rejected[i].error&&got==919);
        for(size_t j=0;j<32;j++)assert(out[j]==0x55aa);
    }
    unsigned missing=919;assert(!jn_date_locale("unknown-locale",&missing)&&missing==919);
    assert(!jn_date_locale(NULL,&missing)&&missing==919);assert(!jn_date_locale("en-US",NULL));
    uint16_t long_picture[JN_DATE_MAX_PICTURE+2];for(size_t i=0;i<JN_DATE_MAX_PICTURE+1;i++)long_picture[i]='z';long_picture[JN_DATE_MAX_PICTURE+1]=0;
    size_t got=919;assert(jn_date_format(locale("en-US"),0,f,long_picture,JN_DATE_MAX_PICTURE+1,out,32,&got)==50&&got==919);
    long_picture[JN_DATE_MAX_PICTURE]=0;check("en-US",0,f,long_picture,long_picture);
    uint16_t alias[16]={'y','y','y','y',0};assert(jn_date_format(locale("en-US"),0,f,alias,4,alias,16,&got)==87&&alias[0]=='y');
    uint16_t embedded[3]={'a',0,'b'};assert(jn_date_format(locale("en-US"),0,f,embedded,3,out,32,&got)==87);
    assert(jn_date_format(UINT32_MAX,0,f,NULL,0,out,32,&got)==87);
    assert(jn_date_format(locale("en-US"),0,f,NULL,0,NULL,1,&got)==87);
    assert(jn_date_format(locale("en-US"),0,f,NULL,0,out,32,NULL)==87);
    printf("{\"formatCases\":%u,\"independentGregorianCases\":%u,\"primaryWindowsReferenceCases\":3,\"exactAndShortBufferGuards\":true,\"utf16QuotesAndLocaleIdentity\":true,\"unsupportedCalendarsAndPicturesExplicit\":true,\"errorsLeaveOutputsUnchanged\":true,\"windowsOracleExecuted\":false,\"gameplay\":false}\n",cases,weekday_cases);
}
