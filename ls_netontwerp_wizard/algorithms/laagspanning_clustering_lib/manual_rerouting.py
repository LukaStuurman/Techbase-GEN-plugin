"""Bounded fixed-assignment rerouting on real trench edges, without QGIS."""
from __future__ import annotations

from collections import Counter
import copy
import itertools
import math

import networkx as nx
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, MultiPoint, Point
from shapely.ops import unary_union
from shapely.strtree import STRtree


OVERRIDE_CHECKS = frozenset({"station_capacity", "max_route", "shared_routes", "cluster_exclaves"})


class ClusterEditError(RuntimeError):
    def __init__(self, message: str, diagnostics: dict):
        super().__init__(message)
        self.diagnostics = diagnostics

    def to_dict(self):
        return copy.deepcopy(self.diagnostics)


def edit_issue(code, rule, message, remedy, *, connection_ids=(), clusters=(),
               geometry=None, location="", override_check=None):
    """Return a JSON-safe, map-addressable explanation of one violated rule."""
    if not location and geometry is not None and not geometry.is_empty:
        point = geometry.representative_point()
        location = f"Bij RD {point.x:.1f}, {point.y:.1f}"
    return {
        "code": str(code), "rule": str(rule), "message": str(message),
        "location": str(location), "remedy": str(remedy),
        "connection_ids": sorted({int(value) for value in connection_ids}),
        "clusters": list(dict.fromkeys(str(value) for value in clusters)),
        "geometry_wkt": geometry.wkt if geometry is not None and not geometry.is_empty else "",
        "crs": "EPSG:28992", "override_check": override_check,
        "can_override": override_check in OVERRIDE_CHECKS,
    }


def _key(first, second):
    return (first, second) if first < second else (second, first)


def _parts(geometry):
    if geometry is None or geometry.is_empty:
        return
    if geometry.geom_type in ("LineString", "LinearRing"):
        yield geometry
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from _parts(part)


def route_overlaps(routes, assignment, connection_ids, station_names):
    issues = []
    for first, geometry in enumerate(routes):
        if geometry is None or geometry.is_empty:
            continue
        for second in range(first + 1, len(routes)):
            other = routes[second]
            if other is None or other.is_empty:
                continue
            shared = geometry.intersection(other)
            if shared.length <= .01:
                continue
            ids = [connection_ids[index] for index in np.flatnonzero(
                (assignment == first) | (assignment == second)
            )]
            issues.append(edit_issue(
                "route_conflict", "Elke cluster gebruikt een eigen kabelroute.",
                f"{station_names[first]} en {station_names[second]} gebruiken {shared.length:.1f} m van dezelfde sleufroute.",
                "Verplaats de volledige betrokken kabeltak, kies een ander doelstation of teken een werkelijk beschikbare alternatieve sleuf. "
                "Met 'Toch toepassen' kun je deze gedeelde route bewust als afwijking vastleggen.",
                connection_ids=ids, clusters=[station_names[first], station_names[second]],
                geometry=shared, override_check="shared_routes",
            ))
    return issues


def reroute_fixed_assignments(
    graph, source_nodes, target_nodes, assignment, old_routes, station_names,
    affected_indices, *, graph_edge_line, merge_linework,
    previous_assignment=None, previous_distances=None, connection_ids=None,
    allow_shared=False, relocated_indices=(), max_attempts=24,
    max_extra_clusters=6, metadata=None, preserved_indices=None, max_route_m=None,
):
    """Try exclusive routing orders, then move only demonstrated blockers.

    Assignment and graph inputs are never mutated. Every resulting segment is
    an existing graph edge. A physically disconnected terminal is never waived.
    The bounded search reports that no solution was *found*, not impossibility.
    """
    assignment = np.asarray(assignment, dtype=int)
    previous_assignment = assignment if previous_assignment is None else np.asarray(previous_assignment, dtype=int)
    sources, targets = list(source_nodes), list(target_nodes)
    count = len(sources)
    ids = list(range(len(targets))) if connection_ids is None else [int(value) for value in connection_ids]
    if len(ids) != len(targets):
        raise ValueError("Aansluitings-ID's passen niet bij de netwerkaansluitingen.")
    original_distances = (np.zeros(len(targets), dtype=float) if previous_distances is None
                          else np.asarray(previous_distances, dtype=float).copy())
    if len(original_distances) != len(targets):
        raise ValueError("Bestaande Route_m-waarden passen niet bij de aansluitingen.")
    affected = {int(index) for index in affected_indices if int(index) >= 0}
    if any(index >= count for index in affected):
        raise ValueError("Ongeldige clusterindex bij automatisch herrouteren.")
    original_affected = set(affected)
    info = metadata if metadata is not None else {}
    info.update(auto_reroute=True, routing_attempts=0, rerouted_clusters=[], issues=[])

    graph_edges = list(graph.edges)
    keys = [_key(*edge) for edge in graph_edges]
    lines = [graph_edge_line(graph, *edge) for edge in graph_edges]
    tree = STRtree(lines)
    owners = {}
    owner_distance = {}
    # Match the closest prior route only; two genuinely parallel cables must
    # not both become owned merely because they are less than 16 cm apart.
    for station, geometry in enumerate(old_routes):
        for part in _parts(geometry):
            for raw_index in tree.query(part.buffer(.16, cap_style="flat", join_style="mitre")):
                index = int(raw_index)
                distance = float(lines[index].interpolate(.5, normalized=True).distance(part))
                if distance > .16 + 1e-9:
                    continue
                edge = keys[index]
                best = owner_distance.get(edge, math.inf)
                if distance < best - 1e-7:
                    owners[edge] = {station}
                    owner_distance[edge] = distance
                elif abs(distance - best) <= 1e-7:
                    owners.setdefault(edge, set()).add(station)

    owned_nodes = [set() for _ in sources]
    owned_edges = [set() for _ in sources]
    for edge, candidates in owners.items():
        for station in candidates:
            owned_edges[station].add(edge)
            owned_nodes[station].update(edge)
    # Resolve rounding/parallel-cable ambiguity only within the node tolerance,
    # and always against the *previous* owner. Never snap a moved terminal onto
    # its new station's old route, which would invent a connection.
    for station, nodes in enumerate(owned_nodes):
        if not nodes:
            continue
        node_list = sorted(nodes)
        own_tree = cKDTree(np.asarray(node_list, dtype=float))
        if station not in relocated_indices and sources[station] not in nodes:
            distance, position = own_tree.query(sources[station])
            if distance <= .2:
                sources[station] = node_list[int(position)]
        for point_index in np.flatnonzero(previous_assignment == station):
            if targets[point_index] in nodes:
                continue
            distance, position = own_tree.query(targets[point_index])
            if distance <= .2:
                targets[point_index] = node_list[int(position)]

    component = {node: index for index, nodes in enumerate(nx.connected_components(graph)) for node in nodes}
    checked = set()

    def check_reachable(stations):
        issues = []
        for station in sorted(stations - checked):
            bad = [int(index) for index in np.flatnonzero(assignment == station)
                   if sources[station] not in component or targets[index] not in component
                   or component[targets[index]] != component[sources[station]]]
            if bad:
                issues.append(edit_issue(
                    "network_disconnected", "Een aansluiting moet via bestaande sleuven bereikbaar zijn vanaf haar station.",
                    f"{len(bad)} aansluiting(en) hebben geen aaneengesloten kabelroute naar {station_names[station]}; het sleuvennet is hier fysiek onderbroken.",
                    "Controleer en verbind de echte sleuven of kies een bereikbaar station. Deze blokkade kan niet worden overruled; er wordt geen rechte hulpkabel verzonnen.",
                    connection_ids=[ids[index] for index in bad], clusters=[station_names[station]],
                    geometry=MultiPoint([targets[index] for index in bad]),
                ))
            checked.add(station)
        if issues:
            info["issues"] = issues
            raise ClusterEditError("Geen fysieke kabelroute tussen aansluiting en station.", copy.deepcopy(info))

    class Blocked(Exception):
        def __init__(self, station, point_index, blockers):
            self.station, self.point_index, self.blockers = station, point_index, blockers

    def trace(station, reserved):
        member_indices = np.flatnonzero(assignment == station)
        if not len(member_indices):
            return set(), {}, False
        source = sources[station]

        def weight(first, second, data):
            if reserved.get(_key(first, second), set()) - {station}:
                return None
            return float(data["weight"])

        predecessors, distances = nx.dijkstra_predecessor_and_distance(graph, source, weight=weight)
        used, measured = set(), {}
        for raw_index in member_indices:
            index = int(raw_index)
            target = targets[index]
            if target not in distances:
                # This path exists by the physical preflight. Prefer a path
                # crossing fewer reserved edges when finding the actual blocker.
                def diagnostic_weight(first, second, data):
                    blocking = reserved.get(_key(first, second), set()) - {station}
                    # The orders of the affected clusters are already being
                    # tried. Find an alternative through a releasable neighbour
                    # instead of repeatedly reporting the same internal block.
                    penalty = 1000000000. if blocking & affected else 1000000. if blocking else 0.
                    return float(data["weight"]) + penalty
                path = nx.shortest_path(graph, source, target, weight=diagnostic_weight)
                blockers = set().union(*(reserved.get(_key(a, b), set()) for a, b in zip(path[:-1], path[1:]))) - {station}
                raise Blocked(station, index, blockers)
            measured[index] = float(distances[target])
            node = target
            guard = 0
            while node != source:
                previous = predecessors[node][0]
                used.add(_key(node, previous))
                node = previous
                guard += 1
                if guard > graph.number_of_nodes():
                    raise RuntimeError("Lus in de berekende kabelroute.")
        collapsed = (not used and old_routes[station] is not None and not old_routes[station].is_empty
                     and np.all(previous_assignment[member_indices] == station))
        if collapsed:
            used = set(owned_edges[station])
            blockers = set().union(*(reserved.get(edge, set()) for edge in used)) - {station}
            if blockers:
                raise Blocked(station, int(member_indices[0]), blockers)
            measured = {int(index): float(original_distances[index]) for index in member_indices}
        return used, measured, collapsed

    def attempt(order, exclusive=True):
        reserved = {}
        if exclusive:
            for edge, candidates in owners.items():
                fixed = candidates - affected
                if fixed:
                    reserved[edge] = set(fixed)
        result = list(old_routes)
        distances = original_distances.copy()
        preserved = set()
        for station in order:
            used, measured, collapsed = trace(station, reserved)
            result[station] = old_routes[station] if collapsed else merge_linework([graph_edge_line(graph, *edge) for edge in sorted(used)])
            if collapsed:
                preserved.add(station)
            if exclusive:
                for edge in used:
                    reserved.setdefault(edge, set()).add(station)
            for index, distance in measured.items():
                distances[index] = distance
        return result, distances, preserved

    def finish(result, distances, preserved, issues):
        info["issues"] = issues
        info["rerouted_clusters"] = [station_names[index] for index, geometry in enumerate(result)
                                      if not geometry.equals(old_routes[index])]
        if preserved_indices is not None:
            preserved_indices.update(preserved)
        return result, np.asarray([float(geometry.length) for geometry in result]), distances

    best_exclusive = None

    def length_valid(distances):
        return max_route_m is None or not np.any(distances > float(max_route_m) + 1e-6)

    while True:
        check_reachable(affected)
        ordered = tuple(sorted(affected))
        orders = []
        candidates = [ordered, tuple(reversed(ordered))]
        candidates += [(first,) + tuple(index for index in ordered if index != first) for first in ordered[:10]]
        if len(ordered) <= 4:
            candidates += list(itertools.permutations(ordered))
        for order in candidates:
            if order not in orders:
                orders.append(order)
            if len(orders) >= 12:
                break
        blockers = Counter()
        for order in orders:
            if info["routing_attempts"] >= max_attempts:
                break
            info["routing_attempts"] += 1
            try:
                result, distances, preserved = attempt(order)
                issues = route_overlaps(result, assignment, ids, station_names)
                if not issues:
                    if length_valid(distances):
                        return finish(result, distances, preserved, [])
                    excess = np.maximum(0., distances - float(max_route_m))
                    score = (int(np.count_nonzero(excess > 1e-6)), float(excess.max(initial=0.)), float(excess.sum()))
                    if best_exclusive is None or score < best_exclusive[0]:
                        best_exclusive = (score, result, distances, preserved)
                for issue in issues:
                    blockers.update(station_names.index(name) for name in issue["clusters"] if station_names.index(name) not in affected)
            except Blocked as exc:
                blockers.update(exc.blockers - affected)
        remaining = max_extra_clusters - len(affected - original_affected)
        extra = [index for index, _ in sorted(blockers.items(), key=lambda item: (-item[1], item[0])) if index not in affected][:remaining]
        if not extra or info["routing_attempts"] >= max_attempts or remaining <= 0:
            break
        affected.update(extra)

    # A conscious shared-route override still uses only existing network edges.
    # It never creates a straight line between disconnected network components.
    result, distances, preserved = attempt(tuple(sorted(affected)), exclusive=False)
    issues = route_overlaps(result, assignment, ids, station_names)
    if best_exclusive is not None and not ((not issues or allow_shared) and length_valid(distances)):
        _score, result, distances, preserved = best_exclusive
        return finish(result, distances, preserved, [])
    if not issues or allow_shared:
        return finish(result, distances, preserved, issues)
    for issue in issues:
        issue["message"] += f" Automatisch herrouteren vond na {info['routing_attempts']} routevolgordes geen route zonder gedeelde kabeldelen."
    if not length_valid(distances):
        too_long = np.flatnonzero(distances > float(max_route_m) + 1e-6)
        issues.append(edit_issue(
            "max_route", "De kabelroute blijft binnen de ingestelde maximale lengte.",
            f"Ook met gedeelde sleuven komen {len(too_long)} aansluiting(en) boven {float(max_route_m):.1f} m; langste route is {float(distances[too_long].max()):.1f} m.",
            "Kies een bereikbaar station dichterbij of leg de lengteoverschrijding bewust als afzonderlijke afwijking vast.",
            connection_ids=[ids[index] for index in too_long],
            clusters=[station_names[index] for index in sorted(set(assignment[too_long]))],
            geometry=MultiPoint([targets[index] for index in too_long]), override_check="max_route",
        ))
    info["issues"] = issues
    raise ClusterEditError("Geen vrije kabelroute gevonden voor deze clusteraanpassing.", copy.deepcopy(info))
