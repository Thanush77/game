/* Original typed query implementation. No host locale, user preferences or IO. */
#include "PreparedLocaleInfo.h"
#include <string.h>
struct jnli_record { uint32_t text[19],number[16];uint16_t font[16]; };
#include "PreparedLocaleInfoData.inc"
JN_LOCALE_INFO_API unsigned jn_locale_info(unsigned row,uint32_t type,uint16_t *output,size_t capacity,size_t *required) {
    if(!required||row>=sizeof(jnli_records)/sizeof(*jnli_records)||(capacity&&!output))return 87;
    if(type&~UINT32_C(0xf000ffff))return 1004;
    if(type&JN_LI_GENITIVE)return 50; /* valid month-name facility not implemented */
    uint32_t selector=type&0xffffU;int kind=0,field=0,preference=0;
    switch(selector) {
#define JN_LI_CASE_TEXT(name,value,index,override) case value:kind=1;field=index;preference=override;break;
        JN_LI_TEXT_SELECTORS(JN_LI_CASE_TEXT)
#undef JN_LI_CASE_TEXT
#define JN_LI_CASE_NUMBER(name,value,index,override) case value:kind=2;field=index;preference=override;break;
        JN_LI_NUMBER_SELECTORS(JN_LI_CASE_NUMBER)
#undef JN_LI_CASE_NUMBER
        case JN_LI_FONTSIGNATURE:kind=3;break;
        case 0:return 1004;
        default:return 50;
    }
    if((type&JN_LI_RETURN_NUMBER)&&kind!=2)return 1004;
    if(preference&&!(type&JN_LI_NOUSEROVERRIDE))return 50;
    const struct jnli_record *r=&jnli_records[row];uint16_t local[16];const uint16_t *data;size_t units;
    if(kind==1) {
        data=jnli_pool+r->text[field];units=0;while(data[units])units++;units++;
    }else if(kind==3) { data=r->font;units=16; }
    else {
        uint32_t value=r->number[field];data=local;
        if(type&JN_LI_RETURN_NUMBER) { local[0]=(uint16_t)value;local[1]=(uint16_t)(value>>16);units=2; }
        else {
            uint16_t reverse[16];size_t digits=0;
            unsigned base=(selector==1||selector==9)?16:10;
            unsigned minimum=base==16?4:selector==0x1012?3:1;
            do { unsigned digit=value%base;reverse[digits++]=(uint16_t)(digit<10?'0'+digit:'a'+digit-10);value/=base; }while(value);
            while(digits<minimum)reverse[digits++]='0';
            for(size_t i=0;i<digits;i++)local[i]=reverse[digits-1-i];local[digits]=0;units=digits+1;
        }
    }
    if(units>JN_LI_MAX_UNITS)return 50;
    if(capacity&&capacity<units)return 122;
    if(capacity)memcpy(output,data,units*2);
    *required=units;return 0;
}
