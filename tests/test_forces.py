"""
unit tests for the force formulas, checked against results worked out on
paper.
"""

import numpy as np
import pytest

from example_graphs import two_cliques, two_nodes
from force_simulation import (energy, move, net_forces, pairwise,
                              residual_force, stiffness)


def test_residual_ignores_force_pushing_into_a_wall():
    # node 0 rests on the right wall and is pushed further right: the wall
    # cancels that push, so only its upward part counts. node 1 is free
    positions = np.array([[0.5, 0.0], [0.0, 0.0]])
    forces = np.array([[4.0, 0.3], [0.1, 0.0]])
    assert np.isclose(residual_force(positions, forces, 1.0, 1.0), 0.3)
    # a push away from the wall is not cancelled
    forces = np.array([[-4.0, 0.3], [0.1, 0.0]])
    assert np.isclose(residual_force(positions, forces, 1.0, 1.0), np.hypot(4.0, 0.3))


def test_move_caps_the_step_and_stays_in_the_frame():
    positions = np.array([[0.0, 0.0], [0.0, 0.0], [0.45, 0.0]])
    forces = np.array([[0.02, 0.0], [3.0, 4.0], [1.0, 0.0]])
    moved = move(positions, forces, temperature=0.1, width=1.0, height=1.0,
                 step_size=np.array([0.5, 0.5, 0.5]))
    # small force: the step is step_size * force
    assert np.allclose(moved[0], [0.01, 0.0])
    # large force: the step has length temperature, along the force
    assert np.allclose(moved[1], [0.06, 0.08])
    # a step that would leave the frame ends on its edge
    assert np.allclose(moved[2], [0.5, 0.0])


def test_two_nodes_at_distance_k_feel_no_force():
    # at d = k the attraction d**2 / k and the repulsion k**2 / d are equal
    k = 0.2
    positions = np.array([[0.0, 0.0], [k, 0.0]])
    diff, dist = pairwise(positions, 1e-12)
    forces = net_forces(positions, diff, dist, two_nodes(), k)
    assert np.allclose(forces, 0.0, atol=1e-12)


def test_two_nodes_at_distance_k_have_stiffness_3():
    # spring 2d/k = 2 plus repulsion k**2/d**2 = 1
    k = 0.2
    _, dist = pairwise(np.array([[0.0, 0.0], [k, 0.0]]), 1e-12)
    assert np.allclose(stiffness(dist, two_nodes(), k), [3.0, 3.0])


@pytest.mark.parametrize("gravity", [0.0, 1.0])
def test_forces_are_minus_the_gradient_of_the_energy(gravity):
    # move one coordinate a tiny amount h in both directions; the change in
    # energy divided by 2h approximates the derivative, which must equal
    # minus the force (the check of the energy derivation, with and without
    # the central gravity)
    adjacency = two_cliques(size=3)
    k = 0.3
    positions = np.random.default_rng(1).uniform(-0.5, 0.5, size=(6, 2))
    diff, dist = pairwise(positions, 1e-12)
    forces = net_forces(positions, diff, dist, adjacency, k, gravity)

    def energy_at(p):
        return energy(p, pairwise(p, 1e-12)[1], adjacency, k, gravity)

    h = 1e-6
    for v in range(6):
        for axis in range(2):
            shifted_up = positions.copy()
            shifted_down = positions.copy()
            shifted_up[v, axis] += h
            shifted_down[v, axis] -= h
            slope = (energy_at(shifted_up) - energy_at(shifted_down)) / (2 * h)
            assert np.isclose(-slope, forces[v, axis], rtol=1e-5, atol=1e-8)
