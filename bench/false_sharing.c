#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <gem5/m5ops.h>
#define NT    4
#ifndef ITERS
#define ITERS 20000
#endif

struct packed { volatile long v; };                  // 4 counters share one 64 B line
struct padded { volatile long v; char pad[56]; };    // 1 counter per line
struct packed P[NT] __attribute__((aligned(64)));
struct padded Q[NT] __attribute__((aligned(64)));
int mode;

void *work(void *arg) {
    long id = (long)arg;
    for (int i = 0; i < ITERS; i++) {
        if (mode == 0) P[id].v++; else Q[id].v++;
    }
    return NULL;
}

int main(int argc, char **argv) {
    mode = argc > 1 ? atoi(argv[1]) : 0;
    pthread_t t[NT];
    m5_reset_stats(0, 0);      // zero all stats here: start of the region of interest
    for (long i = 1; i < NT; i++) pthread_create(&t[i], NULL, work, (void *)i);
    work((void *)0);                                  // main thread is worker 0
    for (int i = 1; i < NT; i++) pthread_join(t[i], NULL);
    m5_dump_stats(0, 0);       // write a stats block here: end of the region of interest
    long s = 0;
    for (int i = 0; i < NT; i++) s += mode ? Q[i].v : P[i].v;
    printf("mode=%d sum=%ld\n", mode, s);
    return 0;
}
