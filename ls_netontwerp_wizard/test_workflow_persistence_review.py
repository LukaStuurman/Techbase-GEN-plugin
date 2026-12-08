"""Native regressions for repair drawing and durable workflow state."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt.QtCore import QVariant
from qgis.PyQt import sip
from qgis.PyQt.QtWidgets import QLabel
try:
    from qgis.PyQt.QtGui import QAction
except ImportError:
    from qgis.PyQt.QtWidgets import QAction
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
    QgsFeature, QgsField, QgsGeometry, QgsProcessingException, QgsProject,
    QgsVectorFileWriter, QgsVectorLayer,
)


class WorkflowPersistence(unittest.TestCase):
    def setUp(self):
        from ls_netontwerp_wizard.workflow import WorkflowRunner
        self.runner = WorkflowRunner
        self.directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.directory.name)
        self.project = QgsProject.instance()
        self.project.clear()
        self.project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        self.project.setFileName(str(self.root / "work.qgz"))
        self.state = {"result_dir": str(self.root), "work_project": str(self.root / "work.qgz"),
                      "clustering_dir": str(self.root), "status": "ontwerpstroom_controleren", "values": {}}

    def tearDown(self):
        self.project.clear()
        self.directory.cleanup()

    def persist(self, geometry_type, rows, path, table, fields=()):
        layer = QgsVectorLayer(geometry_type + "?crs=EPSG:28992", table, "memory")
        layer.dataProvider().addAttributes([QgsField(name, kind) for name, kind in fields])
        layer.updateFields()
        for wkt, values in rows:
            feature = QgsFeature(layer.fields())
            feature.setGeometry(QgsGeometry.fromWkt(wkt))
            feature.setAttributes(values)
            self.assertTrue(layer.dataProvider().addFeatures([feature])[0])
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", table
        error = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(path), self.project.transformContext(), options)
        self.assertEqual(error[0], QgsVectorFileWriter.NoError, error)
        return f"{path}|layername={table}"

    def repair_tool(self):
        from ls_netontwerp_wizard.network_repair import RepairDrawing
        self.persist("LineString", [
            ("LINESTRING(155000 463000,155010 463000)", ["LS"]),
            ("LINESTRING(155020 463000,155030 463000)", ["LS"]),
        ], self.root / "input.gpkg", "cables", [("Functie", QVariant.String)])
        self.persist("Polygon", [
            ("POLYGON((154990 462990,155040 462990,155040 463020,154990 463020,154990 462990))", [])
        ], self.root / "plan.gpkg", "plangebied")
        self.state.update(import_gpkg=str(self.root / "input.gpkg"), plan_gpkg=str(self.root / "plan.gpkg"))
        self.state["values"].update(layer_main_cables="cables", field_main_function="Functie", node_tolerance=1.)

        class Interface:
            def __init__(self):
                self.add = QAction(None)
                self.pan = QAction(None)
            def setActiveLayer(self, layer):
                self.layer = layer
            def actionAddFeature(self):
                return self.add
            def actionPan(self):
                return self.pan

        host = SimpleNamespace(prepared_state=self.state, iface=Interface(),
                               showNormal=lambda: None, showMinimized=lambda: None,
                               clustering_issue_label=QLabel())
        return RepairDrawing(host), host

    def test_repair_keeps_existing_crs_attributes_and_pending_edits(self):
        tool, host = self.repair_tool()
        rd = QgsCoordinateReferenceSystem("EPSG:28992")
        self.project.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
        old = QgsGeometry.fromWkt("LINESTRING(155010 463000,155015 463005,155020 463000)")
        layer = self.runner.save_precluster_trench(self.state, old, rd)
        original_uri = self.state["repair_trenches"]
        original_crs = layer.crs()
        fid = next(layer.getFeatures()).id()
        edited_rd = QgsGeometry.fromWkt("LINESTRING(155010 463000,155015 463007,155020 463000)")
        edited = QgsGeometry(edited_rd)
        edited.transform(QgsCoordinateTransform(rd, layer.crs(), self.project))
        edited.convertToMultiType()
        self.assertTrue(layer.startEditing())
        self.assertTrue(layer.changeGeometry(fid, edited))
        self.assertTrue(layer.changeAttributeValue(fid, layer.fields().lookupField("Opmerking"), "Deze notitie behouden"))
        tool.start()
        # This starts on the open edit, over the allowed tolerance from its
        # previous on-disk geometry.  Validation must include the live layer.
        new_rd = QgsGeometry.fromWkt("LINESTRING(155015 463007,155025 463008,155030 463000)")
        feature = QgsFeature(tool.layer.fields())
        feature.setGeometry(new_rd)
        self.assertTrue(tool.layer.addFeature(feature))
        QgsApplication.processEvents()
        QgsApplication.processEvents()
        self.assertIsNone(tool.layer, host.clustering_issue_label.text())
        saved = QgsVectorLayer(self.state["repair_trenches"], "saved", "ogr")
        self.assertTrue(saved.isValid(), host.clustering_issue_label.text())
        self.assertEqual(saved.crs(), original_crs)
        self.assertEqual(self.state["repair_trenches"], original_uri)
        self.assertEqual(saved.featureCount(), 2)
        self.assertIn("Opmerking", saved.fields().names())
        self.assertEqual(next(saved.getFeatures())["Opmerking"], "Deze notitie behouden")
        shapes = []
        for row in saved.getFeatures():
            shape = QgsGeometry(row.geometry())
            shape.transform(QgsCoordinateTransform(saved.crs(), rd, self.project))
            shapes.append(shape)
        for expected in (edited_rd, new_rd):
            self.assertLess(min(shape.hausdorffDistance(expected) for shape in shapes), .01)

    def test_cancel_keeps_existing_unsaved_trench_edits(self):
        tool, host = self.repair_tool()
        layer = self.runner.save_precluster_trench(
            self.state, QgsGeometry.fromWkt("LINESTRING(155010 463000,155020 463000)"), self.project.crs()
        )
        fid = next(layer.getFeatures()).id()
        self.assertTrue(layer.startEditing())
        self.assertTrue(layer.changeAttributeValue(fid, layer.fields().lookupField("Opmerking"), "Nog in bewerking"))
        tool.start()
        temporary = tool.layer
        tool.cancel()
        self.assertIsNone(tool.layer)
        self.assertTrue(sip.isdeleted(temporary))
        self.assertTrue(layer.isEditable())
        self.assertEqual(next(layer.getFeatures())["Opmerking"], "Nog in bewerking")
        self.assertEqual(layer.featureCount(), 1)

    def test_cancelled_timer_cannot_finish_or_remove_new_drawing(self):
        tool, host = self.repair_tool()
        tool.start()
        old = tool.layer
        feature = QgsFeature(old.fields())
        feature.setGeometry(QgsGeometry.fromWkt("LINESTRING(155010 463000,155020 463000)"))
        self.assertTrue(old.addFeature(feature))
        tool.cancel()
        tool.start()
        current = tool.layer
        QgsApplication.processEvents()
        QgsApplication.processEvents()
        self.assertIs(tool.layer, current)
        self.assertFalse(sip.isdeleted(current))
        self.assertTrue(current.isEditable())
        self.assertNotIn("repair_trenches", self.state)
        feature = QgsFeature(current.fields())
        feature.setGeometry(QgsGeometry.fromWkt("LINESTRING(155010 463000,155015 463008,155020 463000)"))
        self.assertTrue(current.addFeature(feature))
        QgsApplication.processEvents()
        QgsApplication.processEvents()
        self.assertIsNone(tool.layer, host.clustering_issue_label.text())
        saved = QgsVectorLayer(self.state["repair_trenches"], "saved", "ogr")
        self.assertEqual(saved.featureCount(), 1)
        self.assertGreater(next(saved.getFeatures()).geometry().length(), 15.)

    def test_deleted_or_cleared_drawing_ignores_pending_timer(self):
        for clear_project in (False, True):
            with self.subTest(clear_project=clear_project):
                tool, host = self.repair_tool()
                tool.start()
                drawing = tool.layer
                feature = QgsFeature(drawing.fields())
                feature.setGeometry(QgsGeometry.fromWkt("LINESTRING(155010 463000,155020 463000)"))
                self.assertTrue(drawing.addFeature(feature))
                if clear_project:
                    self.project.clear()
                else:
                    self.project.removeMapLayer(drawing.id())
                self.assertTrue(sip.isdeleted(drawing))
                QgsApplication.processEvents()
                QgsApplication.processEvents()
                self.assertIsNone(tool.layer)
                self.assertNotIn("repair_trenches", self.state)

    def test_repair_project_reopens_without_temporary_drawing(self):
        tool, host = self.repair_tool()
        tool.start()
        feature = QgsFeature(tool.layer.fields())
        feature.setGeometry(QgsGeometry.fromWkt("LINESTRING(155010 463000,155020 463000)"))
        self.assertTrue(tool.layer.addFeature(feature))
        QgsApplication.processEvents()
        QgsApplication.processEvents()
        self.assertIsNone(tool.layer, host.clustering_issue_label.text())
        reopened = QgsProject()
        self.assertTrue(reopened.read(self.state["work_project"]))
        self.assertFalse(reopened.mapLayersByName("Ontbrekende sleuf tekenen"))
        persisted = [layer for layer in reopened.mapLayers().values()
                     if layer.customProperty("LSNetontwerp/precluster_trenches", False)]
        self.assertEqual(len(persisted), 1)
        self.assertEqual(persisted[0].featureCount(), 1)
        reopened.clear()

    def test_csv_refuses_numeric_station_before_editing(self):
        csv = self.root / "stations.csv"
        csv.write_text("Master Asset ID;SourceFile\nasset-1;001.020\n", encoding="utf-8")
        points = QgsVectorLayer("Point?crs=EPSG:28992", "points", "memory")
        points.dataProvider().addAttributes([QgsField("Master Asset ID", QVariant.String), QgsField("Station", QVariant.Double)])
        points.updateFields()
        feature = QgsFeature(points.fields())
        feature.setAttributes(["asset-1", 9.0])
        feature.setGeometry(QgsGeometry.fromWkt("POINT(155000 463000)"))
        self.assertTrue(points.dataProvider().addFeatures([feature])[0])
        with self.assertRaisesRegex(QgsProcessingException, "tekst"):
            self.runner._apply_station_names_from_csv(points, {"station_names_csv": str(csv), "station_name_csv_field": "SourceFile"})
        self.assertFalse(points.isEditable())
        self.assertEqual(next(points.getFeatures())["Station"], 9.0)

    @unittest.skipUnless(os.name == "posix", "Uses a POSIX per-process file-size limit")
    def test_interrupted_state_write_preserves_previous_json(self):
        self.runner._write_state(self.state)
        state_file = self.root / "ls_netontwerp_workflow.json"
        previous = state_file.read_bytes()
        script = """
import json, os, resource, signal, sys
from pathlib import Path
from qgis.core import QgsApplication
app = QgsApplication([], False)
app.initQgis()
sys.path.insert(0, sys.argv[2])
from ls_netontwerp_wizard.workflow import WorkflowRunner
state = json.loads(Path(sys.argv[1]).read_text())
state['pending_message'] = 'x' * 16384
signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
resource.setrlimit(resource.RLIMIT_FSIZE, (256, 256))
try:
    WorkflowRunner._write_state(state)
except OSError:
    os._exit(0)
os._exit(2)
"""
        result = subprocess.run([sys.executable, "-c", script, str(state_file), str(Path(__file__).resolve().parent.parent)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(state_file.read_bytes(), previous)
        self.assertEqual(json.loads(state_file.read_text())["status"], "ontwerpstroom_controleren")


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(WorkflowPersistence))
    os._exit(0 if result.wasSuccessful() else 1)
