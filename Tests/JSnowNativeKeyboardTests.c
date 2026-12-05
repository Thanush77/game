// SPDX-License-Identifier: GPL-2.0-or-later
// Real session keyboard storage and production USER polling handler. This is
// not a game/control compatibility claim; queued input stays unsupported.
#include <stdio.h>
#include <pthread.h>
#include "../RuntimeDeviceProbe/JitFreeModuleBridge.c"
#include "../jsnow/Runtime/NativeSessionControl.h"
static unsigned tests;
#define REQUIRE(c) do { if(!(c)) { fprintf(stderr,"keyboard contract line %d\n",__LINE__);exit(1); }tests++; } while(0)
static JSnowNativeKeyboard *keyboard;
static uint16_t read_key(void *context,int32_t key) { return jsnow_native_keyboard_read(context,key); }
static uint16_t reserved_bits(void *context,int32_t key) { (void)context;(void)key;return 0xffff; }
static void *producer(void *context) {
    JSnowNativeKeyboard *k=context;
    for(unsigned i=0;i<20000;i++) {
        jsnow_native_keyboard_set(k,0x57,1);jsnow_native_keyboard_set(k,0x57,0);
    }
    return NULL;
}
// Uses the real exclusive session/thread-local callback wrapper, with no game
// impersonation. A fixture entry is sufficient to exercise this ownership API.
int pc_gta_startup_probe(int argc,char **argv) {
    (void)argc;(void)argv;
    REQUIRE(jsnow_native_read_async_key(NULL,0x57)==0x8001);
    REQUIRE(jsnow_native_read_async_key(NULL,0x57)==0x8000);
    REQUIRE(jsnow_native_run(0,NULL,NULL)==126);
    return 37;
}
int main(void) {
    keyboard=jsnow_native_keyboard_create();REQUIRE(keyboard);
    JSnowNativeKeyboard *other=jsnow_native_keyboard_create();REQUIRE(other);
    for(int key=0;key<256;key++)REQUIRE(!jsnow_native_keyboard_read(keyboard,key));
    jsnow_native_keyboard_set(keyboard,0x57,1);
    REQUIRE(jsnow_native_keyboard_read(keyboard,0x57)==0x8001);
    jsnow_native_keyboard_set(keyboard,0x57,1); // repeated UIKit down is not a new edge
    REQUIRE(jsnow_native_keyboard_read(keyboard,0x57)==0x8000);
    REQUIRE(!jsnow_native_keyboard_read(other,0x57));
    jsnow_native_keyboard_set(keyboard,0x57,0);
    REQUIRE(!jsnow_native_keyboard_read(keyboard,0x57));
    jsnow_native_keyboard_set(keyboard,0x57,1);jsnow_native_keyboard_set(keyboard,0x57,0);
    REQUIRE(jsnow_native_keyboard_read(keyboard,0x57)==1); // tap between engine queries
    REQUIRE(!jsnow_native_keyboard_read(keyboard,0x57));
    for(unsigned pair=0;pair<3;pair++) {
        int left=0xa0+(int)pair*2,right=left+1,generic=0x10+(int)pair;
        jsnow_native_keyboard_set(keyboard,left,1);
        REQUIRE(jsnow_native_keyboard_read(keyboard,generic)==0x8001);
        jsnow_native_keyboard_set(keyboard,right,1);
        REQUIRE(jsnow_native_keyboard_read(keyboard,generic)==0x8000);
        jsnow_native_keyboard_set(keyboard,left,0);
        REQUIRE(jsnow_native_keyboard_read(keyboard,generic)==0x8000);
        jsnow_native_keyboard_set(keyboard,right,0);
        REQUIRE(!jsnow_native_keyboard_read(keyboard,generic));
    }
    const int invalid[]={-1,256,INT32_MIN,INT32_MAX};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        jsnow_native_keyboard_set(keyboard,invalid[i],1);
        REQUIRE(!jsnow_native_keyboard_read(keyboard,invalid[i]));
    }
    jsnow_native_keyboard_set(keyboard,0x57,1);
    Process process={0};process.user.width=1024;
    process.keyboard=(PCJitFreeKeyboardProvider){keyboard,read_key};
    uint64_t args[16]={0x123400000057ULL},value=0;
    REQUIRE(user_nt_call(NULL,&process,0x13d0,args,&value) && value==0x8001);
    REQUIRE(user_nt_call(NULL,&process,0x13d0,args,&value) && value==0x8000);
    args[0]=UINT32_MAX;
    REQUIRE(user_nt_call(NULL,&process,0x13d0,args,&value) && !value);
    process.keyboard.read_async_key=reserved_bits;args[0]=0x57;
    REQUIRE(user_nt_call(NULL,&process,0x13d0,args,&value) && value==0x8001);
    process.keyboard.read_async_key=NULL;
    REQUIRE(!user_nt_call(NULL,&process,0x13d0,args,&value)); // old zero-config contract retained
    REQUIRE(!user_nt_call(NULL,&process,0x1410,args,&value)); // don't fake queue state
    REQUIRE(!user_nt_call(NULL,&process,0x1414,args,&value));
    jsnow_native_keyboard_reset(keyboard);
    for(int key=0;key<256;key++)REQUIRE(!jsnow_native_keyboard_read(keyboard,key));
    pthread_t thread;REQUIRE(!pthread_create(&thread,NULL,producer,keyboard));
    for(unsigned i=0;i<20000;i++) {
        uint16_t state=jsnow_native_keyboard_read(keyboard,0x57);
        REQUIRE(!(state&~0x8001U));
        if(i%31==0)jsnow_native_keyboard_reset(keyboard);
    }
    REQUIRE(!pthread_join(thread,NULL));jsnow_native_keyboard_reset(keyboard);
    REQUIRE(!jsnow_native_keyboard_read(keyboard,0x57));
    jsnow_native_keyboard_set(keyboard,0x57,1);
    JSnowNativeControl control={.context=keyboard,.read_async_key=read_key};
    REQUIRE(!jsnow_native_read_async_key(NULL,0x57)); // no active session
    REQUIRE(jsnow_native_run(0,NULL,&control)==37);
    REQUIRE(!jsnow_native_read_async_key(NULL,0x57)); // session callback released
    jsnow_native_keyboard_destroy(other);jsnow_native_keyboard_destroy(keyboard);
    printf("{\"scope\":\"native async keyboard state and USER handler only\",\"passed\":true,\"checks\":%u,\"gameExecuted\":false}\n",tests);
    return 0;
}
