"""Exact graph distances under candidate changes, graph edits and parallel scans."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch
import sys

import numpy as np
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ls_netontwerp_wizard import automatic_clustering_optimization as optimization


def reference(adjacency, sources, targets):
    values = dijkstra(adjacency, directed=False, indices=np.asarray(sources, dtype=int))
    return np.asarray(values[:, np.asarray(targets, dtype=int)].T)


def path_graph(size=20):
    # These small fixtures fit the 32-bit sparse-index interface also used by
    # older SciPy versions bundled with supported QGIS distributions.
    rows = np.concatenate([np.arange(size - 1, dtype=np.int32), np.arange(1, size, dtype=np.int32)])
    columns = np.concatenate([np.arange(1, size, dtype=np.int32), np.arange(size - 1, dtype=np.int32)])
    return csr_array((np.ones(len(rows)), (rows, columns)), shape=(size, size))


@contextmanager
def cached_engine(full_bytes=128 * 1024 * 1024, compact_bytes=64 * 1024 * 1024):
    engine = SimpleNamespace(network_distance_matrix=reference)
    with patch.object(optimization, "_DISTANCE_FULL_CACHE_BYTES", full_bytes), \
            patch.object(optimization, "_DISTANCE_COMPACT_CACHE_BYTES", compact_bytes):
        optimization._install_distance_cache(engine)
    yield engine


class NetworkDistanceCacheTests(TestCase):
    def test_candidate_subsets_order_and_duplicates_reuse_exact_source_rows(self):
        graph = path_graph()
        with cached_engine() as engine:
            for removed in range(8):
                sources = [value for value in range(10) if value != removed]
                targets = list(reversed(sources)) + [sources[0], sources[0]]
                np.testing.assert_array_equal(
                    engine.network_distance_matrix(graph, sources, targets),
                    reference(graph, sources, targets),
                )
            info = engine.network_distance_matrix._ls_cache_info()
            self.assertEqual(info["rows_calculated"], 10)
            self.assertGreater(info["full_hits"], 0)
            # Callers may alter returned matrices without changing cached data.
            engine.network_distance_matrix(graph, [0, 0, 9], [9, 0])[:] = -999
            np.testing.assert_array_equal(
                engine.network_distance_matrix(graph, [0, 0, 9], [9, 0]),
                reference(graph, [0, 0, 9], [9, 0]),
            )

    def test_changed_edge_costs_in_same_array_invalidate_cached_routes(self):
        graph = path_graph(4)
        with cached_engine() as engine:
            first = engine.network_distance_matrix(graph, [0, 3], [0, 1, 2, 3])
            pointer = graph.data.__array_interface__["data"][0]
            graph.data[:] *= 2
            self.assertEqual(pointer, graph.data.__array_interface__["data"][0])
            result = engine.network_distance_matrix(graph, [0, 3], [0, 1, 2, 3])
            np.testing.assert_array_equal(result, first * 2)
            np.testing.assert_array_equal(result, reference(graph, [0, 3], [0, 1, 2, 3]))
            self.assertEqual(engine.network_distance_matrix._ls_cache_info()["graph_resets"], 2)

    def test_rewired_graph_and_different_graph_never_reuse_old_distances(self):
        graph = path_graph(4)
        with cached_engine() as engine:
            first = engine.network_distance_matrix(graph, [0, 3], [0, 1, 2, 3])
            # The same six edges, buffers and row degrees, but a different path:
            # 0--2--1--3 instead of 0--1--2--3.
            graph.indices[:] = [2, 2, 3, 0, 1, 1]
            result = engine.network_distance_matrix(graph, [0, 3], [0, 1, 2, 3])
            self.assertFalse(np.array_equal(first, result))
            np.testing.assert_array_equal(result, reference(graph, [0, 3], [0, 1, 2, 3]))
            other = path_graph(4)
            np.testing.assert_array_equal(
                engine.network_distance_matrix(other, [0, 3], [0, 1, 2, 3]), first,
            )

    def test_parallel_candidate_scans_calculate_each_source_once(self):
        graph = path_graph(100)
        requests = [(list(range(10)), [index, 99 - index, index]) for index in range(16)]
        with cached_engine() as engine:
            with ThreadPoolExecutor(max_workers=8) as executor:
                results = list(executor.map(
                    lambda request: engine.network_distance_matrix(graph, *request), requests,
                ))
            for result, request in zip(results, requests):
                np.testing.assert_array_equal(result, reference(graph, *request))
            self.assertEqual(engine.network_distance_matrix._ls_cache_info()["rows_calculated"], 10)

    def test_changed_row_pointers_in_place_invalidate_cached_routes(self):
        graph = csr_array((
            np.asarray([1., 2., 3., 4.]), np.asarray([1, 2, 3, 0], dtype=np.int32),
            np.asarray([0, 1, 2, 3, 4], dtype=np.int32),
        ), shape=(4, 4))
        with cached_engine() as engine:
            first = engine.network_distance_matrix(graph, [0, 1], [1, 2, 3])
            # Move one edge to another source row without replacing any sparse
            # buffer. Both representations have sorted indices in every row.
            graph.indptr[:] = [0, 2, 2, 3, 4]
            result = engine.network_distance_matrix(graph, [0, 1], [1, 2, 3])
            self.assertFalse(np.array_equal(first, result))
            np.testing.assert_array_equal(result, reference(graph, [0, 1], [1, 2, 3]))
            self.assertEqual(engine.network_distance_matrix._ls_cache_info()["graph_resets"], 2)

    def test_lru_payloads_stay_bounded_and_eviction_preserves_results(self):
        graph = path_graph(20)
        with cached_engine(full_bytes=320, compact_bytes=240) as engine:
            for index in range(12):
                sources, targets = [index, index + 1, index + 2], [index + 3, 0]
                np.testing.assert_array_equal(
                    engine.network_distance_matrix(graph, sources, targets),
                    reference(graph, sources, targets),
                )
                info = engine.network_distance_matrix._ls_cache_info()
                self.assertLessEqual(info["full_bytes"], info["full_limit"])
                self.assertLessEqual(info["compact_bytes"], info["compact_limit"])
            self.assertEqual(info["full_entries"], 2)

    def test_compact_fallback_and_empty_or_disconnected_requests(self):
        graph = path_graph(20)
        graph[10, 11] = graph[11, 10] = 0
        graph.eliminate_zeros()
        with cached_engine(full_bytes=0, compact_bytes=4096) as engine:
            for _ in range(3):
                np.testing.assert_array_equal(
                    engine.network_distance_matrix(graph, [0, 19, 0], [1, 18]),
                    reference(graph, [0, 19, 0], [1, 18]),
                )
            info = engine.network_distance_matrix._ls_cache_info()
            self.assertEqual(info["rows_calculated"], 2)
            self.assertEqual(info["full_entries"], 0)
            self.assertGreater(info["compact_hits"], 0)
            self.assertEqual(engine.network_distance_matrix(graph, [], [0]).shape, (1, 0))
            self.assertEqual(engine.network_distance_matrix(graph, [0], []).shape, (0, 1))
            self.assertEqual(engine.network_distance_matrix(graph, [], []).shape, (0, 0))
            self.assertEqual(engine.network_distance_matrix._ls_cache_info(), info)

    def test_solver_choices_match_fresh_distances_for_feasible_and_impossible_cases(self):
        graph = path_graph(41)
        nodes = [(float(index), 0.0) for index in range(41)]
        cases = [
            ([5, 10, 15, 20], [1, 0, 2, 1], [0], [25, 35], [8], 8),
            ([5, 10, 15, 20, 25, 30, 35], [3, 2, 3, 2, 3, 2, 3], [0], [15, 25, 40], [6], 7),
            ([0, 10, 20, 30, 40], [1, 2, 4, 2, 1], [0, 40], [15, 25], [3, 3], 4),
            ([5, 10], [100, 100], [0], [15], [1], 1),
        ]
        for units, loads, existing, candidates, capacities, new_capacity in cases:
            with cached_engine() as fast:
                original = SimpleNamespace(network_distance_matrix=reference)
                answers = []
                for engine in (original, fast):
                    engine.log = lambda *_: None
                    engine.CPU_THREADS = 4
                    engine.MAX_ROUTE_M = 200
                    engine.TARGET_UTILIZATION = .9
                    engine.TARGET_UTILIZATION_PENALTY = 10000
                    try:
                        answers.append(optimization._make_greedy_solver(engine)(
                            graph, nodes, np.array(units), np.array(loads, dtype=float),
                            np.array(existing), list(candidates), np.array(capacities, dtype=float),
                            new_capacity, np.arange(len(nodes)), np.zeros(len(nodes), dtype=int),
                        ))
                    except RuntimeError as error:
                        answers.append(str(error))
                if isinstance(answers[0], str):
                    self.assertEqual(answers[0], answers[1])
                else:
                    for before, after in zip(*answers):
                        np.testing.assert_array_equal(before, after)


if __name__ == "__main__":
    main(verbosity=2)
