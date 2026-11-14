"""
detector.py

turns a measurement of a window into a score that says how unusual it is,
after removing what the number of nodes alone explains.

most measurements of a window grow with its number of nodes (a window with
twice the hosts has about twice the energy, twice the edges, and so on), so
their raw values mostly say how busy the minute was. the baseline is a
straight line fitted on benign windows; the score of a window is how far it
lies from that line, in units of the usual benign scatter.
"""

import numpy as np


def fit_line(nodes, values):
    """
    fit values = slope * nodes + intercept by least squares on benign
    windows. returns (slope, intercept, spread), where spread is the standard
    deviation of what the line leaves unexplained.
    """
    slope, intercept = np.polyfit(nodes, values, 1)
    leftover = values - (slope * nodes + intercept)
    # two numbers were fitted, so two degrees of freedom are used up
    spread = np.std(leftover, ddof=2)
    return slope, intercept, spread


def z_score(nodes, values, line):
    """
    distance of each value from the fitted line, divided by the benign
    spread. about 95% of benign windows are expected between -2 and 2.
    """
    slope, intercept, spread = line
    return (values - (slope * nodes + intercept)) / spread
