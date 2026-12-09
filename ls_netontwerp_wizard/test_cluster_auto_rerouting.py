"""Real GeoPandas/NetworkX regressions for fixed cluster reassignment."""
import json
import os
from pathlib import Path
import sys
import unittest

os.environ.setdefault("MPLBACKEND", "Agg")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT / "algorithms/laagspanning_clustering_lib"))

import geopandas as gpd
import networkx as nx
import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
import maak_clustering_engine as engine


def fixture(alternative=True, connected=True, neighbor=False):
    crs = engine.CRS_RD
    cables = [((0, 0), (5, 0)), ((5, 0), (10, 0)), ((10, 0), (15, 0)),
              ((5, -5), (5, -10))]
    if connected:
        cables.append(((5, -5), (5, 0)))
    if alternative:
        cables.extend([((0, 0), (0, 5)), ((0, 5), (15, 5)), ((15, 5), (15, 0))])
    if neighbor:
        cables.extend([((15, 5), (20, 5)), ((0, 5), (0, 10)),
                       ((0, 10), (20, 10)), ((20, 10), (20, 5))])
        third_station, third_point = (0, 5), (20, 5)
        third_route = LineString([(0, 5), (15, 5), (20, 5)])
    else:
        cables.append(((100, 0), (100, 10)))
        third_station, third_point = (100, 0), (100, 10)
        third_route = LineString([third_station, third_point])
    old_routes = [LineString([(0, 0), (5, 0), (10, 0), (15, 0)]),
                  LineString([(5, -5), (5, -10)]), third_route]
    return [
        gpd.GeoDataFrame({"__src_fid": [101, 102, 103, 104], "Cluster": ["A", "A", "B", "C"],
                          "Ontwerp_A": [10., 1., 1., 1.], "Route_m": [10., 15., 5., third_route.length],
                          "Notitie": ["verplaatsen", "behouden", "behouden", "ongewijzigd"]},
                         geometry=[Point(10, 0), Point(15, 0), Point(5, -10), Point(third_point)], crs=crs),
        gpd.GeoDataFrame({"__src_fid": [1, 2, 3], "Cluster": ["A", "B", "C"],
                          "Type": ["Bestaand"] * 3, "KVA": [630.] * 3},
                         geometry=[Point(0, 0), Point(5, -5), Point(third_station)], crs=crs),
        gpd.GeoDataFrame({"__src_fid": [1, 2, 3], "Cluster": ["A", "B", "C"]},
                         geometry=[box(-1, -1, 16, 11), box(4, -11, 6, -1), box(99, -1, 101, 11)], crs=crs),
        gpd.GeoDataFrame({"__src_fid": [1, 2, 3], "Cluster": ["A", "B", "C"],
                          "Route_km": [route.length / 1000 for route in old_routes]},
                         geometry=old_routes, crs=crs),
        gpd.GeoDataFrame({"Rekenfactor": [1.] * len(cables)},
                         geometry=[LineString(edge) for edge in cables], crs=crs),
    ]


class AutoRerouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine.log = lambda *_: None

    def move(self, frames, **kwargs):
        return engine.recalculate_manual_assignment(
            *frames, selected_source_fids={101}, target_station_source_fid=2,
            node_tolerance_m=0., defer_area_rebuild=True, **kwargs
        )

    def assert_real_routes(self, frames, result, exclusive=True):
        network = unary_union(frames[4].geometry.tolist())
        for route in result[3].geometry:
            self.assertLess(route.difference(network.buffer(1e-8)).length, 1e-6)
        if exclusive:
            routes = list(result[3].geometry)
            for first, route in enumerate(routes):
                for other in routes[first + 1:]:
                    self.assertLess(route.intersection(other).length, .01)
        self.assertEqual(result[0].Cluster.tolist(), ["B", "A", "B", "C"])
        self.assertEqual(result[0].Notitie.tolist(), frames[0].Notitie.tolist())
        json.dumps(result[5])

    def test_move_reroutes_source_with_alternative_order_and_preserves_others(self):
        frames = fixture()
        before = [frame.copy() for frame in frames]
        with self.assertRaises(engine.ClusterEditError):
            self.move(frames, auto_reroute=False)
        result = self.move(frames)
        self.assert_real_routes(frames, result)
        self.assertEqual(result[5]["rerouted_clusters"], ["A", "B"])
        self.assertGreaterEqual(result[5]["routing_attempts"], 2)
        self.assertEqual(result[5]["applied_overrides"], [])
        self.assertEqual(result[0].Route_m.tolist(), [10., 25., 5., 10.])
        self.assertTrue(result[3].geometry.iloc[2].equals(frames[3].geometry.iloc[2]))
        self.assertTrue(all(original.equals(current) for original, current in zip(before, frames)))

    def test_actual_blocking_neighbor_can_reroute_without_reassigning_its_points(self):
        frames = fixture(neighbor=True)
        result = self.move(frames)
        self.assert_real_routes(frames, result)
        self.assertEqual(set(result[5]["rerouted_clusters"]), {"A", "B", "C"})
        self.assertGreater(result[5]["routing_attempts"], 2)
        self.assertLessEqual(result[5]["routing_attempts"], 24)

    def test_unavoidable_overlap_explains_the_rule_and_requires_explicit_override(self):
        frames = fixture(alternative=False)
        before = [frame.copy() for frame in frames]
        with self.assertRaises(engine.ClusterEditError) as failure:
            self.move(frames)
        issue = failure.exception.diagnostics["issues"][0]
        self.assertEqual(issue["code"], "route_conflict")
        self.assertEqual(issue["override_check"], "shared_routes")
        self.assertTrue(issue["can_override"])
        self.assertEqual(set(issue["clusters"]), {"A", "B"})
        self.assertIn(101, issue["connection_ids"])
        self.assertTrue(all(issue[key] for key in ("rule", "message", "location", "remedy", "geometry_wkt")))
        json.dumps(failure.exception.to_dict())
        self.assertTrue(all(original.equals(current) for original, current in zip(before, frames)))
        result = self.move(frames, override_checks={"shared_routes"})
        self.assert_real_routes(frames, result, exclusive=False)
        self.assertEqual(result[5]["applied_overrides"], ["shared_routes"])
        self.assertFalse(result[5]["used_forced_direct_routes"])
        self.assertAlmostEqual(result[3].geometry.iloc[0].intersection(result[3].geometry.iloc[1]).length, 5.)

    def test_disconnected_network_is_never_overridden_or_replaced_with_a_straight_line(self):
        frames = fixture(connected=False)
        before = [frame.copy() for frame in frames]
        for options in ({}, {"override_checks": set(engine.OVERRIDE_CHECKS)}, {"force_assignment": True}):
            with self.subTest(options=options), self.assertRaises(engine.ClusterEditError) as failure:
                self.move(frames, **options)
            issue = next(issue for issue in failure.exception.diagnostics["issues"] if issue["code"] == "network_disconnected")
            self.assertFalse(issue["can_override"])
            self.assertIsNone(issue["override_check"])
            self.assertEqual(issue["connection_ids"], [101])
        self.assertTrue(all(original.equals(current) for original, current in zip(before, frames)))

    def test_only_named_capacity_and_length_deviations_are_accepted(self):
        frames = fixture()
        frames[1].loc[frames[1].Cluster == "B", "KVA"] = 3.45
        with self.assertRaises(engine.ClusterEditError) as failure:
            self.move(frames, max_route_m=22.)
        self.assertEqual({issue["code"] for issue in failure.exception.diagnostics["issues"]}, {"station_capacity", "max_route"})
        with self.assertRaises(engine.ClusterEditError) as failure:
            self.move(frames, max_route_m=22., override_checks={"station_capacity"})
        self.assertIn("max_route", {issue["code"] for issue in failure.exception.diagnostics["issues"]})
        result = self.move(frames, max_route_m=22., override_checks={"station_capacity", "max_route"})
        self.assert_real_routes(frames, result)
        self.assertEqual(result[5]["applied_overrides"], ["max_route", "station_capacity"])

    def test_route_length_limit_is_part_of_the_order_search(self):
        frames = fixture()
        for edge in [((5, -5), (0, -25)), ((0, -25), (10, -25)), ((10, -25), (10, 0))]:
            frames[4].loc[len(frames[4])] = {"Rekenfactor": 1., "geometry": LineString(edge)}
        frames[4].set_crs(engine.CRS_RD, inplace=True)
        unconstrained = self.move(frames, max_route_m=850.)
        self.assertGreater(float(unconstrained[0].Route_m.iloc[0]), 40.)
        result = self.move(frames, max_route_m=40.)
        self.assert_real_routes(frames, result)
        self.assertEqual(result[0].Route_m.tolist(), [10., 25., 5., 10.])
        self.assertGreaterEqual(result[5]["routing_attempts"], 2)
        self.assertEqual(result[5]["applied_overrides"], [])

    def test_zero_calculation_factor_keeps_real_geometry_and_exclusivity(self):
        frames = fixture()
        for index, edge in enumerate(frames[4].geometry):
            if edge.bounds[3] > 0 and edge.bounds[2] < 20:
                frames[4].loc[index, "Rekenfactor"] = 0.
        result = self.move(frames)
        self.assert_real_routes(frames, result)
        self.assertLess(float(result[0].Route_m.iloc[1]), 1e-3)
        self.assertAlmostEqual(result[3].geometry.iloc[0].length, 25.)
        self.assertAlmostEqual(float(result[3].Route_km.iloc[0]), .025)

    def test_refresh_preserves_collapsed_visible_route_and_input_node_lists(self):
        graph = nx.Graph()
        old = LineString([(0., 0.), (0., 10.), (10., 10.), (10., 0.)])
        for first, second in zip(list(old.coords)[:-1], list(old.coords)[1:]):
            graph.add_edge(first, second, weight=Point(first).distance(Point(second)))
        graph.add_edge((0., 0.), (10., 0.), weight=10.)
        sources, targets, preserved = [(0., 0.)], [(0., 0.)], set()
        result = engine.build_refreshed_fixed_routes(
            graph, sources, targets, np.asarray([0]), [old], ["A"],
            previous_point_route_distance=np.asarray([7.5]), preserved_station_indices=preserved,
        )
        self.assertTrue(result[0][0].equals(old))
        self.assertEqual(float(result[2][0]), 7.5)
        self.assertEqual(preserved, {0})
        self.assertEqual(sources, [(0., 0.)])
        self.assertEqual(targets, [(0., 0.)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
