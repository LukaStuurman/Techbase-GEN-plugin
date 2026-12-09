from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import OrderedDict
from threading import Lock

import numpy as np
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree


def _positive_int(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _qgis_thread_budget(context=None) -> tuple[int, int, int | None]:
    """Return (logical processors, usable QGIS budget, explicit context limit)."""
    logical = max(1, os.cpu_count() or 1)
    limits = [logical, 64]
    context_limit = None
    try:
        context_limit = _positive_int(context.maximumThreads()) if context is not None else None
    except (AttributeError, RuntimeError, TypeError):
        context_limit = None
    if context_limit:
        limits.append(context_limit)
    try:
        from qgis.core import QgsApplication

        app_limit = _positive_int(QgsApplication.maxThreads())
    except (ImportError, AttributeError, RuntimeError, TypeError):
        app_limit = None
    if app_limit:
        limits.append(app_limit)
    return logical, max(1, min(limits)), context_limit


def _install_qgis_thread_budget(workflow_runner_class) -> None:
    original = workflow_runner_class._configure_cpu_threads
    if getattr(original, "_ls_auto_cluster_optimized", False):
        return

    def configured(self):
        logical, qgis_budget, _context_limit = _qgis_thread_budget(
            getattr(self, "context", None)
        )
        if self.v.get("auto_cpu_threads", True):
            # Keep one logical processor free where possible, but never exceed
            # QGIS' own Processing/application thread budget.
            preferred = max(1, logical - 1)
            threads = min(preferred, qgis_budget)
        else:
            requested = max(1, int(self.v.get("cpu_threads", 1)))
            threads = min(requested, logical, qgis_budget, 64)
        threads = max(1, int(threads))
        self.v["effective_cpu_threads"] = threads
        for variable in (
            "LS_NETONTWERP_THREADS",
            "OMP_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
        ):
            os.environ[variable] = str(threads)
        self.progress(
            0,
            f"CPU-versnelling: {threads} thread(s); QGIS-budget {qgis_budget}, "
            f"systeem {logical} logisch",
        )
        return threads

    configured._ls_auto_cluster_optimized = True
    workflow_runner_class._configure_cpu_threads = configured


def _install_engine_loader_patch(workflow_runner_class) -> None:
    original = workflow_runner_class._algorithm
    if getattr(original, "_ls_auto_cluster_optimized", False):
        return

    def algorithm(self, key):
        instance = original(self, key)
        if key != "clustering" or not hasattr(instance, "_load_engine"):
            return instance
        original_loader = instance._load_engine

        def optimized_loader():
            engine = original_loader()
            install_engine_optimizations(engine)
            return engine

        instance._load_engine = optimized_loader
        return instance

    algorithm._ls_auto_cluster_optimized = True
    workflow_runner_class._algorithm = algorithm


def install_workflow_optimizations(workflow_runner_class) -> None:
    """Install safe automatic-clustering accelerations into the wizard runner."""
    if getattr(workflow_runner_class, "_ls_auto_cluster_optimizations_installed", False):
        return
    _install_qgis_thread_budget(workflow_runner_class)
    _install_engine_loader_patch(workflow_runner_class)
    workflow_runner_class._ls_auto_cluster_optimizations_installed = True


# Cache payloads are bounded independently of the size of the candidate search.
# Full rows allow a different target set to reuse the same Dijkstra calculation.
# Compact rows retain the old benefit when a graph is too large for full rows.
_DISTANCE_FULL_CACHE_BYTES = 128 * 1024 * 1024
_DISTANCE_COMPACT_CACHE_BYTES = 64 * 1024 * 1024
_DISTANCE_WORK_BYTES = 64 * 1024 * 1024

# Compact candidate trials perform many short Python/NumPy operations. Running
# those loops concurrently costs more interpreter/thread hand-offs than useful
# parallel work. Keep larger distance matrices on the existing parallel path.
_PARALLEL_CANDIDATE_MIN_VALUES = 1_000_000


def _candidate_scan_workers(thread_budget, candidate_count, unit_count, source_count):
    """Use the QGIS budget as a ceiling, with serial compact candidate scans."""
    available = min(max(1, int(thread_budget)), max(1, int(candidate_count)), 24)
    # Include source-to-demand and source-to-source matrices, plus both
    # temporary member-cost matrices in the worst case that all units belong
    # to one station. This is a conservative work estimate, not a RAM limit.
    values = int(source_count) * (3 * int(unit_count) + int(source_count))
    if values <= _PARALLEL_CANDIDATE_MIN_VALUES:
        return 1
    return available


def _install_distance_cache(engine) -> None:
    """Reuse exact source distances across changing candidate/target subsets."""
    if getattr(engine.network_distance_matrix, "_ls_compact_cache", False):
        return

    full_rows = OrderedDict()
    compact_rows = OrderedDict()
    cache_lock = Lock()
    cached_graph = None
    graph_state = None
    full_bytes = compact_bytes = 0
    full_limit = max(0, int(_DISTANCE_FULL_CACHE_BYTES))
    compact_limit = max(0, int(_DISTANCE_COMPACT_CACHE_BYTES))
    work_limit = max(8, int(_DISTANCE_WORK_BYTES))
    metrics = dict(rows_calculated=0, full_hits=0, compact_hits=0, graph_resets=0)

    def graph_snapshot(adjacency):
        return (
            adjacency.shape, adjacency.format, adjacency.dtype.str,
            adjacency.indptr.copy(), adjacency.indices.copy(), adjacency.data.copy(),
        )

    def graph_unchanged(adjacency):
        # Object identity and buffer addresses alone miss edits to edge costs or
        # topology. Compare the sparse arrays too, without retaining old graphs.
        return (
            adjacency is cached_graph
            and adjacency.shape == graph_state[0]
            and adjacency.format == graph_state[1]
            and adjacency.dtype.str == graph_state[2]
            and np.array_equal(adjacency.indptr, graph_state[3])
            and np.array_equal(adjacency.indices, graph_state[4])
            and np.array_equal(adjacency.data, graph_state[5])
        )

    def store_full(source, row):
        nonlocal full_bytes
        size = row.nbytes
        if size > full_limit:
            return
        previous = full_rows.pop(source, None)
        if previous is not None:
            full_bytes -= previous.nbytes
        while full_rows and full_bytes + size > full_limit:
            _key, evicted = full_rows.popitem(last=False)
            full_bytes -= evicted.nbytes
        retained = row.copy()
        retained.flags.writeable = False
        full_rows[source] = retained
        full_bytes += size

    def store_compact(source, target_key, row):
        nonlocal compact_bytes
        key = (source, target_key)
        # Charge target bytes per entry even though rows from the same call
        # share that immutable object. This conservatively bounds key storage.
        size = row.nbytes + len(target_key)
        if size > compact_limit:
            return
        previous = compact_rows.pop(key, None)
        if previous is not None:
            compact_bytes -= previous.nbytes + len(target_key)
        while compact_rows and compact_bytes + size > compact_limit:
            old_key, evicted = compact_rows.popitem(last=False)
            compact_bytes -= evicted.nbytes + len(old_key[1])
        row.flags.writeable = False
        compact_rows[key] = row
        compact_bytes += size

    def cached_network_distance_matrix(adjacency, source_indices, target_indices):
        nonlocal cached_graph, graph_state, full_bytes, compact_bytes
        sources = np.asarray(source_indices, dtype=int).reshape(-1)
        targets = np.asarray(target_indices, dtype=int).reshape(-1)
        result = np.empty((len(targets), len(sources)), dtype=float)
        if len(sources) == 0 or len(targets) == 0:
            return result

        positions = {}
        for column, source in enumerate(sources):
            positions.setdefault(int(source), []).append(column)
        target_key = np.ascontiguousarray(targets, dtype=np.int64).tobytes()

        def set_columns(source, values):
            for column in positions[source]:
                result[:, column] = values

        # A candidate scan can request an uncached source on several threads at
        # once. Keep calculation and insertion in the same critical section, so
        # each missing row is calculated once, not once per candidate worker.
        with cache_lock:
            if graph_state is None or not graph_unchanged(adjacency):
                full_rows.clear()
                compact_rows.clear()
                full_bytes = compact_bytes = 0
                cached_graph = adjacency
                graph_state = graph_snapshot(adjacency)
                metrics["graph_resets"] += 1

            missing = []
            for source in positions:
                row = full_rows.get(source)
                if row is not None:
                    full_rows.move_to_end(source)
                    compact = np.asarray(row[targets], dtype=float)
                    store_compact(source, target_key, compact)
                    set_columns(source, compact)
                    metrics["full_hits"] += 1
                    continue
                key = (source, target_key)
                compact = compact_rows.get(key)
                if compact is not None:
                    compact_rows.move_to_end(key)
                    set_columns(source, compact)
                    metrics["compact_hits"] += 1
                    continue
                missing.append(source)

            bytes_per_source = max(8, int(adjacency.shape[0]) * 8)
            batch_size = max(1, work_limit // bytes_per_source)
            for start in range(0, len(missing), batch_size):
                batch = missing[start : start + batch_size]
                calculated = dijkstra(
                    adjacency, directed=False, indices=np.asarray(batch, dtype=int),
                    return_predecessors=False,
                )
                calculated = np.asarray(calculated, dtype=float)
                if calculated.ndim == 1:
                    calculated = calculated[None, :]
                for source, row in zip(batch, calculated):
                    compact = np.asarray(row[targets], dtype=float)
                    set_columns(source, compact)
                    store_full(source, row)
                    store_compact(source, target_key, compact)
                metrics["rows_calculated"] += len(batch)
        return result

    def cache_info():
        with cache_lock:
            return dict(
                metrics, full_entries=len(full_rows), compact_entries=len(compact_rows),
                full_bytes=full_bytes, compact_bytes=compact_bytes,
                full_limit=full_limit, compact_limit=compact_limit,
            )

    cached_network_distance_matrix._ls_compact_cache = True
    cached_network_distance_matrix._ls_cache = compact_rows
    cached_network_distance_matrix._ls_cache_info = cache_info
    engine.network_distance_matrix = cached_network_distance_matrix


def _make_greedy_solver(engine):
    def solve_greedy_voronoi_connected_assignment(
        adjacency,
        node_list,
        unit_node_indices,
        loads,
        existing_source_indices,
        candidate_source_indices,
        existing_capacities,
        new_capacity,
        regular_node_indices,
        graph_component_by_node_index,
        preferred_candidate_indices=None,
    ):
        """Memory-lean exact equivalent of the automatic Voronoi fallback.

        Candidate scans operate only on source-to-demand distances. Full graph
        ownership is constructed once, after the final candidate set is known.
        Every capacity, route and source-node ownership rule remains enforced.
        """
        node_xy = np.asarray(node_list, dtype=float)
        unit_node_indices_arr = np.asarray(unit_node_indices, dtype=int)
        loads_arr = np.asarray(loads, dtype=float)
        existing_source_indices_arr = np.asarray(existing_source_indices, dtype=int)
        existing_capacities_arr = np.asarray(existing_capacities, dtype=float)
        regular_node_indices_arr = np.asarray(regular_node_indices, dtype=int)
        graph_components = np.asarray(graph_component_by_node_index, dtype=int)

        regular_by_component: dict[int, np.ndarray] = {}
        regular_tree_by_component: dict[int, cKDTree] = {}
        for component_index in np.unique(graph_components):
            indices = regular_node_indices_arr[
                graph_components[regular_node_indices_arr] == component_index
            ]
            if len(indices):
                regular_by_component[int(component_index)] = indices
                regular_tree_by_component[int(component_index)] = cKDTree(node_xy[indices])

        units_by_graph_node: dict[int, np.ndarray] = {}
        for graph_index in np.unique(unit_node_indices_arr):
            units_by_graph_node[int(graph_index)] = np.flatnonzero(
                unit_node_indices_arr == int(graph_index)
            )

        last_overloaded = None
        last_assignment = None
        last_unit_distances = None
        last_problem_units = None

        def compact_distances(source_indices):
            return engine.network_distance_matrix(
                adjacency,
                np.asarray(source_indices, dtype=int),
                unit_node_indices_arr,
            )

        def build_node_cluster(source_indices, biases):
            source_indices = np.asarray(source_indices, dtype=int)
            node_count = int(adjacency.shape[0])
            best_distance = np.full(node_count, np.inf, dtype=float)
            owner = np.full(node_count, -1, dtype=int)
            # Keep full-graph Dijkstra peak memory around 192 MiB. This work is
            # done only once for the finally accepted source set.
            bytes_per_source = max(8, node_count * 8)
            batch_size = max(
                1,
                min(len(source_indices), (192 * 1024 * 1024) // bytes_per_source),
            )
            for start in range(0, len(source_indices), batch_size):
                batch = source_indices[start : start + batch_size]
                distances = dijkstra(
                    adjacency,
                    directed=False,
                    indices=batch,
                    return_predecessors=False,
                )
                distances = np.asarray(distances, dtype=float)
                if distances.ndim == 1:
                    distances = distances[None, :]
                for offset, row in enumerate(distances):
                    station_index = start + offset
                    adjusted = row + float(biases[station_index])
                    better = adjusted < best_distance
                    best_distance[better] = adjusted[better]
                    owner[better] = station_index
            # Preserve the original fallback's hard root ownership override.
            for station_index, graph_index in enumerate(source_indices):
                owner[int(graph_index)] = station_index
            return owner

        def evaluate(selected_candidates, record_failure=True, build_full_ownership=False):
            nonlocal last_overloaded, last_assignment, last_unit_distances, last_problem_units
            source_indices = np.concatenate(
                [
                    existing_source_indices_arr,
                    np.asarray(
                        [candidate_source_indices[index] for index in selected_candidates],
                        dtype=int,
                    ),
                ]
            )
            if len(np.unique(source_indices)) != len(source_indices):
                return None
            unit_distance_matrix = compact_distances(source_indices)
            root_distances = engine.network_distance_matrix(adjacency, source_indices, source_indices)
            if np.any(~np.isfinite(unit_distance_matrix).any(axis=1)):
                return None
            capacities = np.concatenate(
                [
                    existing_capacities_arr,
                    np.full(len(selected_candidates), new_capacity, dtype=float),
                ]
            )
            biases = np.zeros(len(capacities), dtype=float)
            assignment = np.argmin(unit_distance_matrix, axis=1)
            unit_distances = np.zeros(len(loads_arr), dtype=float)
            station_loads = np.zeros(len(capacities), dtype=float)
            unit_range = np.arange(len(loads_arr))
            source_range = np.arange(len(source_indices))
            capacity_limits = capacities + 1e-6
            best_excess = np.inf
            stalled_iterations = 0
            root_mismatch = np.zeros(len(loads_arr), dtype=bool)

            for _balance_iteration in range(10000):
                unit_distances = unit_distance_matrix[unit_range, assignment]
                station_loads = np.bincount(
                    assignment, weights=loads_arr, minlength=len(capacities)
                )
                root_owners = (root_distances + biases[None, :]).argmin(axis=1)
                stolen_roots = (root_owners != source_range).nonzero()[0]
                if len(stolen_roots):
                    break
                if (~np.isfinite(unit_distances)).any() or (
                    unit_distances > engine.MAX_ROUTE_M + 1e-7
                ).any():
                    break
                overloaded = (station_loads > capacity_limits).nonzero()[0]
                if not len(overloaded):
                    # The full weighted Voronoi ownership differs from demand
                    # assignment only where a source root is forcibly owned by
                    # itself. Check those demand nodes cheaply during scans.
                    for station_index, graph_index in enumerate(source_indices):
                        root_units = units_by_graph_node.get(int(graph_index))
                        if root_units is not None and np.any(
                            assignment[root_units] != station_index
                        ):
                            root_mismatch[root_units] = assignment[root_units] != station_index
                    if root_mismatch.any():
                        break
                    node_cluster = None
                    if build_full_ownership:
                        node_cluster = build_node_cluster(source_indices, biases)
                        if np.any(node_cluster[unit_node_indices_arr] != assignment):
                            return None
                    utilization = station_loads / capacities
                    distance_cost = float(
                        np.sum((loads_arr + 0.5) * unit_distances)
                    )
                    target_cost = float(
                        np.sum(np.abs(utilization - engine.TARGET_UTILIZATION))
                        * engine.TARGET_UTILIZATION_PENALTY
                    )
                    return (
                        assignment,
                        node_cluster,
                        capacities,
                        unit_distances,
                        distance_cost + target_cost,
                    )

                # A repeating weighted partition is not proof of infeasibility.
                # Return its actual demand bottlenecks to candidate recovery.
                excess = float(np.maximum(station_loads - capacities, 0.).sum())
                if excess < best_excess - 1e-6:
                    best_excess = excess
                    stalled_iterations = 0
                else:
                    stalled_iterations += 1
                    if stalled_iterations >= 200:
                        break

                overload_ratio = station_loads[overloaded] / capacities[overloaded]
                station_index = int(overloaded[int(overload_ratio.argmax())])
                members = (assignment == station_index).nonzero()[0]
                if not len(members):
                    break
                alternative_cost = unit_distance_matrix[members] + biases[None, :]
                alternative_cost[:, station_index] = np.inf
                alternative_station = alternative_cost.argmin(axis=1)
                alternative_distance = unit_distance_matrix[
                    members, alternative_station
                ]
                transferable = np.isfinite(alternative_distance) & (
                    alternative_distance <= engine.MAX_ROUTE_M + 1e-7
                )
                if not transferable.any():
                    break
                margins = (
                    alternative_cost[unit_range[:len(members)], alternative_station]
                    - (unit_distance_matrix[members, station_index] + biases[station_index])
                )
                margins[~transferable] = np.inf
                required_increase = float(margins.min())
                if not np.isfinite(required_increase):
                    break
                biases[station_index] += max(0.0, required_increase) + 0.05
                # A common shift changes no argmin. Keep values numerically
                # bounded only when every bias has become positive.
                minimum_bias = float(biases.min())
                if minimum_bias > 0.0:
                    biases -= minimum_bias
                if _balance_iteration == 9999:
                    # Preserve the final evaluated state when the iteration
                    # budget ends; these arrays seed the next capacity site.
                    continue
                if minimum_bias > 0.0:
                    # A common shift can affect floating-point ties. Recompute
                    # every row in that case to preserve the original result.
                    assignment = (unit_distance_matrix + biases[None, :]).argmin(axis=1)
                else:
                    # Only this station became less attractive. A unit owned
                    # by any other station keeps its previous exact argmin.
                    # The other columns already contain their unchanged
                    # biased distances. Restore this column with the updated
                    # bias instead of copying and adding the entire matrix.
                    alternative_cost[:, station_index] = (
                        unit_distance_matrix[members, station_index] + biases[station_index]
                    )
                    assignment[members] = alternative_cost.argmin(axis=1)

            if record_failure:
                last_overloaded = np.flatnonzero(
                    station_loads > capacities + 1e-6
                )
                last_assignment = assignment
                last_unit_distances = unit_distances
                problem = np.isin(assignment, last_overloaded) | (~np.isfinite(unit_distances)) | (unit_distances > engine.MAX_ROUTE_M + 1e-7) | root_mismatch
                if len(stolen_roots):
                    problem |= np.isin(assignment, root_owners[stolen_roots])
                last_problem_units = np.flatnonzero(problem)
            return None

        selected = (
            list(preferred_candidate_indices)
            if preferred_candidate_indices is not None
            else list(range(len(candidate_source_indices)))
        )
        current = evaluate(selected)
        added_for_capacity = 0
        while current is None and last_problem_units is not None and len(last_problem_units):
            if added_for_capacity >= 50:
                break
            existing_sources = set(int(value) for value in existing_source_indices_arr)
            candidate_sources = set(int(value) for value in candidate_source_indices)
            chosen_graph_index = None
            for members in [last_problem_units]:
                scores = (last_unit_distances[members] + 10.0) * (
                    loads_arr[members] + 0.5
                )
                for member in members[np.argsort(scores)[::-1]]:
                    unit_graph_index = int(unit_node_indices_arr[int(member)])
                    component_index = int(graph_components[unit_graph_index])
                    component_regular = regular_by_component.get(component_index)
                    component_tree = regular_tree_by_component.get(component_index)
                    if component_regular is None or component_tree is None:
                        continue
                    _distance, local_indices = component_tree.query(
                        node_xy[unit_graph_index],
                        k=min(25, len(component_regular)),
                    )
                    for local_index in np.atleast_1d(local_indices):
                        graph_index = int(component_regular[int(local_index)])
                        if graph_index in existing_sources or graph_index in candidate_sources:
                            continue
                        chosen_graph_index = graph_index
                        break
                    if chosen_graph_index is not None:
                        break
                if chosen_graph_index is not None:
                    break
            if chosen_graph_index is None:
                break
            candidate_source_indices.append(chosen_graph_index)
            selected.append(len(candidate_source_indices) - 1)
            added_for_capacity += 1
            engine.log(
                f"Capaciteitskandidaat {added_for_capacity} toegevoegd op "
                f"kabelknoop {node_list[chosen_graph_index]}."
            )
            last_overloaded = None
            last_assignment = None
            last_unit_distances = None
            current = evaluate(selected)
        if current is None:
            raise RuntimeError(
                "Ook met alle beschikbare kandidaatstations ontstaat geen "
                "capaciteitsgeldige kabel-Voronoi-verdeling"
            )

        def evaluate_removal(candidate_index):
            trial = [index for index in selected if index != candidate_index]
            evaluated = evaluate(trial, record_failure=False)
            if evaluated is not None:
                return (evaluated[4], candidate_index, trial, evaluated)
            return None

        def candidate_progress(completed, total):
            # Report real completed checks without refreshing the interface on
            # every small trial. Route/capacity decisions themselves are intact.
            interval = max(1, int(total) // 8)
            if completed == total or completed % interval == 0:
                engine.log(f"Kandidaatcontrole: {completed}/{total} afgerond.")

        pending_removals: list[int] = []
        existing_count = len(existing_source_indices_arr)
        while selected:
            # Empty candidates can usually be discarded together. The same full
            # feasibility evaluation still validates the batch, so no rule is
            # relaxed and interacting candidates fall back to the normal scan.
            assignment_now = current[0]
            station_counts = np.bincount(
                assignment_now,
                minlength=existing_count + len(selected),
            )
            empty_candidates = [
                selected[position]
                for position in range(len(selected))
                if station_counts[existing_count + position] == 0
            ]
            if empty_candidates:
                empty_set = set(empty_candidates)
                trial = [index for index in selected if index not in empty_set]
                evaluated = evaluate(trial, record_failure=False)
                if evaluated is not None:
                    selected = trial
                    current = evaluated
                    pending_removals = []
                    engine.log(
                        f"{len(empty_candidates)} lege automatische "
                        "stationskandidaat/kandidaten in één controle verwijderd."
                    )
                    continue

            if pending_removals:
                ordered_pending = [
                    index for index in pending_removals if index in selected
                ]
                carried_valid = []
                carry_workers = _candidate_scan_workers(
                    engine.CPU_THREADS, len(ordered_pending), len(loads_arr),
                    existing_count + len(selected),
                )
                engine.log(
                    f"{len(ordered_pending)} eerder bruikbare kandidaatstations "
                    "opnieuw controleren..."
                )
                if carry_workers > 1:
                    with ThreadPoolExecutor(max_workers=carry_workers) as executor:
                        for completed, result in enumerate(executor.map(evaluate_removal, ordered_pending), 1):
                            if result is not None:
                                carried_valid.append(result)
                            candidate_progress(completed, len(ordered_pending))
                else:
                    for completed, candidate_index in enumerate(ordered_pending, 1):
                        result = evaluate_removal(candidate_index)
                        if result is not None:
                            carried_valid.append(result)
                        candidate_progress(completed, len(ordered_pending))
                if carried_valid:
                    ordered_carried = [
                        value[1]
                        for value in sorted(
                            carried_valid, key=lambda value: (value[0], value[1])
                        )
                    ]
                    accelerated_removed = []
                    batch_size = len(ordered_carried)
                    while batch_size >= 2:
                        trial_removed = set(ordered_carried[:batch_size])
                        trial = [
                            index for index in selected if index not in trial_removed
                        ]
                        evaluated = evaluate(trial, record_failure=False)
                        if evaluated is not None:
                            accelerated_removed = ordered_carried[:batch_size]
                            selected = trial
                            current = evaluated
                            break
                        batch_size //= 2
                    if not accelerated_removed:
                        _score, removed, selected, current = min(
                            carried_valid, key=lambda value: (value[0], value[1])
                        )
                        accelerated_removed = [removed]
                    removed_set = set(accelerated_removed)
                    pending_removals = [
                        index
                        for index in ordered_carried
                        if index not in removed_set and index in selected
                    ]
                    engine.log(
                        "Overbodige kabel-Voronoi-kandidaat/kandidaten via "
                        "versnelde herscan verwijderd: "
                        + ", ".join(
                            str(index + 1) for index in sorted(accelerated_removed)
                        )
                        + "."
                    )
                    continue
                pending_removals = []

            valid_removals = []
            removal_workers = _candidate_scan_workers(
                engine.CPU_THREADS, len(selected), len(loads_arr),
                existing_count + len(selected),
            )
            engine.log(
                f"{len(selected)} kandidaatstations controleren op capaciteit "
                "en bereikbaarheid..."
            )
            if removal_workers > 1 and len(selected) > 1:
                with ThreadPoolExecutor(max_workers=removal_workers) as executor:
                    futures = {
                        executor.submit(evaluate_removal, candidate_index): candidate_index
                        for candidate_index in selected
                    }
                    for completed, future in enumerate(as_completed(futures), 1):
                        result = future.result()
                        if result is not None:
                            valid_removals.append(result)
                        candidate_progress(completed, len(selected))
            else:
                for completed, candidate_index in enumerate(selected, 1):
                    result = evaluate_removal(candidate_index)
                    if result is not None:
                        valid_removals.append(result)
                    candidate_progress(completed, len(selected))
            if not valid_removals:
                break

            ordered_removals = [
                value[1]
                for value in sorted(
                    valid_removals, key=lambda value: (value[0], value[1])
                )
            ]
            removed_batch = []
            batch_size = len(ordered_removals)
            while batch_size >= 2:
                trial_removed = set(ordered_removals[:batch_size])
                trial = [index for index in selected if index not in trial_removed]
                evaluated = evaluate(trial, record_failure=False)
                if evaluated is not None:
                    removed_batch = ordered_removals[:batch_size]
                    selected = trial
                    current = evaluated
                    break
                batch_size //= 2
            if not removed_batch:
                _score, removed, selected, current = min(
                    valid_removals, key=lambda value: (value[0], value[1])
                )
                removed_batch = [removed]
            removed_set = set(removed_batch)
            pending_removals = [
                index
                for index in ordered_removals
                if index not in removed_set and index in selected
            ]
            engine.log(
                "Overbodige kabel-Voronoi-kandidaat/kandidaten verwijderd: "
                + ", ".join(str(index + 1) for index in sorted(removed_batch))
                + "."
            )

        # Full node ownership is needed only for the final accepted candidate
        # set. Candidate trials have already checked the equivalent demand-node
        # ownership condition without materialising source x graph matrices.
        final_current = evaluate(
            selected, record_failure=False, build_full_ownership=True
        )
        if final_current is None or final_current[1] is None:
            raise RuntimeError(
                "De uiteindelijke kabel-Voronoi-verdeling kon niet worden bevestigd"
            )
        assignment, node_cluster, capacities, unit_distances, _score = final_current
        min_utilization = float(
            np.min(
                np.bincount(
                    assignment, weights=loads_arr, minlength=len(capacities)
                )
                / capacities
            )
        )
        engine.log(
            f"Kabel-Voronoi-terugval geldig met {len(selected)} nieuw(e) "
            "station(s); compacte afstandscache en eenmalige "
            "netwerkeigendomcontrole gebruikt."
        )
        return assignment, min_utilization, node_cluster, selected, unit_distances

    return solve_greedy_voronoi_connected_assignment


def _wrap_timed(engine, name: str, label: str) -> None:
    original = getattr(engine, name, None)
    if original is None or getattr(original, "_ls_timed", False):
        return

    def timed(*args, **kwargs):
        started = time.perf_counter()
        try:
            return original(*args, **kwargs)
        finally:
            elapsed = time.perf_counter() - started
            engine.log(f"Snelheidsprofiel {label}: {elapsed:.2f} s")

    timed._ls_timed = True
    setattr(engine, name, timed)


def install_engine_optimizations(engine) -> None:
    """Patch only the pure NumPy/SciPy automatic-clustering calculation core."""
    if getattr(engine, "_LS_AUTO_CLUSTER_OPTIMIZED", False):
        return
    _install_distance_cache(engine)
    engine.solve_greedy_voronoi_connected_assignment = _make_greedy_solver(engine)
    engine.solve_greedy_voronoi_connected_assignment._ls_optimized = True
    for name, label in (
        ("solve_facility_selection", "stationskeuze MILP"),
        ("solve_fixed_assignment", "definitieve toedeling MILP"),
        ("solve_cable_connected_assignment", "kabelverbonden toedeling"),
        ("solve_greedy_voronoi_connected_assignment", "kabel-Voronoi terugval"),
        ("build_exclusive_routes", "exclusieve routes"),
    ):
        _wrap_timed(engine, name, label)
    engine._LS_AUTO_CLUSTER_OPTIMIZED = True
    engine.log(
        "Automatische clustering optimalisatie actief: QGIS-threadbudget, "
        "compacte netwerkafstandscache en memory-lean Voronoi-kandidaatscans."
    )
