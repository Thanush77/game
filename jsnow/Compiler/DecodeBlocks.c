// SPDX-License-Identifier: GPL-2.0-or-later
// Host compiler front end: decode bytes as data; never execute guest code.
#include "blink/x86.h"
#include "blink/rde.h"
#include "blink/modrm.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int hex_digit(char c) {
    if(c>='0' && c<='9')return c-'0';
    if(c>='a' && c<='f')return c-'a'+10;
    if(c>='A' && c<='F')return c-'A'+10;
    return -1;
}
static int decode(const char *encoded,int single) {
    size_t n=strlen(encoded);
    if(!n || (n&1) || n>4096)return 2;
    uint8_t code[2048];n/=2;
    for(size_t i=0;i<n;i++) {
        int a=hex_digit(encoded[i*2]),b=hex_digit(encoded[i*2+1]);
        if(a<0 || b<0)return 2;
        code[i]=(uint8_t)(a*16+b);
    }
    fputs("{\"operations\":[",stdout);
    size_t offset=0;unsigned count=0;
    while(offset<n) {
        struct XedDecodedInst x={0};
        if(count>=64 || DecodeInstruction(&x,code+offset,n-offset>15 ? 15 : n-offset,XED_MODE_LONG) ||
           !x.length || x.length>n-offset)return 3;
        uint64_t rde=x.op.rde;
        unsigned op=(unsigned)Mopcode(rde),width=1U<<RegLog2(rde),kind=0;
        if((op>=0xb8 && op<=0xbf) || (op>=0x140 && op<=0x14f))width=Rexw(rde) ? 8U : Osz(rde) ? 2U : 4U;
        if(op>=0xb0 && op<=0xb7)width=1;
        int base=-1,index=-1,rip=0,scale=0;
        int allowed=!Lock(rde) && !Rep(rde) && !Osz(rde) &&
            Eamode(rde)==XED_MODE_LONG && Mode(rde)==XED_MODE_LONG &&
            !Sego(rde);
        size_t padding_prefix=0;
        while(padding_prefix<x.length && (code[offset+padding_prefix]==0x66 || code[offset+padding_prefix]==0x2e))padding_prefix++;
        if((op==0x90 && padding_prefix+1==x.length && code[offset+padding_prefix]==0x90) ||
           (op==0x11f && !ModrmReg(rde) && padding_prefix+2<x.length && code[offset+padding_prefix]==0x0f && code[offset+padding_prefix+1]==0x1f)) {
            allowed=1;kind=15;
        }
        if(allowed && (width==4 || width==8)) {
            if(op==0x89 || op==0x8b)kind=1;
            else if(op==0xc7 && !ModrmReg(rde))kind=2;
            else if(op<=0x3b && ((op&7)==1 || (op&7)==3))kind=3;
            else if(op==0x81 || op==0x83)kind=4;
            else if(op==0x85)kind=5;
            else if((op==0xc1 || op==0xd1 || op==0xd3) && ModrmReg(rde)>=4)kind=6;
            else if(op==0xff && ModrmReg(rde)<=1)kind=11;
            else if(op==0x8d && !IsModrmRegister(rde))kind=12;
            else if(op>=0xb8 && op<=0xbf)kind=13;
            else if(op>=0x140 && op<=0x14f)kind=14;
        }
        if(!IsModrmRegister(rde)) {
            if(SibExists(rde)) {
                if(SibHasBase(rde))base=RexbBase(rde);
                if(SibHasIndex(rde))index=Rexx(rde)*8+SibIndex(rde);
                scale=SibScale(rde);
            } else if(ModrmRm(rde)==5 && !ModrmMod(rde))rip=1;
            else base=RexbRm(rde);
        }
        if(count++)fputc(',',stdout);
        fprintf(stdout,"{\"opcode\":%u,\"kind\":%u,\"length\":%u,\"width\":%u,"
            "\"reg\":%u,\"rm\":%u,\"registerOperand\":%s,\"alu\":%u,\"base\":%d,\"index\":%d,"
            "\"scale\":%d,\"ripRelative\":%s,\"displacement\":%lld,\"immediate\":%lld,\"segment\":%u,\"locked\":%u,\"repeat\":%u,\"operand16\":%u,\"rex\":%u,\"rexW\":%u,\"address64\":%s,\"allowed\":%s}",
            op,kind,x.length,width,((op>=0xb0 && op<=0xbf) || (op>=0x50 && op<=0x5f)) ? (unsigned)RexbSrm(rde) : (unsigned)RexrReg(rde),
            (unsigned)RexbRm(rde),IsModrmRegister(rde) ? "true" : "false",(unsigned)ModrmReg(rde),
            base,index,scale,rip ? "true" : "false",(long long)x.op.disp,(long long)x.op.uimm0,
            (unsigned)Sego(rde),(unsigned)Lock(rde),(unsigned)Rep(rde),(unsigned)Osz(rde),
            (unsigned)Rex(rde),(unsigned)Rexw(rde),Eamode(rde)==XED_MODE_LONG && Mode(rde)==XED_MODE_LONG ? "true" : "false",allowed ? "true" : "false");
        offset+=x.length;
        if(single)break;
    }
    fputs("]}\n",stdout);
    return 0;
}
int main(int argc,char **argv) {
    if(argc==2 && !strcmp(argv[1],"--stream")) {
        char line[33];
        while(fgets(line,sizeof(line),stdin)) {
            size_t bytes=strlen(line);
            if(!bytes || line[bytes-1]!='\n' || bytes>31)return 2;
            line[bytes-1]=0;
            int status=decode(line,1);
            if(status)return status;
            if(fflush(stdout))return 4;
        }
        return ferror(stdin) ? 4 : 0;
    }
    int single=argc==3 && !strcmp(argv[1],"--one");
    if(argc!=2 && !single)return 2;
    return decode(argv[single ? 2 : 1],single);
}
