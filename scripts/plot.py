#!/usr/bin/env python3
"""Plot the chiplet sweep: results/results.csv -> results/fig_*.png"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = {1: "#257de0", 2: "#f47230", 4: "#00b894"}           # CCDS -> fixed color
WIDTH_RAMP = {128: "#84b9f3", 64: "#257de0", 32: "#0f4a96"}    # narrower = darker
TITLES = {"false_sharing": "False sharing", "stream": "Private streaming",
          "stencil": "Stencil + spin barrier"}
plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2,
                     "axes.edgecolor": GRID, "axes.spines.top": False,
                     "axes.spines.right": False})

allruns = pd.read_csv("results/results.csv")
allruns = allruns[allruns["ok"]]
if "l2" not in allruns:
    allruns["l2"] = "dist"
df = allruns[allruns.l2 == "dist"]                 # figures 1-2: distributed L2 only
lat = df[df["width"] == 128].copy()
base = lat[(lat.ccds == 1) & (lat.d2d_lat == 1)].set_index("workload")["sim_seconds"]
lat["slowdown"] = lat.sim_seconds / lat.workload.map(base)

# Figure 1: slowdown vs die-to-die latency, one panel per workload, shared y-axis
fig, axes = plt.subplots(1, 3, figsize=(11, 3.8), sharey=True)
for ax, wl in zip(axes, TITLES):
    d = lat[lat.workload == wl]
    ends = []
    for c, color in SERIES.items():
        s = d[d.ccds == c].sort_values("d2d_lat")
        ax.plot(s.d2d_lat, s.slowdown, color=color, lw=2, marker="o", ms=5,
                markeredgecolor="white", markeredgewidth=1.5)
        ends.append([s.slowdown.iloc[-1], s.slowdown.iloc[-1], c, color])
    ends.sort()                                   # spread end labels so they never collide
    for i in range(1, len(ends)):
        ends[i][1] = max(ends[i][1], ends[i - 1][1] + 0.09)
    for y, ylab, c, color in ends:
        ax.annotate(f"{c} CCD{'s' if c > 1 else ''}  {y:.2f}x", (40, y), xytext=(43, ylab),
                    textcoords="data", va="center", fontsize=9, color=INK,
                    arrowprops=dict(arrowstyle="-", color=color, lw=1) if abs(ylab - y) > 0.02 else None)
    ax.set_title(TITLES[wl], loc="left", fontsize=11, color=INK)
    ax.set_xlabel("Die-to-die link latency (cycles)")
    ax.set_xticks([1, 5, 10, 20, 40])
    ax.set_xlim(0, 58)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.axhline(1, color=INK2, lw=0.8)
axes[0].set_ylabel("Slowdown vs 1 CCD, 1-cycle link")
fig.suptitle("Sensitivity to die-to-die latency grows with chiplet count for memory traffic",
             x=0.01, ha="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig("results/fig_d2d_latency.png", dpi=200)

# Figure 2: network-wide link width at CCDS=2, D2D=10
w = df[(df.ccds == 2) & (df.d2d_lat == 10)].copy()
wb = w[w.width == 128].set_index("workload")["sim_seconds"]
w["slowdown"] = w.sim_seconds / w.workload.map(wb)
fig, ax = plt.subplots(figsize=(7, 3.6))
bw, gap = 0.26, 0.02
for i, wd in enumerate([128, 64, 32]):
    s = w[w.width == wd].set_index("workload").reindex(list(TITLES))
    x = [j + (i - 1) * (bw + gap) for j in range(len(TITLES))]
    bars = ax.bar(x, s.slowdown, width=bw, color=WIDTH_RAMP[wd], label=f"{wd}-bit")
    for b, v in zip(bars, s.slowdown):
        if wd != 128:
            ax.annotate(f"{v:.2f}x", (b.get_x() + bw / 2, v), xytext=(0, 3),
                        textcoords="offset points", ha="center", fontsize=8, color=INK)
ax.set_xticks(range(len(TITLES)), list(TITLES.values()))
ax.set_ylabel("Slowdown vs 128-bit links")
ax.set_ylim(0, w.slowdown.max() * 1.15)
ax.grid(axis="y", color=GRID, lw=0.8)
ax.set_axisbelow(True)
ax.legend(frameon=False, ncol=3, loc="upper left")
ax.set_title("Narrower network links (2 CCDs, 10-cycle die-to-die link)",
             loc="left", fontsize=11, color=INK)
fig.tight_layout()
fig.savefig("results/fig_link_width.png", dpi=200)

# Figure 3: L2 placement (distributed vs on the IOD), 4 CCDs
PLACE = {"dist": ("#257de0", "L2 next to cores"), "iod": ("#f47230", "L2 on IOD")}
p = allruns[(allruns.ccds == 4) & (allruns.width == 128) & (allruns.d2d_lat.isin([1, 10, 40]))]
if (p.l2 == "iod").any():
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8))
    for ax, wl in zip(axes, TITLES):
        ends = []
        for pl, (color, name) in PLACE.items():
            s = p[(p.workload == wl) & (p.l2 == pl)].sort_values("d2d_lat")
            ax.plot(s.d2d_lat, s.sim_seconds * 1e3, color=color, lw=2, marker="o", ms=5,
                    markeredgecolor="white", markeredgewidth=1.5)
            ends.append([s.sim_seconds.iloc[-1] * 1e3, s.sim_seconds.iloc[-1] * 1e3, name, color])
        ends.sort()
        ax.set_ylim(bottom=0)
        lo, hi = ax.get_ylim()
        for i in range(1, len(ends)):
            ends[i][1] = max(ends[i][1], ends[i - 1][1] + 0.08 * (hi - lo))
        for y, ylab, name, color in ends:
            ax.annotate(f"{name}  {y:.2f} ms", (40, y), xytext=(43, ylab), textcoords="data",
                        va="center", fontsize=9, color=INK,
                        arrowprops=dict(arrowstyle="-", color=color, lw=1)
                        if abs(ylab - y) > 0.02 * (hi - lo) else None)
        ax.set_title(TITLES[wl], loc="left", fontsize=11, color=INK)
        ax.set_xlabel("Die-to-die link latency (cycles)")
        ax.set_xticks([1, 10, 40])
        ax.set_xlim(0, 70)
        ax.grid(axis="y", color=GRID, lw=0.8)
    axes[0].set_ylabel("ROI time (ms), 4 CCDs")
    fig.suptitle("Moving the L2 onto the IOD helps streaming but hurts sharing",
                 x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig("results/fig_l2_placement.png", dpi=200)
print("wrote figures to results/")
