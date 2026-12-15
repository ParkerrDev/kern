// Freestanding primitives for the little-endian stream object backend.
// The host reserves ten words as in the portable module ABI.
typedef long long i64;
typedef unsigned long long u64;
typedef unsigned char byte;
typedef float f32;
typedef double f64;
typedef _Bool boolean;
typedef struct { byte *base; u64 size, cursor; } Slice;
typedef struct { void *fault; u64 reserved[3]; Slice input, output; } Header;
_Static_assert(sizeof(Header)==80 && sizeof(unsigned)==4, "64-bit stream ABI required");
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error stream objects require little endian
#endif
extern _Noreturn void slop_stop(void *);
#define require(ok) do { if (__builtin_expect(!(ok),0)) slop_stop(s->io.fault); } while (0)

static inline u64 bits32(f32 a) {
    return __builtin_isnan(a) ? 0x7fc00000u : __builtin_bit_cast(unsigned,a);
}
static inline u64 bits64(f64 a) {
    return __builtin_isnan(a) ? 0x7ff8000000000000ull : __builtin_bit_cast(u64,a);
}
// Input can be short. Output must be written in full.
static inline i64 transfer(Header *h, byte *data, u64 n, int output) {
    Slice *stream = output ? &h->output : &h->input;
    if (stream->cursor > stream->size) slop_stop(h->fault);
    u64 left = stream->size - stream->cursor;
    if (n > left) {
        if (output) slop_stop(h->fault);
        n = left;
    }
    if (n) {
        byte *external = stream->base + stream->cursor;
        if (output) __builtin_memcpy(external,data,n);
        else __builtin_memcpy(data,external,n);
        stream->cursor += n;
    }
    return (i64)n;
}
