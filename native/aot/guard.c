// Build with the host libc. Recovery stays outside the optimized task.
#include <fenv.h>
#include <setjmp.h>
#include <string.h>

extern int slop_run(void *,void *);
extern const unsigned slop_storage;
#if defined(METALLANG_AVX2) || defined(SLOP_AVX2)
extern int slop_run_avx2(void *,void *);
extern const unsigned slop_storage_avx2;
#endif

_Noreturn void slop_stop(void *frame) {
    longjmp(*(jmp_buf *)frame,1);
}

static int invoke(void *arena) {
    jmp_buf frame;
    if (setjmp(frame)) return 2;
#if defined(METALLANG_AVX2) || defined(SLOP_AVX2)
    if (__builtin_cpu_supports("avx2") && slop_storage==slop_storage_avx2)
        return slop_run_avx2(arena,&frame);
#endif
    return slop_run(arena,&frame);
}

int metallang_stream(void *arena) {
    fenv_t saved;
    if (fegetenv(&saved)) return 2;
    int status=fesetenv(FE_DFL_ENV) ? 2 : invoke(arena);
    memset(arena,0,sizeof(void *));
    return fesetenv(&saved) ? 2 : status;
}

// Existing host programs still link against the original entry point.
int slop_stream(void *arena) {
    return metallang_stream(arena);
}
