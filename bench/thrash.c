#include <stdio.h>
#include <stdlib.h>
#define SIZE_KB 320
#define PASSES  20
int main() {
    int n = SIZE_KB * 1024 / sizeof(int);
    volatile int *a = malloc(n * sizeof(int));
    long sum = 0;
    for (int i = 0; i < n; i++) a[i] = i;
    for (int p = 0; p < PASSES; p++)
        for (int i = 0; i < n; i += 16)   // 16 ints = 64 B = one cache line
            sum += a[i];
    printf("%ld\n", sum);
    return 0;
}
