"""Native regressions for cancelling queued drawing actions and closing projects."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QVariant
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField,
    QgsGeometry, QgsProject, QgsVectorFileWriter, QgsVectorLayer,
)

class DrawingLifecycle(unittest.TestCase):
    def setUp(self):
        from ls_netontwerp_wizard.dialog import LSNetontwerpDialog
        self.directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.directory.name)
        self.project = QgsProject.instance()
        self.project.clear()
        self.project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        self.project.setFileName(str(self.root / "work.qgz"))
        self.host = LSNetontwerpDialog(None)

    def tearDown(self):
        for attribute in ("_area_draw_layer", "_network_draw_layer"):
            layer = getattr(self.host, attribute)
            if layer is not None and sip.isdeleted(layer):
                setattr(self.host, attribute, None)
        self.host._clear_area_draw_layer()
        self.host._clear_network_draw_layer()
        self.host.close()
        self.host.deleteLater()
        self.project.clear()
        self.settle()
        self.directory.cleanup()

    @staticmethod
    def settle():
        app = QgsApplication.instance()
        app.sendPostedEvents()
        app.processEvents()

    def drawing(self, kind):
        layer = QgsVectorLayer("LineString?crs=EPSG:28992", "Temporary " + kind, "memory")
        self.project.addMapLayer(layer)
        self.assertTrue(layer.startEditing())
        setattr(self.host, "_" + kind + "_draw_layer", layer)
        setattr(self.host, "_" + kind + "_draw_processing", False)
        callback = (self.host._on_area_boundary_feature if kind == "area"
                    else self.host._on_new_trench_feature)
        layer.featureAdded.connect(callback)
        return layer

    def queue_feature(self, layer):
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromWkt("LINESTRING(155000 463000,155010 463010)"))
        self.assertTrue(layer.addFeature(feature))

    def persist(self, geometry_type, name, rows):
        layer = QgsVectorLayer(geometry_type + "?crs=EPSG:28992", name, "memory")
        layer.dataProvider().addAttributes([QgsField("Cluster", QVariant.String)])
        layer.updateFields()
        for cluster, wkt in rows:
            feature = QgsFeature(layer.fields())
            feature.setAttributes([cluster])
            feature.setGeometry(QgsGeometry.fromWkt(wkt))
            self.assertTrue(layer.dataProvider().addFeatures([feature])[0])
        path = self.root / (name + ".gpkg")
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", name
        result = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(path), self.project.transformContext(), options)
        self.assertEqual(result[0], QgsVectorFileWriter.NoError, result)
        saved = QgsVectorLayer(str(path) + "|layername=" + name, name, "ogr")
        self.assertTrue(saved.isValid())
        self.project.addMapLayer(saved)
        return saved

    def test_removed_boundary_layer_cancels_safely(self):
        layer = self.drawing("area")
        self.host._area_selected_ids = [1, 2]
        self.project.removeMapLayer(layer.id())
        self.host._clear_area_draw_layer()
        self.assertIsNone(self.host._area_draw_layer)
        self.assertFalse(self.host._area_draw_processing)
        self.assertEqual(self.host._area_selected_ids, [])

    def test_project_clear_before_boundary_processing_is_safe(self):
        self.drawing("area")
        self.host._area_selected_ids = [1, 2]
        self.project.clear()
        self.host._process_area_boundary()
        self.assertIsNone(self.host._area_draw_layer)
        self.assertFalse(self.host._area_draw_processing)

    def test_cancelled_boundary_callback_leaves_new_drawing_untouched(self):
        previous = self.drawing("area")
        self.queue_feature(previous)
        self.assertTrue(self.host._area_draw_processing)
        self.host._clear_area_draw_layer()
        current = self.drawing("area")
        self.settle()
        self.assertIs(self.host._area_draw_layer, current)
        self.assertFalse(sip.isdeleted(current))
        self.assertTrue(current.isEditable())
        self.assertFalse(self.host._area_draw_processing)

    def test_cancelled_trench_callback_leaves_new_drawing_untouched(self):
        previous = self.drawing("network")
        self.queue_feature(previous)
        self.assertTrue(self.host._network_draw_processing)
        self.host._clear_network_draw_layer()
        current = self.drawing("network")
        self.settle()
        self.assertIs(self.host._network_draw_layer, current)
        self.assertFalse(sip.isdeleted(current))
        self.assertTrue(current.isEditable())
        self.assertFalse(self.host._network_draw_processing)

    def test_closing_dialog_removes_unfinished_boundary(self):
        layer = self.drawing("area")
        layer_id = layer.id()
        self.host.show()
        self.host.reject()
        self.assertIsNone(self.host._area_draw_layer)
        self.assertIsNone(self.project.mapLayer(layer_id))

    def test_plugin_unload_removes_unfinished_boundary(self):
        from ls_netontwerp_wizard.plugin import LSNetontwerpPlugin
        layer = self.drawing("area")
        layer_id = layer.id()
        plugin = LSNetontwerpPlugin(None)
        plugin.dialog = self.host
        plugin.unload()
        self.assertIsNone(self.host._area_draw_layer)
        self.assertIsNone(self.project.mapLayer(layer_id))

    def test_precluster_save_reopens_without_temporary_drawing(self):
        work = self.root / "work.qgz"
        self.host.prepared_state = {
            "result_dir": str(self.root), "work_project": str(work),
            "status": "ontwerpstroom_controleren", "values": {},
        }
        layer = self.drawing("network")
        self.host._network_drawing_precluster = True
        self.queue_feature(layer)
        self.settle()
        self.assertIn("Sleuf opgeslagen", self.host.network_status_label.text())
        self.assertIsNone(self.host._network_draw_layer)
        self.assertTrue(self.project.read(str(work)))
        self.assertNotIn("Temporary network", [layer.name() for layer in self.project.mapLayers().values()])
        saved = QgsVectorLayer(self.host.prepared_state["repair_trenches"], "saved", "ogr")
        self.assertTrue(saved.isValid())
        self.assertEqual(saved.featureCount(), 1)

    def test_boundary_save_reopens_without_temporary_drawing(self):
        areas = self.persist("Polygon", "areas", [
            ("A", "POLYGON((155000 463000,155005 463000,155005 463010,155000 463010,155000 463000))"),
            ("B", "POLYGON((155005 463000,155010 463000,155010 463010,155005 463010,155005 463000))"),
        ])
        points = self.persist("Point", "points", [("A", "POINT(155002 463005)"), ("B", "POINT(155008 463005)")])
        self.host.areas_layer_combo.clear()
        self.host.areas_layer_combo.addItem(areas.name(), areas.id())
        self.host.areas_connection_combo.clear()
        self.host.areas_connection_combo.addItem(points.name(), points.id())
        self.host._area_selected_ids = [feature.id() for feature in areas.getFeatures()]
        layer = self.drawing("area")
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromWkt("LINESTRING(155005 463000,155006 463005,155005 463010)"))
        self.assertTrue(layer.addFeature(feature))
        self.settle()
        self.assertIn("Gereed: de grens", self.host.areas_status_label.text())
        self.assertIsNone(self.host._area_draw_layer)
        self.assertTrue(self.project.read(str(self.root / "work.qgz")))
        self.assertNotIn("Temporary area", [layer.name() for layer in self.project.mapLayers().values()])
        saved_areas = self.project.mapLayersByName("areas")[0]
        self.assertEqual(saved_areas.featureCount(), 2)
        self.assertTrue(all(feature.geometry().isGeosValid() for feature in saved_areas.getFeatures()))


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.setOrganizationName("TechbaseNativeTests")
    app.setApplicationName("DrawingLifecycle")
    app.initQgis()
    suite = (unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:], sys.modules[__name__])
             if len(sys.argv) > 1 else unittest.defaultTestLoader.loadTestsFromTestCase(DrawingLifecycle))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    os._exit(0 if result.wasSuccessful() else 1)
