// SPDX-License-Identifier: GPL-3.0-or-later
// Private SM4 VS/PS + immediate-constant candidate. Separate from the qualified
// MOV-only production recipe: resource reflection is retained, not erased.
#include "airconv_public.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

static uint32_t u32(const uint8_t *p) { uint32_t v; memcpy(&v,p,4); return v; }
static int fail(int code,const char *s) { fprintf(stderr,"shader-resource-bake: %s\n",s); return code; }
static int profile(const std::vector<uint8_t>& b) {
  if(b.size()<36 || memcmp(b.data(),"DXBC",4) || u32(b.data()+20)!=1 || u32(b.data()+24)!=b.size()) return -2;
  uint32_t count=u32(b.data()+28); if(!count || count>64 || 32+4*count>b.size()) return -2;
  size_t starts[64],ends[64]; int stage=-1;
  for(uint32_t i=0;i<count;i++) {
    size_t p=u32(b.data()+32+4*i); if(p<32+4*count || p>b.size() || b.size()-p<8) return -2;
    size_t bytes=u32(b.data()+p+4); if(bytes>b.size()-p-8) return -2;
    starts[i]=p; ends[i]=p+8+bytes;
    for(uint32_t j=0;j<i;j++) if(p<ends[j] && starts[j]<ends[i]) return -2;
    if(!memcmp(b.data()+p,"DXIL",4)) return -3;
    if(memcmp(b.data()+p,"SHDR",4) && memcmp(b.data()+p,"SHEX",4)) continue;
    if(stage!=-1 || bytes<8 || bytes%4 || u32(b.data()+p+12)!=bytes/4) return -2;
    uint32_t version=u32(b.data()+p+8); stage=(int)(version>>16);
    if(stage>1 || (version&65535)!=0x40) return -3;
    size_t pos=2,n=bytes/4; unsigned immediate_buffers=0;
    while(pos<n) {
      uint32_t t=u32(b.data()+p+8+4*pos),op=t&2047,len=(t>>24)&127;
      // CUSTOMDATA uses its second DWORD for length, not bits24..30.
      // Only one1..4096-float4 immediate constant table is admitted. The
      // original bits are passed intact to DXMT's existing ICB conversion.
      if(op==53) {
        if((t>>11)!=3) return -3;
        if(immediate_buffers++ || n-pos<2) return -2;
        len=u32(b.data()+p+8+4*(pos+1));
        if(len<6 || len>2+4*4096 || len>n-pos || (len-2)%4) return -2;
      } else {
        if(!len || len>n-pos) return -2;
        // Other CUSTOMDATA classes, extended opcode tokens and later models
        // remain explicit stops; framing is not a semantic qualification.
        if(op>=112 || (t&0x80000000)) return -3;
      }
      pos+=len;
    }
  }
  return stage<0 ? -3:stage;
}
struct Handles {
  sm50_shader_t shader=nullptr; sm50_bitcode_t code=nullptr; sm50_error_t error=nullptr;
  ~Handles() { if(error) SM50FreeError(error); if(code) SM50DestroyBitcode(code); if(shader) SM50Destroy(shader); }
};
static void args(const std::vector<MTL_SM50_SHADER_ARGUMENT>& values) {
  putchar('[');
  for(size_t i=0;i<values.size();i++) {
    const auto& v=values[i];
    if(i) putchar(',');
    printf("{\"type\":%u,\"slot\":%u,\"flags\":%u,\"qwordOffset\":%u}",
           (unsigned)v.Type,v.SM50BindingSlot,(unsigned)v.Flags,v.StructurePtrOffset);
  }
  putchar(']');
}
int main(int argc,char **argv) {
  if(argc!=4) return fail(2,"usage: shader-resource-bake input.dxbc new-output.metallib explicit-unorm-mask");
  char *end=nullptr; unsigned long mask=strtoul(argv[3],&end,0);
  if(!argv[3][0] || argv[3][0]=='-' || *end || mask>255) return fail(2,"invalid explicit UNORM target mask");
  int fd=open(argv[1],O_RDONLY|O_NOFOLLOW|O_NONBLOCK); struct stat st;
  if(fd<0) return fail(2,"input open");
  if(fstat(fd,&st) || !S_ISREG(st.st_mode) || st.st_size<36 || st.st_size>4*1024*1024) { close(fd); return fail(2,"input size/type"); }
  std::vector<uint8_t> b((size_t)st.st_size); size_t at=0;
  while(at<b.size()) { ssize_t n=read(fd,b.data()+at,b.size()-at); if(n<=0) { close(fd); return fail(2,"short read"); } at+=(size_t)n; }
  close(fd); int stage=profile(b);
  if(stage==-2) return fail(2,"invalid bounded DXBC framing");
  if(stage<0) return fail(3,"shader outside offline SM4 VS/PS candidate profile");
  if(stage && mask) return fail(2,"UNORM mask applies only to pixel output");
  Handles h; MTL_SHADER_REFLECTION r={};
  if(SM50Initialize(b.data(),b.size(),&h.shader,&r,&h.error) || !h.shader) return fail(4,"DXMT initialization rejected original shader");
  if(r.NumConstantBuffers>14 || r.NumArguments>512 || r.NumOutputElement>32 || r.ArgumentTableQwords>8192)
    return fail(3,"resource reflection exceeds candidate bounds");
  if(!stage && (r.PSValidRenderTargets&~255U)) return fail(3,"pixel target mask outside candidate bounds");
  if((r.NumConstantBuffers && r.ConstanttBufferTableBindIndex!=29) || (!r.NumConstantBuffers && r.ConstanttBufferTableBindIndex!=UINT32_MAX) ||
     (r.NumArguments && r.ArgumentBufferBindIndex!=30) || (!r.NumArguments && r.ArgumentBufferBindIndex!=UINT32_MAX))
    return fail(4,"unexpected pinned converter table slots");
  std::vector<MTL_SM50_SHADER_ARGUMENT> constants(r.NumConstantBuffers),arguments(r.NumArguments);
  SM50GetArgumentsInfo(h.shader,constants.data(),arguments.data());
  for(const auto& a:constants) if(a.Type!=SM50BindingType::ConstantBuffer || a.SM50BindingSlot>=14) return fail(4,"invalid constant binding");
  for(const auto& a:arguments) if(a.Type==SM50BindingType::ConstantBuffer || (unsigned)a.Type>3 || a.StructurePtrOffset>=r.ArgumentTableQwords) return fail(4,"invalid argument binding");
  SM50_SHADER_COMMON_DATA common={nullptr,SM50_SHADER_COMMON,SM50_SHADER_METAL_310};
  SM50_SHADER_PSO_PIXEL_SHADER_DATA pixel={&common,SM50_SHADER_PSO_PIXEL_SHADER,UINT32_MAX,false,false,(uint32_t)mask};
  auto compilation=(SM50_SHADER_COMPILATION_ARGUMENT_DATA*)(stage?(void*)&common:(void*)&pixel);
  if(SM50Compile(h.shader,compilation,"jsnow_baked_entry",&h.code,&h.error) || !h.code) return fail(4,"DXMT compilation rejected original shader");
  SM50_COMPILED_BITCODE code={}; SM50GetCompiledBitcode(h.code,&code);
  if(!code.Data || code.Size<88 || code.Size>16*1024*1024 || memcmp(code.Data,"MTLB",4)) return fail(4,"invalid compiler output");
  fd=open(argv[2],O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600); if(fd<0) return fail(5,"output must be new"); at=0;
  while(at<code.Size) { ssize_t n=write(fd,(const uint8_t*)code.Data+at,(size_t)code.Size-at); if(n<=0) { close(fd); return fail(5,"output write"); } at+=(size_t)n; }
  if(close(fd)) return fail(5,"output close");
#ifdef PCG_IOS_SHADER_TARGET
  const char *target="ios18.0-metal3.1";
#else
  const char *target="macos14.4-metal3.1";
#endif
  printf("{\"version\":1,\"profile\":\"sm40-vsps-resource-icb-candidate-v1\",\"target\":\"%s\",\"stage\":\"%s\",\"entry\":\"jsnow_baked_entry\",\"bytes\":%llu,\"constantTable\":%u,\"argumentTable\":%u,\"constantSlotMask\":%u,\"samplerSlotMask\":%u,\"srvSlotMaskLo\":%llu,\"srvSlotMaskHi\":%llu,\"uavSlotMask\":%llu,\"argumentTableQwords\":%u,\"outputElements\":%u,\"renderTargets\":%u,\"unormMask\":%lu,\"constants\":",
    target,stage?"vertex":"pixel",(unsigned long long)code.Size,r.ConstanttBufferTableBindIndex,r.ArgumentBufferBindIndex,
    r.ConstantBufferSlotMask,r.SamplerSlotMask,(unsigned long long)r.SRVSlotMaskLo,(unsigned long long)r.SRVSlotMaskHi,
    (unsigned long long)r.UAVSlotMask,r.ArgumentTableQwords,r.NumOutputElement,stage?0:r.PSValidRenderTargets,mask);
  args(constants); printf(",\"arguments\":"); args(arguments);
  printf(",\"runtimeBindingQualified\":false,\"visualEquivalenceQualified\":false,\"productionRecipeEnabled\":false}\n");
  return 0;
}
