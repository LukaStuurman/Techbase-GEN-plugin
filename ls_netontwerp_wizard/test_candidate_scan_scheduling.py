"""Compact candidate scans stay deterministic, bounded and visibly progressing."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ls_netontwerp_wizard import automatic_clustering_optimization as optimization


def reference_distances(graph, sources, targets):
    values = dijkstra(graph, directed=False, indices=np.asarray(sources, dtype=int))
    return np.asarray(values[:, np.asarray(targets, dtype=int)].T)


def graph_fixture(size=41):
    left = np.arange(size - 1, dtype=np.int32)
    right = left + 1
    rows = np.concatenate((left, right))
    columns = np.concatenate((right, left))
    graph = csr_array((np.ones(len(rows)), (rows, columns)), shape=(size, size))
    return graph, [(float(index), 0.0) for index in range(size)]


def run_case(case, parallel=False, forbid_threads=False):
    graph, nodes = graph_fixture()
    units, loads, existing, candidates, capacities, new_capacity, route_limit = case
    messages = []
    engine = SimpleNamespace(network_distance_matrix=reference_distances,
        log=messages.append, CPU_THREADS=4, MAX_ROUTE_M=route_limit,
        TARGET_UTILIZATION=.9, TARGET_UTILIZATION_PENALTY=10000)
    optimization._install_distance_cache(engine)
    workers = []
    class ObservedPool(ThreadPoolExecutor):
        def __init__(self, *args, **kwargs):
            if forbid_threads:
                raise AssertionError("A compact scan started a thread pool")
            workers.append(kwargs.get("max_workers", args[0] if args else None))
            super().__init__(*args, **kwargs)
    with patch.object(optimization, "ThreadPoolExecutor", ObservedPool), \
            patch.object(optimization, "_PARALLEL_CANDIDATE_MIN_VALUES",
                         0 if parallel else 1_000_000):
        try:
            result = optimization._make_greedy_solver(engine)(
                graph, nodes, np.asarray(units), np.asarray(loads, dtype=float),
                np.asarray(existing), list(candidates), np.asarray(capacities, dtype=float),
                new_capacity, np.arange(len(nodes)), np.zeros(len(nodes), dtype=int))
        except RuntimeError as error:
            result = str(error)
    return result, messages, workers


class CandidateScanSchedulingTests(unittest.TestCase):
    def test_compact_scans_match_the_parallel_path_exactly(self):
        cases = [
            # Empty candidates and zero-current connections.
            ([5, 10, 15, 20], [1, 0, 2, 1], [0], [25, 35], [8], 8, 200),
            # Capacity balancing and repeated candidate removal.
            ([5, 10, 15, 20, 25, 30, 35], [3, 2, 3, 2, 3, 2, 3], [0], [15, 25, 40], [6], 7, 200),
            # Ties and a connection placed at a station root.
            ([0, 10, 20, 30, 40], [1, 2, 4, 2, 1], [0, 40], [15, 25], [3, 3], 4, 200),
            # Route constraints require retained local stations.
            ([5, 15, 25, 35], [2, 2, 2, 2], [0], [10, 20, 30, 40], [8], 8, 12),
            # Indivisible demand cannot be made feasible by scheduling changes.
            ([5, 10], [100, 100], [0], [15], [1], 1, 200),
        ]
        parallel_used = False
        for case in cases:
            with self.subTest(case=case):
                original, _old_messages, old_workers = run_case(case, parallel=True)
                changed, _new_messages, new_workers = run_case(case, forbid_threads=True)
                parallel_used |= bool(old_workers)
                self.assertEqual(new_workers, [])
                self.assertTrue(all(1 <= count <= 4 for count in old_workers))
                if isinstance(original, str):
                    self.assertEqual(original, changed)
                else:
                    for before, after in zip(original, changed):
                        np.testing.assert_array_equal(before, after)
        self.assertTrue(parallel_used, "The independent parallel branch was not exercised")

    def test_large_scans_keep_the_existing_thread_budget_ceiling(self):
        choose = optimization._candidate_scan_workers
        self.assertEqual(choose(4, 62, 2763, 114), 1)
        self.assertEqual(choose(1, 100, 100000, 100), 1)
        self.assertEqual(choose(4, 100, 100000, 100), 4)
        # A small demand set can still have a large source-to-source matrix.
        self.assertEqual(choose(4, 100, 100, 1200), 4)
        self.assertEqual(choose(8, 3, 100000, 100), 3)
        self.assertEqual(choose(64, 100, 100000, 100), 24)
        self.assertEqual(choose(0, 100, 100000, 100), 1)

    def test_completed_candidate_counts_are_ordered_and_finish_each_scan(self):
        case = ([5, 10, 15, 20, 25, 30, 35], [3, 2, 3, 2, 3, 2, 3], [0],
                [15, 25, 40], [6], 7, 200)
        for parallel in (False, True):
            with self.subTest(parallel=parallel):
                _result, messages, _workers = run_case(case, parallel=parallel)
                active, done, scans = None, 0, 0
                for message in messages:
                    start = re.match(r"(\d+) (?:eerder bruikbare )?kandidaatstations ", message)
                    progress = re.fullmatch(r"Kandidaatcontrole: (\d+)/(\d+) afgerond\.", message)
                    if start:
                        if active is not None:
                            self.assertEqual(done, active)
                        active, done = int(start.group(1)), 0
                        scans += 1
                    elif progress:
                        completed, total = map(int, progress.groups())
                        self.assertEqual(total, active)
                        self.assertGreater(completed, done)
                        self.assertLessEqual(completed, total)
                        done = completed
                self.assertGreater(scans, 0)
                self.assertEqual(done, active)


if __name__ == "__main__":
    unittest.main(verbosity=2)
