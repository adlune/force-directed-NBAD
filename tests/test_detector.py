"""
tests for the baseline line and the z-score, on numbers worked out by hand.
"""

import numpy as np

from detector import fit_line, z_score


def test_fit_line_recovers_a_known_line():
    # values lie on 2 * nodes + 1, shifted by +1 and -1 alternately
    nodes = np.array([10.0, 20.0, 30.0, 40.0])
    values = 2 * nodes + 1 + np.array([1.0, -1.0, -1.0, 1.0])
    slope, intercept, spread = fit_line(nodes, values)
    assert np.isclose(slope, 2.0)
    assert np.isclose(intercept, 1.0)
    # four leftovers of size 1, two degrees of freedom: sqrt(4 / 2)
    assert np.isclose(spread, np.sqrt(2.0))


def test_z_score_measures_distance_from_the_line():
    line = (2.0, 1.0, 0.5)
    # at nodes = 10 the line predicts 21; 22 is two spreads above it
    assert np.allclose(z_score(np.array([10.0]), np.array([22.0]), line), [2.0])
