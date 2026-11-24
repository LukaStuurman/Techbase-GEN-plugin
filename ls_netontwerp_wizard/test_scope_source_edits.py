"""Keep the work Scope in sync with saved source edits and LOVION undo."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.core import QgsApplication, QgsCoordinateReferenceSystem, QgsField, QgsPointXY, QgsProject

from ls_netontwerp_wizard.test_scope_workflow import persist


class ScopeSourceEdits(unittest.TestCase):
    def setUp(self):
        from ls_netontwerp_wizard.connection_sources import CURRENT_FIELDS
        from ls_netontwerp_wizard.dashboard_warning_dialog import LSNetontwerpDashboardDialog
        from ls_netontwerp_wizard.workflow import WorkflowRunner

        self.directory = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.directory.name)
        self.project = QgsProject.instance()
        self.project.clear()
        self.project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        self.work = self.root / "work.qgz"
        self.project.setFileName(str(self.work))
        self.points = persist(self.project, self.root / "points.gpkg", "points", [
            QgsField("Master Asset ID", QVariant.String), QgsField("Station", QVariant.String),
            *[QgsField(name, QVariant.Double) for name in CURRENT_FIELDS],
        ], [(155000, 463000, ["asset-1", "S1", 8.7, 8.7, 0., 0., 8.7, 8.7])])
        self.points.setCustomProperty("LSNetontwerp/review_current_layer", True)
        persist(self.project, self.root / "import.gpkg", "stations",
                [QgsField("Station", QVariant.String)],
                [(155000, 463010, ["S1"]), (155020, 463010, ["S2"])])
        self.host = LSNetontwerpDashboardDialog(None)
        values = self.host.values()
        values.update(layer_stations="stations", field_station_name="Station",
                      field_design_current="Hoogste Trafo", only_plan=False)
        state = {"result_dir": str(self.root), "work_project": str(self.work),
                 "points_gpkg": str(self.root / "points.gpkg"), "points_layer": "points",
                 "import_gpkg": str(self.root / "import.gpkg"),
                 "status": "ontwerpstroom_controleren", "values": values}
        self.host.prepared_state = state
        self.warning = patch.object(QMessageBox, "warning", side_effect=AssertionError("Unexpected Scope warning"))
        self.warning.start()
        self.assertTrue(WorkflowRunner.refresh_work_scope(state))
        self.scope = self.project.layoutManager().layoutByName("Scope")

    def tearDown(self):
        self.warning.stop()
        self.host.close()
        self.host.deleteLater()
        self.project.clear()
        self.directory.cleanup()

    def snapshot(self):
        return next(layer for layer in self.scope.itemById("scopekaart").layers()
                    if layer.customProperty("LSNetontwerp/scope_role", "") == "connections")

    def assert_one_scope(self):
        self.assertEqual(self.project.layoutManager().layoutByName("Scope"), self.scope)
        self.assertEqual(sum(bool(layer.customProperty("LSNetontwerp/scope_snapshot", False))
                             for layer in self.project.mapLayers().values()), 2)

    def edit_current(self):
        fid = next(self.points.getFeatures()).id()
        return self.host.zero_current_page.apply_values_to_layer(
            self.points, [fid], "Zakelijk",
            {"consumption_trafo": 42., "consumption_cable": 20.,
             "generation_trafo": 0., "generation_cable": 0.}, manual_override=True)

    def test_current_edit_updates_scope(self):
        self.assertEqual(self.edit_current(), 1)
        self.assertEqual(next(self.points.getFeatures())["Hoogste Trafo"], 42.)
        self.assertEqual(next(self.snapshot().getFeatures())["Ontwerp_A"], 42.)
        self.assert_one_scope()

    def test_manual_newbuild_and_undo_update_scope(self):
        page = self.host.connection_sources_page
        page.refresh()
        page._manual_target, page._manual_target_crs = self.points.id(), self.points.crs()
        page._manual_points = [QgsPointXY(155010, 463000)]
        page.manual_current_mode.setCurrentIndex(page.manual_current_mode.findData("manual"))
        for spin, value in zip(page.manual_build_currents, [12., 10., 0., 0.]):
            spin.setValue(value)
        page.add_manual_points()
        self.assertEqual(self.points.featureCount(), 2, page.status.text())
        self.assertEqual(self.snapshot().featureCount(), 2)
        self.assertEqual(sorted(f["Ontwerp_A"] for f in self.snapshot().getFeatures()), [8.7, 12.])
        page.undo_manual_addition()
        self.assertEqual(self.points.featureCount(), 1, page.status.text())
        self.assertEqual(self.snapshot().featureCount(), 1)
        self.assert_one_scope()

    def test_bag_addition_updates_scope(self):
        bag = persist(self.project, self.root / "bag.gpkg", "bag",
                      [QgsField(name, QVariant.String) for name in ("identificatie", "huisnummer", "gebruiksdoel")],
                      [(155015, 463000, ["0000010000000001", "12", "woonfunctie"])])
        bag.selectAll()
        page = self.host.connection_sources_page
        page.refresh()
        page.source_combo.setCurrentIndex(page.source_combo.findData(bag.id()))
        page.manual.setChecked(True)
        for spin, value in zip(page.currents, [15., 10., 0., 0.]):
            spin.setValue(value)
        page.add_objects()
        self.assertEqual(self.points.featureCount(), 2, page.status.text())
        self.assertEqual(self.snapshot().featureCount(), 2)
        self.assert_one_scope()

    def apply_lovion_report(self, panel):
        session = panel.session()
        session.add(["S2"])
        report = self.root / "lovion.json"
        report.write_text(json.dumps({"RequestedStations": ["S2"], "ImportedRows": 1,
            "Records": [{"Station": "S2", "ImportedCount": 1, "ExpectedCount": 1,
                         "Outcome": "imported", "Status": "in bedrijf", "Transformer": 1,
                         "TransformerCount": 1}]}), encoding="utf-8")
        report.with_suffix(".csv").write_text("SourceFile,Master Asset ID\nS2,asset-1\n", encoding="utf-8")
        session.apply_report(report, ["S2"])
        # The real completion callback is exercised; no Windows input or login.
        panel.on_completed("Gecontroleerd rapport toegepast")
        self.assertEqual(next(self.points.getFeatures())["Station"], "S2")
        self.assertEqual(next(self.snapshot().getFeatures())["Station"], "S2")

    def test_lovion_completion_remove_and_reset_update_scope(self):
        page = self.host.station_link_page
        page.refresh()
        panel = page.lovion_panel
        self.apply_lovion_report(panel)
        panel.table.selectRow(0)
        panel.remove()
        self.assertEqual(next(self.snapshot().getFeatures())["Station"], "S1")
        self.apply_lovion_report(panel)
        panel.reset()
        self.assertEqual(next(self.snapshot().getFeatures())["Station"], "S1")
        self.assert_one_scope()

    def test_edit_does_not_refresh_scope_in_another_project(self):
        self.project.setFileName(str(self.root / "completed_design.qgz"))
        self.assertEqual(self.edit_current(), 1)
        self.assertEqual(next(self.snapshot().getFeatures())["Ontwerp_A"], 8.7)
        self.assert_one_scope()


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ScopeSourceEdits))
    if result.wasSuccessful():
        print("SCOPE_SOURCE_EDITS_OK (currents, manual/BAG newbuild, LOVION completion/remove/reset, frozen result guard)", flush=True)
    os._exit(0 if result.wasSuccessful() else 1)
