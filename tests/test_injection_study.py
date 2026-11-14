"""
tests for the synthetic attacks: each shape must add exactly the nodes and
edges it is defined to add, and leave the original graph untouched.
"""

import numpy as np
import pandas as pd
import pytest

from graph_builder import build_graph
from injection_study import busiest_internal_host, inject


def make_window():
    # two internal hosts and two outside hosts; 192.168.10.5 has two
    # connections and 192.168.10.9 has one
    return pd.DataFrame({
        "src_ip": ["192.168.10.5", "192.168.10.5", "192.168.10.9"],
        "dst_ip": ["8.8.8.8", "9.9.9.9", "8.8.8.8"],
        "timestamp": pd.Timestamp("2017-07-03 09:06:00"),
        "label": "BENIGN",
    })


def test_busiest_internal_host():
    assert busiest_internal_host(make_window()) == "192.168.10.5"


@pytest.mark.parametrize("shape, extra_nodes, extra_edges", [
    ("new_star", 4, 3),      # the new center and its 3 new leaves
    ("grown_hub", 3, 3),     # 3 new leaves on an existing host
    ("cross_links", 1, 3),   # one new address joined to 3 existing hosts
])
def test_each_shape_adds_its_nodes_and_edges(shape, extra_nodes, extra_edges):
    window = make_window()
    nodes, adjacency = build_graph(window)
    attacked = inject(window, shape, 3, np.random.default_rng(0))
    new_nodes, new_adjacency = build_graph(attacked)

    assert len(new_nodes) == len(nodes) + extra_nodes
    assert new_adjacency.sum() // 2 == adjacency.sum() // 2 + extra_edges

    # the original hosts keep exactly the edges they had among themselves
    old = np.isin(new_nodes, nodes)
    assert np.array_equal(new_adjacency[np.ix_(old, old)], adjacency)


def test_grown_hub_attaches_to_the_busiest_internal_host():
    attacked = inject(make_window(), "grown_hub", 3, np.random.default_rng(0))
    nodes, adjacency = build_graph(attacked)
    hub = list(nodes).index("192.168.10.5")
    assert adjacency[hub].sum() == 2 + 3
