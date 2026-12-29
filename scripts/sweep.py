#!/usr/bin/env python3
"""Run the chiplet sweep and collect region-of-interest stats into results/results.csv."""
import argparse, csv, itertools, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor

GEM5 = "build/X86/gem5.opt"
SE = "configs/deprecated/example/se.py"
WORKLOADS = {   # name: (command + args, string the run must print)
    "false_sharing": (["bench/false_sharing", "0"], "mode=0 sum=80000"),
    "stream":        (["bench/stream_private"],     "stream sum=8589410304"),
    "stencil":       (["bench/stencil"],            "stencil checksum=5135.297384"),
}
METRICS = {
    "sim_seconds":    r"^simSeconds\s+(\S+)",
    "pkt_latency_ps": r"^system\.ruby\.network\.average_packet_latency\s+(\S+)",
    "avg_hops":       r"^system\.ruby\.network\.average_hops\s+(\S+)",
    "packets":        r"^system\.ruby\.network\.packets_injected::total\s+(\S+)",
    "fwd_getx":       r"^system\.ruby\.L1Cache_Controller\.Fwd_GETX::total\s+(\S+)",
}

def configs():
    seen = set()
    main = [dict(workload=w, ccds=c, d2d_lat=l, width=128)
            for w, c, l in itertools.product(WORKLOADS, [1, 2, 4], [1, 5, 10, 20, 40])]
    width = [dict(workload=w, ccds=2, d2d_lat=10, width=wd)
             for w, wd in itertools.product(WORKLOADS, [128, 64, 32])]
    place = [dict(workload=w, ccds=c, d2d_lat=l, width=128, l2="iod")
             for w, c, l in itertools.product(WORKLOADS, [2, 4], [1, 10, 40])]
    for c in main + width+place:
        if outdir(c) not in seen:
            seen.add(outdir(c))
            yield c

def outdir(c):
    return (f"results/{c['workload']}_c{c['ccds']}_l{c['d2d_lat']}_w{c['width']}"
            + ("_l2iod" if c.get("l2") == "iod" else ""))

def roi_block(path):
    blocks = open(path).read().split("---------- Begin Simulation Statistics ----------")
    return blocks[1] if len(blocks) > 1 else ""

def run(c):
    c = dict({"l2": "dist"}, **c)
    d = outdir(c)
    args, expect = WORKLOADS[c["workload"]]
    log = os.path.join(d, "run.log")
    if not (os.path.exists(log) and expect in open(log).read()):   # skip runs already done
        os.makedirs(d, exist_ok=True)
        cmd = [GEM5, f"--outdir={d}", SE,
               "--cpu-type=X86TimingSimpleCPU", "--num-cpus=4",
               "--ruby", "--network=garnet", "--topology=Chiplet",
               "--num-l2caches=4", "--num-dirs=4",
               "--l1d_size=32kB", "--l1i_size=32kB", "--l2_size=256kB",
               "--mem-size=512MB", f"--link-width-bits={c['width']}",
               "-c", args[0]] + (["-o", " ".join(args[1:])] if len(args) > 1 else [])
        env = dict(os.environ, CCDS=str(c["ccds"]), D2D_LAT=str(c["d2d_lat"]),
                   L2_ON_IOD="1" if c["l2"] == "iod" else "0")
        with open(log, "w") as f:
            subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
    row = dict(c, ok=expect in open(log).read())
    stats = os.path.join(d, "stats.txt")
    block = roi_block(stats) if os.path.exists(stats) else ""
    for k, pat in METRICS.items():
        m = re.search(pat, block, re.M)
        row[k] = float(m.group(1)) if m else None
    print(f"{'OK  ' if row['ok'] else 'FAIL'} {d}  sim={row['sim_seconds']}", flush=True)
    return row

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-j", type=int, default=2, help="parallel gem5 runs")
    ap.add_argument("--smoke", action="store_true", help="quick check before the full sweep")
    a = ap.parse_args()
    cs = list(configs())
    if a.smoke:
        cs = [dict(workload=w, ccds=2, d2d_lat=10, width=128) for w in WORKLOADS] + \
             [dict(workload="stencil", ccds=2, d2d_lat=10, width=64)]
    with ThreadPoolExecutor(a.j) as ex:
        rows = list(ex.map(run, cs))
    with open("results/results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    bad = [r for r in rows if not r["ok"]]
    print(f"\n{len(rows) - len(bad)}/{len(rows)} runs OK -> results/results.csv")
    for r in bad:
        print("FAILED:", outdir(r), "(see run.log)")

if __name__ == "__main__":
    main()
