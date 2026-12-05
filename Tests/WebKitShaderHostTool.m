// The parser provider in this HOST test is explicitly an instrumented ABI double.
#define main original_common_shader_tests_main
#include "JitFreeShaderBridgeTests.c"
#undef main
#include "../PCGameRuntime/WebKitGuestEngine/ShaderHost.h"
#import <Foundation/Foundation.h>
static int32_t compiler_provider(void *context,uint32_t code,void *packed,size_t bytes){
 State *state=context;
 if(code==76 && state->init_error){
  state->native_calls++;CHECK(bytes==sizeof(struct sm50_compile_params));
  struct sm50_compile_params *p=packed;*p->error=new_native(state,3,NULL);p->ret=1;return 0;
 }
 return native(context,code,packed,bytes);
}
int main(void){
 State *state=calloc(1,sizeof(*state));if(!state)return 2;
 PCJitFreeMetalProvider provider={state,compiler_provider,NULL};void *host=pc_webkit_shader_create(&provider);if(!host)return 2;
 char *line=NULL;size_t capacity=0;
 while(getline(&line,&capacity,stdin)>0){
  char *reply;
  if(!strcmp(line,"stats\n")){
   char *base=pc_webkit_shader_stats(host);NSData *data=[NSData dataWithBytes:base length:strlen(base)];
   NSMutableDictionary *r=[[NSJSONSerialization JSONObjectWithData:data options:NSJSONReadingMutableContainers error:NULL] retain];free(base);
   r[@"nativeCalls"]=@(state->native_calls);r[@"nativeObjects"]=@(state->live);r[@"provider"]=@"instrumented ABI test double";
   data=[NSJSONSerialization dataWithJSONObject:r options:0 error:NULL];reply=malloc(data.length+1);memcpy(reply,data.bytes,data.length);reply[data.length]=0;[r release];
  }
  else if(!strcmp(line,"provider-error\n")){state->init_error=1;reply=strdup("{\"configured\":true}");}
  else if(!strcmp(line,"provider-ok\n")){state->init_error=0;reply=strdup("{\"configured\":true}");}
  else reply=pc_webkit_shader_handle(host,line);
  puts(reply?reply:"{\"rejected\":true}");fflush(stdout);free(reply);
 }
 uint32_t status=pc_webkit_shader_destroy(&host);fprintf(stderr,"{\"cleanupStatus\":%u,\"nativeObjects\":%u,\"nativeCalls\":%u,\"provider\":\"instrumented ABI test double\"}\n",status,state->live,state->native_calls);
 free(line);free(state);return status?1:0;
}
