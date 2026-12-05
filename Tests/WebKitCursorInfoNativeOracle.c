// SPDX-License-Identifier: GPL-2.0-or-later
// Original Wine function with explicitly unavailable shared input/position.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stddef.h>
typedef uint32_t NTSTATUS;
typedef int BOOL;
typedef struct {int32_t x,y;} POINT;
typedef struct {uint32_t cbSize,flags;void *hCursor;POINT ptScreenPos;} CURSORINFO;
typedef struct {uint32_t cursor;int cursor_count;} input_shm_t;
struct object_lock {unsigned dummy;};
_Static_assert(sizeof(CURSORINFO)==24 && offsetof(CURSORINFO,hCursor)==8,"Win64 CURSORINFO layout");
#define WINAPI
#define OBJECT_LOCK_INIT {0}
#define STATUS_PENDING 0x103u
#define TRUE 1
#define FALSE 0
#define CURSOR_SHOWING 1
static unsigned input_calls,position_calls;
static NTSTATUS get_shared_input(unsigned id,struct object_lock *lock,const input_shm_t **out)
{(void)id;(void)lock;(void)out;input_calls++;return 0xc0000002u;}
static BOOL NtUserGetCursorPos(POINT *point){(void)point;position_calls++;return FALSE;}
static void *wine_server_ptr_handle(uint32_t n){return (void *)(uintptr_t)n;}
#include "original-cursor-info.inc"
int main(void)
{
    uint32_t sizes[]={0,1,23,24,32,0xffffffff};
    unsigned first=1;
    puts("{\"scope\":\"Original pinned Wine GetCursorInfo, modeled unavailable shared-input and position transports\",\"cases\":[");
    for(unsigned fill=0;fill<=0xa5;fill+=0xa5)for(unsigned i=0;i<sizeof(sizes)/sizeof(sizes[0]);i++)
    {
        CURSORINFO info;memset(&info,fill,sizeof(info));info.cbSize=sizes[i];input_calls=position_calls=0;
        unsigned result=NtUserGetCursorInfo(&info);
        printf("%s{\"size\":%u,\"fill\":%u,\"result\":%u,\"inputCalls\":%u,\"positionCalls\":%u,\"bytes\":[",first?"":",",sizes[i],fill,result,input_calls,position_calls);
        first=0;for(unsigned j=0;j<sizeof(info);j++)printf("%s%u",j?",":"",((unsigned char *)&info)[j]);printf("]}");
    }
    input_calls=position_calls=0;unsigned null_result=NtUserGetCursorInfo(NULL);
    printf("],\"nullResult\":%u,\"nullInputCalls\":%u,\"nullPositionCalls\":%u}\n",null_result,input_calls,position_calls);
    return 0;
}
