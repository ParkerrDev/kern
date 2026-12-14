/* Run the console host on Linux with substitutes for the four DLL calls. */
#include <assert.h>
#include <stdlib.h>
#include <string.h>

#define __declspec(attribute)
#define KERN_ARITY 2
#include "host.c"

static const Wide *command;
static const char *expected;
static int write_error, short_write;

const Wide *GetCommandLineW(void) {
    return command;
}

void *GetStdHandle(unsigned id) {
    assert(id == (unsigned)-11);
    return &expected;
}

int WriteFile(void *handle, const void *data, unsigned size, unsigned *written,
              void *overlapped) {
    assert(handle == &expected && !overlapped);
    assert(expected && strlen(expected) == size && !memcmp(data, expected, size));
    expected = NULL;
    *written = size - short_write;
    return !write_error;
}

void ExitProcess(unsigned status) {
    exit(status);
}

int kern_run(const long long *args, long long *result) {
    *result = args[1];
    return (int)args[0];
}

static void check(const Wide *input, unsigned status, const char *output) {
    command = input;
    expected = output;
    assert(run() == status);
    assert(!expected);
}

int main(void) {
    check(u"\"C:\\a b\\\u03bc.exe\"\t0 \"-9223372036854775808\"  ", 0, "-9223372036854775808\n");
    check(u"app \"0\" 9223372036854775807", 0, "9223372036854775807\n");
    check(u"app 0 -0", 0, "0\n");
    check(u"app 0 0000000000000000000000000000000000017", 0, "17\n");
    check(u"app 0", 64, NULL);
    check(u"app 0 0 0", 64, NULL);
    check(u"app 0 \"\"", 64, NULL);
    check(u"app 0 \"1 2\"", 64, NULL);
    check(u"app 0 \"1\"\"2\"", 64, NULL);
    check(u"app 0 \"2", 64, NULL);
    check(u"app 0 \u0132", 64, NULL);
    check(u"app 0 +1", 64, NULL);
    check(u"app 0 9223372036854775808", 64, NULL);
    check(u"app 0 -9223372036854775809", 64, NULL);
    check(u"app 66 1", 66, NULL);
    check(u"app 67 1", 67, NULL);
    write_error = 1;
    check(u"app 0 2", 1, "2\n");
    write_error = 0;
    short_write = 1;
    check(u"app 0 3", 1, "3\n");
    return 0;
}
