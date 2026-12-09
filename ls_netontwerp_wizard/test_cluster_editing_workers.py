"""Native QGIS worker, explicit-exception and transaction regressions."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

PLUGIN = Path(__file__).resolve().parent
sys.path.insert(0, str(PLUGIN.parent))
sys.path.insert(0, str(PLUGIN / "algorithms/laagspanning_clustering_lib"))

from qgis.core import (QgsApplication, QgsProcessingContext, QgsProcessingException,
                       QgsProcessingFeedback, QgsProject, QgsVectorLayer)

APP = QgsApplication([], False)
APP.initQgis()

from ls_netontwerp_wizard.test_cluster_management import fixture_frames
from ls_netontwerp_wizard.algorithms.handmatige_cluster_correctie_tool import HandmatigeClusterCorrectieAlgorithm
from ls_netontwerp_wizard.batch_editing import ClusterBatchError, apply_snapshot, run_batch
from ls_netontwerp_wizard.cluster_management import fingerprint, layer_source
from ls_netontwerp_wizard.cluster_editing_feedback import (
    load_project_diagnostics, parse_diagnostics, read_project_diagnostics_state,
)
from ls_netontwerp_wizard.dashboard_warning_dialog import LSNetontwerpDashboardDialog


class WorkerEditing(unittest.TestCase):
    def setUp(self):
        QgsProject.instance().clear()
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.folder = Path(self.temp.name)
        self.layers = {}
        self.dialog = None
        self.operation = {"kind": "retire", "source": "A", "target": "B"}

    def tearDown(self):
        if self.dialog is not None:
            self.dialog.close()
            self.dialog.deleteLater()
        QgsProject.instance().clear()
        self.layers.clear()
        self.temp.cleanup()

    def load(self, *, low_capacity=False, disconnected=False, sequence_fields=True):
        frames = fixture_frames()
        if low_capacity:
            frames["stations"].loc[frames["stations"].Cluster == "B", "KVA"] = 10.0
        if disconnected:
            frames["cables"] = frames["cables"].drop(index=3)
        if not sequence_fields:
            for name in ("stations", "areas", "routes"):
                frames[name] = frames[name].drop(columns="Volgnummer")
        tables = {"connections": "aansluitingen_geclusterd", "stations": "stations_ontwerp",
                  "areas": "clustergebieden", "routes": "cluster_kabelroutes", "cables": "sleuven_genood"}
        names = {"connections": "Aansluitingen geclusterd", "stations": "Stations ontwerp",
                 "areas": "Clustergebieden", "routes": "Kabelroutes per cluster", "cables": "Sleuven geknipt/genood"}
        self.source = self.folder / "clustering_ontwerp.gpkg"
        for key, table in tables.items():
            frames[key].drop(columns="__src_fid").to_file(self.source, layer=table, driver="GPKG")
        for key, table in tables.items():
            layer = QgsVectorLayer(f"{self.source}|layername={table}", names[key], "ogr")
            self.assertTrue(layer.isValid())
            QgsProject.instance().addMapLayer(layer)
            self.layers[key] = layer
        self.layers["plan"] = None
        return fingerprint(self.layers)

    def batch(self, *, preview=True, maximum_route=850, checks=None):
        return run_batch(self.layers, [self.operation], self.folder / "correcties", maximum_route,
                         preview, QgsProcessingFeedback(), override_checks=checks)

    def manual(self, *, checks=(), maximum_route=850):
        algorithm = HandmatigeClusterCorrectieAlgorithm()
        algorithm.initAlgorithm()
        self.assertTrue(algorithm.parameterDefinition("SLEUVEN_AUTOMATISCH_AANPASSEN").defaultValue())
        self.layers["connections"].selectByIds([1])
        self.layers["stations"].selectByIds([2])
        context = QgsProcessingContext()
        context.setProject(QgsProject.instance())
        return algorithm.processAlgorithm({
            "AANSLUITINGEN": self.layers["connections"], "STATIONS": self.layers["stations"],
            "GEBIEDEN": self.layers["areas"], "KABELROUTES": self.layers["routes"], "SLEUVEN": self.layers["cables"],
            "HELE_BRONCLUSTER_VERWIJDEREN": True, "MAX_ROUTE_M": maximum_route,
            "REGELUITZONDERINGEN": json.dumps(list(checks)), "BACKUPMAP": str(self.folder / "handmatig"),
        }, context, QgsProcessingFeedback())

    def test_batch_diagnostics_and_only_reviewed_rules(self):
        before = self.load(low_capacity=True)
        with self.assertRaises(ClusterBatchError) as caught:
            self.batch()
        issue = caught.exception.diagnostics["issues"][0]
        self.assertEqual(issue["override_check"], "station_capacity")
        self.assertTrue(issue["can_override"])
        self.assertIn(1, issue["connection_ids"])
        self.assertTrue(issue["geometry_wkt"])
        self.assertTrue(Path(caught.exception.log_path).exists())
        self.assertEqual(fingerprint(self.layers), before)
        with self.assertRaises(ClusterBatchError) as caught:
            self.batch(maximum_route=15, checks={"station_capacity"})
        self.assertIn("max_route", {item.get("override_check") for item in caught.exception.diagnostics["issues"]})
        self.assertEqual(fingerprint(self.layers), before)
        summary, _, _ = self.batch(maximum_route=15, checks={"station_capacity", "max_route"})
        self.assertEqual(set(summary["applied_overrides"]), {"station_capacity", "max_route"})
        self.assertTrue(summary["auto_reroute"])
        self.assertGreater(summary["routing_attempts"], 0)
        self.assertFalse(summary["used_forced_direct_routes"])
        self.assertEqual(fingerprint(self.layers), before)

    def test_manual_worker_error_survives_processing_serialization(self):
        before = self.load(low_capacity=True)
        with self.assertRaises(QgsProcessingException) as caught:
            self.manual()
        diagnostics = parse_diagnostics(str(caught.exception))
        self.assertEqual(diagnostics["issues"][0]["override_check"], "station_capacity")
        self.assertEqual(fingerprint(self.layers), before)
        result = self.manual(checks={"station_capacity"})
        self.assertEqual(parse_diagnostics(result)["applied_overrides"], ["station_capacity"])
        self.assertGreater(result["AANGEPASTE_ROUTES_AANTAL"], 0)
        self.assertTrue(Path(result["SAMENVATTING_JSON"]).exists())
        self.assertEqual(self.layers["stations"].featureCount(), 2)

    def test_disconnected_network_is_never_overridden(self):
        before = self.load(disconnected=True)
        with self.assertRaises(ClusterBatchError) as caught:
            self.batch(checks={"station_capacity", "max_route", "shared_routes", "cluster_exclaves"})
        hard = [item for item in caught.exception.diagnostics["issues"] if item["code"] == "network_disconnected"]
        self.assertTrue(hard)
        self.assertFalse(hard[0]["can_override"])
        self.assertEqual(fingerprint(self.layers), before)

    def test_ui_preview_apply_reopen_and_undo_preserve_exception_audit(self):
        before = self.load(low_capacity=True)
        project = QgsProject.instance()
        self.assertTrue(project.write(str(self.folder / "project.qgz")))
        self.dialog = LSNetontwerpDashboardDialog(None)
        page = self.dialog.cluster_management_page
        page.refresh()
        self.assertTrue(page.auto_reroute.isChecked())
        page.add_operation(self.operation, "A naar B")
        page.execute(True)
        self.assertTrue(page.edit_feedback.override_checks())
        with patch("ls_netontwerp_wizard.cluster_management.confirm_overrides", return_value=["station_capacity"]):
            page.apply_with_exceptions()
        self.assertIn("bewuste afwijkingen", page.status.text())
        self.assertNotIn("akkoord", page.status.text())
        self.assertIn("nog niet toegepast", page.edit_feedback.heading.text())
        self.assertEqual(fingerprint(self.layers), before)
        self.assertFalse(read_project_diagnostics_state())
        page.execute(False)
        self.assertEqual(page.queue.count(), 0, page.status.text())
        self.assertIn("bewuste afwijkingen", page.status.text())
        self.assertTrue(page.edit_feedback.applied)
        self.assertEqual(load_project_diagnostics(page.layers)["applied_overrides"], ["station_capacity"])
        # A policy-only preview performs no new routing/capacity calculation.
        # It must not hide an earlier explicit deviation or claim an all-clear.
        page.add_operation({"kind": "protect", "station": "B", "protected": True}, "B beschermen")
        page.execute(True)
        self.assertIn("Eerder", page.edit_feedback.heading.text())
        self.assertNotIn("akkoord", page.status.text())
        page.clear_queue()
        project_path = project.fileName()
        project.clear()
        self.layers.clear()
        self.assertTrue(project.read(project_path))
        page.refresh()
        self.assertTrue(page.edit_feedback.applied)
        self.assertIn("bewuste afwijking", page.edit_feedback.heading.text())
        page.undo()
        self.assertEqual(fingerprint(page.layers), before, page.status.text())
        self.assertFalse(read_project_diagnostics_state())

    def test_changed_request_cannot_reuse_failure_confirmation(self):
        before = self.load(low_capacity=True)
        self.dialog = LSNetontwerpDashboardDialog(None)
        page = self.dialog.cluster_management_page
        page.refresh()
        page.add_operation(self.operation, "A naar B")
        page.execute(True)
        page.maximum_route.setValue(20)
        with patch("ls_netontwerp_wizard.cluster_management.confirm_overrides") as confirm:
            page.apply_with_exceptions()
            confirm.assert_not_called()
        self.assertIn("opnieuw", page.status.text())
        self.assertEqual(fingerprint(self.layers), before)

    def test_change_during_confirmation_cannot_reuse_reviewed_exception(self):
        self.load(low_capacity=True)
        self.dialog = LSNetontwerpDashboardDialog(None)
        page = self.dialog.cluster_management_page
        page.refresh()
        page.add_operation(self.operation, "A naar B")
        page.execute(True)
        layer = self.layers["connections"]
        def change_during_confirmation(*_):
            field = layer.fields().lookupField("Ontwerp_A")
            self.assertTrue(layer.dataProvider().changeAttributeValues({1: {field: 11.0}}))
            return ["station_capacity"]
        with patch("ls_netontwerp_wizard.cluster_management.confirm_overrides", side_effect=change_during_confirmation), \
             patch("ls_netontwerp_wizard.cluster_management.run_batch") as calculate:
            page.apply_with_exceptions()
            calculate.assert_not_called()
        self.assertIn("tijdens de bevestiging", page.status.text())
        self.assertFalse(page._reviewed_overrides)
        self.assertEqual(layer.getFeature(1)["Cluster"], "A")
        self.assertEqual(layer.getFeature(1)["Ontwerp_A"], 11.0)

    def test_filtered_result_rejected_before_worker_and_mutation(self):
        self.load()
        def records():
            return {key: [(feature.id(), feature.attributes(), bytes(feature.geometry().asWkb()))
                          for feature in layer.getFeatures()]
                    for key, layer in self.layers.items() if layer is not None}
        before = records()
        self.assertTrue(self.layers["connections"].setSubsetString('"Cluster" = \'B\''))
        with patch("subprocess.Popen", side_effect=AssertionError("Worker must not start")):
            with self.assertRaisesRegex(ValueError, "laagfilter"):
                self.batch(preview=False)
        self.layers["connections"].setSubsetString("")
        self.assertEqual(records(), before)
        # On a case-sensitive filesystem these are independent databases.
        # Treating them as one could write station data into the wrong file.
        alternate = self.source.with_name("Clustering_ontwerp.gpkg")
        if not alternate.exists():
            shutil.copyfile(self.source, alternate)
            self.assertFalse(os.path.samefile(self.source, alternate))
            original_station_layer = self.layers["stations"]
            alternate_layer = QgsVectorLayer(f"{alternate}|layername=stations_ontwerp", "Stations ander bestand", "ogr")
            self.assertTrue(alternate_layer.isValid())
            originals = {path: path.read_bytes() for path in (self.source, alternate)}
            self.layers["stations"] = alternate_layer
            with patch("subprocess.Popen", side_effect=AssertionError("Worker must not start")), \
                 patch("sqlite3.connect", side_effect=AssertionError("Database mutation must not start")):
                with self.assertRaisesRegex(ValueError, "hetzelfde"):
                    self.batch(preview=False)
                with self.assertRaisesRegex(QgsProcessingException, "hetzelfde"):
                    self.manual()
                with self.assertRaisesRegex(ValueError, "hetzelfde"):
                    apply_snapshot(self.layers, self.folder / "never-created.gpkg")
            self.assertNotEqual(layer_source(original_station_layer), layer_source(alternate_layer))
            self.assertNotEqual(fingerprint({"stations": original_station_layer}), fingerprint({"stations": alternate_layer}))
            self.layers["stations"] = original_station_layer
            for path, data in originals.items():
                self.assertEqual(path.read_bytes(), data)

    def test_manual_apply_rolls_back_all_tables_and_optional_schema(self):
        before = self.load(sequence_fields=False)
        with sqlite3.connect(self.source) as database:
            database.execute("CREATE TRIGGER reject_update BEFORE UPDATE ON clustergebieden BEGIN SELECT RAISE(ABORT,'native rollback test'); END")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "native rollback test"):
            self.manual()
        self.assertEqual(fingerprint(self.layers), before)
        with sqlite3.connect(self.source) as database:
            fields = {row[1] for row in database.execute("PRAGMA table_info(stations_ontwerp)")}
        self.assertNotIn("Volgnummer", fields)

    def test_manual_layout_failure_reports_applied_result(self):
        before = self.load()
        with patch.object(HandmatigeClusterCorrectieAlgorithm, "_refresh_project_layout_after_correction",
                          side_effect=RuntimeError("native layout callback failed")):
            result = self.manual()
        self.assertNotEqual(fingerprint(self.layers), before)
        self.assertEqual(self.layers["stations"].featureCount(), 2)
        self.assertIn("toegepast", result["WAARSCHUWINGEN"])
        self.assertTrue(parse_diagnostics(result)["post_commit_warnings"])

    def test_batch_layout_failure_keeps_success_and_exact_undo(self):
        before = self.load(sequence_fields=False)
        self.dialog = LSNetontwerpDashboardDialog(None)
        page = self.dialog.cluster_management_page
        page.refresh()
        page.add_operation(self.operation, "A naar B")
        with patch.object(HandmatigeClusterCorrectieAlgorithm, "_refresh_project_layout_after_correction",
                          side_effect=RuntimeError("native layout callback failed")):
            page.execute(False)
            self.assertEqual(page.queue.count(), 0, page.status.text())
            self.assertEqual(self.layers["stations"].featureCount(), 2)
            self.assertIn("Gereed", page.status.text())
            self.assertIn("layout", page.status.text())
            self.assertTrue(QgsProject.instance().readEntry("LSNetontwerp", "batch_undo", "")[0])
            page.undo()
        self.assertIn("ongedaan gemaakt", page.status.text())
        self.assertIn("layout", page.status.text())
        self.assertEqual(fingerprint(page.layers), before)


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(WorkerEditing))
    if result.wasSuccessful():
        print("CLUSTER_EDITING_WORKERS_TEST_OK", flush=True)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result.wasSuccessful() else 1)
