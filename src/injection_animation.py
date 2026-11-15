"""
injection_animation.py

an animation of the injection study on one benign window. the window first
settles on its own; then each attack shape grows in steps (5, 10, 20, ...
injected edges), and after every step the layout relaxes again from where it
was. under each layout, two scores are drawn as the attack grows: the energy
score and the score of the plain count that sees that shape best. a score
beyond +2 or -2 would be flagged.

the scores use the lines fitted in the injection study, so the table written
by injection_study.py is needed.

usage:
  python src/injection_animation.py results/injection_study.csv
      data/raw/Monday-WorkingHours.pcap_ISCX.csv
"""

import sys

import matplotlib
matplotlib.use("Agg")   # draw to files only; no window is needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.collections import LineCollection

import theme
from detector import fit_line, z_score
from force_simulation import ideal_distance, run_simulation
from graph_builder import (build_graph, flows_in_window, load_flows,
                           nodes_outside_largest_component)
from injection_report import plain_count, shape_titles
from injection_study import inject, injected_prefix, sizes
from run_windows import starting_layout

theme.apply()

moving_frames = 16      # frames that show the layout relaxing after a step
still_frames = 10       # frames that hold the settled layout
score_limit = 9.0       # scores beyond this are drawn at the edge of the panel


def grow_attack(window, shape, lines, rng):
    """
    simulate the window with no attack and then with the attack at each
    size, every stage starting from the settled layout of the one before.
    returns one dictionary per stage with the graph, the layouts to show and
    the scores of the settled layout.
    """
    n_hosts = len(build_graph(window)[0])
    # cross_links needs as many existing hosts as its size
    stage_sizes = [0] + [s for s in sizes if shape != "cross_links" or s <= n_hosts]
    # the largest attack is built once; its first rows are the smaller ones,
    # so the attack only ever gains edges from one stage to the next
    full = inject(window, shape, stage_sizes[-1], rng)

    previous = {}
    stages = []
    for size in stage_sizes:
        nodes, adjacency = build_graph(full.iloc[:len(window) + size])
        k = ideal_distance(len(nodes), 1.0, 1.0)
        start = starting_layout(nodes, adjacency, previous, k, 1.0, 1.0, rng)
        result = run_simulation(adjacency, positions=start, tolerance=1e-2)
        previous = dict(zip(nodes, result["positions"]))

        # most of the motion happens early, so the shown iterations are
        # spaced evenly on a logarithmic scale; the settled layout is held
        history = result["history"]["positions"]
        picks = np.unique(np.geomspace(1, len(history), moving_frames).astype(int) - 1)
        layouts = [history[i] for i in picks]
        layouts += [history[-1]] * (moving_frames + still_frames - len(layouts))

        values = {
            "energy": result["energy"],
            "edges": adjacency.sum() // 2,
            "max_degree": adjacency.sum(axis=1).max(),
            "outside": nodes_outside_largest_component(adjacency),
        }
        stages.append({
            "size": size,
            "adjacency": adjacency,
            "injected": np.char.startswith(nodes.astype(str), injected_prefix),
            "layouts": layouts,
            "scores": {name: float(z_score(len(nodes), value, lines[name]))
                       for name, value in values.items()},
        })
    return stages


def animate(all_stages, path, title):
    """save the GIF: one column per shape, layout on top, scores below."""
    per_stage = moving_frames + still_frames
    n_stages = max(len(stages) for stages in all_stages.values())
    stage_sizes = [0] + sizes

    fig = plt.figure(figsize=(12, 7.4))
    grid = fig.add_gridspec(2, 3, height_ratios=[1.75, 1], hspace=0.2,
                            left=0.06, right=0.985, top=0.84, bottom=0.085)
    columns = []
    for column, (shape, stages) in enumerate(all_stages.items()):
        ax = fig.add_subplot(grid[0, column])
        ax.set_xlim(-0.34, 0.34)
        ax.set_ylim(-0.34, 0.34)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(shape_titles[shape])
        edges = LineCollection([], colors=theme.edge_color, linewidths=0.6)
        attack_edges = LineCollection([], colors=theme.ink, linewidths=0.7)
        ax.add_collection(edges)
        ax.add_collection(attack_edges)
        nodes = ax.scatter([], [], edgecolors=theme.surface, linewidths=0.4, zorder=3)
        label = ax.text(0.5, 0.0, "", transform=ax.transAxes, ha="center",
                        va="top", color=theme.ink_secondary, fontsize=9.5)

        # the score panel: one position per stage, evenly spaced
        ax_score = fig.add_subplot(grid[1, column])
        for level in (-2, 2):
            ax_score.axhline(level, color=theme.ink_muted, linewidth=1,
                             linestyle=(0, (4, 3)))
        count, count_label = plain_count[shape]
        plain_line, = ax_score.plot([], [], color=theme.gray_500, linewidth=1.2,
                                    marker="s", markersize=4.5, label=count_label)
        energy_line, = ax_score.plot([], [], color=theme.line_color, marker="o",
                                     markersize=4.5, label="energy")
        ax_score.set_xlim(-0.3, len(stage_sizes) - 0.7)
        # room above the highest score for the legend
        ax_score.set_ylim(-4.5, score_limit + 3.5)
        ax_score.set_yticks(range(-4, 9, 2))
        ax_score.set_xticks(range(len(stage_sizes)))
        ax_score.set_xticklabels(stage_sizes)
        ax_score.set_xlabel("injected edges")
        ax_score.grid(axis="x", visible=False)
        ax_score.legend(frameon=False, fontsize=8.5, loc="upper left")
        if column == 0:
            ax_score.set_ylabel("score (flagged beyond ±2)")
        columns.append((stages, count, edges, attack_edges, nodes, label,
                        plain_line, energy_line))

    fig.text(0.015, 0.975, title, fontsize=14, fontweight="semibold",
             color=theme.ink, va="top")
    fig.text(0.015, 0.925, "black: the injected edges and their new addresses. "
             "below: the energy score against the plain count that sees each "
             "shape best", fontsize=10, color=theme.ink_secondary, va="top")

    def update(frame):
        # called once per frame; every column shows the same stage
        stage_number, step = divmod(frame, per_stage)
        for (stages, count, edges, attack_edges, nodes, label,
             plain_line, energy_line) in columns:
            # a shape with fewer stages stays on its last settled layout
            finished = stage_number >= len(stages)
            stage = stages[-1] if finished else stages[stage_number]
            positions = stage["layouts"][-1 if finished else step]
            injected = stage["injected"]

            rows, cols = np.nonzero(np.triu(stage["adjacency"]))
            segments = np.stack([positions[rows], positions[cols]], axis=1)
            new_edge = injected[rows] | injected[cols]
            edges.set_segments(segments[~new_edge])
            attack_edges.set_segments(segments[new_edge])

            node_sizes, _ = theme.node_sizes(stage["adjacency"], largest=60.0)
            nodes.set_offsets(positions)
            nodes.set_sizes(node_sizes)
            nodes.set_facecolors(np.where(injected, theme.node_color, theme.gray_500))
            label.set_text(f"{stage['size']} injected edges, "
                           f"{len(positions)} hosts")

            # a stage's scores appear once its layout has settled
            settled = stage_number + (step >= moving_frames or finished)
            shown = stages[:settled]
            x = range(len(shown))
            clip = lambda name: np.clip([s["scores"][name] for s in shown],
                                        -score_limit, score_limit)
            plain_line.set_data(x, clip(count))
            energy_line.set_data(x, clip("energy"))

    animation = FuncAnimation(fig, update, frames=n_stages * per_stage, blit=False)
    animation.save(path, writer=PillowWriter(fps=10), dpi=80)
    plt.close(fig)


if __name__ == "__main__":
    table = pd.read_csv(sys.argv[1], parse_dates=["window"])
    fit = table[table["group"] == "fit"]
    lines = {name: fit_line(fit["nodes"].to_numpy(float), fit[name].to_numpy(float))
             for name in ["energy", "edges", "max_degree", "outside"]}

    start = pd.Timestamp("2017-07-03 15:06")
    window = flows_in_window(load_flows(sys.argv[2]), start)
    all_stages = {shape: grow_attack(window, shape, lines, np.random.default_rng(0))
                  for shape in shape_titles}
    for shape, stages in all_stages.items():
        print(shape, [(s["size"], round(s["scores"]["energy"], 1),
                       round(s["scores"][plain_count[shape][0]], 1)) for s in stages])
    animate(all_stages, "results/injection_growth.gif",
            "One benign minute as each injected attack grows")
