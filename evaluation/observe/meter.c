#define _GNU_SOURCE
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

/* Keep the waiting interpreter outside the timed region. Only benchmark public
   fixtures here. The final stderr line belongs to the timer. */
static int64_t ns(struct timespec t) {
    return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

static long long us(struct timeval t) {
    return t.tv_sec * 1000000LL + t.tv_usec;
}

int main(int argc, char **argv) {
    struct timespec before, after, resolution;
    struct rusage usage;
    int status;
    if (argc < 2 || clock_getres(CLOCK_MONOTONIC, &resolution) ||
        clock_gettime(CLOCK_MONOTONIC, &before)) return 1;
    pid_t child = fork();
    if (child < 0) return 1;
    if (!child) {
        execv(argv[1], argv + 1);
        _exit(127);
    }
    pid_t result;
    do {
        result = wait4(child, &status, 0, &usage);
    } while (result < 0 && errno == EINTR);
    if (result != child || clock_gettime(CLOCK_MONOTONIC, &after) ||
        !WIFEXITED(status) || WEXITSTATUS(status) == 127) return 1;
    return fprintf(stderr, "\nKERN_TIME %lld %lld %lld %lld %lld %ld %ld %ld %ld %d\n",
                   (long long)ns(before), (long long)ns(after), (long long)ns(resolution),
                   us(usage.ru_utime), us(usage.ru_stime), usage.ru_maxrss,
                   usage.ru_minflt, usage.ru_majflt, usage.ru_nivcsw, WEXITSTATUS(status)) < 0;
}
