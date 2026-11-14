"""
tests for graph_builder.py, using a tiny hand-made table of flows whose
correct graph we can work out on paper.
"""

import numpy as np
import pandas as pd

from graph_builder import (build_graph, flows_in_window,
                           nodes_outside_largest_component, parse_timestamps)


def test_timestamps_with_seconds_are_day_first():
    # the format with seconds writes the day before the month; hours below 8
    # are afternoon hours on a 12 hour clock, 8 to 12 are left as they are
    raw = pd.Series([" 03/07/2017 08:55:58", "03/07/2017 12:10:00", "03/07/2017 1:05:09"])
    expected = pd.to_datetime(["2017-07-03 08:55:58", "2017-07-03 12:10:00",
                               "2017-07-03 13:05:09"])
    assert list(parse_timestamps(raw)) == list(expected)


def test_timestamps_without_seconds_are_month_first():
    raw = pd.Series(["7/7/2017 9:34", "7/7/2017 12:59", "7/7/2017 3:30", "7/7/2017 5:02"])
    expected = pd.to_datetime(["2017-07-07 09:34", "2017-07-07 12:59",
                               "2017-07-07 15:30", "2017-07-07 17:02"])
    assert list(parse_timestamps(raw)) == list(expected)


def test_nodes_outside_largest_component():
    # a chain of three nodes, a separate pair, and a node with no edges
    adjacency = np.zeros((6, 6), dtype=int)
    for a, b in [(0, 1), (1, 2), (3, 4)]:
        adjacency[a, b] = adjacency[b, a] = 1
    assert nodes_outside_largest_component(adjacency) == 3


def make_flows():
    # four flows between hosts a, b, c, d:
    #   a -> b and b -> a must become one single edge a - b
    #   a -> c gives the edge a - c
    #   d -> d is a host talking to itself and must be ignored
    return pd.DataFrame({
        "src_ip": ["a", "b", "a", "d"],
        "dst_ip": ["b", "a", "c", "d"],
        "timestamp": pd.to_datetime([
            "2017-07-03 09:00:10",
            "2017-07-03 09:00:20",
            "2017-07-03 09:00:59",
            "2017-07-03 09:01:00",
        ]),
    })


def test_nodes_are_sorted_and_skip_self_loops():
    nodes, _ = build_graph(make_flows())
    # d only appears in a self-loop, so it is not a node
    assert list(nodes) == ["a", "b", "c"]


def test_adjacency_matches_hand_calculation():
    _, adjacency = build_graph(make_flows())
    # rows and columns follow the node order a, b, c
    expected = np.array([
        [0, 1, 1],
        [1, 0, 0],
        [1, 0, 0],
    ])
    assert np.array_equal(adjacency, expected)


def test_adjacency_is_symmetric_with_empty_diagonal():
    _, adjacency = build_graph(make_flows())
    assert np.array_equal(adjacency, adjacency.T)
    assert np.all(np.diag(adjacency) == 0)


def test_window_excludes_its_end():
    flows = make_flows()
    start = pd.Timestamp("2017-07-03 09:00:00")
    window = flows_in_window(flows, start, length="60s")
    # 09:01:00 is the start of the next window, so only 3 flows belong here
    assert len(window) == 3
