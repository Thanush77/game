#include "AndroidSystemEmulator.h"
#include <dlfcn.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/sysctl.h>
#include <sys/types.h>
#include <unistd.h>
#include <crt_externs.h>
#include <poll.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>

int pc_android_system_prepare_graphics(const char *directory) {
    if (!directory || strlen(directory)>3500) return -1;
    char path[4096];
    if (setenv("ANGLE_DEFAULT_PLATFORM","metal",1)) return -1;
    snprintf(path,sizeof(path),"%s/GLESv2.framework/GLESv2",directory);
    if (!dlopen(path,RTLD_NOW|RTLD_GLOBAL)) return -1;
    snprintf(path,sizeof(path),"%s/EGL.framework/EGL",directory);
    return dlopen(path,RTLD_NOW|RTLD_GLOBAL) ? 0 : -1;
}

int pc_android_system_debugger_state(void) {
    int mib[] = {CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()};
    struct kinfo_proc info = {0}; size_t size = sizeof(info);
    if (sysctl(mib, 4, &info, &size, NULL, 0)) return -1;
    return !!(info.kp_proc.p_flag & P_TRACED);
}

int pc_android_system_run(const char *framework, unsigned argc,
                          const char *const *argv, const char *console_path) {
    static atomic_bool used = 0;
    if (!framework || !console_path || !argv || argc < 2 || argc > 128) return -1;
    if (atomic_exchange(&used, 1)) return -2;
    int capture = open(console_path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (capture < 0) return -3;
    int oldout = dup(STDOUT_FILENO), olderr = dup(STDERR_FILENO);
    if (oldout < 0 || olderr < 0) {
        if (oldout >= 0) close(oldout);
        if (olderr >= 0) close(olderr);
        close(capture); return -3;
    }
    fflush(NULL);
    dup2(capture, STDOUT_FILENO); dup2(capture, STDERR_FILENO); close(capture);
    void *handle = dlopen(framework, RTLD_NOW | RTLD_LOCAL);
    int result = -4;
    if (!handle) fprintf(stderr, "QEMU framework load failed: %s\n", dlerror());
    else {
        int (*initialize)(int, const char *[], const char *[]) = dlsym(handle, "qemu_init");
        void (*loop)(void) = dlsym(handle, "qemu_main_loop");
        void (*cleanup)(void) = dlsym(handle, "qemu_cleanup");
        if (initialize && loop && cleanup) {
            result = initialize((int)argc, (const char **)argv, (const char **)*_NSGetEnviron());
            if (result == 0) { loop(); cleanup(); }
        } else fprintf(stderr, "Required QEMU lifecycle exports missing\n");
        // QEMU process-global/thread state makes dlclose/reinitialization unsafe.
    }
    fflush(NULL);
    dup2(oldout, STDOUT_FILENO); dup2(olderr, STDERR_FILENO);
    close(oldout); close(olderr);
    return result;
}

static int qmp_line(int fd, char *line, size_t capacity) {
    size_t used = 0;
    while (used < capacity-1) {
        struct pollfd ready = {fd, POLLIN, 0};
        if (poll(&ready, 1, 1500) != 1) return -1;
        ssize_t n = read(fd, line+used, 1);
        if (n != 1) return -1;
        if (line[used++] == '\n') { line[used] = 0; return strstr(line,"\"error\"") ? -1 : 0; }
    }
    return -1;
}

static int qmp_reply(int fd) {
    char line[8192];
    return qmp_line(fd,line,sizeof(line));
}

static int qmp_send(int fd, const char *message) {
    size_t n=strlen(message), sent=0;
    while(sent<n) {
        ssize_t got=write(fd,message+sent,n-sent);
        if(got<=0)return -1;
        sent+=(size_t)got;
    }
    return 0;
}

static int qmp_connect(const char *socket_path) {
    struct sockaddr_un address = {0};
    if (!socket_path || strlen(socket_path) >= sizeof(address.sun_path)) return -1;
    address.sun_family = AF_UNIX;
    memcpy(address.sun_path, socket_path, strlen(socket_path)+1);
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    int no_sigpipe = 1;
    setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &no_sigpipe, sizeof(no_sigpipe));
    if (connect(fd, (struct sockaddr *)&address, sizeof(address)) || qmp_reply(fd)) {
        close(fd); return -1;
    }
    return fd;
}

static int qmp_command(int fd, const char *command, char *reply, size_t capacity) {
    if (qmp_send(fd, command)) return -1;
    // Events can precede a command response. Never mistake an event for it.
    for (unsigned i=0; i<8; i++) {
        if (qmp_line(fd, reply, capacity)) return -1;
        if (strstr(reply, "\"return\"")) return 0;
    }
    return -1;
}

int pc_android_system_qmp(const char *socket_path, const char *command,
                          char *reply, size_t capacity) {
    if (!command || !reply || capacity < 2 || capacity > 131072 ||
        strlen(command) > 4096 || strchr(command, '\n') || strchr(command, '\r')) return -1;
    reply[0] = 0;
    int fd = qmp_connect(socket_path);
    if (fd < 0) return -1;
    char handshake[8192];
    int result = qmp_command(fd, "{\"execute\":\"qmp_capabilities\"}\r\n", handshake, sizeof(handshake));
    if (!result) {
        if (qmp_send(fd, command) || qmp_send(fd, "\r\n")) result = -1;
        else {
            result = -1;
            for (unsigned i = 0; i < 16; i++) {
                if (qmp_line(fd, reply, capacity)) break;
                if (strstr(reply, "\"return\"")) { result = 0; break; }
            }
        }
    }
    close(fd);
    return result;
}

int pc_android_system_observe(const char *socket_path) {
    static atomic_bool observing = 0;
    if (atomic_exchange(&observing, 1)) return -1;
    int result = -1, fd = qmp_connect(socket_path);
    char reply[16384];
    if (fd >= 0 && !qmp_command(fd, "{\"execute\":\"qmp_capabilities\"}\r\n", reply, sizeof(reply))) {
        const char *commands[] = {
            "{\"execute\":\"query-status\"}\r\n",
            "{\"execute\":\"query-cpus-fast\"}\r\n",
            "{\"execute\":\"human-monitor-command\",\"arguments\":{\"command-line\":\"info jit\"}}\r\n",
            "{\"execute\":\"human-monitor-command\",\"arguments\":{\"command-line\":\"info registers\"}}\r\n"
        };
        result = 0;
        for (unsigned i=0; i<sizeof(commands)/sizeof(commands[0]); i++) {
            if (qmp_command(fd, commands[i], reply, sizeof(reply))) { result=-1; break; }
            fprintf(stderr, "HALLOW_VM_OBSERVATION %u %s", i, reply);
        }
    }
    if (result) fprintf(stderr, "HALLOW_VM_OBSERVATION_FAILED\n");
    fflush(stderr);
    if (fd >= 0) close(fd);
    atomic_store(&observing, 0);
    return result;
}

int pc_android_system_request_stop(const char *socket_path) {
    static atomic_bool stopping = 0;
    struct sockaddr_un address = {0};
    if (!socket_path || strlen(socket_path) >= sizeof(address.sun_path)) return -1;
    if(atomic_exchange(&stopping,1))return -1;
    address.sun_family = AF_UNIX;
    memcpy(address.sun_path,socket_path,strlen(socket_path)+1);
    int fd=socket(AF_UNIX,SOCK_STREAM,0);
    if(fd<0){atomic_store(&stopping,0);return -1;}
    int no_sigpipe=1;
    setsockopt(fd,SOL_SOCKET,SO_NOSIGPIPE,&no_sigpipe,sizeof(no_sigpipe));
    int result=-1;
    if(connect(fd,(struct sockaddr *)&address,sizeof(address))==0 && qmp_reply(fd)==0 &&
       qmp_send(fd,"{\"execute\":\"qmp_capabilities\"}\r\n")==0 && qmp_reply(fd)==0) {
        char stats[16384];
        if(qmp_send(fd,"{\"execute\":\"human-monitor-command\",\"arguments\":{\"command-line\":\"info jit\"}}\r\n")==0 &&
           qmp_line(fd,stats,sizeof(stats))==0) {
            fprintf(stderr,"HALLOW_TRANSLATION_CACHE_STATS %s",stats);fflush(stderr);
        }
        if(qmp_send(fd,"{\"execute\":\"quit\"}\r\n")==0)result=0;
    }
    close(fd);if(result)atomic_store(&stopping,0);return result;
}
