"""Exercise the actual dashboard and Scope controls with native QGIS/Qt objects."""

import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt.QtCore import QSettings, QTimer, QVariant
from qgis.PyQt.QtWidgets import QPushButton
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField,
    QgsGeometry, QgsLayoutItemLabel, QgsLayoutPoint, QgsProject,
    QgsVectorLayer,
)


class ScopeControls(unittest.TestCase):
    def setUp(self):
        from ls_netontwerp_wizard.dashboard_warning_dialog import LSNetontwerpDashboardDialog
        from ls_netontwerp_wizard.test_scope_workflow import persist
        from ls_netontwerp_wizard.workflow import WorkflowRunner
        self.runner = WorkflowRunner
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.temp.name)
        self.project = QgsProject.instance()
        self.project.clear()
        self.project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        self.work = self.root / "work.qgz"
        self.project.setFileName(str(self.work))
        self.host = LSNetontwerpDashboardDialog(None)
        self.host.settings = QSettings(str(self.root / "settings.ini"), getattr(QSettings, "Format", QSettings).IniFormat)
        self.host._restore_settings()
        self.points = persist(self.project, self.root / "points.gpkg", "points", [
            QgsField("Master Asset ID", QVariant.String), QgsField("Station", QVariant.String),
            QgsField("Hoogste Trafo", QVariant.Double), QgsField("Hoogste Kabel", QVariant.Double),
        ], [(155010, 463010, ["one", "S1", 10., 8.]),
            (155030, 463030, ["two", "S2", 12., 9.]),
            (155050, 463050, ["three", "S3", 14., 11.])])
        self.points.setName("LS-aansluitingen ontwerpstroom")
        self.stations = persist(self.project, self.root / "import.gpkg", "stations", [
            QgsField("Station", QVariant.String), QgsField("trafo_power", QVariant.String),
        ], [(155010, 463010, ["S1", "630 kVA"]),
            (155120, 463050, ["S2", "400 kVA"]),
            (155100, 463050, ["S3", "250 kVA"]),
            (155190, 463050, ["S4", "160 kVA"])])
        self.stations.setName("Bestaande stations (bron)")
        scope = self.polygon("Werkelijke scope", 155000, 463000, 155100, 463100)
        _, plan_uri = WorkflowRunner({}, lambda *_: None)._write_plan(scope, self.root / "plan.gpkg")
        plan = QgsVectorLayer(plan_uri, "Plangebied", "ogr")
        WorkflowRunner._style_plan_area(plan)
        self.project.addMapLayer(plan)
        self.neighborhood = self.polygon("Afwijkend buurtgebied", 154980, 462990, 155130, 463110)
        self.project.addMapLayer(self.neighborhood)
        values = self.host.values()
        values.update(layer_stations="stations", field_station_name="Station",
                      field_station_capacity="trafo_power", field_design_current="Hoogste Trafo",
                      plan=plan_uri, neighborhood="", hide_stations_outside_scope=False, only_plan=True)
        self.state = {
            "result_dir": str(self.root), "work_project": str(self.work),
            "points_gpkg": str(self.root / "points.gpkg"), "points_layer": "points",
            "import_gpkg": str(self.root / "import.gpkg"), "plan_gpkg": str(self.root / "plan.gpkg"),
            "clustering_dir": str(self.root / "05_clustering"), "status": "ontwerpstroom_controleren",
            "values": values,
        }
        self.host.prepared_state = self.state
        self.assertTrue(WorkflowRunner.refresh_work_scope(self.state))
        self.host.show()
        self.settle()

    def tearDown(self):
        self.host.close()
        self.host.deleteLater()
        self.project.clear()
        self.settle()
        self.temp.cleanup()

    @staticmethod
    def settle():
        app = QgsApplication.instance()
        app.sendPostedEvents()
        app.processEvents()

    @staticmethod
    def polygon(name, x1, y1, x2, y2):
        layer = QgsVectorLayer("Polygon?crs=EPSG:28992", name, "memory")
        feature = QgsFeature()
        feature.setGeometry(QgsGeometry.fromWkt(
            f"POLYGON(({x1} {y1},{x2} {y1},{x2} {y2},{x1} {y2},{x1} {y1}))"))
        assert layer.dataProvider().addFeatures([feature])[0]
        layer.updateExtents()
        return layer

    def layout(self):
        return self.project.layoutManager().layoutByName("Scope")

    def scope_stations(self):
        return next(layer for layer in self.layout().itemById("scopekaart").layers()
                    if layer.customProperty("LSNetontwerp/scope_role", "") == "stations")

    def neighborhood_layers(self):
        return [layer for layer in self.layout().itemById("scopekaart").layers()
                if layer.customProperty("LSNetontwerp/scope_role", "") == "neighborhood"]

    def open_scope(self):
        buttons = [button for button in self.host._dashboard_widget.findChildren(QPushButton)
                   if button.text() == "2e. Scope-layout aanpassen"]
        self.assertEqual(len(buttons), 1)
        self.host.show_home_page()
        self.settle()
        self.assertTrue(buttons[0].isVisible())
        buttons[0].click()
        self.settle()
        self.assertIs(self.host.page_stack.currentWidget(), self.host.scope_page)
        return self.host.scope_page

    def test_input_values_and_settings_roundtrip(self):
        self.host.neighborhood_edit.setText("/tmp/different_area.gpkg|layername=buurten")
        self.host.scope_page.hide_outside.setChecked(True)
        values = self.host.values()
        self.assertEqual(values["neighborhood"], "/tmp/different_area.gpkg|layername=buurten")
        self.assertTrue(values["hide_stations_outside_scope"])
        self.host._save_settings(values)
        self.host.neighborhood_edit.clear()
        self.host.scope_page.hide_outside.setChecked(False)
        self.host._restore_settings()
        self.assertEqual(self.host.neighborhood_edit.text(), values["neighborhood"])
        self.assertTrue(self.host.scope_page.hide_outside.isChecked())

    def test_scope_button_recognizes_native_boundary_snapshot(self):
        page = self.open_scope()
        boundary = page._scope_layer(self.layout())
        self.assertIsNotNone(boundary)
        self.assertEqual(boundary.customProperty("LSNetontwerp/scope_role", ""), "boundary")
        self.assertEqual(page.scope_label.text(), "Scopegrens")
        self.assertTrue(page.hide_outside.isEnabled())
        self.assertTrue(page.apply_button.isEnabled())

    def test_precluster_trench_dashboard_button_creates_layer_and_disables_route_refresh(self):
        button = next(button for button in self.host._dashboard_widget.findChildren(QPushButton)
                      if button.text() == "Sleuvenlaag voorbereiden")
        self.host.show_home_page()
        button.click()
        self.settle()
        self.assertIs(self.host.page_stack.currentWidget(), self.host.network_page)
        self.assertTrue(self.host.network_create_layer_button.isVisible())
        self.assertFalse(self.host.network_refresh_button.isEnabled())
        self.assertFalse(self.host.network_selected_refresh_button.isEnabled())
        layer = self.host._network_selected_layer("SLEUVEN")
        self.assertIsNotNone(layer)
        self.assertEqual(layer.name(), "Nieuwe sleuven")
        self.assertEqual(layer.source(), self.state["repair_trenches"])
        self.host.network_create_layer_button.click()
        self.assertIs(self.host._network_selected_layer("SLEUVEN"), layer)
        self.host.run_route_refresh(False)
        self.assertIn("zodra de clustering is gemaakt", self.host.network_status_label.text())
        self.assertFalse(Path(self.state["clustering_dir"]).exists())

    def test_removed_drawing_layer_cancels_without_accessing_deleted_qgis_object(self):
        layer = QgsVectorLayer("LineString?crs=EPSG:28992", "Temporary drawing", "memory")
        self.project.addMapLayer(layer)
        self.assertTrue(layer.startEditing())
        self.host._network_draw_layer = layer
        self.host._network_draw_processing = True
        self.host._network_drawing_precluster = True
        self.project.removeMapLayer(layer.id())
        self.host._clear_network_draw_layer()
        self.assertIsNone(self.host._network_draw_layer)
        self.assertFalse(self.host._network_draw_processing)
        self.assertFalse(self.host._network_drawing_precluster)

    def test_project_clear_before_pending_drawing_callback_is_safe(self):
        layer = QgsVectorLayer("LineString?crs=EPSG:28992", "Temporary drawing", "memory")
        self.project.addMapLayer(layer)
        self.assertTrue(layer.startEditing())
        self.host._network_draw_layer = layer
        self.host._network_draw_processing = True
        self.host._network_drawing_precluster = True
        called = []

        def finish_drawing():
            self.host._process_drawn_trench(-1)
            called.append(True)

        QTimer.singleShot(0, finish_drawing)
        self.project.clear()
        self.settle()
        self.assertEqual(called, [True])
        self.assertIsNone(self.host._network_draw_layer)
        self.assertNotIn("repair_trenches", self.state)

    def test_apply_neighborhood_and_filter_persists_layout_edits_and_reopens(self):
        page = self.open_scope()
        index = page.neighborhood.findData("layer:" + self.neighborhood.id())
        self.assertGreaterEqual(index, 0)
        page.neighborhood.setCurrentIndex(index)
        page.hide_outside.setChecked(True)
        note = QgsLayoutItemLabel(self.layout())
        note.setId("manual_note")
        note.setText("Opmaak vóór clustering bewaren")
        note.attemptMove(QgsLayoutPoint(34, 41))
        self.layout().addLayoutItem(note)
        self.layout().itemById("scopekaart").setMapRotation(17.5)
        self.assertTrue(page.apply(), page.status.text())
        self.assertEqual({f["Station"] for f in self.scope_stations().getFeatures()}, {"S1", "S3"})
        self.assertEqual(self.stations.featureCount(), 4)
        self.assertEqual(self.stations.subsetString(), "")
        self.assertEqual(len(self.neighborhood_layers()), 1)
        self.assertEqual(self.layout().itemById("manual_note").text(), "Opmaak vóór clustering bewaren")
        self.assertAlmostEqual(self.layout().itemById("scopekaart").mapRotation(), 17.5)
        self.assertEqual(self.state["plan_gpkg"], str(self.root / "plan.gpkg"))
        self.assertNotEqual(self.state["neighborhood_uri"].split("|")[0], self.state["plan_gpkg"])
        self.assertIn("2 stations zichtbaar", page.status.text())

        self.project.clear()
        self.assertTrue(self.project.read(str(self.work)))
        self.host._restore_prepared_state()
        page.refresh()
        self.assertTrue(page.hide_outside.isChecked())
        self.assertEqual(len(self.neighborhood_layers()), 1)
        self.assertEqual({f["Station"] for f in self.scope_stations().getFeatures()}, {"S1", "S3"})
        self.assertEqual(self.layout().itemById("manual_note").text(), "Opmaak vóór clustering bewaren")

    def test_hide_then_show_restores_unlinked_outside_stations(self):
        page = self.open_scope()
        original = {f["Station"] for f in self.scope_stations().getFeatures()}
        self.assertEqual(original, {"S1", "S2", "S3", "S4"})
        page.hide_outside.setChecked(True)
        self.assertTrue(page.apply(), page.status.text())
        self.assertEqual({f["Station"] for f in self.scope_stations().getFeatures()}, {"S1", "S3"})
        page.hide_outside.setChecked(False)
        self.assertTrue(page.apply(), page.status.text())
        self.assertEqual({f["Station"] for f in self.scope_stations().getFeatures()}, original)

    def test_final_project_page_changes_only_presentation_and_can_remove_neighborhood(self):
        page = self.open_scope()
        page.neighborhood.setCurrentIndex(page.neighborhood.findData("layer:" + self.neighborhood.id()))
        self.assertTrue(page.apply(), page.status.text())
        source_hash = hashlib.sha256(self.work.read_bytes()).hexdigest()
        result_dir = self.root / "result"
        result_dir.mkdir()
        result_path = result_dir / "result.qgz"
        self.assertTrue(self.project.write(str(result_path)))
        self.assertFalse(self.host._is_precluster_work_project())
        page.refresh()
        page.neighborhood.setCurrentIndex(0)
        page.hide_outside.setChecked(True)
        self.assertTrue(page.apply(), page.status.text())
        self.assertEqual(self.neighborhood_layers(), [])
        self.assertEqual(hashlib.sha256(self.work.read_bytes()).hexdigest(), source_hash)
        self.assertTrue((result_dir / "scope.qpt").is_file())
        self.project.clear()
        self.assertTrue(self.project.read(str(result_path)))
        page.refresh()
        self.assertEqual(page.neighborhood.currentData(), "")
        page.hide_outside.setChecked(False)
        self.assertTrue(page.apply(), page.status.text())
        self.assertEqual({f["Station"] for f in self.scope_stations().getFeatures()}, {"S1", "S2", "S3", "S4"})
        live_points = next(layer for layer in self.project.mapLayers().values()
                           if layer.source() == f"{self.root / 'points.gpkg'}|layername=points")
        context = self.runner._save_scope_presentation(self.state, live_points)
        self.assertEqual(context["neighborhood_uri"], "")
        self.assertFalse(context["hide_stations_outside_scope"])


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ScopeControls))
    os._exit(0 if result.wasSuccessful() else 1)
