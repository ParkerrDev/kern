/* Test oracle. Run the existing host against its original seven-input
   module. Emit observable state and the complete display list. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../draw.h"

static Todo s;
static Canvas list;
static void failed(void) { exit(65); }

static void send_bytes(const void *value, size_t n)
{
    if (fwrite(value, 1, n, stdout) != n)
        exit(1);
}

int main(void)
{
    int ev[4];
    while (fread(ev, sizeof ev, 1, stdin) == 1) {
        int x = ev[1], y = ev[2], a = ev[3], result = -1;
        Clock carry = 0;
        switch (ev[0]) {
        case 0: initialize(&s, x); break;
        case 1: down(&s, x, y, a); break;
        case 2: drag(&s, x, y, a); break;
        case 3: up(&s, x, y, a); break;
        case 4: cancel_press(&s); break;
        case 5: wheel(&s, x); break;
        case 6: key(&s, x, a); break;
        case 7: carry = y; advance(&s, x, &carry); break;
        case 8: result = hit(&s, x, y); break;
        case 9: activate(&s, x, a); break;
        case 10:
            memset(&list, 0, sizeof list);
            draw_scene(&list, &s);
            send_bytes(&list, sizeof(int) + sizeof(Draw)*list.count);
            continue;
        case 11:
            send_bytes(s.rows, sizeof(Row)*s.count);
            continue;
        default: return 64;
        }
        int header[] = {s.count, s.completed, (int)s.next, s.timed, s.offset,
                        s.focus, s.held, s.hover, s.pos, s.velocity, moving(&s),
                        result, (int)carry, s.keyboard};
        send_bytes(header, sizeof header);
        send_bytes(s.rows, sizeof(Row)*(s.count < 12 ? s.count : 12));
    }
    return ferror(stdin) || fflush(stdout);
}
