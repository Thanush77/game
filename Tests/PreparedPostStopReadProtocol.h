/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Local, read-only diagnostics AFTER execution has irreversibly stopped.
 * No product command channel, guest step/write/API or host-address reader.
 * The caller owns the stopped session and MUST NOT resume it. It must poll
 * input with the remaining deadline: this helper performs no blocking read.
 * Monotonic timestamps are injected by that caller, in nanoseconds. */
#ifndef JSNOW_POST_STOP_READ_PROTOCOL_H
#define JSNOW_POST_STOP_READ_PROTOCOL_H
#include "PreparedTerminalImageObservation.h"
#include <limits.h>

#define JN_POST_STOP_REQUEST_LIMIT 32U
#define JN_POST_STOP_RANGE_LIMIT 4096U
#define JN_POST_STOP_TOTAL_BYTES 262144U
#define JN_POST_STOP_LINE_BYTES 80U
#define JN_POST_STOP_DURATION_NS UINT64_C(30000000000)
#define JN_POST_STOP_INLINE static inline __attribute__((unused))

typedef struct {
    uint64_t started_ns,last_ns;
    size_t captured_bytes;
    unsigned requests,closed;
} JNPostStopReadProtocol;

JN_POST_STOP_INLINE void jn_post_stop_read_init(JNPostStopReadProtocol *state,uint64_t now_ns) {
    if(state)*state=(JNPostStopReadProtocol){now_ns,now_ns,0,0,0};
}

JN_POST_STOP_INLINE int jn_post_stop_digit(unsigned char c,unsigned base) {
    if(c>='0' && c<='9')return c-'0';
    if(base==16 && c>='a' && c<='f')return c-'a'+10;
    if(base==16 && c>='A' && c<='F')return c-'A'+10;
    return -1;
}

JN_POST_STOP_INLINE int jn_post_stop_number(const char *line,size_t bytes,size_t *cursor,
                                          unsigned base,uint64_t *value) {
    size_t start=*cursor;uint64_t result=0;
    while(*cursor<bytes) {
        int digit=jn_post_stop_digit((unsigned char)line[*cursor],base);
        if(digit<0 || (unsigned)digit>=base)break;
        if(result>(UINT64_MAX-(unsigned)digit)/base)return 0;
        result=result*base+(unsigned)digit;(*cursor)++;
    }
    if(*cursor==start)return 0;
    *value=result;return 1;
}

/* Exact syntax: READ <hexadecimal address> <decimal length> followed by an
 * optional LF or CRLF. Hex may start with0x. No signs, whitespace extensions,
 * NUL bytes, extra tokens or partial numbers are accepted. */
JN_POST_STOP_INLINE int jn_post_stop_read_parse(const char *line,size_t bytes,
                                              uint64_t *address,size_t *length) {
    if(!line || !address || !length || !bytes || bytes>JN_POST_STOP_LINE_BYTES)return 0;
    if(bytes && line[bytes-1]=='\n'){bytes--;if(bytes && line[bytes-1]=='\r')bytes--;}
    if(bytes<8 || memcmp(line,"READ ",5))return 0;
    size_t cursor=5;uint64_t at=0,count=0;
    if(cursor+2<=bytes && line[cursor]=='0' && (line[cursor+1]=='x' || line[cursor+1]=='X'))cursor+=2;
    if(!jn_post_stop_number(line,bytes,&cursor,16,&at) || cursor>=bytes || line[cursor++]!=' ')return 0;
    if(!jn_post_stop_number(line,bytes,&cursor,10,&count) || cursor!=bytes ||
       !count || count>JN_POST_STOP_RANGE_LIMIT || at>UINT64_MAX-count)return 0;
    *address=at;*length=(size_t)count;return 1;
}

JN_POST_STOP_INLINE void jn_post_stop_image_print(FILE *output,const JNTerminalImageObservation *image) {
    if(output==stdout){jn_terminal_image_print(image);return;}
    fprintf(output,"{\"address\":\"0x%llx\",\"bytes\":%zu,\"readable\":%s,\"hex\":\"",
            (unsigned long long)image->address,image->bytes,image->readable ? "true":"false");
    if(image->readable)for(size_t i=0;i<image->bytes;i++)fprintf(output,"%02x",image->data[i]);
    fputs("\"}",output);
}

JN_POST_STOP_INLINE int jn_post_stop_error(JNPostStopReadProtocol *state,FILE *output,const char *error) {
    fprintf(output,"{\"accepted\":false,\"sequence\":%u,\"error\":\"%s\",\"closed\":%s}\n",
            state->requests,error,state->closed ? "true":"false");
    if(fflush(output) || ferror(output)){state->closed=1;return -1;}
    return state->closed ? 0:1;
}

/* Return1: handled and another line may be offered;0: permanently closed,
 * including a stopped-session rejection that could emit its JSON response;
 * -1: missing state/output or output error, also closed when a state exists.
 * Malformed/denied lines consume request quota. A parsed request reserves both
 * copies' bytes before either read. Even denied requests cannot evade limits.
 * Result/CPU/internal budget preservation is inherited from the checked reader
 * and qualified against the real core by the accompanying tests. */
JN_POST_STOP_INLINE int jn_post_stop_read_line(JNPostStopReadProtocol *state,JNPreparedCPU *cpu,
                                             int irreversibly_stopped,uint64_t now_ns,
                                             const char *line,size_t line_bytes,FILE *output) {
    if(!state || !output){if(state)state->closed=1;return -1;}
    if(state->closed)return 0;
    if(!irreversibly_stopped || !cpu || !cpu->context) {
        state->closed=1;return jn_post_stop_error(state,output,"stopped-session-required");
    }
    if(now_ns<state->started_ns || now_ns<state->last_ns || now_ns-state->started_ns>=JN_POST_STOP_DURATION_NS) {
        state->closed=1;return jn_post_stop_error(state,output,"deadline");
    }
    state->last_ns=now_ns;
    if(state->requests>=JN_POST_STOP_REQUEST_LIMIT || state->captured_bytes>JN_POST_STOP_TOTAL_BYTES) {
        state->closed=1;return jn_post_stop_error(state,output,"quota");
    }
    state->requests++;
    if(state->requests==JN_POST_STOP_REQUEST_LIMIT)state->closed=1;
    uint64_t address;size_t bytes;
    if(!jn_post_stop_read_parse(line,line_bytes,&address,&bytes))return jn_post_stop_error(state,output,"syntax-or-range");
    if(bytes>(JN_POST_STOP_TOTAL_BYTES-state->captured_bytes)/2) {
        state->closed=1;return jn_post_stop_error(state,output,"byte-quota");
    }
    state->captured_bytes+=2*bytes;
    JNTerminalImageObservation first,second;
    int first_admitted=jn_terminal_image_capture(cpu,address,bytes,&first);
    int second_admitted=jn_terminal_image_capture(cpu,address,bytes,&second);
    int matched=first_admitted && second_admitted && first.readable && second.readable &&
        first.address==second.address && first.bytes==second.bytes && !memcmp(first.data,second.data,bytes);
    fprintf(output,"{\"accepted\":true,\"sequence\":%u,\"requestAdmitted\":%s,\"matchedReadableCopies\":%s,\"first\":",
            state->requests,first_admitted && second_admitted ? "true":"false",matched ? "true":"false");
    jn_post_stop_image_print(output,&first);fputs(",\"second\":",output);jn_post_stop_image_print(output,&second);
    fprintf(output,",\"capturedBytesCharged\":%zu,\"closed\":%s}\n",state->captured_bytes,state->closed ? "true":"false");
    if(fflush(output) || ferror(output)){state->closed=1;return -1;}
    return state->closed ? 0:1;
}

#undef JN_POST_STOP_INLINE
#endif
