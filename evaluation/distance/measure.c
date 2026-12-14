#define _GNU_SOURCE
#include <stdio.h>
#include <sys/wait.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

// Fork from a small process so the Python runner's own RSS is not charged.
static double ms(struct timeval t) {
    return t.tv_sec * 1000.0 + t.tv_usec / 1000.0;
}

int main(int argc, char **argv) {
    if (argc < 2) return 1;
    struct timespec start, end;
    struct rusage usage;
    int status;
    if (clock_gettime(CLOCK_MONOTONIC, &start)) return 1;
    pid_t pid = fork();
    if (pid < 0) return 1;
    if (pid == 0) {
        execvp(argv[1], argv + 1);
        _exit(127);
    }
    if (wait4(pid, &status, 0, &usage) != pid || status != 0) return 1;
    if (clock_gettime(CLOCK_MONOTONIC, &end)) return 1;
    double elapsed = (end.tv_sec - start.tv_sec) * 1000.0 +
                     (end.tv_nsec - start.tv_nsec) / 1000000.0;
    fprintf(stderr, "%.6f %.3f %ld\n", elapsed,
            ms(usage.ru_utime) + ms(usage.ru_stime), usage.ru_maxrss);
    return 0;
}
