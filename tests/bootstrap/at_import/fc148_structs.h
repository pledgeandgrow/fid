/* FC148 (docs/roadmap/compiler-roadmap.md): structs and literal #defines
   for `fid parse-header`. Shaped like SDL_rect.h and sqlite3.h. */
#include <stdint.h>

#define FC_MAX_RECTS 16
#define FC_SCALE 1.5
#define FC_HALF (0.5f)
#define FC_BIG 2e3
#define FC_VERSION "3.45.1"
#define FC_SOURCE_ID "2024-01-30 " "abc123"
#define FC_CALL(x) ((x) + 1)
#define FC_EXPR FC_MAX_RECTS * fc_unknown

typedef struct SDL_Point {
    int x;
    int y;
} SDL_Point;

typedef struct {
    float x, y;
    float w, h;
} SDL_FRect;

struct fc_vfs {
    int iVersion;
    int szOsFile;
    const char *zName;
    struct fc_vfs *pNext;
    void *pAppData;
};

typedef struct fc_line {
    SDL_Point a;
    SDL_Point b;
    uint8_t color;
} fc_line;

typedef struct fc_bits {
    unsigned int flag : 1;
    unsigned int rest : 31;
} fc_bits;

typedef struct fc_buf {
    char data[64];
    int len;
} fc_buf;

int fc_rect_count(const SDL_Point *p, int n);
