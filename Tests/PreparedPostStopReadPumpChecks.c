/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Standalone pump/framing tests, intentionally without the guest runtime.
 * The mock below does NOT qualify image reads: PreparedPostStopReadProtocolChecks
 * owns actual-core admission/state-preservation tests. Compile/run only in the
 * sole owner's build lane. Writing this source is not a passing qualification. */
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

/* Replace only the protocol dependency, retaining its public field names and
 * limits. The real pump header and all its native POSIX operations are tested. */
#define JSNOW_POST_STOP_READ_PROTOCOL_H
#define JN_POST_STOP_REQUEST_LIMIT 32U
#define JN_POST_STOP_LINE_BYTES 80U
#define JN_POST_STOP_DURATION_NS UINT64_C(30000000000)
typedef struct {void *context;uint64_t sentinel;} JNPreparedCPU;
typedef struct {
    uint64_t started_ns,last_ns;
    size_t captured_bytes;
    unsigned requests,closed;
} JNPostStopReadProtocol;
static unsigned offered_lines,denied_lines;
static char last_line[JN_POST_STOP_LINE_BYTES+1];
static size_t last_line_bytes;
static void jn_post_stop_read_init(JNPostStopReadProtocol *state,uint64_t now_ns) {
    memset(state,0,sizeof(*state));state->started_ns=state->last_ns=now_ns;
}
static int jn_post_stop_error(JNPostStopReadProtocol *state,FILE *output,const char *error) {
    if(fprintf(output,"{\"error\":\"%s\",\"sequence\":%u,\"closed\":%u}\n",
               error,state->requests,state->closed)<0 || fflush(output))return -1;
    return state->closed ? 0:1;
}
static int jn_post_stop_read_line(JNPostStopReadProtocol *state,JNPreparedCPU *cpu,
        int stopped,uint64_t now_ns,const char *line,size_t bytes,FILE *output) {
    assert(cpu && cpu->context && stopped && !state->closed);
    assert(now_ns>=state->last_ns && now_ns-state->started_ns<JN_POST_STOP_DURATION_NS);
    assert(bytes && bytes<=JN_POST_STOP_LINE_BYTES && line[bytes-1]=='\n');
    offered_lines++;state->last_ns=now_ns;state->requests++;
    if(state->requests==JN_POST_STOP_REQUEST_LIMIT)state->closed=1;
    memcpy(last_line,line,bytes);last_line[bytes]=0;last_line_bytes=bytes;
    int denied=bytes>=7 && !memcmp(line,"READ 0 ",7);
    denied_lines+=(unsigned)denied;
    if(fprintf(output,"{\"mockOffered\":%u,\"denied\":%u}\n",offered_lines,denied)<0 || fflush(output))return -1;
    return state->closed ? 0:1;
}
#include "PreparedPostStopReadPump.h"

typedef struct {
    const char *input;size_t input_bytes,position;
    uint64_t now,start,advance_first_read_ns;
    unsigned clock_calls,wait_calls,read_calls,get_calls,set_calls,regular_calls;
    int flags,original_flags,regular,get_failure,set_failure_on,read_failure_on;
    int wait_interrupt_on,read_interrupt_on,read_again_on,poll_error_on,poll_invalid_on;
    int clock_failure_on,clock_rollback_on,rollback_after_read;
    int expire_on_wait,expire_on_read,expire_after_bytes,silent_open;
    int last_timeout,min_timeout,max_timeout;
} FakeIO;

static int fake_now(void *context,uint64_t *now_ns) {
    FakeIO *fake=context;fake->clock_calls++;
    if((int)fake->clock_calls==fake->clock_failure_on)return 0;
    if((int)fake->clock_calls==fake->clock_rollback_on)fake->now--;
    else fake->now++;
    *now_ns=fake->now;return 1;
}
static int fake_get(void *context,int fd) {
    FakeIO *fake=context;(void)fd;fake->get_calls++;
    if(fake->get_failure){errno=EBADF;return -1;}return fake->flags;
}
static int fake_set(void *context,int fd,int flags) {
    FakeIO *fake=context;(void)fd;fake->set_calls++;
    if((int)fake->set_calls==fake->set_failure_on){errno=EIO;return -1;}
    fake->flags=flags;return 0;
}
static int fake_regular(void *context,FILE *output) {
    FakeIO *fake=context;(void)output;fake->regular_calls++;return fake->regular;
}
static int fake_wait(void *context,int fd,int timeout_ms,short *events) {
    FakeIO *fake=context;(void)fd;fake->wait_calls++;
    assert(fake->flags&O_NONBLOCK);
    assert(timeout_ms>=0 && timeout_ms<=30000);
    fake->last_timeout=timeout_ms;
    if(!fake->min_timeout || timeout_ms<fake->min_timeout)fake->min_timeout=timeout_ms;
    if(timeout_ms>fake->max_timeout)fake->max_timeout=timeout_ms;
    *events=0;
    if((int)fake->wait_calls==fake->expire_on_wait ||
       (fake->expire_after_bytes>=0 && fake->position>=(size_t)fake->expire_after_bytes) || fake->silent_open) {
        fake->now=fake->start+JN_POST_STOP_DURATION_NS;return 0;
    }
    if((int)fake->wait_calls==fake->wait_interrupt_on){errno=EINTR;return -1;}
    if((int)fake->wait_calls==fake->poll_error_on){errno=EIO;return -1;}
    if((int)fake->wait_calls==fake->poll_invalid_on){*events=POLLNVAL;return 1;}
    *events=fake->position<fake->input_bytes ? POLLIN:POLLHUP;return 1;
}
static ssize_t fake_read(void *context,int fd,void *bytes,size_t count) {
    FakeIO *fake=context;(void)fd;fake->read_calls++;assert(count==1);
    assert(fake->flags&O_NONBLOCK);
    if((int)fake->read_calls==fake->read_interrupt_on){errno=EINTR;return -1;}
    if((int)fake->read_calls==fake->read_again_on){errno=EAGAIN;return -1;}
    if((int)fake->read_calls==fake->read_failure_on){errno=EIO;return -1;}
    if(fake->position==fake->input_bytes)return 0;
    *(char *)bytes=fake->input[fake->position++];
    if(fake->read_calls==1)fake->now+=fake->advance_first_read_ns;
    if((int)fake->read_calls==fake->expire_on_read)fake->now=fake->start+JN_POST_STOP_DURATION_NS;
    if(fake->rollback_after_read){fake->now-=2;fake->rollback_after_read=0;}
    return 1;
}
static FakeIO fake_new(const char *input) {
    FakeIO fake;memset(&fake,0,sizeof(fake));fake.input=input;fake.input_bytes=strlen(input);
    fake.now=fake.start=UINT64_C(100000000000);fake.regular=1;
    fake.flags=fake.original_flags=O_RDONLY;fake.expire_after_bytes=-1;return fake;
}
static void reset_protocol_mock(void) {
    offered_lines=denied_lines=0;last_line_bytes=0;memset(last_line,0,sizeof(last_line));
}
static int run_fake(FakeIO *fake,int stopped,JNPostStopReadProtocol *state,FILE **output) {
    reset_protocol_mock();*output=tmpfile();assert(*output);
    JNPostStopReadPumpIO io={fake,fake_now,fake_get,fake_set,fake_regular,fake_wait,fake_read};
    JNPreparedCPU cpu={fake,UINT64_C(0xa51276de)};JNPreparedCPU before=cpu;
    int result=jn_post_stop_read_pump_with_io(&cpu,stopped,17,*output,state,&io);
    assert(!memcmp(&cpu,&before,sizeof(cpu)));
    return result;
}
static int output_has(FILE *output,const char *wanted) {
    assert(!fflush(output));rewind(output);char text[8192];size_t bytes=fread(text,1,sizeof(text)-1,output);
    text[bytes]=0;return strstr(text,wanted)!=NULL;
}

static void check_complete_and_denied(void) {
    FakeIO fake=fake_new("READ 140001000 1\nREAD 0 1\r\n");
    fake.wait_interrupt_on=1;fake.read_interrupt_on=1;fake.read_again_on=2;
    JNPostStopReadProtocol state;FILE *output;
    assert(!run_fake(&fake,1,&state,&output));
    assert(offered_lines==2 && denied_lines==1 && state.requests==2 && state.closed);
    assert(last_line_bytes==10 && !memcmp(last_line,"READ 0 1\r\n",10));
    assert(fake.position==fake.input_bytes && fake.flags==fake.original_flags && fake.set_calls==2);
    assert(output_has(output,"\"error\":\"eof\""));fclose(output);
}
static void check_partial_eof_and_deadline(void) {
    JNPostStopReadProtocol state;FILE *output;
    FakeIO fake=fake_new("READ 140001000 1");
    assert(!run_fake(&fake,1,&state,&output));
    assert(!offered_lines && state.requests==1 && state.closed);
    assert(output_has(output,"eof-partial-line") && fake.flags==fake.original_flags);fclose(output);
    fake=fake_new("READ 140001000 1\n");fake.expire_after_bytes=4;
    assert(!run_fake(&fake,1,&state,&output));
    assert(!offered_lines && !state.requests && fake.position==4 && state.closed);
    assert(output_has(output,"deadline") && fake.flags==fake.original_flags);fclose(output);
    fake=fake_new("");fake.silent_open=1;
    assert(!run_fake(&fake,1,&state,&output));
    assert(!fake.read_calls && fake.wait_calls==1 && !offered_lines && state.closed);
    assert(output_has(output,"deadline"));fclose(output);
}
static void check_clock_boundaries(void) {
    JNPostStopReadProtocol state;FILE *output;
    FakeIO fake=fake_new("READ 140001000 1\n");fake.expire_on_wait=1;
    assert(!run_fake(&fake,1,&state,&output));
    assert(!fake.read_calls && !offered_lines && output_has(output,"deadline"));fclose(output);
    fake=fake_new("READ 140001000 1\n");fake.rollback_after_read=1;
    assert(!run_fake(&fake,1,&state,&output));
    assert(fake.position==1 && !offered_lines && state.closed && output_has(output,"deadline"));fclose(output);
    fake=fake_new("\n");fake.expire_on_read=1;
    assert(!run_fake(&fake,1,&state,&output));
    assert(fake.position==1 && !offered_lines && !state.requests && output_has(output,"deadline"));fclose(output);
    fake=fake_new("R");fake.advance_first_read_ns=UINT64_C(29500000000);
    assert(!run_fake(&fake,1,&state,&output));
    assert(!offered_lines && fake.max_timeout==29999 && fake.min_timeout<=499);
    assert(output_has(output,"eof-partial-line"));fclose(output);
    fake=fake_new("READ 140001000 1\n");fake.clock_failure_on=3;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(state.closed && !offered_lines && output_has(output,"clock") && fake.flags==fake.original_flags);fclose(output);
}
static void check_oversize_and_quota(void) {
    char input[160];memset(input,'x',81);strcpy(input+81,"\nREAD 140001000 1\n");
    FakeIO fake=fake_new(input);JNPostStopReadProtocol state;FILE *output;
    assert(!run_fake(&fake,1,&state,&output));
    assert(fake.position==81 && !offered_lines && state.requests==1 && state.closed);
    assert(output_has(output,"oversized-line") && fake.flags==fake.original_flags);fclose(output);
    /* Exactly80bytes includingLF is a complete line; the protocol decides
     * whether its syntax is acceptable. The pump never silently truncates it. */
    memset(input,'x',79);input[79]='\n';input[80]=0;fake=fake_new(input);
    assert(!run_fake(&fake,1,&state,&output));
    assert(offered_lines==1 && last_line_bytes==80 && state.requests==1);fclose(output);
    char many[1024];many[0]=0;
    for(unsigned i=0;i<33;i++)strcat(many,"READ 140001000 1\n");
    fake=fake_new(many);
    assert(!run_fake(&fake,1,&state,&output));
    assert(offered_lines==32 && state.requests==32 && state.closed);
    assert(fake.position==32*strlen("READ 140001000 1\n") && fake.position<fake.input_bytes);
    assert(fake.flags==fake.original_flags);fclose(output);
}
static void check_setup_and_io_failures(void) {
    JNPostStopReadProtocol state;FILE *output;
    FakeIO fake=fake_new("");fake.regular=0;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(state.closed && !fake.clock_calls && !fake.get_calls && !fake.wait_calls);fclose(output);
    fake=fake_new("");assert(run_fake(&fake,0,&state,&output)==-1);
    assert(state.closed && !fake.get_calls && output_has(output,"stopped-session-required"));fclose(output);
    fake=fake_new("");fake.get_failure=1;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(!fake.set_calls && !fake.wait_calls && output_has(output,"input-flags"));fclose(output);
    fake=fake_new("");fake.set_failure_on=1;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(fake.set_calls==1 && !fake.wait_calls && output_has(output,"input-nonblocking"));fclose(output);
    fake=fake_new("");fake.set_failure_on=2;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(fake.set_calls==2 && state.closed && output_has(output,"input-flags-restore"));fclose(output);
    fake=fake_new("");fake.flags=fake.original_flags=O_RDONLY|O_NONBLOCK;
    assert(!run_fake(&fake,1,&state,&output));
    assert(!fake.set_calls && fake.flags==fake.original_flags);fclose(output);
    fake=fake_new("");fake.poll_error_on=1;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(!fake.read_calls && fake.flags==fake.original_flags && output_has(output,"input-poll"));fclose(output);
    fake=fake_new("");fake.poll_invalid_on=1;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(!fake.read_calls && fake.flags==fake.original_flags && output_has(output,"input-poll"));fclose(output);
    fake=fake_new("R");fake.read_failure_on=1;
    assert(run_fake(&fake,1,&state,&output)==-1);
    assert(!offered_lines && fake.flags==fake.original_flags && output_has(output,"input-read"));fclose(output);
}
static void check_real_pipe_and_output_contract(void) {
    int descriptors[2];assert(!pipe(descriptors));
    const char line[]="READ 140001000 1\n";
    assert(write(descriptors[1],line,sizeof(line)-1)==(ssize_t)(sizeof(line)-1));
    assert(!close(descriptors[1]));int before_flags=fcntl(descriptors[0],F_GETFL);assert(before_flags>=0);
    FILE *output=tmpfile();assert(output);JNPreparedCPU cpu={&descriptors,17};JNPostStopReadProtocol state;
    reset_protocol_mock();assert(!jn_post_stop_read_pump(&cpu,1,descriptors[0],output,&state));
    assert(offered_lines==1 && state.closed && output_has(output,"eof"));
    assert(fcntl(descriptors[0],F_GETFL)==before_flags);assert(!close(descriptors[0]));fclose(output);
    /* A pipe output is rejected before polling or printing. No consumer can
     * keep the pump trapped in a blocking stdio flush. */
    assert(!pipe(descriptors));output=fdopen(descriptors[1],"w");assert(output);
    reset_protocol_mock();assert(jn_post_stop_read_pump(&cpu,1,descriptors[0],output,&state)==-1);
    assert(state.closed && !offered_lines);fclose(output);assert(!close(descriptors[0]));
}
int main(void) {
    check_complete_and_denied();check_partial_eof_and_deadline();check_clock_boundaries();
    check_oversize_and_quota();check_setup_and_io_failures();check_real_pipe_and_output_contract();
    puts("post-stop pump framing/I/O checks passed; mock protocol, no guest execution or image qualification");
    return 0;
}
