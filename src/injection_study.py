"""
injection_study.py

a controlled experiment: add a synthetic attack of known shape and size to
benign windows, simulate the window with and without it, and record the
measurements of both. because we add the attack ourselves, we know exactly
which windows are attacked and how strongly.

the graph is undirected, so only the shape drawn by the new edges matters:
  new_star     one new address joined to `size` new addresses
  grown_hub    the busiest internal host joined to `size` new addresses
  cross_links  one new address joined to `size` hosts already in the window

usage:
  python src/injection_study.py data/raw/Monday-WorkingHours.pcap_ISCX.csv
      --output results/injection_study.csv
"""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from force_simulation import run_simulation
from graph_builder import (build_graph, flows_in_window, load_flows,
                           nodes_outside_largest_component, window_starts)

shapes = ["new_star", "grown_hub", "cross_links"]
sizes = [5, 10, 20, 40, 80, 160]
internal_prefix = "192.168.10."
injected_prefix = "198.18."


def synthetic_addresses(count):
    """
    `count` addresses from 198.18.0.0/15, a range reserved for testing that
    real traffic does not use, so they never collide with a real host.
    """
    return [f"{injected_prefix}{i // 256}.{i % 256}" for i in range(count)]


def busiest_internal_host(window_flows):
    """the internal address that talks to the most distinct hosts."""
    nodes, adjacency = build_graph(window_flows)
    degree = adjacency.sum(axis=1)
    internal = np.char.startswith(nodes.astype(str), internal_prefix)
    return nodes[internal][np.argmax(degree[internal])]


def inject(window_flows, shape, size, rng):
    """
    return the flows of the window plus the flows of one synthetic attack.
    each new flow is one row with a source, a destination, the time of the
    window and the label INJECTED; build_graph turns each row into an edge.
    """
    new = synthetic_addresses(size + 1)
    if shape == "new_star":
        sources, targets = [new[0]] * size, new[1:]
    elif shape == "grown_hub":
        sources, targets = new[1:], [busiest_internal_host(window_flows)] * size
    elif shape == "cross_links":
        hosts = build_graph(window_flows)[0]
        sources, targets = [new[0]] * size, rng.choice(hosts, size, replace=False)
    attack = pd.DataFrame({
        "src_ip": sources,
        "dst_ip": targets,
        "timestamp": window_flows["timestamp"].iloc[0],
        "label": "INJECTED",
    })
    return pd.concat([window_flows, attack], ignore_index=True)


def measure(job):
    """
    simulate one graph and return one row of measurements. job is a
    dictionary with the adjacency matrix, the seed, the tolerance and the
    labels that identify the observation (window, group, shape, size).
    """
    adjacency = job.pop("adjacency")
    clock = time.perf_counter()
    result = run_simulation(adjacency, seed=job["seed"], tolerance=job["tolerance"],
                            record_history=False)
    degree = adjacency.sum(axis=1)
    return {
        **job,
        "nodes": len(adjacency),
        "edges": adjacency.sum() // 2,
        "max_degree": degree.max(),
        "outside": nodes_outside_largest_component(adjacency),
        "iterations": result["iterations"],
        "converged": result["converged"],
        "energy": result["energy"],
        "spring_energy": result["spring_energy"],
        "seconds": time.perf_counter() - clock,
    }


def build_jobs(flows, seeds, tolerance, n_attacked):
    """
    one job per graph and seed. minutes that are multiples of 12 form the
    fit set and minutes 6 later the test set; the attacks go into n_attacked
    windows of the test set, spread evenly over the day.
    """
    starts = window_starts(flows)
    # the first and last minutes of the capture are incomplete
    starts = starts[1:-1]
    fit = starts[starts.minute % 12 == 0]
    test = starts[starts.minute % 12 == 6]
    attacked = test[np.linspace(0, len(test) - 1, n_attacked).astype(int)]

    graphs = []     # (labels, adjacency) for every graph to simulate
    for group, group_starts in [("fit", fit), ("test", test)]:
        for start in group_starts:
            window = flows_in_window(flows, start)
            labels = {"window": start, "group": group, "shape": "none", "size": 0}
            graphs.append((labels, build_graph(window)[1]))
            if start not in attacked:
                continue
            # the random targets of cross_links come from a generator seeded
            # with the window's time of day, so the study is repeatable
            rng = np.random.default_rng(start.hour * 60 + start.minute)
            n_hosts = len(build_graph(window)[0])
            for shape in shapes:
                for size in sizes:
                    if shape == "cross_links" and size > n_hosts:
                        continue
                    labels = {"window": start, "group": "attacked",
                              "shape": shape, "size": size}
                    graphs.append((labels, build_graph(inject(window, shape, size, rng))[1]))

    return [{**labels, "seed": seed, "tolerance": tolerance, "adjacency": adjacency}
            for labels, adjacency in graphs for seed in seeds]


def main():
    parser = argparse.ArgumentParser(description="injection study on benign windows")
    parser.add_argument("file", help="the benign CSV file (Monday)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seeds", type=int, default=3, help="seeds 0 .. seeds-1")
    parser.add_argument("--tolerance", type=float, default=1e-2)
    parser.add_argument("--attacked", type=int, default=10, help="number of attacked windows")
    parser.add_argument("--output", default="results/injection_study.csv")
    args = parser.parse_args()

    jobs = build_jobs(load_flows(args.file), range(args.seeds), args.tolerance,
                      args.attacked)
    # the largest graphs first, so the slow jobs do not all end up at the end
    jobs.sort(key=lambda job: -len(job["adjacency"]))
    print(f"{len(jobs)} simulations on {args.workers} processes", flush=True)

    clock = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        table = pd.DataFrame(list(pool.map(measure, jobs)))
    print(f"done in {time.perf_counter() - clock:.0f} s", flush=True)

    table = table.sort_values(["window", "shape", "size", "seed"])
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.output, index=False)


# the guard is required for the process pool: each worker process imports
# this file, and without it every worker would start its own pool
if __name__ == "__main__":
    main()
