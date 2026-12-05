// SPDX-License-Identifier: GPL-2.0-or-later
// Executes original pinned Wine functions; only server transport is modeled.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stddef.h>
typedef uint16_t WCHAR, ATOM, RTL_ATOM;
typedef uint32_t ULONG, UINT;
typedef struct {uint16_t Length,MaximumLength;WCHAR *Buffer;} UNICODE_STRING;
_Static_assert(sizeof(UNICODE_STRING)==16 && offsetof(UNICODE_STRING,Buffer)==8,"Win64 descriptor layout");
#define WINAPI
#define MAX_ATOM_LEN 255
#define MAXINTATOM 0xc000
#define STATUS_INVALID_PARAMETER 0xc000000d
#define ERROR_INSUFFICIENT_BUFFER 122
#define min(a,b) ((a)<(b)?(a):(b))
static unsigned last_error;
static const WCHAR name_units[]={72,65,76,76,79,87,32,0x3a9,32,0xd83d,0xde97};
static void RtlSetLastWin32Error(unsigned n){last_error=n;}
static unsigned set_ntstatus(unsigned n){if(n)last_error=n==STATUS_INVALID_PARAMETER?87:6;return !n;}
static void ascii_to_unicode(WCHAR *out,const char *in,unsigned n){for(unsigned i=0;i<n;i++)out[i]=(unsigned char)in[i];}
struct reply {unsigned size;};
struct request {ATOM atom;void *out;unsigned capacity;};
static unsigned server_call(struct request *req,struct reply *reply) {
    if(req->atom!=0xc001){last_error=6;return 1;}
    reply->size=min(sizeof(name_units),req->capacity);memcpy(req->out,name_units,reply->size);return 0;
}
#define SERVER_START_REQ(name) do {struct request request={0},*req=&request;struct reply response={0},*reply=&response;
#define SERVER_END_REQ } while(0)
#define wine_server_set_reply(req,b,n) do {(req)->out=(b);(req)->capacity=(n);} while(0)
#define wine_server_call_err(req) server_call(req,reply)
#define wine_server_reply_size(reply) ((reply)->size)
#include "original-atom-functions.inc"
int main(void) {
    const ATOM atoms[]={0,1,42,32768,32770,49151,49152,49153,65535};
    const unsigned capacities[]={0,1,2,3,4,5,7,8,12,14,32};
    unsigned first=1;
    printf("{\"scope\":\"Original pinned Wine atom functions; modeled USER server lookup\",\"nameUnits\":[");
    for(unsigned i=0;i<sizeof(name_units)/2;i++)printf("%s%u",i?",":"",name_units[i]);
    printf("],\"cases\":[");
    for(unsigned i=0;i<sizeof(atoms)/sizeof(atoms[0]);i++)for(unsigned j=0;j<sizeof(capacities)/sizeof(capacities[0]);j++) {
        WCHAR buffer[16];memset(buffer,0xa5,sizeof(buffer));
        UNICODE_STRING name={0xdead,capacities[j],buffer};last_error=0x33445566;
        unsigned count=NtUserGetAtomName(atoms[i],&name);
        printf("%s{\"atom\":%u,\"capacity\":%u,\"count\":%u,\"error\":%u,\"length\":%u,\"bytes\":[",first?"":",",atoms[i],capacities[j],count,last_error,name.Length);
        first=0;for(unsigned k=0;k<sizeof(buffer);k++)printf("%s%u",k?",":"",((unsigned char *)buffer)[k]);printf("]}");
    }
    puts("]}");return 0;
}
