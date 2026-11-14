"""
injection_report.py

reads the table written by injection_study.py and answers its question: at
what attack size does each measurement flag the attacked windows, and do the
physical measurements (energy, spring energy) flag attacks that plain counts
of the graph (edges, largest degree, nodes outside the largest component)
miss?

every measurement is scored the same way: a straight line against the number
of nodes is fitted on the fit windows, and an observation is flagged when it
lies more than 2 benign spreads away from that line.

usage:
  python src/injection_report.py results/injection_study.csv
      data/raw/Monday-WorkingHours.pcap_ISCX.csv

the second argument is optional; with it, the example layouts are drawn too.
"""

import sys

import matplotlib
matplotlib.use("Agg")   # draw to files only; no window is needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection

import theme
from detector import fit_line, z_score
from force_simulation import run_simulation
from graph_builder import build_graph, flows_in_window, load_flows
from injection_study import inject, injected_prefix

theme.apply()

# measurement -> label in the figure; the first two are the physics
measurements = {
    "energy": "energy",
    "spring_energy": "spring energy",
    "edges": "edges",
    "max_degree": "largest degree",
    "outside": "nodes outside main component",
}
physics = ["energy", "spring_energy"]
# one marker per measurement, so the gray lines can be told apart
markers = {"energy": "o", "spring_energy": "o", "edges": "s",
           "max_degree": "^", "outside": "D"}
shape_titles = {
    "new_star": "New star",
    "grown_hub": "Grown hub",
    "cross_links": "Cross links",
}
threshold = 2.0


def flag_table(table):
    """
    one column of True and False per measurement: is the observation more
    than `threshold` benign spreads away from the line fitted on the fit
    windows?
    """
    fit = table[table["group"] == "fit"]
    flags = pd.DataFrame(index=table.index)
    for name in measurements:
        line = fit_line(fit["nodes"].to_numpy(float), fit[name].to_numpy(float))
        z = z_score(table["nodes"].to_numpy(float), table[name].to_numpy(float), line)
        flags[name] = abs(z) > threshold
    return flags


def draw(rates, false_alarms, path):
    """one panel per attack shape: fraction of attacked observations flagged."""
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.6), sharey=True)
    for ax, (shape, title) in zip(axes, shape_titles.items()):
        part = rates.loc[shape]
        for name, label in measurements.items():
            is_physics = name in physics
            ax.plot(part.index, part[name], marker=markers[name], markersize=4.5,
                    color=theme.line_color if is_physics else theme.gray_500,
                    linewidth=1.8 if is_physics else 1.0,
                    linestyle="--" if name == "spring_energy" else "-",
                    label=f"{label} ({false_alarms[name]:.0%})",
                    zorder=3 if is_physics else 2)
        ax.set_xscale("log", base=2)
        ax.set_xticks(part.index)
        ax.set_xticklabels(part.index)
        ax.set_xlabel("attack size (new edges)")
        ax.set_ylim(-0.04, 1.04)
        theme.style_axis(ax, title)
    axes[0].set_ylabel("fraction of attacked observations flagged")
    axes[2].legend(title="measurement (false alarms)", frameon=False, fontsize=8.5,
                   title_fontsize=8.5, loc="center left", bbox_to_anchor=(1.02, 0.5))

    fig.text(0.015, 0.97, "Which measurements see an injected attack",
             fontsize=14, fontweight="semibold", color=theme.ink, va="top")
    fig.text(0.015, 0.905, "black: physical measurements of the layout; gray: "
             "plain counts of the graph; all with the node count removed",
             fontsize=10, color=theme.ink_secondary, va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.86), w_pad=2)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def draw_layouts(flows, table, path, start="2017-07-03 15:06", size=40):
    """
    the same window drawn four times: as it is, and with each attack shape
    added. the injected addresses and their edges are black, the rest gray,
    and each panel shows the energy score of that layout.
    """
    fit = table[table["group"] == "fit"]
    line = fit_line(fit["nodes"].to_numpy(float), fit["energy"].to_numpy(float))
    window = flows_in_window(flows, pd.Timestamp(start))
    titles = {"none": "No attack", **shape_titles}

    fig, axes = plt.subplots(1, 4, figsize=(13, 4.2))
    for ax, (shape, title) in zip(axes, titles.items()):
        attacked = window if shape == "none" else inject(
            window, shape, size, np.random.default_rng(0))
        nodes, adjacency = build_graph(attacked)
        result = run_simulation(adjacency, tolerance=1e-2, record_history=False)
        positions = result["positions"]
        score = z_score(len(nodes), result["energy"], line)

        # an edge is part of the attack when one of its ends is injected
        injected = np.char.startswith(nodes.astype(str), injected_prefix)
        rows, cols = np.nonzero(np.triu(adjacency))
        segments = np.stack([positions[rows], positions[cols]], axis=1)
        new_edge = injected[rows] | injected[cols]
        ax.add_collection(LineCollection(segments[~new_edge],
                                         colors=theme.edge_color, linewidths=0.6))
        ax.add_collection(LineCollection(segments[new_edge],
                                         colors=theme.ink, linewidths=0.7))

        sizes, _ = theme.node_sizes(adjacency, largest=60.0)
        ax.scatter(positions[~injected, 0], positions[~injected, 1],
                   s=sizes[~injected], color=theme.gray_500,
                   edgecolors=theme.surface, linewidths=0.4, zorder=3)
        ax.scatter(positions[injected, 0], positions[injected, 1],
                   s=sizes[injected], color=theme.node_color,
                   edgecolors=theme.surface, linewidths=0.4, zorder=4)

        ax.set_xlim(-0.33, 0.33)
        ax.set_ylim(-0.33, 0.33)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(title)
        ax.text(0.5, -0.02, f"{len(nodes)} hosts, energy score {score:+.1f}",
                transform=ax.transAxes, ha="center", va="top",
                color=theme.ink_secondary, fontsize=9)

    fig.text(0.015, 0.97, "One benign minute, and the same minute with each "
             "injected attack", fontsize=14, fontweight="semibold",
             color=theme.ink, va="top")
    fig.text(0.015, 0.905, f"black: the {size} injected edges and their new "
             "addresses; a score beyond ±2 is flagged",
             fontsize=10, color=theme.ink_secondary, va="top")
    fig.tight_layout(rect=(0, 0.03, 1, 0.82), w_pad=1)
    fig.savefig(path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    table = pd.read_csv(sys.argv[1], parse_dates=["window"])
    flags = flag_table(table)

    # false alarms: unattacked test windows, which the fit never saw
    false_alarms = flags[table["group"] == "test"].mean()
    attacked = table["group"] == "attacked"
    rates = flags[attacked].groupby([table["shape"][attacked],
                                     table["size"][attacked]]).mean()

    pd.set_option("display.width", 200)
    print("false alarm rate on unattacked test observations:")
    print(false_alarms.round(3).to_string())
    print("\nfraction of attacked observations flagged:")
    print(rates.round(2).to_string())

    draw(rates, false_alarms, "results/injection_study.png")
    # with the flows file as second argument, also draw the example layouts
    if len(sys.argv) > 2:
        draw_layouts(load_flows(sys.argv[2]), table, "results/injection_layouts.png")
