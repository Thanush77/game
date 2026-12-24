#include "astcenc.h"
#include <cstdio>
#include <vector>
#include <cstdint>
int main(int c,char**v){ // in.astc out.raw (w h as two int32, then RGBA bytes)
 for(int q=1;q+1<c;q+=2){ FILE*f=fopen(v[q],"rb"); if(!f)return 1; uint8_t h[16]; if(fread(h,1,16,f)!=16)return 1; int bx=h[4],by=h[5]; int32_t s[2]={h[7]|h[8]<<8|h[9]<<16,h[10]|h[11]<<8|h[12]<<16}; std::vector<uint8_t> d(((s[0]+bx-1)/bx)*(size_t)((s[1]+by-1)/by)*16); if(fread(d.data(),1,d.size(),f)!=d.size())return 1; fclose(f);
  astcenc_config cf; astcenc_config_init(ASTCENC_PRF_LDR,bx,by,1,ASTCENC_PRE_FASTEST,ASTCENC_FLG_DECOMPRESS_ONLY,&cf); astcenc_context*x; if(astcenc_context_alloc(&cf,1,&x,nullptr))return 2;
  std::vector<uint8_t> o((size_t)s[0]*s[1]*4); void*sl=o.data(); astcenc_image im{(unsigned)s[0],(unsigned)s[1],1,ASTCENC_TYPE_U8,&sl}; astcenc_swizzle sw{ASTCENC_SWZ_R,ASTCENC_SWZ_G,ASTCENC_SWZ_B,ASTCENC_SWZ_A}; if(astcenc_decompress_image(x,d.data(),d.size(),&im,&sw,0))return 3; astcenc_context_free(x);
  f=fopen(v[q+1],"wb"); fwrite(s,4,2,f); fwrite(o.data(),1,o.size(),f); fclose(f); } }
