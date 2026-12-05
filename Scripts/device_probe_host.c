// Exercise the exact device probe implementation as an unsigned Mac process.
// This verifies instructions/rewrite/output only, not iOS execution permission.
#include "../RuntimeDeviceProbe/ExecutionProbe.h"
#include <stdio.h>
#include <string.h>

struct observations { int count; int values[2]; };

static int record(void *context, const char *stage, int error, int value) {
    struct observations *seen = context;
    if (strcmp(stage, "generatedCodeReturned") == 0) {
        if (seen->count < 2) seen->values[seen->count] = value;
        seen->count++;
    }
    // The probe emits fixed stage names, not user-controlled strings.
    fprintf(stderr, "[native-probe] %s errno=%d value=%d\n", stage, error, value);
    return fflush(stderr) == 0;
}

int main(void) {
    struct observations seen = {0};
    int status = pc_probe_run(record, &seen);
    int pass = status == 0 && seen.count == 2 && seen.values[0] == 42 && seen.values[1] == 43;
    printf("{\"scope\":\"MAC TEST\",\"architecture\":\"%s\","
           "\"probeExitCode\":%d,\"observedReturns\":[%d,%d],\"returnCount\":%d,"
           "\"nativeRewritePassed\":%s,\"physicalIPhoneTested\":false}\n",
           pc_probe_architecture(), status, seen.values[0], seen.values[1], seen.count,
           pass ? "true" : "false");
    return pass ? 0 : 1;
}
