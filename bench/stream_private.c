#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <gem5/m5ops.h>
#define NT 4
#ifndef KB_PER_THREAD
#define KB_PER_THREAD 1024
#endif
#define PASSES 2
long *arr[NT];
long res[NT * 8];                       // one result per cache line (no false sharing)

void *work(void *arg) {
    long id = (long)arg, s = 0;
    long n = KB_PER_THREAD * 1024 / sizeof(long);
    for (int p = 0; p < PASSES; p++)
        for (long i = 0; i < n; i += 8)  // 8 longs = one 64 B line
            s += arr[id][i];
    res[id * 8] = s;
    return NULL;
}

int main() {
    long n = KB_PER_THREAD * 1024 / sizeof(long);
    for (int t = 0; t < NT; t++) {
        arr[t] = calloc(n, sizeof(long));
        for (long i = 0; i < n; i += 8) arr[t][i] = i;
    }
    pthread_t th[NT];
    m5_reset_stats(0, 0);
    for (long i = 1; i < NT; i++) pthread_create(&th[i], NULL, work, (void *)i);
    work((void *)0);
    for (int i = 1; i < NT; i++) pthread_join(th[i], NULL);
    m5_dump_stats(0, 0);
    long tot = 0;
    for (int t = 0; t < NT; t++) tot += res[t * 8];
    printf("stream sum=%ld\n", tot);
    return 0;
}
