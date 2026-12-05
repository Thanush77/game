#include "WineIOSInputWake.h"
#include <assert.h>
#include <poll.h>
#include <pthread.h>
#include <stdio.h>

static void *wait_for_input(void *arg)
{
    struct pollfd p = { .fd = *(int *)arg, .events = POLLIN };
    assert(poll(&p, 1, 2000) == 1 && (p.revents & POLLIN));
    return NULL;
}
int main(void)
{
    int fd[2];
    assert(!pc_wine_input_pipe(fd));
    assert(fcntl(fd[0], F_GETFL) & O_NONBLOCK);
    assert(fcntl(fd[1], F_GETFD) & FD_CLOEXEC);
    assert(!pc_wine_input_drain(fd[0]));
    pthread_t thread;
    assert(!pthread_create(&thread, NULL, wait_for_input, &fd[0]));
    assert(pc_wine_input_wake(fd[1]));
    assert(!pthread_join(thread, NULL));
    assert(pc_wine_input_drain(fd[0]));
    assert(!pc_wine_input_drain(fd[0]));
    /* Saturation coalesces wakeups without blocking or losing readability. */
    for (int i = 0; i < 100000; i++) assert(pc_wine_input_wake(fd[1]));
    assert(pc_wine_input_drain(fd[0]));
    struct pollfd p = { .fd = fd[0], .events = POLLIN };
    assert(poll(&p, 1, 0) == 0);
    assert(pc_wine_input_wake(fd[1]));
    assert(poll(&p, 1, 0) == 1);
    close(fd[0]); close(fd[1]);
    puts("PASS: blocking waiter wakes, nonblocking saturation, drain, and re-arm");
}
