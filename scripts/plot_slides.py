#!/usr/bin/env python3
"""Result charts for the defense slides: the same data and style as plot.py, larger fonts, fewer panels,
one color legend instead of axis labels. Writes <out>/slide-*.pdf|png."""
import argparse
from collections import defaultdict

import matplotlib.pyplot as plt

from aggregate import cost, drop_arg, load, run_ids_arg
from matplotlib.patches import Patch

from plot import PATH_LABEL, bars, present, values
from style import HATCH, color, label, save

# projector: about 1/20 of the slide height for the smallest text
plt.rcParams.update({"font.size": 13, "axes.titlesize": 13, "axes.labelsize": 13, "legend.fontsize": 12,
                     "xtick.labelsize": 12, "ytick.labelsize": 12, "axes.edgecolor": "2b2b2b",
                     "xtick.color": "2b2b2b", "ytick.color": "2b2b2b", "grid.color": "d0d0d0"})
# shown about 14.5 cm wide, so the fonts print at roughly 9-10 pt on the slide
SIZE = (8, 3.7)


def bottom_legend(fig, axes, scenarios):
    """one color legend under the panels instead of configuration names on the x axis"""
    for ax in axes[0]:
        ax.tick_params(axis="x", bottom=False, labelbottom=False)
    fig.legend(handles=[Patch(facecolor=color(s), edgecolor="white", hatch=HATCH.get(s), label=label(s))
                        for s in scenarios], loc="outside lower center", ncol=3)


def latency(rows, outdir):
    rows = [r for r in rows if r["suite"] == "latency"]
    scen = present(rows)
    paths = [p for p in ("same", "cross", "app") if any(r["path"] == p for r in rows)]
    fig, axes = plt.subplots(1, len(paths), figsize=SIZE, squeeze=False)
    for j, path in enumerate(paths):
        bars(axes[0][j], values(rows, path=path, metric="p50_ms"), scen, "ms" if j == 0 else "")
        axes[0][j].set_title(PATH_LABEL[path])
    bottom_legend(fig, axes, scen)
    save(fig, outdir, "slide-latency")


def resources(throughput, costs, res, outdir):
    rows = [r for r in throughput if r["suite"] == "iperf3"]
    crow = [r for r in costs if r["suite"] == "iperf3"]
    per_run = defaultdict(lambda: defaultdict(float))
    for r in res:
        if r["suite"] == "latency" and r["metric"] == "mem_mib" and r["component"] == "proxy":
            per_run[(r["run_id"], r["scenario"], r["path"], r["repeat"])][r["object"]] = r["value"]
    mem = [{"scenario": k[1], "value": sum(v.values())} for k, v in per_run.items()]
    scen = present(rows)
    fig, axes = plt.subplots(1, 3, figsize=SIZE, squeeze=False)
    bars(axes[0][0], values(rows, path="cross", metric="gbps"), scen, "")
    axes[0][0].set_title("Gbit/s medzi uzlami")
    bars(axes[0][1], values(crow, path="cross", metric="mcores_per_gbps_node_net"), scen, "")
    axes[0][1].set_title("CPU na Gbit/s, m")
    bars(axes[0][2], values(mem, ), present(mem), "")
    axes[0][2].set_title("pamäť sidecarov, MiB")
    bottom_legend(fig, axes, scen)
    save(fig, outdir, "slide-resources")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="indir", default="results/bench")
    ap.add_argument("--out", default="results/bench/figures")
    ap.add_argument("--run-id", type=run_ids_arg)
    ap.add_argument("--drop", type=drop_arg, default=[])
    args = ap.parse_args()
    lat, thr, res = load(args.indir, args.run_id, args.drop)
    latency(lat, args.out)
    resources(thr, cost(lat, thr, res), res, args.out)


if __name__ == "__main__":
    main()
