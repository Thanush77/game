// SPDX-License-Identifier: GPL-3.0-or-later
// Isolated Mac DXBC->Metal candidate compiler. No game execution or iOS compiler.
#include "airconv_public.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

static int fail(int code,const char *s){fprintf(stderr,"shader-bake: %s\n",s);return code;}
static uint32_t u32(const uint8_t *p){uint32_t v;memcpy(&v,p,4);return v;}
static int profile(const std::vector<uint8_t>& b){
 if(b.size()<36 || memcmp(b.data(),"DXBC",4) || u32(b.data()+24)!=b.size())return -2;
 uint32_t count=u32(b.data()+28);if(!count || count>64 || 32+4*count>b.size())return -2;
 size_t starts[64],ends[64];int stage=-1;
 for(uint32_t i=0;i<count;i++){
  size_t p=u32(b.data()+32+4*i);if(p<32+4*count || p>b.size() || b.size()-p<8)return -2;
  size_t bytes=u32(b.data()+p+4);if(bytes>b.size()-p-8)return -2;
  starts[i]=p;ends[i]=p+8+bytes;
  for(uint32_t j=0;j<i;j++)if(p<ends[j] && starts[j]<ends[i])return -2;
  if(!memcmp(b.data()+p,"DXIL",4))return -3;
  if(memcmp(b.data()+p,"SHDR",4) && memcmp(b.data()+p,"SHEX",4))continue;
  if(stage!=-1 || bytes<8 || bytes%4 || u32(b.data()+p+12)!=bytes/4)return -2;
  uint32_t version=u32(b.data()+p+8);stage=(int)(version>>16);
  if(stage>1 || (version&15) || ((version>>4)&15)<4 || ((version>>4)&15)>5)return -3;
  size_t pos=2,n=bytes/4;
  while(pos<n){
   uint32_t t=u32(b.data()+p+8+4*pos),op=t&2047,len=(t>>24)&127;
   if(!len || len>n-pos)return -2;
   // Bounded initial MOV/RET + declaration profile. Other shader operations
   // stay explicit recipe requirements until their semantics are qualified.
   bool supported=(op==54 && (len==5 || len==6)) || (op==62 && len==1) ||
       (op==89 && len==4) || (op==95 && len==3) || (op==101 && len==3) || (op==103 && len==4);
   if(!supported || (t&0x80000000))return -3;
   pos+=len;
  }
 }
 return stage<0?-3:stage;
}
struct Handles{
 sm50_shader_t shader=nullptr;sm50_bitcode_t code=nullptr;sm50_error_t error=nullptr;
 ~Handles(){if(error)SM50FreeError(error);if(code)SM50DestroyBitcode(code);if(shader)SM50Destroy(shader);}
};
int main(int argc,char **argv){
 if(argc!=3)return fail(2,"usage: shader-bake input.dxbc new-output.metallib");
 int fd=open(argv[1],O_RDONLY|O_NOFOLLOW|O_NONBLOCK);struct stat st;
 if(fd<0)return fail(2,"input open");
 if(fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size<36 || st.st_size>4*1024*1024){close(fd);return fail(2,"input size/type");}
 std::vector<uint8_t> b((size_t)st.st_size);size_t at=0;
 while(at<b.size()){ssize_t n=read(fd,b.data()+at,b.size()-at);if(n<=0){close(fd);return fail(2,"short read");}at+=(size_t)n;}
 close(fd);int stage=profile(b);
 if(stage==-2)return fail(2,"invalid bounded DXBC container/token stream");
 if(stage<0)return fail(3,"shader requires another feature or pipeline recipe");
 Handles h;MTL_SHADER_REFLECTION reflection={};
 if(SM50Initialize(b.data(),b.size(),&h.shader,&reflection,&h.error) || !h.shader)return fail(4,"DXMT initialization rejected shader");
 if(reflection.NumArguments || reflection.NumConstantBuffers>(stage?0U:1U) ||
    (!stage && reflection.PSValidRenderTargets!=1))return fail(3,"resource layout outside current shader profile");
 SM50_SHADER_COMMON_DATA common={nullptr,SM50_SHADER_COMMON,SM50_SHADER_METAL_310};
 SM50_SHADER_PSO_PIXEL_SHADER_DATA pixel={&common,SM50_SHADER_PSO_PIXEL_SHADER,UINT32_MAX,false,false,1};
 auto args=(SM50_SHADER_COMPILATION_ARGUMENT_DATA*)(stage?(void*)&common:(void*)&pixel);
 if(SM50Compile(h.shader,args,"jsnow_baked_entry",&h.code,&h.error) || !h.code)return fail(4,"DXMT compilation rejected shader");
 SM50_COMPILED_BITCODE code={};SM50GetCompiledBitcode(h.code,&code);
 if(!code.Data || code.Size<88 || code.Size>16*1024*1024 || memcmp(code.Data,"MTLB",4))return fail(4,"invalid compiler output");
 fd=open(argv[2],O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);if(fd<0)return fail(5,"output must be new");at=0;
 while(at<code.Size){ssize_t n=write(fd,(const uint8_t*)code.Data+at,(size_t)code.Size-at);if(n<=0){close(fd);return fail(5,"output write");}at+=(size_t)n;}
 if(close(fd))return fail(5,"output close");
#ifdef PCG_IOS_SHADER_TARGET
 const char *target="ios18.0-metal3.1";
#else
 const char *target="macos14.4-metal3.1";
#endif
 printf("{\"version\":1,\"target\":\"%s\",\"profile\":\"mov-rgba8unorm-v1\",\"stage\":\"%s\",\"entry\":\"jsnow_baked_entry\",\"bytes\":%llu,\"constantTable\":%u,\"constantCount\":%u,\"argumentTable\":%u,\"argumentCount\":%u,\"sampleMask\":4294967295,\"unormMask\":%u}\n",target,stage?"vertex":"pixel",(unsigned long long)code.Size,reflection.ConstanttBufferTableBindIndex,reflection.NumConstantBuffers,reflection.ArgumentBufferBindIndex,reflection.NumArguments,stage?0U:1U);
 return 0;
}
