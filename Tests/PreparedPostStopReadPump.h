/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Optional LOCAL diagnostic input after the owner has irrevocably finished
 * execution and flushed its final result. Never call a guest step/resume after
 * this pump. Output must be a regular file, not an undrained pipe or terminal.
 * This is input framing/deadline plumbing; the protocol owns image admission.
 * The input descriptor must have one owner (no concurrent reads/flag changes).
 * No product command channel, guest writes, backend calls or host pointers. */
#ifndef JSNOW_POST_STOP_READ_PUMP_H
#define JSNOW_POST_STOP_READ_PUMP_H
#include "PreparedPostStopReadProtocol.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

#define JN_POST_STOP_PUMP_INLINE static inline __attribute__((unused))

/* Injection exists only for deterministic framing/I/O tests. Production uses
 * jn_post_stop_read_pump(), whose operations below are fixed POSIX operations.
 * read_input is always asked for exactly one byte: no following command is
 * consumed after a quota/close boundary. These callbacks never receive a CPU. */
typedef struct {
    void *context;
    int (*now_ns)(void *,uint64_t *);
    int (*get_flags)(void *,int);
    int (*set_flags)(void *,int,int);
    int (*output_is_regular)(void *,FILE *);
    int (*wait_input)(void *,int,int,short *);
    ssize_t (*read_input)(void *,int,void *,size_t);
} JNPostStopReadPumpIO;

JN_POST_STOP_PUMP_INLINE int jn_post_stop_pump_now(void *unused,uint64_t *now_ns) {
    (void)unused;struct timespec stamp;
    if(clock_gettime(CLOCK_MONOTONIC,&stamp) || stamp.tv_sec<0 || stamp.tv_nsec<0 ||
       stamp.tv_nsec>=1000000000L ||
       (uint64_t)stamp.tv_sec>(UINT64_MAX-(uint64_t)stamp.tv_nsec)/UINT64_C(1000000000))return 0;
    *now_ns=(uint64_t)stamp.tv_sec*UINT64_C(1000000000)+(uint64_t)stamp.tv_nsec;return 1;
}
JN_POST_STOP_PUMP_INLINE int jn_post_stop_pump_get_flags(void *unused,int fd) {
    (void)unused;return fcntl(fd,F_GETFL);
}
JN_POST_STOP_PUMP_INLINE int jn_post_stop_pump_set_flags(void *unused,int fd,int flags) {
    (void)unused;return fcntl(fd,F_SETFL,flags);
}
JN_POST_STOP_PUMP_INLINE int jn_post_stop_pump_output_regular(void *unused,FILE *output) {
    (void)unused;struct stat status;int fd=fileno(output);
    return fd>=0 && !fstat(fd,&status) && S_ISREG(status.st_mode);
}
JN_POST_STOP_PUMP_INLINE int jn_post_stop_pump_wait(void *unused,int fd,int timeout_ms,short *events) {
    (void)unused;struct pollfd descriptor={fd,POLLIN,0};
    int result=poll(&descriptor,1,timeout_ms);*events=descriptor.revents;return result;
}
JN_POST_STOP_PUMP_INLINE ssize_t jn_post_stop_pump_read(void *unused,int fd,void *bytes,size_t count) {
    (void)unused;return read(fd,bytes,count);
}

JN_POST_STOP_PUMP_INLINE int jn_post_stop_pump_close(JNPostStopReadProtocol *state,
                                                    FILE *output,const char *error,int result) {
    state->closed=1;
    return jn_post_stop_error(state,output,error)<0 ? -1:result;
}

/* A clock sample is checked after poll and read as well as before the wait.
 * last_ns includes partial-input observations, so rollback during a partial
 * line cannot hide between two completed protocol requests. */
JN_POST_STOP_PUMP_INLINE int jn_post_stop_pump_time(JNPostStopReadProtocol *state,
                                                   const JNPostStopReadPumpIO *io,
                                                   FILE *output,uint64_t *now_ns) {
    if(!io->now_ns(io->context,now_ns))return jn_post_stop_pump_close(state,output,"clock",-1);
    if(*now_ns<state->started_ns || *now_ns<state->last_ns ||
       *now_ns-state->started_ns>=JN_POST_STOP_DURATION_NS)
        return jn_post_stop_pump_close(state,output,"deadline",0);
    state->last_ns=*now_ns;return 1;
}

/* Return0: permanently closed (including EOF/deadline/quota/oversize).
 * Return-1: invalid setup or I/O failure. An unsafe/non-regular output receives
 * no response. A successfully changed input flag is restored on every exit;
 * restoration failure is explicit and returns-1. FILE/regular-file writes and
 * checked image copies are ordinary synchronous OS operations. Each input poll
 * timeout is at most the remaining deadline; time is rechecked before reads
 * and admission, including after scheduler delays. */
JN_POST_STOP_PUMP_INLINE int jn_post_stop_read_pump_with_io(
        JNPreparedCPU *cpu,int irreversibly_stopped,int input_fd,FILE *output,
        JNPostStopReadProtocol *state,const JNPostStopReadPumpIO *io) {
    if(!state)return -1;
    jn_post_stop_read_init(state,0);state->closed=1;
    if(!output || !io || !io->now_ns || !io->get_flags || !io->set_flags ||
       !io->output_is_regular || !io->wait_input || !io->read_input || input_fd<0 ||
       !io->output_is_regular(io->context,output))return -1;
    if(fflush(output) || ferror(output))return -1;
    uint64_t now_ns;
    if(!io->now_ns(io->context,&now_ns))return jn_post_stop_pump_close(state,output,"clock",-1);
    jn_post_stop_read_init(state,now_ns);
    if(!irreversibly_stopped || !cpu || !cpu->context)
        return jn_post_stop_pump_close(state,output,"stopped-session-required",-1);
    int original_flags=io->get_flags(io->context,input_fd),changed_flags=0,result=0;
    if(original_flags<0)return jn_post_stop_pump_close(state,output,"input-flags",-1);
    if(!(original_flags&O_NONBLOCK)) {
        if(io->set_flags(io->context,input_fd,original_flags|O_NONBLOCK)<0)
            return jn_post_stop_pump_close(state,output,"input-nonblocking",-1);
        changed_flags=1;
    }
    char line[JN_POST_STOP_LINE_BYTES+1];size_t used=0;
    while(!state->closed) {
        result=jn_post_stop_pump_time(state,io,output,&now_ns);if(result<=0)break;
        uint64_t remaining=JN_POST_STOP_DURATION_NS-(now_ns-state->started_ns);
        /* Round DOWN: a final sub-millisecond remainder uses poll(...,0).
         * No individual wait is deliberately longer than the time left. */
        int timeout_ms=(int)(remaining/UINT64_C(1000000));
        short events=0;int ready=io->wait_input(io->context,input_fd,timeout_ms,&events);
        int wait_error=errno;
        result=jn_post_stop_pump_time(state,io,output,&now_ns);if(result<=0)break;
        if(ready<0) {
            if(wait_error==EINTR)continue;
            result=jn_post_stop_pump_close(state,output,"input-poll",-1);break;
        }
        if(!ready)continue;
        if((events&(POLLERR|POLLNVAL)) || !(events&(POLLIN|POLLHUP))) {
            result=jn_post_stop_pump_close(state,output,"input-poll",-1);break;
        }
        char byte;ssize_t got=io->read_input(io->context,input_fd,&byte,1);int read_error=errno;
        result=jn_post_stop_pump_time(state,io,output,&now_ns);if(result<=0)break;
        if(got<0) {
            if(read_error==EINTR || read_error==EAGAIN || read_error==EWOULDBLOCK)continue;
            result=jn_post_stop_pump_close(state,output,"input-read",-1);break;
        }
        if(!got) {
            /* An EOF fragment is never offered as a complete protocol line. */
            if(used && state->requests<JN_POST_STOP_REQUEST_LIMIT)state->requests++;
            result=jn_post_stop_pump_close(state,output,used ? "eof-partial-line":"eof",0);break;
        }
        if(got!=1) {result=jn_post_stop_pump_close(state,output,"input-read",-1);break;}
        line[used++]=byte;
        if(used>JN_POST_STOP_LINE_BYTES) {
            /* Close at byte81 instead of draining an unbounded unterminated
             * line or treating its suffix as another command. */
            if(state->requests<JN_POST_STOP_REQUEST_LIMIT)state->requests++;
            result=jn_post_stop_pump_close(state,output,"oversized-line",0);break;
        }
        if(byte=='\n') {
            result=jn_post_stop_read_line(state,cpu,irreversibly_stopped,now_ns,line,used,output);
            used=0;if(result<=0)break;
        }
    }
    if(changed_flags && io->set_flags(io->context,input_fd,original_flags)<0)
        return jn_post_stop_pump_close(state,output,"input-flags-restore",-1);
    return result<0 ? -1:0;
}

JN_POST_STOP_PUMP_INLINE int jn_post_stop_read_pump(
        JNPreparedCPU *cpu,int irreversibly_stopped,int input_fd,FILE *output,
        JNPostStopReadProtocol *state) {
    const JNPostStopReadPumpIO io={NULL,jn_post_stop_pump_now,jn_post_stop_pump_get_flags,
        jn_post_stop_pump_set_flags,jn_post_stop_pump_output_regular,
        jn_post_stop_pump_wait,jn_post_stop_pump_read};
    return jn_post_stop_read_pump_with_io(cpu,irreversibly_stopped,input_fd,output,state,&io);
}

#undef JN_POST_STOP_PUMP_INLINE
#endif
