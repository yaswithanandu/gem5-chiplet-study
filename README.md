# Chiplet Interconnect Study in gem5 (Garnet 3.0)

**My changes on top of gem5:** [view the diff against gem5 v26](https://github.com/yaswithanandu/gem5-chiplet-study/compare/gem5-base...main)

How much does a slow die-to-die link cost a chiplet CPU, which workloads feel it, and where should the shared cache live?
This project builds an AMD EPYC-style chiplet system (compute dies around a central I/O die) on gem5's Garnet 3.0 network model, sweeps link latency, width and chiplet count over 69 simulations, and explains the results with a simple die-crossing model that predicts the measured traffic within about 4%.

**Headline results**
- Memory-bound code slows **2.60×** at a 40-cycle die-to-die link with 4 chiplets, against **1.75×** with 1 chiplet: with a shared L2 spread across chiplets, adding chiplets multiplies die-to-die crossings.
- Moving the L2 onto the I/O die makes streaming **1.52× faster** at 40 cycles and makes its latency sensitivity independent of chiplet count, but makes a sharing-heavy workload up to **41% slower**. Neither placement wins everywhere.
- A die-crossing model predicted the growth in I/O-die traffic as 1.5× / 1.75× (2 / 4 chiplets); gem5 measured **1.54× / 1.81×**.

## System modelled

```
 [CCD0: core0, core1 | L1s + L2 banks 0,1] ═══╗
                                              ╠═══ [IOD: 4 directories + memory controllers]
 [CCD1: core2, core3 | L1s + L2 banks 2,3] ═══╝
     fast links inside a chiplet                  slow die-to-die links (D2D_LAT)
```

| Component | Setting |
|---|---|
| Simulator | gem5 v26.0, X86, syscall-emulation mode |
| Cores | 4 × `X86TimingSimpleCPU` (in-order, one outstanding miss per core) |
| Coherence | Ruby, MESI_Two_Level: private 32 KiB L1I/L1D, shared L2 of 4 × 256 KiB banks |
| Memory | 512 MiB over 4 directories / memory channels, all on the I/O die |
| Network | Garnet 3.0, one router per core plus one I/O-die router, 128-bit links, table routing |
| Topology | `configs/topologies/Chiplet.py`: `CCDS` chiplets (1, 2 or 4) connected only through the I/O die; a tree, so routing cannot deadlock |

The topology file is driven by environment variables so sweeps need no edits to gem5: `CCDS`, `D2D_LAT` (die-to-die link latency in network cycles), `L2_ON_IOD` (attach all L2 banks to the I/O die) and `D2D_WIDTH` (see Limitations).

## Workloads

Every benchmark marks its parallel section with gem5 `m5ops` (`m5_reset_stats` / `m5_dump_stats`), so all numbers cover the region of interest only, without program startup. Every run is also checked against a fixed answer: a sweep run counts only if the program printed it.

| Workload | What it stresses | Must print |
|---|---|---|
| `bench/false_sharing.c` | 4 counters in one cache line: coherence ping-pong | `mode=0 sum=80000` |
| `bench/stream_private.c` | each thread streams its own 1 MiB array (4 MiB total, larger than the L2): memory traffic through the I/O die | `stream sum=8589410304` |
| `bench/stencil.c` | 1D stencil with neighbour exchange and a sense-reversing spin barrier | `stencil checksum=5135.297384` |

## Results

### 1. Die-to-die latency × chiplet count

![Slowdown vs die-to-die latency](results/fig_d2d_latency.png)

Slowdown is relative to 1 chiplet with a 1-cycle link.

| Workload | 1 CCD @ 40 cycles | 2 CCDs @ 40 | 4 CCDs @ 40 |
|---|---|---|---|
| Private streaming | 1.75× | 2.31× | **2.60×** |
| Stencil + spin barrier | 1.02× | 1.12× | 1.16× |
| False sharing | 1.01× | 1.23× | 1.12× |

- **Streaming is the most sensitive.** Each core waits for every miss, so the link latency adds directly to each miss.
- **The stencil barely notices.** Its data stays in L1, and only the edge cells and the barrier cross between dies.
- **False sharing is not monotonic,** and that is a real effect, not noise: when transfers get slower, the core that owns the line finishes more increments before losing it, so the total number of transfers falls (`Fwd_GETX` drops from 59,882 on a mesh to 33,013 with a 10-cycle die-to-die link). Changing the network changes how much coherence traffic there is, not just how fast it moves.

### 2. Why more chiplets hurt: a die-crossing model

The L2 is shared and its addresses are interleaved across all 4 core routers. An L1 miss to an L2 bank on another chiplet has to go through the I/O die; an L2 miss goes to the directories on the I/O die. Counting passes through the I/O-die router for one streaming miss:

- 1 CCD: every L2 bank is local, so 2 passes (request to the directory and its reply).
- 2 CCDs: half the banks are remote, so (2 + 4) / 2 = 3 passes.
- 4 CCDs: three quarters are remote, so (2 + 3 × 4) / 4 = 3.5 passes.

| Streaming, 10-cycle link | Predicted vs 1 CCD | Measured I/O-die router activity vs 1 CCD |
|---|---|---|
| 2 CCDs | 1.50× | **1.54×** (1.70 M vs 1.11 M flits) |
| 4 CCDs | 1.75× | **1.81×** (2.00 M vs 1.11 M flits) |

The same model explains the slopes: from 1 to 40 cycles, streaming runtime grew by 2.58 ms (1 CCD), 4.51 ms (2) and 5.55 ms (4), that is 1.75× and 2.15× the 1-CCD slope. The model's count of die crossings per miss predicts 2× and 2.5×; overlap between requests in the network plausibly accounts for the gap.

Note: Garnet's `average_hops` *falls* as chiplets are added (1.85 → 1.63 → 1.26) because it counts every router hop. With 1 CCD the cores form a chain (many hops, none between dies); with 4 CCDs the network is a star (few hops, all between dies). Hop count measures the network's shape, not die crossings.

### 3. Where should the L2 live?

![L2 placement](results/fig_l2_placement.png)

`L2_ON_IOD=1` moves all four L2 banks onto the I/O-die router, next to memory.

| 4 CCDs, 40-cycle link | L2 next to cores | L2 on I/O die |
|---|---|---|
| Private streaming | 8.88 ms | **5.86 ms** (1.52× faster) |
| False sharing | **1.78 ms** | 2.52 ms (41% slower) |
| Stencil | 1.06 ms | 1.02 ms |

- **Streaming:** every miss now crosses between dies exactly twice, whatever the chiplet count. Runtime growth from 1 to 40 cycles is 2.61 ms (2 CCDs) and 2.63 ms (4 CCDs), matching the 1-CCD distributed case (2.58 ms) that also crosses twice, as the model predicts.
- **False sharing:** with the L2 next to the cores, the hot line's home bank sat on CCD0 and nearby cores got cheap local transfers. With the L2 on the I/O die, every ownership transfer goes there first.
- **Takeaway:** each layout loses on one kind of workload. The design that captures both benefits is a cache shared *within* each chiplet with memory on the I/O die, which is the arrangement AMD uses (an L3 per CCD).

### 4. Link width

![Link width](results/fig_link_width.png)

At 2 chiplets and a 10-cycle link, narrowing every network link from 128 to 32 bits slows streaming 1.56×, false sharing 1.30× and the stencil 1.05×. This changes the whole network, not only the die-to-die links (see Limitations).

### 5. Smaller findings along the way

- **Unfairness:** with a slow die-to-die link, cores on the chiplet that holds the hot line's home bank keep winning it. Going from a 1- to a 10-cycle link cut the far chiplet's router activity by 36–48%, against 12–15% for the near chiplet.
- **Replacement policy (warm-up):** on an L2-thrashing loop (320 KiB cycled through a 256 KiB L2), LRU missed 99.98% of the time; BIP and BRRIP cut misses to about 36% and runtime from 13.81 ms to 8.79 ms. A LIP policy written from scratch (`src/mem/cache/replacement_policies/my_lru_rp.*`, class `MyLRU`) reproduced gem5's `BIPRP` with `btp=0` tick for tick.

## Limitations

- **Narrow die-to-die links only (SerDes) deadlock in gem5 v26.** With `D2D_WIDTH=64` or `32`, Garnet 3.0's SerDes bridges hang during startup; one read stayed outstanding for over 434 µs. No upstream gem5 config exercises this path; the credit accounting in `NetworkBridge.cc` (`neutralize` / `extraCredit`) is the suspect. Bandwidth was therefore studied with uniform network width (`--link-width-bits`).
- **Garnet cannot serve functional reads.** `pthread_barrier_wait` uses `futex`, which gem5 emulates with a functional memory read; if the line is in flight in Garnet, gem5 aborts. The stencil therefore uses an atomic spin barrier.
- **In-order cores with one outstanding miss** add every extra cycle of latency straight to runtime. Out-of-order cores that overlap misses would show smaller penalties; the trends, not the absolute factors, are the result.
- **Scale:** 4 cores and microbenchmarks, in syscall-emulation mode.

## Reproduce

```bash
# gem5 with Ruby MESI_Two_Level
python3 `which scons` build/X86/gem5.opt -j2
(cd util/m5 && scons build/x86/out/m5)

# benchmarks (static, with m5ops)
for b in false_sharing stream_private stencil; do
  gcc -O1 -static -pthread -I include -o bench/$b bench/$b.c -L util/m5/build/x86/out -lm5
done

# 69 runs (resumable; skips finished runs), then figures
python3 scripts/sweep.py -j 2
python3 scripts/plot.py
```

## Files

| Path | Contents |
|---|---|
| `configs/topologies/Chiplet.py` | chiplet + I/O-die Garnet topology |
| `configs/chiplet/ruby_baseline.py` | 4-core Ruby baseline (gem5 standard library) |
| `bench/` | workloads |
| `scripts/sweep.py`, `scripts/plot.py` | sweep runner (checks every run's answer) and figures |
| `results/results.csv`, `results/fig_*.png` | all 69 runs and the figures |
| `src/mem/cache/replacement_policies/my_lru_rp.*` | the LIP replacement policy |
| `configs/learning_gem5/part1/two_level_mylru.py` | classic-cache config for policy comparisons |

## Built on gem5

This project builds on the [gem5 simulator](https://github.com/gem5/gem5) (v26.0), its Ruby memory system and the Garnet 3.0 network model. The gem5 source is distributed under the BSD-3-Clause license (see `LICENSE`), and gem5's original README is kept as `README-gem5.md`. My own changes are listed in the [diff against gem5](https://github.com/yaswithanandu/gem5-chiplet-study/compare/gem5-base...main).

If you build on this work, please cite gem5 and Garnet:

- J. Lowe-Power et al., "The gem5 Simulator: Version 20.0+," arXiv:2007.03152, 2020.
- N. Agarwal, T. Krishna, L.-S. Peh, N. K. Jha, "GARNET: A Detailed On-Chip Network Model inside a Full-System Simulator," ISPASS 2009.
- S. Bharadwaj, J. Yin, B. Beckmann, T. Krishna, "Kite: A Family of Heterogeneous Interposer Topologies Enabled via Accurate Interconnect Modeling," DAC 2020 (HeteroGarnet / Garnet 3.0).
