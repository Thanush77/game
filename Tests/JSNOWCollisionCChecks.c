#include "collision_world_c.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(JSCHit)==72,"Swift/C hit layout changed");
_Static_assert(offsetof(JSCHit,fraction)==24,"Swift/C fraction offset");
_Static_assert(offsetof(JSCHit,primitive_tests)==56,"Swift/C count offset");
static unsigned checks;
static void check(int yes,const char *why){++checks;if(!yes){fprintf(stderr,"%s\n",why);exit(1);}}
static void u32(unsigned char *b,unsigned v){for(unsigned i=0;i<4;++i)b[i]=(unsigned char)(v>>(8*i));}
static void f32(unsigned char *b,float v){unsigned q;memcpy(&q,&v,4);u32(b,q);}
int main(void){
    unsigned char b[144]={0};memcpy(b,"JSCL0001",8);
    u32(b+8,1);u32(b+12,1); // one triangle and one leaf
    f32(b+40,-1);f32(b+44,-1);f32(b+52,1);f32(b+56,-1);f32(b+68,1);
    f32(b+104,-1);f32(b+108,-1);f32(b+116,1);f32(b+120,1);
    u32(b+128,1);u32(b+136,1);
    char error[96];memset(error,0xa5,sizeof(error));
    JSCWorld *w=jsc_world_create(b,sizeof(b),error,sizeof(error));
    check(w!=NULL,"valid C world rejected");check(error[0]==0,"success retained error");
    check(jsc_world_shapes(w)==1&&jsc_world_shapes(NULL)==0,"shape counts");
    memset(b,0,sizeof(b)); // the world must own its data, not borrow this buffer
    double a[3]={0,0,2},z[3]={0,0,-2};JSCHit h;
    check(jsc_world_segment(w,a,z,&h,error,sizeof(error))==1,"valid C query");
    check(h.hit==1&&h.fraction==.5&&h.normal_z==1&&h.reserved==0,"literal C triangle hit");
    check(h.primitive_tests==1&&h.node_visits==1,"C query counts");
    a[0]=3;check(jsc_world_segment(w,a,z,&h,NULL,0)==1&&!h.hit,"C query miss");
    a[0]=0;a[2]=NAN;memset(&h,0xa5,sizeof(h));
    check(jsc_world_segment(w,a,z,&h,error,sizeof(error))==0,"C NaN accepted");
    check(!h.hit&&h.fraction==1&&error[0]!=0,"C error output was stale");
    a[2]=2;
    check(!jsc_world_segment(NULL,a,z,&h,error,sizeof(error)),"null C world accepted");
    check(!jsc_world_segment(w,NULL,z,&h,error,sizeof(error)),"null C from accepted");
    check(!jsc_world_segment(w,a,NULL,&h,error,sizeof(error)),"null C to accepted");
    check(!jsc_world_segment(w,a,z,NULL,error,sizeof(error)),"null C output accepted");
    char short_error[3]={'x','x','x'};
    check(!jsc_world_create(b,sizeof(b),short_error,sizeof(short_error)),"bad C payload accepted");
    check(short_error[2]==0&&short_error[0]!=0,"C error truncation missing NUL");
    char zero='x';check(!jsc_world_create(NULL,0,&zero,0)&&zero=='x',"zero error capacity write");
    check(!jsc_world_create(NULL,0,NULL,0),"null payload accepted");
    check(jsc_world_segment(w,a,z,&h,error,sizeof(error))&&h.hit,"rejection changed valid world");
    check(jsc_world_sphere_sweep(w,a,z,.5,&h,error,sizeof(error)),"C sphere sweep rejected");
    check(h.hit&&h.fraction==.375&&h.normal_z==1&&h.reserved==0,"literal C sphere contact");
    check(jsc_world_sphere_sweep(w,a,a,.5,&h,error,sizeof(error))&&!h.hit,"stationary C miss");
    check(!jsc_world_sphere_sweep(w,a,z,0,&h,error,sizeof(error)),"zero C sweep radius accepted");
    check(!h.hit&&h.fraction==1&&error[0]!=0,"C sweep error output stale");
    check(!jsc_world_sphere_sweep(w,a,z,NAN,&h,error,sizeof(error)),"NaN C sweep radius accepted");
    check(!jsc_world_sphere_sweep(NULL,a,z,.5,&h,error,sizeof(error)),"null C sweep world accepted");
    check(!jsc_world_sphere_sweep(w,NULL,z,.5,&h,error,sizeof(error)),"null C sweep from accepted");
    check(!jsc_world_sphere_sweep(w,a,NULL,.5,&h,error,sizeof(error)),"null C sweep to accepted");
    check(!jsc_world_sphere_sweep(w,a,z,.5,NULL,error,sizeof(error)),"null C sweep output accepted");
    // Input can alias valid fields of output: the bridge must copy first.
    union { JSCHit hit; double coordinates[9]; } overlap={0};
    overlap.coordinates[4]=0;overlap.coordinates[5]=0;overlap.coordinates[6]=2;
    check(jsc_world_sphere_sweep(w,overlap.coordinates+4,z,.5,&overlap.hit,NULL,0)&&overlap.hit.hit&&overlap.hit.fraction==.375,
          "C sweep cleared aliased coordinates before copying");
    a[2]=NAN;check(!jsc_world_sphere_sweep(w,a,z,.5,&h,short_error,sizeof(short_error))&&short_error[2]==0,
          "C sweep did not reject nonfinite input with bounded error");
    jsc_world_destroy(w);jsc_world_destroy(NULL);
    printf("collision C ABI checks=%u PASS\n",checks);return 0;
}
