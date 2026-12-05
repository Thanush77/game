#include <windows.h>
volatile DWORD EnvQueryResults[10];
char EnvQueryOutput[16];
__attribute__((noreturn)) void EnvironmentVariableMain(void) {
    SetLastError(0x12345678);
    EnvQueryResults[0]=GetEnvironmentVariableA("RAD_NO_SET_THREAD_NAMES",0,0);
    EnvQueryResults[1]=GetLastError();
    EnvQueryResults[2]=GetEnvironmentVariableA("rad_no_set_thread_names",EnvQueryOutput,1);
    EnvQueryResults[3]=GetLastError();
    EnvQueryResults[4]=GetEnvironmentVariableA("RAD_NO_SET_THREAD_NAMES",EnvQueryOutput,2);
    EnvQueryResults[5]=GetLastError();
    EnvQueryResults[6]=GetEnvironmentVariableA("MISSING",EnvQueryOutput,16);
    EnvQueryResults[7]=GetLastError();
    ExitProcess(EnvQueryResults[0]==2 && EnvQueryResults[1]==0x12345678 &&
        EnvQueryResults[2]==2 && EnvQueryResults[3]==0x12345678 &&
        EnvQueryResults[4]==1 && EnvQueryResults[5]==0x12345678 &&
        EnvQueryResults[6]==0 && EnvQueryResults[7]==ERROR_ENVVAR_NOT_FOUND &&
        EnvQueryOutput[0]=='1' && !EnvQueryOutput[1] ? 0:1);
}
