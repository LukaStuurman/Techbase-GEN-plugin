"""Keep the v1.33.14 balance results while reusing candidate cost arrays.

These expected results were captured from the unchanged v1.33.14 solver, rather
than from a second path through the optimized implementation. They cover common
bias normalization, exact ties, fractional loads, shared roots and route limits.
"""
from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ls_netontwerp_wizard import automatic_clustering_optimization as optimization


def reference_distances(graph, sources, targets):
    values = dijkstra(graph, directed=False, indices=np.asarray(sources, dtype=int))
    return np.asarray(values[:, np.asarray(targets, dtype=int)].T)


def solve_case(size, scale, units, loads, existing, candidates, capacities,
               new_capacity, route_limit=200.0):
    left = np.arange(size - 1, dtype=np.int32)
    right = left + 1
    rows = np.concatenate((left, right))
    columns = np.concatenate((right, left))
    graph = csr_array(
        (np.full(len(rows), scale), (rows, columns)), shape=(size, size)
    )
    nodes = [(float(index) * scale, 0.0) for index in range(size)]
    engine = SimpleNamespace(
        network_distance_matrix=reference_distances,
        log=lambda message: None,
        CPU_THREADS=1,
        MAX_ROUTE_M=route_limit,
        TARGET_UTILIZATION=0.9,
        TARGET_UTILIZATION_PENALTY=10000,
    )
    optimization._install_distance_cache(engine)
    return optimization._make_greedy_solver(engine)(
        graph, nodes, np.asarray(units), np.asarray(loads, dtype=float),
        np.asarray(existing), candidates, np.asarray(capacities, dtype=float),
        new_capacity, np.arange(size), np.zeros(size, dtype=int),
    )


class CompactBalanceEquivalenceTests(unittest.TestCase):
    def assertExactResult(self, result, assignment, utilization, ownership,
                          selected, distances):
        self.assertEqual(len(result), 5)
        expected = (assignment, utilization, ownership, selected, distances)
        for actual, reference in zip(result, expected):
            np.testing.assert_array_equal(actual, reference)

    def test_bias_normalization_and_ties_keep_capacity_recovery(self):
        # Both sources become overloaded in turn. This exercises the common
        # bias shift and requires an extra source for the indivisible demand.
        candidates = [20]
        result = solve_case(
            21, 1.0, [9, 10, 11], [3, 3, 3], [0], candidates, [5], 5,
        )
        self.assertExactResult(
            result, [0, 2, 1], 0.6, [0] * 10 + [2] + [1] * 10,
            [0, 1], [9.0, 0.0, 9.0],
        )
        self.assertEqual(candidates, [20, 10])

    def test_fractional_loads_and_shared_station_roots_keep_ownership(self):
        candidates = [4, 8, 12]
        result = solve_case(
            17, 0.25, [0, 3, 7, 8, 8, 9, 13, 16],
            [0.1, 0.2, 0.3, 0.2, 0.2, 0.3, 0.2, 0.1],
            [0, 16], candidates, [0.5, 0.5], 0.5,
        )
        self.assertExactResult(
            result, [0, 2, 2, 3, 3, 4, 4, 1], 0.2,
            [0, 0, 0, 2, 2, 2, 2, 2, 3, 4, 4, 4, 4, 4, 1, 1, 1],
            [0, 1, 2], [0.0, 0.25, 0.75, 0.0, 0.0, 0.75, 0.25, 0.0],
        )
        self.assertEqual(candidates, [4, 8, 12])

    def test_route_tolerance_keeps_required_local_candidates(self):
        candidates = [4, 8, 12, 16, 20]
        result = solve_case(
            21, 0.25, [2, 6, 10, 14, 18], [0.5] * 5,
            [0], candidates, [1], 1, route_limit=0.5 - 1e-7,
        )
        self.assertExactResult(
            result, [0, 1, 1, 2, 2], 0.5,
            [0] * 5 + [1] * 8 + [2] * 8, [1, 3], [0.5] * 5,
        )
        self.assertEqual(candidates, [4, 8, 12, 16, 20])

    def test_indivisible_overload_remains_infeasible(self):
        candidates = [8]
        with self.assertRaisesRegex(
            RuntimeError, "geen capaciteitsgeldige kabel-Voronoi-verdeling"
        ):
            solve_case(9, 1.0, [3, 5], [2, 2], [0], candidates, [1], 1)
        # Failed states must still seed the same capacity candidate sequence.
        self.assertEqual(candidates, [8, 5, 6, 3, 4, 7, 2, 1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
