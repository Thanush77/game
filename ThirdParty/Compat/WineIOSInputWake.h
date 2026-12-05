/* SPDX-License-Identifier: LGPL-2.1-or-later */
#ifndef PC_WINE_IOS_INPUT_WAKE_H
#define PC_WINE_IOS_INPUT_WAKE_H
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>

/* A nonblocking, level-triggered wake source; event data stays in the ring. */
static inline int pc_wine_input_pipe(int fd[2])
{
    if (pipe(fd)) return -1;
    for (int i = 0; i < 2; i++) {
        int flags = fcntl(fd[i], F_GETFL);
        if (flags < 0 || fcntl(fd[i], F_SETFL, flags | O_NONBLOCK) < 0 ||
            fcntl(fd[i], F_SETFD, FD_CLOEXEC) < 0) {
            int saved = errno;
            close(fd[0]); close(fd[1]); errno = saved;
            return -1;
        }
    }
    return 0;
}
static inline int pc_wine_input_wake(int fd)
{
    const char byte = 1;
    ssize_t n;
    do n = write(fd, &byte, 1); while (n < 0 && errno == EINTR);
    return n == 1 || (n < 0 && errno == EAGAIN);
}
static inline int pc_wine_input_drain(int fd)
{
    char bytes[256];
    int drained = 0;
    ssize_t n;
    do {
        n = read(fd, bytes, sizeof(bytes));
        if (n > 0) drained = 1;
    } while (n > 0 || (n < 0 && errno == EINTR));
    return drained;
}
#endif
