/* Independent Intel CVTPD2PS result bits and MXCSR. No guest engine involved.
 * clang -arch x86_64 -O2 Tests/WebKitPackedNarrowNativeOracle.c -o oracle */
#include <inttypes.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#ifndef __x86_64__
#error Execute this reference on Intel x64.
#endif
typedef struct { uint64_t bits; const char *name; } edge;
static const edge edges[]={
 {UINT64_C(0),"zero"},{UINT64_C(0x8000000000000000),"negative-zero"},
 {UINT64_C(0x3ff0000000000000),"one"},{UINT64_C(0xbff0000000000000),"negative-one"},
 {UINT64_C(0x3ff000000fffffff),"one-midpoint-below"},{UINT64_C(0x3ff0000010000000),"one-midpoint"},
 {UINT64_C(0x3ff0000010000001),"one-midpoint-above"},{UINT64_C(0xbff0000010000000),"negative-one-midpoint"},
 {UINT64_C(0x3ff0000030000000),"odd-one-midpoint"},{UINT64_C(0xbff0000030000000),"negative-odd-one-midpoint"},
 {UINT64_C(0x36a0000000000000),"float-min-subnormal"},{UINT64_C(0xb6a0000000000000),"negative-float-min-subnormal"},
 {UINT64_C(0x368fffffffffffff),"half-min-subnormal-below"},{UINT64_C(0x3690000000000000),"half-min-subnormal"},
 {UINT64_C(0x3690000000000001),"half-min-subnormal-above"},{UINT64_C(0xb690000000000000),"negative-half-min-subnormal"},
 {UINT64_C(0x380fffffc0000000),"float-max-subnormal"},{UINT64_C(0xb80fffffc0000000),"negative-float-max-subnormal"},
 {UINT64_C(0x380fffffdfffffff),"min-normal-midpoint-below"},{UINT64_C(0x380fffffe0000000),"min-normal-midpoint"},
 {UINT64_C(0x380fffffe0000001),"min-normal-midpoint-above"},{UINT64_C(0xb80fffffe0000000),"negative-min-normal-midpoint"},
 {UINT64_C(0x380fffffefffffff),"min-normal-quarter-below"},{UINT64_C(0x380ffffff0000000),"min-normal-quarter"},
 {UINT64_C(0x380ffffff0000001),"min-normal-quarter-above"},{UINT64_C(0xb80fffffefffffff),"negative-min-normal-quarter-below"},
 {UINT64_C(0xb80ffffff0000000),"negative-min-normal-quarter"},{UINT64_C(0xb80ffffff0000001),"negative-min-normal-quarter-above"},
 {UINT64_C(0x380fffffffffffff),"min-normal-below"},{UINT64_C(0x3810000000000000),"float-min-normal"},
 {UINT64_C(0x3810000000000001),"min-normal-above"},{UINT64_C(0xb80fffffffffffff),"negative-min-normal-below"},
 {UINT64_C(0xb810000000000000),"negative-float-min-normal"},
 {UINT64_C(0x47efffffe0000000),"float-max-finite"},{UINT64_C(0xc7efffffe0000000),"negative-float-max-finite"},
 {UINT64_C(0x47efffffefffffff),"overflow-midpoint-below"},{UINT64_C(0x47effffff0000000),"overflow-midpoint"},
 {UINT64_C(0x47effffff0000001),"overflow-midpoint-above"},{UINT64_C(0xc7effffff0000000),"negative-overflow-midpoint"},
 {UINT64_C(0x47f0000000000000),"two-to-128"},{UINT64_C(0xc7f0000000000000),"negative-two-to-128"},
 {UINT64_C(0x7fefffffffffffff),"double-max-finite"},{UINT64_C(0xffefffffffffffff),"negative-double-max-finite"},
 {UINT64_C(0x0000000000000001),"double-min-subnormal"},{UINT64_C(0x8000000000000001),"negative-double-min-subnormal"},
 {UINT64_C(0x000fffffffffffff),"double-max-subnormal"},{UINT64_C(0x800fffffffffffff),"negative-double-max-subnormal"},
 {UINT64_C(0x0010000000000000),"double-min-normal"},{UINT64_C(0x8010000000000000),"negative-double-min-normal"},
 {UINT64_C(0x7ff0000000000000),"infinity"},{UINT64_C(0xfff0000000000000),"negative-infinity"},
 {UINT64_C(0x7ff8123456789abc),"qnan-payload"},{UINT64_C(0xfff8123456789abc),"negative-qnan-payload"},
 {UINT64_C(0x7ff0123456789abc),"snan-payload"},{UINT64_C(0xfff0123456789abc),"negative-snan-payload"},
 {UINT64_C(0x7ff0000000000001),"snan-low-payload"},{UINT64_C(0xfff0000000000001),"negative-snan-low-payload"},
 {UINT64_C(0x7fffffffffffffff),"qnan-full-payload"},{UINT64_C(0xffffffffffffffff),"negative-qnan-full-payload"},
 {UINT64_C(0x3ff199999999999a),"one-point-one"},{UINT64_C(0xbff199999999999a),"negative-one-point-one"}
};
static uint64_t random_state=UINT64_C(0xe9b5624d13af08c7);
static uint64_t random_finite(void){random_state^=random_state<<13;random_state^=random_state>>7;random_state^=random_state<<17;
 uint64_t v=random_state;return (v&UINT64_C(0x7ff0000000000000))==UINT64_C(0x7ff0000000000000)?v^UINT64_C(0x0010000000000000):v;}
static void hex(const void *p){const unsigned char *v=p;for(unsigned i=0;i<16;i++)printf("%02x",v[i]);}
static void fault_exit(int signal_number){_exit(100+signal_number);}
static int memory_probe(unsigned offset){
 pid_t child=fork();if(child<0)return -1;
 if(!child){struct rlimit no_core={0,0};setrlimit(RLIMIT_CORE,&no_core);signal(SIGSEGV,fault_exit);signal(SIGBUS,fault_exit);
  unsigned char input[32] __attribute__((aligned(16)))={0};uint64_t output[2];
  __asm__ volatile("cvtpd2ps (%1),%%xmm0;movdqu %%xmm0,%0":"=m"(output):"r"(input+offset):"xmm0","memory");_exit(0);}
 int status;if(waitpid(child,&status,0)<0)return -1;return WIFEXITED(status)?WEXITSTATUS(status):200+WTERMSIG(status);
}
int main(void){
 uint32_t saved;__asm__ volatile("stmxcsr %0":"=m"(saved));unsigned count=0;
 int aligned=memory_probe(0),unaligned=memory_probe(1);
 printf("{\"architecture\":\"x86_64\",\"reference\":\"native CVTPD2PS\",\"memoryProbe\":{\"alignedExit\":%d,\"unalignedExit\":%d},\"cases\":[",aligned,unaligned);
 for(unsigned mode=0;mode<16;mode++)for(unsigned i=0;i<128;i++){
  uint64_t input[2],output[2];const char *name="random-finite";uint32_t after,
   csr=0x1f80|((mode&3)<<13)|((mode&4)?0x40:0)|((mode&8)?0x8000:0)|(i&1?4:0);
  unsigned n=sizeof(edges)/sizeof(edges[0]);
  if(i<n){input[0]=edges[i].bits;input[1]=0;name=edges[i].name;}
  else if(i<96){input[0]=edges[i%n].bits;input[1]=edges[(i*11+7)%n].bits;name="edge-pair";}
  else{input[0]=random_finite();input[1]=random_finite();}
  __asm__ volatile("ldmxcsr %2;movdqu %3,%%xmm1;cvtpd2ps %%xmm1,%%xmm0;movdqu %%xmm0,%0;stmxcsr %1"
   :"=m"(output),"=m"(after):"m"(csr),"m"(input):"xmm0","xmm1","cc","memory");
  printf("%s{\"tag\":\"%s\",\"initialCSR\":%u,\"csr\":%u,\"input\":\"",count++?",\n":"",name,csr,after);hex(input);
  printf("\",\"output\":\"");hex(output);printf("\"}");
 }
 __asm__ volatile("ldmxcsr %0"::"m"(saved));printf("],\"caseCount\":%u}\n",count);return aligned!=0||unaligned==0;
}
