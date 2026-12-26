#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    const size_t n = 20000000;
    unsigned char *is = (unsigned char *)malloc(n);
    if (is == NULL) {
        return 2;
    }
    memset(is, 1, n);
    is[0] = 0;
    is[1] = 0;
    for (size_t p = 2; p * p < n; ++p) {
        if (is[p]) {
            for (size_t m = p * p; m < n; m += p) {
                is[m] = 0;
            }
        }
    }
    size_t count = 0;
    for (size_t i = 0; i < n; ++i) {
        count += is[i];
    }
    free(is);
    printf("%zu\n", count);
    return 0;
}
