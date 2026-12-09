"""Native plan persistence: safe reuse, edited inputs, selections and reopen."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qgis.core import (QgsApplication, QgsFeature, QgsField, QgsGeometry, QgsProject,
                       QgsVectorFileWriter, QgsVectorLayer)
from qgis.PyQt.QtCore import QVariant
from ls_netontwerp_wizard.clustering_options import save_options
from ls_netontwerp_wizard.workflow import WorkflowRunner

APP = QgsApplication([], False)
APP.initQgis()


class PlanSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.project = QgsProject.instance()
        self.project.clear()
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.folder.name)
        self.project.setFileName(str(self.root / "work.qgz"))
        points = QgsVectorLayer("Point?crs=EPSG:28992", "Points", "memory")
        points.dataProvider().addAttributes([QgsField("stroom", QVariant.String)])
        points.updateFields()
        for value in ("1.234,5", None):
            feature = QgsFeature(points.fields())
            feature.setAttributes([value])
            feature.setGeometry(QgsGeometry.fromWkt("POINT(155000 407000)"))
            self.assertTrue(points.dataProvider().addFeatures([feature])[0])
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", "points"
        path = self.root / "points.gpkg"
        self.assertEqual(QgsVectorFileWriter.writeAsVectorFormatV3(
            points, str(path), self.project.transformContext(), options)[0], QgsVectorFileWriter.NoError)
        self.points = QgsVectorLayer(str(path) + "|layername=points", "Points", "ogr")
        self.project.addMapLayer(self.points)
        self.plan = QgsVectorLayer("Polygon?crs=EPSG:4326", "Source plan", "memory")
        self.plan.dataProvider().addAttributes([QgsField("name", QVariant.String)])
        self.plan.updateFields()
        for x in (5.4, 5.45):
            feature = QgsFeature(self.plan.fields())
            feature.setAttributes([str(x)])
            feature.setGeometry(QgsGeometry.fromWkt(
                f"POLYGON(({x} 51.4,{x+.01} 51.4,{x+.01} 51.41,{x} 51.41,{x} 51.4))"))
            self.assertTrue(self.plan.dataProvider().addFeatures([feature])[0])
        self.project.addMapLayer(self.plan)
        self.state = {"status": "ontwerpstroom_controleren", "result_dir": str(self.root),
                      "points_gpkg": str(path), "points_layer": "points", "plan_gpkg": "",
                      "values": {"field_design_current": "stroom", "max_route": 700,
                                 "new_station_kva": 630, "target_utilization": 90,
                                 "node_tolerance": .05, "manual_station_count": 0,
                                 "only_plan": True}}

    def tearDown(self):
        self.project.clear()
        self.plan = self.points = None
        self.folder.cleanup()

    def save(self, plan=None, selected=False):
        self.state = save_options(self.state, self.state["values"], self.plan if plan is None else plan, selected)
        return Path(self.state["plan_gpkg"])

    def saved_layer(self, path=None):
        return QgsVectorLayer(WorkflowRunner._layer(path or self.state["plan_gpkg"], "plangebied"), "Read back", "ogr")

    def test_identical_selected_saves_reuse_snapshot_and_project_layer(self):
        self.plan.selectByIds([next(self.plan.getFeatures()).id()])
        paths = [self.save(selected=True) for _ in range(5)]
        self.assertEqual(len(set(paths)), 1)
        self.assertEqual(len(list(self.root.glob("02_plangebied_*.gpkg"))), 1)
        self.assertEqual(len(self.project.mapLayers()), 3)
        saved = self.saved_layer()
        self.assertEqual(saved.featureCount(), 1)
        self.assertEqual(saved.crs().authid(), "EPSG:28992")
        # A reopened dialog uses the stored RD layer, not the original 4326 layer.
        self.assertEqual(self.save(saved), paths[0])
        self.assertEqual(len(self.project.mapLayers()), 3)

    def test_changed_selection_attributes_and_geometry_create_new_preserved_snapshots(self):
        features = list(self.plan.getFeatures())
        self.plan.selectByIds([features[0].id()])
        first = self.save(selected=True)
        original_geometry = QgsGeometry(next(self.saved_layer(first).getFeatures()).geometry())
        self.plan.selectByIds([features[1].id()])
        second = self.save(selected=True)
        self.assertNotEqual(first, second)
        self.assertTrue(self.plan.dataProvider().changeAttributeValues({features[1].id(): {0: "renamed"}}))
        third = self.save(selected=True)
        self.assertNotEqual(second, third)
        geometry = QgsGeometry(features[1].geometry())
        geometry.translate(.001, 0)
        self.assertTrue(self.plan.dataProvider().changeGeometryValues({features[1].id(): geometry}))
        fourth = self.save(selected=True)
        self.assertNotEqual(third, fourth)
        self.assertEqual(self.save(selected=True), fourth)
        self.assertTrue(next(self.saved_layer(first).getFeatures()).geometry().equals(original_geometry))

    def test_changed_stored_file_is_not_reused_for_an_unchanged_source(self):
        first = self.save()
        saved = WorkflowRunner._project_layer_by_source(WorkflowRunner._layer(first, "plangebied"))
        feature = next(saved.getFeatures())
        original_geometry = QgsGeometry(feature.geometry())
        changed = QgsGeometry(feature.geometry())
        changed.translate(25, 0)
        self.assertTrue(saved.dataProvider().changeGeometryValues({feature.id(): changed}))
        fresh = self.save()
        self.assertNotEqual(fresh, first)
        self.assertTrue(next(self.saved_layer(fresh).getFeatures()).geometry().equals(original_geometry))

    def test_null_attribute_and_literal_null_text_have_distinct_snapshots(self):
        fid = next(self.plan.getFeatures()).id()
        self.assertTrue(self.plan.dataProvider().changeAttributeValues({fid: {0: None}}))
        first = self.save()
        self.assertTrue(self.plan.dataProvider().changeAttributeValues({fid: {0: "NULL"}}))
        second = self.save()
        self.assertNotEqual(first, second)
        self.assertEqual(next(self.saved_layer(second).getFeatures())["name"], "NULL")

    def test_empty_selection_and_pending_edits_leave_previous_state_intact(self):
        first = self.save()
        state_bytes = Path(self.state["state_file"]).read_bytes()
        previous = copy.deepcopy(self.state)
        with self.assertRaisesRegex(ValueError, "geen vlakken geselecteerd"):
            self.save(selected=True)
        self.assertTrue(self.plan.startEditing())
        with self.assertRaisesRegex(ValueError, "bewerkingen"):
            self.save()
        self.plan.rollBack()
        self.assertEqual(self.state, previous)
        self.assertEqual(Path(self.state["state_file"]).read_bytes(), state_bytes)
        self.assertEqual(self.save(), first)

    def test_unusable_current_column_explains_fix_before_any_snapshot_is_written(self):
        ids = [feature.id() for feature in self.points.getFeatures()]
        index = self.points.fields().lookupField("stroom")
        for value, expected in (("geen stroom", "Kies de berekende ontwerpstroomkolom"),
                                ("inf", "Herstel deze waarden")):
            self.assertTrue(self.points.dataProvider().changeAttributeValues({fid: {index: value} for fid in ids}))
            with self.assertRaisesRegex(ValueError, expected):
                self.save()
            self.assertFalse(list(self.root.glob("02_plangebied_*.gpkg")))

    def test_reopened_saved_project_reuses_its_plan_without_a_duplicate(self):
        first = self.save()
        state = json.loads(Path(self.state["state_file"]).read_text(encoding="utf-8"))
        project_file = self.project.fileName()
        # Only persisted OGR layers are needed to reopen; the source is memory.
        self.project.removeMapLayer(self.plan.id())
        self.assertTrue(self.project.write())
        self.project.clear()
        self.assertTrue(self.project.read(project_file))
        plan = WorkflowRunner._project_layer_by_source(WorkflowRunner._layer(first, "plangebied"))
        self.state = state
        self.assertEqual(self.save(plan), first)
        self.assertEqual(len(self.project.mapLayers()), 2)


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PlanSnapshotTests))
    QgsProject.instance().clear()
    # Do not tear Qt down while Python wrapper references are still being freed.
    os._exit(0 if result.wasSuccessful() else 1)
