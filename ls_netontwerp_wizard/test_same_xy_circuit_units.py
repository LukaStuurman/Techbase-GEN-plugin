"""Coincident customers remain separate only with distinct source-wire proof."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import geopandas as gpd
import networkx as nx
import numpy as np
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, Point

from ls_netontwerp_wizard.existing_locked_clustering import (
    original_connection_units, prepare_retention, solve_locked_voronoi,
)
from ls_netontwerp_wizard.existing_residual_circuits import CircuitNode


def fixture():
    points = gpd.GeoDataFrame({
        "Station": ["S", "S"], "Kabel Subgroep": ["A-00", "B-00"],
        "Master Asset ID": ["old", "released"],
        "Ontwerpstroom": [10., 20.], "Opwek ontwerpstroom": [0., 0.],
        "Ontwerpstroom kabel": [10., 20.], "Kabel opwek ontwerpstroom": [0., 0.],
    }, geometry=[Point(100, 0), Point(100, 0)], crs=28992)
    stations = gpd.GeoDataFrame({"Stationsnaa": ["S"], "Max_A": [15.]},
                              geometry=[Point(0, 0)], crs=28992)
    line = LineString([(0, 0), (50, 0), (100, 0)])
    cables = gpd.GeoDataFrame({
        "Kabel Subgroep": ["A-00", "B-00"], "Type": ["150AL", "150AL"],
        "master_asset_id": ["wire-A", "wire-B"],
    }, geometry=[line, line], crs=28992)
    return points, stations, cables


def test():
    points, stations, cables = fixture()
    info = prepare_retention(points, stations, cables, 850.)
    assert info["retained_by_index"] == {0: "S"}
    graph = nx.Graph()
    graph.add_edge((0., 0.), (50., 0.), weight=50.,
                   route_geometry=LineString([(0, 0), (50, 0)]))
    graph.add_edge((50., 0.), (100., 0.), weight=50.,
                   route_geometry=LineString([(50, 0), (100, 0)]))
    nodes = list(graph.nodes)
    point_nodes = np.array([2, 2])

    def solve(groups, original):
        point_to_unit = np.empty(len(points), dtype=int)
        for unit, members in enumerate(groups):
            point_to_unit[members] = unit
        unit_nodes = np.array([point_nodes[members[0]] for members in groups])
        loads = np.array([points.iloc[members].Ontwerpstroom.sum() for members in groups])

        def solver(adjacency, model_nodes, targets, demand, old_sources,
                   proposed, old_capacity, new_capacity, regular, components, preferred):
            assert not len(old_sources)
            assert demand.tolist() == [20.]
            source_index = next(i for i, node_index in enumerate(proposed)
                                if isinstance(model_nodes[node_index], CircuitNode)
                                and tuple(model_nodes[node_index]) == (50., 0.))
            source = proposed[source_index]
            distances = dijkstra(adjacency, directed=False, indices=source)
            assert distances[targets].tolist() == [50.]
            assert not np.isfinite(distances[2])  # Old wire A stays separate.
            partition = np.full(len(model_nodes), -1, dtype=int)
            partition[np.isfinite(distances)] = 0
            return np.array([0]), .2, partition, [source_index], distances[targets]

        result = solve_locked_voronoi(
            graph, nodes, unit_nodes, loads, point_to_unit, ["S"],
            np.array([0]), np.array([1]), original, 100., 850., solver, lambda _: None,
        )
        return result, point_to_unit

    # The previous XY-only grouping rejects these distinct original wires.
    try:
        solve([[0, 1]], info)
    except ValueError as exc:
        assert "Behouden en vrijgegeven aansluiting" in str(exc)
    else:
        raise AssertionError("Coincident combined electrical unit unexpectedly accepted")
    groups = original_connection_units(point_nodes, info, points=points)
    assert groups == [[0], [1]], groups
    result, point_to_unit = solve(groups, info)
    assert result["assignment"][point_to_unit].tolist() == [0, 1]
    assert result["node_cluster"][2] == 0
    assert isinstance(result["model_nodes"][result["unit_node_indices"][1]], CircuitNode)
    assert points.geometry.iloc[0].equals(points.geometry.iloc[1])

    # Subgroup names alone never prove electrical separation.
    shared = deepcopy(info)
    for edge_id in shared["edge_source_assets"]:
        shared["edge_source_assets"][edge_id] = ("same-physical-wire",)
    assert original_connection_units(point_nodes, shared) == [[0, 1]]
    try:
        solve(original_connection_units(point_nodes, shared), shared)
    except ValueError as exc:
        assert "Behouden en vrijgegeven aansluiting" in str(exc)
    else:
        raise AssertionError("Shared conductor assigned to two stations")
    unknown = deepcopy(info)
    unknown["edge_source_assets"][next(iter(unknown["edge_source_assets"]))] = ()
    assert original_connection_units(point_nodes, unknown) == [[0, 1]]
    multiple = deepcopy(info)
    multiple["connections_by_index"][1].extend(multiple["connections_by_index"][0])
    assert original_connection_units(point_nodes, multiple) == [[0, 1]]

    # A flat cabinet remains indivisible even if its source declares two wires.
    flat = deepcopy(info)
    flat["equipment_terminals"] = {0: {"flatkast": "F"}, 1: {"flatkast": "F"}}
    assert original_connection_units(point_nodes, flat) == [[0, 1]]
    flat_points = points.assign(Multistory="F")
    assert original_connection_units(point_nodes, info, points=flat_points) == [[0, 1]]
    # Existing grouping at different network nodes remains unchanged.
    assert original_connection_units(np.array([1, 2]), shared) == [[0], [1]]
    print("SAME_XY_CIRCUIT_UNITS_OK (distinct assets assigned separately, shared and uncertain wires and flat cabinets indivisible)")


def native_test():
    """Run the whole production engine, including the exported assignments."""
    import tempfile
    from qgis.core import QgsApplication
    from ls_netontwerp_wizard.algorithms.laagspanning_clustering_tool import LaagspanningClusteringAlgorithm

    app = QgsApplication([], False)
    app.initQgis()
    points, stations, cables = fixture()
    points = points.rename(columns={"Master Asset ID": "Master_asset_id"})
    points["GebiedLabel"] = ""
    stations["Status"] = "10.35KVA"
    with tempfile.TemporaryDirectory(prefix="same_xy_clustering_",
                                    dir=Path(__file__).resolve().parent.parent.parent,
                                    ignore_cleanup_errors=True) as directory:
        root = Path(directory)
        for name, frame in (("points", points), ("stations", stations), ("cables", cables)):
            frame.to_file(root / (name + ".gpkg"), driver="GPKG")
        engine = LaagspanningClusteringAlgorithm._load_engine()
        engine.POINTS_PATH = root / "points.gpkg"
        engine.STATIONS_PATH = root / "stations.gpkg"
        engine.CABLES_PATH = root / "cables.gpkg"
        engine.OUT = root / "result"
        engine.PRESERVE_EXISTING_DIRECTIONS = True
        engine.AUTO_NEW_STATIONS = True
        engine.NEW_KVA = 100.
        engine.NODE_TOLERANCE_M = 0.
        engine.CPU_THREADS = 1
        engine.CREATE_QGIS_PROJECT = engine.WRITE_SHAPEFILES = False
        # Map presentation has separate native regressions; retain all actual
        # clustering, route, geometry and file writing code in this test.
        engine.make_map = lambda *_args: None
        engine.main()
        output = engine.OUT / "clustering_ontwerp.gpkg"
        connections = gpd.read_file(output, layer="aansluitingen_geclusterd")
        designed = gpd.read_file(output, layer="stations_ontwerp")
        assert len(connections) == 2 and connections.Ontwerp_A.sum() == 30.
        assert dict(zip(connections.Master_asset_id, connections.Cluster)) == {"old": "S", "released": "N-01"}
        assert dict(zip(designed.Cluster, designed.Belast_A)) == {"S": 10., "N-01": 20.}
        assert dict(zip(connections.Master_asset_id, connections.Route_m)) == {"old": 100., "released": 50.}
        assert connections.geometry.iloc[0].equals(connections.geometry.iloc[1])
    print("SAME_XY_NATIVE_CLUSTERING_OK (two original identities retained, old and new assignments, 100m and 50m proven routes)", flush=True)


if __name__ == "__main__":
    test()
    if "--native" in sys.argv:
        native_test()
        import os
        os._exit(0)
