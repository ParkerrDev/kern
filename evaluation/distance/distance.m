#include "row.h"
__attribute__((objc_root_class))
@interface Word
+ (int)compare:(const char *)x length:(int)m with:(const char *)y length:(int)n;
@end
@implementation Word
+ (int)compare:(const char *)x length:(int)m with:(const char *)y length:(int)n {
    return distance(x, m, y, n);
}
@end
#define PAIR(x, m, y, n) [Word compare:x length:m with:y length:n]
#include "pairs.h"
