/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Include the real core to compare private remaining-budget/result state.
 * An owned session is permanently cancelled before any request is accepted. */
#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedPostStopReadPump.h"
#include <assert.h>

static unsigned checks;
static const uint64_t start_ns=UINT64_C(123456789000);
static void state_equal(const JNPreparedSession *session,const JNPreparedCPU *cpu,
                        const JNPreparedResult *result,uint64_t remaining,
                        const JNPreparedGuestSnapshot *snapshot) {
    assert(!memcmp(&session->cpu,cpu,sizeof(*cpu)) && !memcmp(&session->result,result,sizeof(*result)));
    assert(session->context.remaining==remaining);
    JNPreparedGuestSnapshot after={0};assert(jn_prepared_session_inspect((JNPreparedSession*)session,&after));
    assert(!memcmp(&after,snapshot,sizeof(after)));
}
static char *read_response(FILE *file,char *buffer,size_t bytes) {
    assert(!fseek(file,0,SEEK_SET));assert(fgets(buffer,(int)bytes,file));return buffer;
}
static void handle(JNPreparedSession *session,JNPostStopReadProtocol *protocol,const char *line,size_t bytes,
                   uint64_t now,int stopped,int expected,const char *fragment) {
    JNPreparedCPU cpu;JNPreparedResult result;
    memcpy(&cpu,&session->cpu,sizeof(cpu));memcpy(&result,&session->result,sizeof(result));
    uint64_t remaining=session->context.remaining;JNPreparedGuestSnapshot snapshot={0};
    assert(jn_prepared_session_inspect(session,&snapshot));FILE *out=tmpfile();assert(out);
    assert(jn_post_stop_read_line(protocol,&session->cpu,stopped,now,line,bytes,out)==expected);
    state_equal(session,&cpu,&result,remaining,&snapshot);
    if(fragment) {
        char response[18000];assert(strstr(read_response(out,response,sizeof(response)),fragment));
        assert(response[strlen(response)-1]=='\n');assert(!fgets(response,sizeof(response),out));
    } else {assert(!fseek(out,0,SEEK_SET));assert(fgetc(out)==EOF);}
    assert(!fclose(out));checks++;
}
static unsigned check_real_pump(JNPreparedSession *session) {
    unsigned pump_cases=0;
    for(unsigned which=0;which<6;which++) {
        JNPreparedCPU cpu;JNPreparedResult result;JNPreparedGuestSnapshot snapshot={0};
        memcpy(&cpu,&session->cpu,sizeof(cpu));memcpy(&result,&session->result,sizeof(result));
        uint64_t remaining=session->context.remaining;
        assert(jn_prepared_session_inspect(session,&snapshot));
        int input_pipe[2];assert(!pipe(input_pipe));
        char line[81];size_t bytes;
        if(which==2){memset(line,'x',sizeof(line));bytes=sizeof(line);}
        else if(which==5){memcpy(line,"READ 0 1\n",9);bytes=9;}
        else {
            int n=snprintf(line,sizeof(line),"READ 0x%llx 32%s",(unsigned long long)TEST_CODE,which==1 ? "":"\n");
            assert(n>0 && (size_t)n<sizeof(line));bytes=(size_t)n;
        }
        if(which!=3)assert(write(input_pipe[1],line,bytes)==(ssize_t)bytes);
        assert(!close(input_pipe[1]));
        int flags=fcntl(input_pipe[0],F_GETFL);assert(flags>=0);
        if(which==4){assert(!fcntl(input_pipe[0],F_SETFL,flags|O_NONBLOCK));flags|=O_NONBLOCK;}
        FILE *output;int output_pipe[2]={-1,-1};
        if(which==3){assert(!pipe(output_pipe));output=fdopen(output_pipe[1],"w");}
        else output=tmpfile();
        assert(output);JNPostStopReadProtocol protocol;
        int observed=jn_post_stop_read_pump(&session->cpu,1,input_pipe[0],output,&protocol);
        assert(observed==(which==3 ? -1:0) && protocol.closed);
        assert(fcntl(input_pipe[0],F_GETFL)==flags);
        state_equal(session,&cpu,&result,remaining,&snapshot);
        if(which==3) {
            assert(!protocol.requests && !protocol.captured_bytes);
            assert(!fclose(output));char unexpected;
            assert(read(output_pipe[0],&unexpected,1)==0);assert(!close(output_pipe[0]));
        } else {
            char response[18000];assert(!fseek(output,0,SEEK_SET));
            size_t n=fread(response,1,sizeof(response)-1,output);assert(n>0);response[n]=0;
            assert(protocol.requests==1 && response[n-1]=='\n');
            if(which==0 || which==4) {
                assert(protocol.captured_bytes==64 && strstr(response,"\"matchedReadableCopies\":true"));
                assert(strstr(response,"\"error\":\"eof\""));
            } else if(which==5) {
                assert(protocol.captured_bytes==2 && strstr(response,"\"requestAdmitted\":false"));
                assert(strstr(response,"\"error\":\"eof\""));
            } else {
                assert(!protocol.captured_bytes && !strstr(response,"\"accepted\":true"));
                assert(strstr(response,which==1 ? "eof-partial-line":"oversized-line"));
            }
            assert(!fclose(output));
        }
        assert(!close(input_pipe[0]));pump_cases++;checks++;
    }
    return pump_cases;
}
int main(void) {
    int status;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(session && !status);jn_prepared_session_cancel(session);
    JNPreparedResult stopped;assert(jn_prepared_session_step(session,1,&stopped)==JN_PREPARED_CANCELLED);
    session->context.remaining=UINT64_C(1234567);
    for(unsigned i=0;i<16;i++)if(i!=4)session->cpu.reg[i]=UINT64_C(0x1234567887654000)+i;
    memset(session->cpu.xmm,0x9b,sizeof(session->cpu.xmm));session->cpu.flags=0xed7;
    JNPostStopReadProtocol protocol;jn_post_stop_read_init(&protocol,start_ns);
    char command[80];snprintf(command,sizeof(command),"READ 0x%llx 32\n",(unsigned long long)TEST_CODE);
    handle(session,&protocol,command,strlen(command),start_ns,1,1,"\"matchedReadableCopies\":true");
    assert(protocol.requests==1 && protocol.captured_bytes==64 && !protocol.closed);
    snprintf(command,sizeof(command),"READ %llX 1\r\n",(unsigned long long)TEST_DATA);
    handle(session,&protocol,command,strlen(command),start_ns+1,1,1,"\"readable\":true");
    snprintf(command,sizeof(command),"READ 0x%llx 4096\n",(unsigned long long)TEST_CODE);
    handle(session,&protocol,command,strlen(command),start_ns+2,1,1,"\"requestAdmitted\":true,\"matchedReadableCopies\":false");
    snprintf(command,sizeof(command),"READ %llx 1",(unsigned long long)(jn_prepared_base+0x600));
    handle(session,&protocol,command,strlen(command),start_ns+3,1,1,"\"readable\":false");
    const char *outside[]={"READ 0 1\n","READ fffffffffffffffe 1\n","READ 70000000 8\n"};
    for(unsigned i=0;i<3;i++)handle(session,&protocol,outside[i],strlen(outside[i]),start_ns+4+i,1,1,"\"requestAdmitted\":false");
    uint32_t old;
    assert(!jn_prepared_protect_memory(&session->cpu,TEST_CODE,32,1,&old));
    snprintf(command,sizeof(command),"READ %llx 32",(unsigned long long)TEST_CODE);
    handle(session,&protocol,command,strlen(command),start_ns+8,1,1,"\"requestAdmitted\":true,\"matchedReadableCopies\":false");
    assert(!jn_prepared_protect_memory(&session->cpu,TEST_CODE,32,2,&old));
    handle(session,&protocol,command,strlen(command),start_ns+9,1,1,"\"matchedReadableCopies\":true");

    const char *invalid[]={"","READ","read 140001000 4"," READ 140001000 4","READ  140001000 4", "READ 140001000  4",
        "READ -1 4","READ +1 4","READ 0x 4","READ 0xG 4","READ 140001000 -1","READ 140001000 +1",
        "READ 140001000 0","READ 140001000 4097","READ 10000000000000000 1","READ ffffffffffffffff 1",
        "READ fffffffffffffffe 2","READ 140001000 18446744073709551616","READ 140001000 4junk", "READ 140001000 4 extra",
        "READ\t140001000 4","READ 140001000\t4","READ 140001000 4\r","READ 140001000 4\n\n"};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        jn_post_stop_read_init(&protocol,start_ns);
        handle(session,&protocol,invalid[i],strlen(invalid[i]),start_ns,1,1,"\"error\":\"syntax-or-range\"");
        assert(protocol.requests==1 && !protocol.captured_bytes && !protocol.closed);
    }
    const char embedded[]="READ 140001000 4\0ignored";
    jn_post_stop_read_init(&protocol,start_ns);
    handle(session,&protocol,embedded,sizeof(embedded)-1,start_ns,1,1,"\"error\":\"syntax-or-range\"");
    char long_line[81];memset(long_line,'a',sizeof(long_line));
    handle(session,&protocol,long_line,sizeof(long_line),start_ns,1,1,"\"error\":\"syntax-or-range\"");
    jn_post_stop_read_init(&protocol,start_ns);
    snprintf(command,sizeof(command),"READ %llx 4096",(unsigned long long)TEST_CODE);
    for(unsigned i=0;i<JN_POST_STOP_REQUEST_LIMIT;i++)
        handle(session,&protocol,command,strlen(command),start_ns+i,1,i==31?0:1,"\"accepted\":true");
    assert(protocol.closed && protocol.requests==32 && protocol.captured_bytes==262144);
    handle(session,&protocol,command,strlen(command),start_ns+33,1,0,NULL);
    jn_post_stop_read_init(&protocol,start_ns);
    for(unsigned i=0;i<32;i++)handle(session,&protocol,"x",1,start_ns+i,1,i==31?0:1,"\"accepted\":false");
    assert(protocol.requests==32 && protocol.closed && !protocol.captured_bytes);
    jn_post_stop_read_init(&protocol,start_ns);protocol.captured_bytes=JN_POST_STOP_TOTAL_BYTES-1;
    handle(session,&protocol,"READ 140001000 1",16,start_ns,1,0,"\"error\":\"byte-quota\"");
    assert(protocol.captured_bytes==JN_POST_STOP_TOTAL_BYTES-1);
    jn_post_stop_read_init(&protocol,start_ns);
    handle(session,&protocol,command,strlen(command),start_ns+JN_POST_STOP_DURATION_NS-1,1,1,"\"accepted\":true");
    handle(session,&protocol,command,strlen(command),start_ns+JN_POST_STOP_DURATION_NS,1,0,"\"error\":\"deadline\"");
    jn_post_stop_read_init(&protocol,start_ns);
    handle(session,&protocol,command,strlen(command),start_ns-1,1,0,"\"error\":\"deadline\"");
    jn_post_stop_read_init(&protocol,start_ns);
    handle(session,&protocol,command,strlen(command),start_ns+10,1,1,"\"accepted\":true");
    handle(session,&protocol,command,strlen(command),start_ns+9,1,0,"\"error\":\"deadline\"");
    jn_post_stop_read_init(&protocol,start_ns);
    handle(session,&protocol,command,strlen(command),start_ns,0,0,"\"error\":\"stopped-session-required\"");
    jn_post_stop_read_init(&protocol,start_ns);FILE *out=tmpfile();assert(out);
    assert(jn_post_stop_read_line(&protocol,NULL,1,start_ns,command,strlen(command),out)==0 && protocol.closed);checks++;
    assert(jn_post_stop_read_line(NULL,&session->cpu,1,start_ns,command,strlen(command),out)==-1);checks++;
    jn_post_stop_read_init(&protocol,start_ns);
    assert(jn_post_stop_read_line(&protocol,&session->cpu,1,start_ns,command,strlen(command),NULL)==-1 && protocol.closed);checks++;
    assert(!fclose(out));
    uint64_t address=0;size_t length=0;
    assert(!jn_post_stop_read_parse(NULL,4,&address,&length));
    assert(!jn_post_stop_read_parse("READ 1 1",8,NULL,&length));
    assert(!jn_post_stop_read_parse("READ 1 1",8,&address,NULL));checks+=3;
    unsigned pump_cases=check_real_pump(session);assert(pump_cases==6);
    jn_prepared_session_destroy(session);
    printf("{\"cases\":%u,\"wholeCPUResultSnapshotAndRemainingUnchanged\":true,\"requestLimit\":32,"
           "\"rangeLimit\":4096,\"bothCopiesByteLimit\":262144,\"deadlineNanoseconds\":30000000000,"
           "\"realCheckedReaderUsed\":true,\"guestWasPermanentlyCancelled\":true,"
           "\"realPumpEndToEndCases\":%u,\"inputFlagsRestored\":true,\"gameExecuted\":false}\n",checks,pump_cases);
}
