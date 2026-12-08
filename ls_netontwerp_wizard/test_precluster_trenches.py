"""Real QGIS regressions for editable precluster inputs and presentation state."""

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsFeature, QgsGeometry, QgsLayoutItemLabel, QgsPrintLayout,
    QgsProcessingException, QgsProject, QgsVectorLayer,
)


class PreclusterInputs(unittest.TestCase):
    def setUp(self):
        from ls_netontwerp_wizard.workflow import WorkflowRunner
        self.runner = WorkflowRunner
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.temp.name)
        self.project = QgsProject.instance()
        self.project.clear()
        self.project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        self.project.setFileName(str(self.root / "work.qgz"))
        self.state = {
            "result_dir": str(self.root), "work_project": str(self.root / "work.qgz"),
            "status": "ontwerpstroom_controleren", "values": {},
        }

    def tearDown(self):
        self.project.clear()
        self.temp.cleanup()

    @staticmethod
    def memory(kind, records):
        layer = QgsVectorLayer(kind + "?crs=EPSG:28992&field=Functie:string&field=Bron:string", kind, "memory")
        for wkt, attributes in records:
            feature = QgsFeature(layer.fields())
            feature.setGeometry(QgsGeometry.fromWkt(wkt))
            feature.setAttributes(attributes)
            assert layer.dataProvider().addFeatures([feature])[0]
        layer.updateExtents()
        return layer

    def test_create_draw_edit_reopen_and_merge_without_changing_cables(self):
        from ls_netontwerp_wizard.network_repair import merged_cables
        source = self.memory("LineString", [
            ("LINESTRING(155000 463000,155010 463000)", ["LS", "asset-1"]),
            ("LINESTRING(155020 463000,155030 463000)", ["LS", "asset-2"]),
        ])
        original = [(f.geometry().asWkt(), f.attributes()) for f in source.getFeatures()]
        drawn = self.runner.ensure_precluster_trenches(self.state)
        self.assertEqual(drawn.featureCount(), 0)
        self.assertIs(self.runner.ensure_precluster_trenches(self.state), drawn)
        self.assertFalse((self.root / "05_clustering").exists())

        route = QgsGeometry.fromWkt("LINESTRING(155010 463000,155020 463000)")
        self.assertIs(self.runner.save_precluster_trench(self.state, route, source.crs()), drawn)
        feature = next(drawn.getFeatures())
        self.assertEqual(drawn.featureCount(), 1)
        self.assertEqual(feature["Functie"], "LS")
        edited = QgsGeometry.fromWkt("MULTILINESTRING((155010 463000,155015 463002,155020 463000))")
        self.assertTrue(drawn.startEditing())
        self.assertTrue(drawn.changeGeometry(feature.id(), edited))
        self.runner._commit_precluster_trenches(self.state)
        self.assertFalse(drawn.isEditable())
        persisted = QgsVectorLayer(self.state["repair_trenches"], "saved", "ogr")
        self.assertTrue(next(persisted.getFeatures()).geometry().equals(edited))

        merged = merged_cables(source, self.state["repair_trenches"], "Functie")
        self.assertEqual(merged.featureCount(), 3)
        self.assertEqual([(f.geometry().asWkt(), f.attributes()) for f in source.getFeatures()], original)
        self.assertEqual([f["Bron"] for f in merged.getFeatures()][:2], ["asset-1", "asset-2"])
        self.assertEqual(list(merged.getFeatures())[-1]["Functie"], "LS")
        self.assertTrue(list(merged.getFeatures())[-1].geometry().equals(edited))

        state = json.loads((self.root / "ls_netontwerp_workflow.json").read_text())
        self.project.clear()
        self.assertTrue(self.project.read(state["work_project"]))
        recovered = self.runner.ensure_precluster_trenches(state)
        self.assertEqual(recovered.featureCount(), 1)
        self.assertEqual(len([layer for layer in self.project.mapLayers().values()
                              if layer.source() == state["repair_trenches"]]), 1)
        self.assertTrue(recovered.startEditing())
        self.assertTrue(recovered.deleteFeature(next(recovered.getFeatures()).id()))
        self.runner._commit_precluster_trenches(state)
        self.assertEqual(merged_cables(source, state["repair_trenches"], "Functie").featureCount(), 2)

    def test_drawn_route_transforms_crs_and_rejects_non_lines(self):
        self.runner.ensure_precluster_trenches(self.state)
        rd = QgsGeometry.fromWkt("LINESTRING(155000 463000,155010 463010)")
        geographic = QgsCoordinateReferenceSystem("EPSG:4326")
        wgs = QgsGeometry(rd)
        wgs.transform(QgsCoordinateTransform(self.project.crs(), geographic, self.project))
        layer = self.runner.save_precluster_trench(self.state, wgs, geographic)
        actual = next(layer.getFeatures()).geometry()
        self.assertLess(actual.hausdorffDistance(rd), .01)
        with self.assertRaises(QgsProcessingException):
            self.runner.save_precluster_trench(self.state, QgsGeometry.fromWkt("POINT(155000 463000)"))
        self.assertEqual(layer.featureCount(), 1)

    def test_neighborhood_is_independent_persistent_polygon_and_can_be_cleared(self):
        boundary = self.memory("Polygon", [
            ("POLYGON((155000 463000,155100 463000,155100 463100,155000 463100,155000 463000))", ["gebied", "buurt-1"])
        ])
        self.project.addMapLayer(boundary)
        self.state["plan_gpkg"] = "untouched_scope.gpkg"
        layer = self.runner.set_scope_neighborhood(self.state, boundary)
        uri = self.state["neighborhood_uri"]
        self.assertNotEqual(uri, boundary.source())
        self.assertEqual(self.state["plan_gpkg"], "untouched_scope.gpkg")
        self.assertEqual(next(layer.getFeatures())["Bron"], "buurt-1")
        self.assertIs(self.runner.set_scope_neighborhood(self.state, uri), layer)
        self.project.removeMapLayer(boundary.id())
        state = json.loads((self.root / "ls_netontwerp_workflow.json").read_text())
        self.assertEqual(state["values"]["neighborhood"], uri)
        self.assertTrue(QgsVectorLayer(uri, "reopened", "ogr").isValid())
        invalid = self.memory("LineString", [("LINESTRING(0 0,10 0)", ["LS", "line"])])
        with self.assertRaises(QgsProcessingException):
            self.runner.set_scope_neighborhood(self.state, invalid)
        self.assertEqual(self.state["neighborhood_uri"], uri)
        self.assertTrue(layer.isValid())
        self.assertIsNone(self.runner.set_scope_neighborhood(self.state, ""))
        self.assertEqual(self.state["neighborhood_uri"], "")
        self.assertEqual(self.state["plan_gpkg"], "untouched_scope.gpkg")

    def test_live_layout_is_saved_for_final_scope(self):
        scope = QgsPrintLayout(self.project)
        scope.initializeDefaults()
        scope.setName("Scope")
        label = QgsLayoutItemLabel(scope)
        label.setId("personal_note")
        label.setText("Deze eigen toelichting moet na clustering blijven bestaan.")
        scope.addLayoutItem(label)
        scope.setCustomProperty("LSNetontwerp/hide_stations_outside_scope", True)
        scope.setCustomProperty("LSNetontwerp/neighborhood_uri", "saved.gpkg|layername=buurtgebied")
        self.assertTrue(self.project.layoutManager().addLayout(scope))
        points = self.memory("Point", [("POINT(155000 463000)", ["LS", "point-1"])])
        context = self.runner._save_scope_presentation(self.state, points)
        self.assertTrue(context["hide_stations_outside_scope"])
        self.assertEqual(context["neighborhood_uri"], "saved.gpkg|layername=buurtgebied")
        self.assertIn(label.text(), Path(context["scope_template"]).read_text())
        self.assertEqual(json.loads(points.customProperty("LSNetontwerp/scope_presentation")), context)


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PreclusterInputs))
    # QGIS/Qt provider teardown is unstable in some headless builds.
    os._exit(0 if result.wasSuccessful() else 1)
