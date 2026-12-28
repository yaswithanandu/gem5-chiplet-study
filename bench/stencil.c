#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <gem5/m5ops.h>
#define NT    4
#define CHUNK 1024                      // doubles per thread (8 KB)
#define STEPS 50
#define N     (NT * CHUNK)
double A[N + 2], B[N + 2];              // +2 fixed boundary cells

// Sense-reversing spin barrier: atomics only, no futex syscalls
int bar_count __attribute__((aligned(64))) = 0;
int bar_sense __attribute__((aligned(64))) = 0;

static void barrier(int *local_sense) {
    *local_sense = !*local_sense;
    if (__atomic_add_fetch(&bar_count, 1, __ATOMIC_ACQ_REL) == NT) {
        __atomic_store_n(&bar_count, 0, __ATOMIC_RELAXED);
        __atomic_store_n(&bar_sense, *local_sense, __ATOMIC_RELEASE);
    } else {
        while (__atomic_load_n(&bar_sense, __ATOMIC_ACQUIRE) != *local_sense)
            ;
    }
}

void *work(void *arg) {
    long id = (long)arg;
    int sense = 0;
    double *src = A, *dst = B;
    long lo = 1 + id * CHUNK, hi = lo + CHUNK;
    for (int s = 0; s < STEPS; s++) {
        for (long i = lo; i < hi; i++)
            dst[i] = (src[i - 1] + src[i] + src[i + 1]) / 3.0;
        barrier(&sense);
        double *t = src; src = dst; dst = t;
    }
    return NULL;
}

int main() {
    for (long i = 0; i < N + 2; i++) A[i] = B[i] = (i == 0) ? 1000.0 : 0.0;
    pthread_t th[NT];
    m5_reset_stats(0, 0);
    for (long i = 1; i < NT; i++) pthread_create(&th[i], NULL, work, (void *)i);
    work((void *)0);
    for (int i = 1; i < NT; i++) pthread_join(th[i], NULL);
    m5_dump_stats(0, 0);
    double s = 0;
    for (long i = 0; i < N + 2; i++) s += (STEPS % 2 ? B : A)[i];
    printf("stencil checksum=%.6f\n", s);
    return 0;
}
