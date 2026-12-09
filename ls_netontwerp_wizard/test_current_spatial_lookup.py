"""Native QGIS coverage for indexed housing matches and current-output failures."""
from __future__ import annotations

import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsFeature, QgsField, QgsGeometry, QgsProcessingContext, QgsProcessingException,
    QgsProcessingFeedback, QgsProject, QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant
from ls_netontwerp_wizard.current_spatial_lookup import CurrentBuildingLookup
from ls_netontwerp_wizard.algorithms.woningtype_selectie_herberekenen_tool import _load_design_module


def layer(kind, fields, rows, crs="EPSG:28992"):
    result = QgsVectorLayer(f"{kind}?crs={crs}", "fixture", "memory")
    result.dataProvider().addAttributes([QgsField(name, field_type) for name, field_type in fields])
    result.updateFields()
    features = []
    for wkt, values in rows:
        feature = QgsFeature(result.fields())
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        feature.setAttributes(values)
        features.append(feature)
    assert result.dataProvider().addFeatures(features)[0]
    result.updateExtents()
    return result


def buildings(rows):
    return layer("Polygon", [("Woningtype", QVariant.String), ("bouwjaar", QVariant.Int)], rows)


def points(wkts, usage="woonhuis"):
    return layer("Point", [("service_connection_type_type", QVariant.String),
                          ("Gebruiksdoel", QVariant.String), ("G_Type", QVariant.String)],
                 [(wkt, ["3 x 25 A", usage, "G4"]) for wkt in wkts])


def snapshot(source):
    return [(f.id(), f.attributes(), bytes(f.geometry().asWkb())) for f in source.getFeatures()]


class CountingSource:
    def __init__(self, source):
        self.source, self.reads = source, 0

    def __getattr__(self, name):
        return getattr(self.source, name)

    def getFeatures(self, request=None):
        self.reads += 1
        return self.source.getFeatures(request) if request is not None else self.source.getFeatures()


class CurrentSpatialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QgsApplication.instance() or QgsApplication([], False)
        cls.app.initQgis()
        cls.module = _load_design_module()

    def setUp(self):
        self.context = QgsProcessingContext()
        self.context.setProject(QgsProject.instance())
        self.feedback = QgsProcessingFeedback()

    def lookup(self, housing, connections):
        return CurrentBuildingLookup(housing, connections, "Woningtype", "bouwjaar", self.context, self.feedback)

    def test_exact_before_buffer_boundary_holes_ties_and_single_provider_read(self):
        housing = buildings([
            ("POLYGON((100 0,111 0,111 20,100 20,100 0))", ["A", 2000]),
            ("POLYGON((111 0,121 0,121 20,111 20,111 0))", ["B", 2001]),
            ("POLYGON((120 0,130 0,130 20,120 20,120 0))", ["C", 2002]),
            ("POLYGON((140 0,160 0,160 20,140 20,140 0),(145 5,155 5,155 15,145 15,145 5))", ["D", 2003]),
        ])
        wkts = ["POINT(111.5 10)", "POINT(120.5 10)", "POINT(100 10)",
                "POINT(99.5 10)", "POINT(98.9 10)", "POINT(150 10)", "POINT(145 10)"]
        connections = points(wkts)
        source = CountingSource(housing)
        lookup = self.lookup(source, connections)
        expected = [("B", 2001), ("B", 2001), ("A", 2000), ("A", 2000), ("", 0), ("", 0), ("D", 2003)]
        for _ in range(3):
            self.assertEqual([lookup.match(QgsGeometry.fromWkt(wkt)) for wkt in wkts], expected)
        self.assertEqual(source.reads, 1, "Point matching must not reopen the building provider")

    def test_crs_conversion_and_one_metre_tolerance_in_geographic_coordinates(self):
        housing = buildings([("POLYGON((155000 463000,155010 463000,155010 463020,155000 463020,155000 463000))", ["A", 2025])])
        connections = points(["POINT(154999.25 463010)", "POINT(154998.5 463010)"])
        baseline = [("A", 2025), ("", 0)]
        self.assertEqual([self.lookup(housing, connections).match(f.geometry()) for f in connections.getFeatures()], baseline)
        geographic = QgsCoordinateReferenceSystem("EPSG:4326")
        for source in (connections, housing):
            transform = QgsCoordinateTransform(source.crs(), geographic, self.context.transformContext())
            geometries = {}
            for feature in source.getFeatures():
                geometry = QgsGeometry(feature.geometry())
                geometry.transform(transform)
                geometries[feature.id()] = geometry
            self.assertTrue(source.dataProvider().changeGeometryValues(geometries))
            source.setCrs(geographic)
            source.updateExtents()
            lookup = self.lookup(housing, connections)
            self.assertEqual([lookup.match(f.geometry()) for f in connections.getFeatures()], baseline)

    def test_new_calculation_observes_changed_building_attributes(self):
        housing = buildings([("POLYGON((0 0,20 0,20 20,0 20,0 0))", ["vrijstaande woning", 2025])])
        connections = points(["POINT(10 10)"])
        old = self.lookup(housing, connections)
        feature = next(housing.getFeatures())
        housing.dataProvider().changeAttributeValues({feature.id(): {0: "appartement", 1: 2000}})
        fresh = self.lookup(housing, connections)
        geometry = next(connections.getFeatures()).geometry()
        self.assertEqual(old.match(geometry), ("vrijstaande woning", 2025))
        self.assertEqual(fresh.match(geometry), ("appartement", 2000))

    def test_geometry_edit_with_stale_extent_keeps_the_correct_housing_match(self):
        housing = buildings([
            ("POLYGON((0 0,20 0,20 20,0 20,0 0))", ["A", 2000]),
            ("POLYGON((100 0,120 0,120 20,100 20,100 0))", ["B", 2025]),
        ])
        connections = points(["POINT(10 10)"])
        old_extent = connections.sourceExtent()
        feature = next(connections.getFeatures())
        moved = QgsGeometry.fromWkt("POINT(110 10)")
        self.assertTrue(connections.dataProvider().changeGeometryValues({feature.id(): moved}))
        class StaleExtent(CountingSource):
            def sourceExtent(self):
                return old_extent
        lookup = self.lookup(housing, StaleExtent(connections))
        self.assertEqual(lookup.match(next(connections.getFeatures()).geometry()), ("B", 2025))

    def test_missing_crs_and_cancelled_index_are_explicit_failures(self):
        housing = buildings([("POLYGON((0 0,20 0,20 20,0 20,0 0))", ["A", 2000])])
        connections = points(["POINT(10 10)"])
        self.feedback.cancel()
        with self.assertRaisesRegex(QgsProcessingException, "geannuleerd"):
            self.lookup(housing, connections)
        self.feedback = QgsProcessingFeedback()
        connections.setCrs(QgsCoordinateReferenceSystem())
        with self.assertRaisesRegex(QgsProcessingException, "coördinatenstelsel"):
            self.lookup(housing, connections)

    def parameters(self, connections, housing, **extra):
        return {"INPUT_LAYER": connections, "INPUT_PANDEN": housing, "VAL_KADER": 2,
                "FLD_DOORLAAT": "service_connection_type_type", "FLD_GEBRUIK": "Gebruiksdoel",
                "FLD_GAS": "G_Type", "FLD_WONINGTYPE": "Woningtype", "FLD_BOUWJAAR": "bouwjaar",
                "OUTPUT": "memory:", **extra}

    def test_changed_custom_usage_rules_are_recomputed_between_runs(self):
        housing = buildings([("POLYGON((0 0,20 0,20 20,0 20,0 0))", ["vrijstaande woning", 2025])])
        connections = points(["POINT(10 10)", "POINT(11 10)"], "custom probe")
        algorithm = self.module.OntwerpstroomSpatial(); algorithm.initAlgorithm()
        results = []
        for category in (1, 10, 1):
            result = algorithm.processAlgorithm(self.parameters(connections, housing, MAT_REGEX=["custom probe", category]), self.context, self.feedback)
            output = self.context.getMapLayer(result[algorithm.OUTPUT])
            results.append([feature["Ontwerpstroom"] for feature in output.getFeatures()])
        self.assertEqual(results, [[9.5, 9.5], [8.7, 8.7], [9.5, 9.5]])

    def test_cancelled_and_failed_writes_do_not_return_success(self):
        housing = buildings([("POLYGON((0 0,20 0,20 20,0 20,0 0))", ["A", 2000])])
        connections = points(["POINT(10 10)", "POINT(11 10)"])
        original = snapshot(connections)
        base = self.module.OntwerpstroomSpatial
        class Instrumented(base):
            def parameterAsSink(self, *_args):
                return self.sink, "probe-output"
        class Sink:
            def __init__(self, mode, feedback):
                self.mode, self.feedback, self.count = mode, feedback, 0
            def addFeature(self, *_args):
                self.count += 1
                if self.mode == "cancel":
                    self.feedback.cancel()
                return self.mode != "add"
            def flushBuffer(self):
                return self.mode != "flush"
            def lastError(self):
                return "test storage failure"
        for mode, message in (("cancel", "geannuleerd"), ("add", "kon niet worden opgeslagen"), ("flush", "niet volledig worden opgeslagen")):
            feedback = QgsProcessingFeedback()
            algorithm = Instrumented(); algorithm.initAlgorithm()
            algorithm.sink = Sink(mode, feedback)
            with self.assertRaisesRegex(QgsProcessingException, message):
                algorithm.processAlgorithm(self.parameters(connections, housing), self.context, feedback)
            self.assertEqual(snapshot(connections), original)

    def test_unknown_feature_count_only_finishes_after_successful_output(self):
        housing = buildings([("POLYGON((0 0,20 0,20 20,0 20,0 0))", ["A", 2000])])
        connections = points(["POINT(10 10)"] * 201)
        base = self.module.OntwerpstroomSpatial
        class UnknownCount(CountingSource):
            def featureCount(self):
                return -1
        class Algorithm(base):
            def parameterAsSource(self, parameters, name, context):
                source = super().parameterAsSource(parameters, name, context)
                return UnknownCount(source) if name == self.INPUT_LAYER else source
        class Feedback(QgsProcessingFeedback):
            def __init__(self):
                super().__init__(); self.percentages, self.messages = [], []
            def setProgress(self, value):
                self.percentages.append(value)
                super().setProgress(value)
            def pushInfo(self, message):
                self.messages.append(message)
        algorithm = Algorithm(); algorithm.initAlgorithm()
        feedback = Feedback()
        result = algorithm.processAlgorithm(self.parameters(connections, housing), self.context, feedback)
        self.assertEqual(self.context.getMapLayer(result[algorithm.OUTPUT]).featureCount(), 201)
        self.assertEqual(feedback.percentages, [100])
        self.assertTrue(any("200 aansluitingen verwerkt" in message for message in feedback.messages))


if __name__ == "__main__":
    unittest.main(verbosity=2)
