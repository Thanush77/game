// JSON-lines native Metal transport for Node integration and rejection tests.
#include "../PCGameRuntime/WebKitGuestEngine/MetalHost.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#import <Foundation/Foundation.h>
int main(void) {
    PCJitFreeMetalProvider p=pc_webkit_metal_public_provider();void *host=pc_webkit_metal_create(&p);
    if(!host)return 2;
    char *line=NULL;size_t capacity=0;
    while(getline(&line,&capacity,stdin)>0) {
        char *reply=!strcmp(line,"stats\n")?pc_webkit_metal_stats(host):pc_webkit_metal_handle(host,line);
        puts(reply?reply:"{\"rejected\":true}");fflush(stdout);free(reply);
    }
    char *final=pc_webkit_metal_destroy(host);fprintf(stderr,"%s\n",final?final:"{}");
    free(final);free(line);return 0;
}
