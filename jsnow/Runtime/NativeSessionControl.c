// SPDX-License-Identifier: GPL-2.0-or-later
#include "NativeSessionControl.h"
#include <pthread.h>
#include <stdlib.h>
#include <string.h>
#ifdef __APPLE__
#include <TargetConditionals.h>
#if TARGET_OS_IPHONE
#include <os/proc.h>
#endif
#endif
uint64_t jsnow_native_available_memory(void) {
#if defined(__APPLE__) && TARGET_OS_IPHONE
    return os_proc_available_memory();
#else
    return 0;
#endif
}
extern int pc_gta_startup_probe(int,char **);
static pthread_mutex_t lane=PTHREAD_MUTEX_INITIALIZER;
static _Thread_local const JSnowNativeControl *active;
struct JSnowNativeKeyboard {
    pthread_mutex_t lock;
    uint8_t held[256], pressed[256];
};
JSnowNativeKeyboard *jsnow_native_keyboard_create(void) {
    JSnowNativeKeyboard *k=calloc(1,sizeof(*k));
    if(k && pthread_mutex_init(&k->lock,NULL)) { free(k);return NULL; }
    return k;
}
void jsnow_native_keyboard_destroy(JSnowNativeKeyboard *k) {
    if(!k)return;
    pthread_mutex_destroy(&k->lock);free(k);
}
static void keyboard_set_locked(JSnowNativeKeyboard *k,unsigned key,int down) {
    if(down && !k->held[key])k->pressed[key]=1;
    k->held[key]=(uint8_t)(down!=0);
}
void jsnow_native_keyboard_set(JSnowNativeKeyboard *k,int32_t key,int down) {
    if(!k || (uint32_t)key>=256)return;
    pthread_mutex_lock(&k->lock);
    keyboard_set_locked(k,(unsigned)key,down);
    // Generic modifier state follows the aggregate of its two physical keys.
    if(key>=0xa0 && key<=0xa5) {
        unsigned pair=((unsigned)key-0xa0)/2;
        keyboard_set_locked(k,0x10+pair,k->held[0xa0+pair*2] || k->held[0xa1+pair*2]);
    }
    pthread_mutex_unlock(&k->lock);
}
void jsnow_native_keyboard_reset(JSnowNativeKeyboard *k) {
    if(!k)return;
    pthread_mutex_lock(&k->lock);
    memset(k->held,0,sizeof(k->held));memset(k->pressed,0,sizeof(k->pressed));
    pthread_mutex_unlock(&k->lock);
}
uint16_t jsnow_native_keyboard_read(JSnowNativeKeyboard *k,int32_t key) {
    if(!k || (uint32_t)key>=256)return 0;
    pthread_mutex_lock(&k->lock);
    uint16_t state=(k->held[key] ? 0x8000 : 0) | k->pressed[key];
    k->pressed[key]=0;
    pthread_mutex_unlock(&k->lock);
    return state;
}
uint16_t jsnow_native_read_async_key(void *unused,int32_t key) {
    (void)unused;
    return active && active->read_async_key ? active->read_async_key(active->context,key) : 0;
}
int jsnow_native_stop_requested(void) {
    return active && active->should_stop ? active->should_stop(active->context) : 0;
}
int jsnow_native_run(int argc,char **argv,const JSnowNativeControl *control) {
    if (active || pthread_mutex_trylock(&lane)) return 126;
    active=control;
    int status=pc_gta_startup_probe(argc,argv);
    active=NULL;
    pthread_mutex_unlock(&lane);
    return status;
}
