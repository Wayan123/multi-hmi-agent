/* Host-only memory contract for the V106 §3-9-4 local macro interface. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static short cursor, lamps[9];
static int lose_read;
static short *address(const char *type, int n, int count, int flag) {
    assert(flag == 0);
    if (strcmp(type, "LW") == 0) {
        assert(n == 200 && count == 1);
        return &cursor;
    }
    assert(strcmp(type, "LB") == 0 && n == 100 && count == 9);
    return lamps;
}
int ReadLocal(const char *type, int n, int count, void *data, int flag) {
    if (lose_read) return -1;
    memcpy(data, address(type, n, count, flag), count * sizeof(short));
    return 0;
}
int WriteLocal(const char *type, int n, int count, void *data, int flag) {
    memcpy(address(type, n, count, flag), data, count * sizeof(short));
    return 0;
}
int MacroEntry(void);
static int tick(void) {
    int mask = 0;
    MacroEntry();
    for (int i = 0; i < 6; ++i) {
        assert(lamps[i] == 0 || lamps[i] == 1);
        mask |= lamps[i] << i;
    }
    return mask;
}
int main(int argc, char **argv) {
    assert(argc == 2);
    int ticks = atoi(argv[1]);
    for (int i = 0; i < ticks; ++i) {
        printf("%d\n", tick());
        assert(lamps[6] == (i >= ticks - 3) && lamps[7] && !lamps[8]);
    }
    for (int i = 0; i < 2; ++i) {
        cursor = 0;
        assert(tick() == 0 && !lamps[6]);
        assert(tick() == 1 && lamps[7]);
    }
    lamps[1] = 1;
    assert(tick() == 0 && !lamps[7] && lamps[8]);
    assert(tick() == 0 && !lamps[7] && lamps[8]);
    cursor = 0;
    assert(tick() == 0 && lamps[7] && !lamps[8]);
    tick();
    lamps[0] = 0;
    assert(tick() == 0 && !lamps[7] && !lamps[6]);
    cursor = 30000;
    assert(tick() == 0 && !lamps[7] && !lamps[6]);
    lose_read = 1;
    assert(tick() == 0 && !lamps[7] && !lamps[8]);
    return 0;
}
