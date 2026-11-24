"""Native regressions for station undo, direct Processing and project recovery."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qgis.PyQt.QtCore import QVariant
from qgis.core import (QgsApplication, QgsFeature, QgsField, QgsGeometry,
                       QgsLayoutItemLabel, QgsPrintLayout, QgsReadWriteContext,
                       QgsProcessingContext, QgsProcessingException,
                       QgsProcessingFeedback, QgsProject, QgsVectorFileWriter,
                       QgsVectorLayer)

from ls_netontwerp_wizard.algorithms.laagspanning_clustering_tool import LaagspanningClusteringAlgorithm
from ls_netontwerp_wizard.batch_editing import save_station_rules
from ls_netontwerp_wizard.workflow import WorkflowRunner


class StopBeforeCalculation(Exception):
    pass


def layer(kind, fields, records):
    result = QgsVectorLayer(kind + "?crs=EPSG:28992", kind, "memory")
    provider = result.dataProvider()
    provider.addAttributes([QgsField(name, value_type) for name, value_type in fields])
    result.updateFields()
    for attributes, wkt in records:
        feature = QgsFeature(result.fields())
        feature.setAttributes(attributes)
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        assert provider.addFeatures([feature])[0]
    result.updateExtents()
    return result


class WorkflowRegressions(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(
            prefix="workflow_regression_", dir=Path(__file__).resolve().parent.parent,
            ignore_cleanup_errors=True)
        self.root = Path(self.directory.name)
        self.project = QgsProject.instance()
        self.project.clear()
        self.project.setFileName(str(self.root / "work.qgz"))
        self.old_rules = {"S1": {"type": "Bestaand", "status": "Te verwijderen",
                                  "kva": 630., "x": 0., "y": 0.}}

    def tearDown(self):
        self.project.clear()
        self.directory.cleanup()

    def state(self):
        return {"values": {"open_project": False}, "result_dir": str(self.root),
                "clustering_dir": str(self.root), "status": "ontwerpstroom_controleren",
                "station_rules": dict(self.old_rules)}

    def synchronize_rules(self, state):
        runner = WorkflowRunner(state["values"], lambda *_: None)
        # Stop at the calculation boundary: real rule synchronization runs,
        # but this regression needs no solver, cable graph or source import.
        with patch.object(runner, "_configure_cpu_threads", side_effect=StopBeforeCalculation):
            with self.assertRaises(StopBeforeCalculation):
                runner.cluster(state)

    def test_undo_last_station_rule_stays_undone_on_recluster(self):
        state = self.state()
        WorkflowRunner._write_state(state)
        save_station_rules({})
        # The open dialog still owns its previous in-memory state dictionary.
        self.assertTrue(state["station_rules"])
        self.synchronize_rules(state)
        self.assertEqual(state["station_rules"], {})
        self.assertEqual(json.loads(self.project.readEntry("LSNetontwerp", "station_rules")[0]), {})

    def test_headless_resume_keeps_rules_from_supplied_state(self):
        state = self.state()
        self.synchronize_rules(state)
        self.assertEqual(state["station_rules"], self.old_rules)

    def test_recovery_checks_missing_maps_without_original_source_state(self):
        state = self.state()
        (self.root / "clustering_ontwerp.gpkg").write_bytes(b"existing calculation")
        (self.root / "cluster_overzicht.csv").write_text("Cluster;Belast_A\nS1;10\n")
        algorithm = LaagspanningClusteringAlgorithm()
        calls = []
        def worker(_runner, _output, _gpkg, _feedback, repair_maps=False):
            calls.append(repair_maps)
            return self.root / "clustering_ontwerp.qgz", self.root / "clustering_overzicht.qpt"
        runner = WorkflowRunner(state["values"], lambda *_: None)
        with patch.object(runner, "_algorithm", return_value=algorithm), \
                patch.object(algorithm, "_create_qgis_project_with_retries", side_effect=worker), \
                patch.object(algorithm, "_project_artifacts_valid", return_value=True):
            runner.recover_project(state)
        self.assertEqual(calls, [True])
        self.assertEqual(state["status"], "presentatie_onvolledig")
        self.assertIn("clustering_overzicht.png", state["warnings"][0])
        self.assertIn("clustering_overzicht.pdf", state["warnings"][0])

    def original_presentation(self):
        source = layer("Point", [("Station", QVariant.String)], [(["S1"], "POINT(0 0)")])
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", "stations_ontwerp"
        gpkg = self.root / "clustering_ontwerp.gpkg"
        error = QgsVectorFileWriter.writeAsVectorFormatV3(source, str(gpkg), self.project.transformContext(), options)
        self.assertEqual(error[0], QgsVectorFileWriter.NoError, error)
        saved = QgsVectorLayer(f"{gpkg}|layername=stations_ontwerp", "Stations", "ogr")
        self.project.addMapLayer(saved)
        for name, filename in (("Scope", "scope.qpt"), ("Clustering overzicht", "clustering_overzicht.qpt")):
            layout = QgsPrintLayout(self.project)
            layout.initializeDefaults()
            layout.setName(name)
            label = QgsLayoutItemLabel(layout)
            label.setId("user_note")
            label.setText("Eigen opgeslagen aantekening " + name)
            layout.addLayoutItem(label)
            self.project.layoutManager().addLayout(layout)
            self.assertTrue(layout.saveAsTemplate(str(self.root / filename), QgsReadWriteContext()))
        self.assertTrue(self.project.write(str(self.root / "clustering_ontwerp.qgz")))
        (self.root / "cluster_overzicht.csv").write_text("Cluster;Belast_A\nS1;10\n")
        self.assertTrue(LaagspanningClusteringAlgorithm._project_artifacts_valid(
            self.root / "clustering_ontwerp.qgz", self.root / "clustering_overzicht.qpt"))
        return {name: (self.root / name).read_bytes() for name in (
            "clustering_ontwerp.gpkg", "clustering_ontwerp.qgz", "clustering_overzicht.qpt", "scope.qpt")}

    def test_failed_recovery_preserves_existing_project_and_templates(self):
        before = self.original_presentation()
        state = self.state()
        state["status"] = "presentatie_onvolledig"
        runner = WorkflowRunner(state["values"], lambda *_: None)
        algorithm = LaagspanningClusteringAlgorithm()
        def worker(*_args):
            for name in ("clustering_ontwerp.qgz", "clustering_overzicht.qpt", "scope.qpt"):
                (self.root / name).unlink()
            (self.root / "clustering_ontwerp.qgz").write_bytes(b"partial worker output")
            (self.root / "clustering_overzicht.png").write_bytes(b"partial map")
            raise RuntimeError("injected worker crash")
        with patch.object(runner, "_algorithm", return_value=algorithm), \
                patch.object(algorithm, "_create_qgis_project_with_retries", side_effect=worker):
            with self.assertRaisesRegex(RuntimeError, "injected worker crash"):
                runner.recover_project(state)
        self.assertEqual(state["status"], "presentatie_onvolledig")
        for name, contents in before.items():
            self.assertEqual((self.root / name).read_bytes(), contents, name)
        self.assertFalse((self.root / "clustering_overzicht.png").exists())
        reopened = QgsProject()
        self.assertTrue(reopened.read(str(self.root / "clustering_ontwerp.qgz")))
        self.assertTrue(all(item.isValid() for item in reopened.mapLayers().values()))
        self.assertEqual(reopened.layoutManager().layoutByName("Scope").itemById("user_note").text(),
                         "Eigen opgeslagen aantekening Scope")
        reopened.clear()

    def test_invalid_recovered_project_is_not_accepted(self):
        before = self.original_presentation()
        state = self.state()
        state["status"] = "presentatie_onvolledig"
        runner = WorkflowRunner(state["values"], lambda *_: None)
        algorithm = LaagspanningClusteringAlgorithm()
        def worker(*_args):
            (self.root / "clustering_ontwerp.qgz").write_bytes(b"invalid project")
            return self.root / "clustering_ontwerp.qgz", self.root / "clustering_overzicht.qpt"
        with patch.object(runner, "_algorithm", return_value=algorithm), \
                patch.object(algorithm, "_create_qgis_project_with_retries", side_effect=worker):
            with self.assertRaisesRegex(QgsProcessingException, "ongeldig"):
                runner.recover_project(state)
        self.assertEqual(state["status"], "presentatie_onvolledig")
        for name, contents in before.items():
            self.assertEqual((self.root / name).read_bytes(), contents, name)

    def test_direct_processing_respects_retirement_without_radius_for_old_station(self):
        current_fields = ["Hoogste Trafo", "Ontwerpstroom", "Opwek ontwerpstroom",
                          "Ontwerpstroom kabel", "Kabel opwek ontwerpstroom"]
        points = layer("Point", [(name, QVariant.Double) for name in current_fields]
                       + [("Station", QVariant.String)],
                       [([10., 10., 0., 10., 0., "S1"], "POINT(10 0)")])
        cables = layer("LineString", [("Function", QVariant.String)],
                       [(["LS"], "LINESTRING(0 0,20 0)")])
        stations = layer("Point", [("Station", QVariant.String), ("KVA", QVariant.Double)],
                         [(["S1", 630.], "POINT(0 0)"), (["S2", 630.], "POINT(20 0)")])
        rules = {**self.old_rules,
                 "N_old": {"type": "Nieuw", "status": "Vervallen", "kva": 630.,
                            "x": 100., "y": 0., "radius": 20.},
                 "N_keep": {"type": "Nieuw", "protected": True, "kva": 630.,
                             "x": 200., "y": 0.}}
        save_station_rules(rules)
        algorithm = LaagspanningClusteringAlgorithm()
        algorithm.initAlgorithm()
        captured = {}
        def main():
            exported = QgsVectorLayer(str(engine.STATIONS_PATH), "exported", "ogr")
            captured["stations"] = {str(f["Stationsnaa"]) for f in exported.getFeatures()}
            captured["retired"] = engine.RETIRED_STATION_NAMES
            captured["excluded_areas"] = engine.EXCLUDED_STATION_AREAS
            captured["pinned"] = engine.PINNED_NEW_STATIONS
            # Supply valid design tables so the real wrapper continues
            # through inventory snapshots, validation and project fallback.
            # Numerical station allocation is covered by the engine tests.
            engine.OUT.mkdir()
            gpkg = engine.OUT / "clustering_ontwerp.gpkg"
            area = layer("Polygon", [], [([], "POLYGON((0 -1,20 -1,20 1,0 1,0 -1))")])
            for table, output in (("aansluitingen_geclusterd", points),
                                  ("stations_ontwerp", exported),
                                  ("clustergebieden", area),
                                  ("cluster_kabelroutes", cables),
                                  ("sleuven_genood", cables)):
                options = QgsVectorFileWriter.SaveVectorOptions()
                options.driverName = "GPKG"
                options.layerName = table
                options.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteLayer
                                                if gpkg.exists() else QgsVectorFileWriter.CreateOrOverwriteFile)
                error = QgsVectorFileWriter.writeAsVectorFormatV3(output, str(gpkg), self.project.transformContext(), options)
                self.assertEqual(error[0], QgsVectorFileWriter.NoError, error)
            (engine.OUT / "cluster_overzicht.csv").write_text("Cluster;Belast_A\nS2;10\n")
            (engine.OUT / "LEESMIJ.md").write_text("Synthetic calculation for native wrapper regression.\n")
        engine = SimpleNamespace(main=main)
        parameters = {"AANSLUITINGEN": points, "KABELS": cables, "STATIONS": stations,
                      "ONTWERPSTROOM_VELD": "Hoogste Trafo", "STATION_NAAM_VELD": "Station",
                      "STATION_CAPACITEIT_VELD": "KVA", "AUTOMATISCH_AANTAL": True,
                      "BEHOUD_BESTAANDE_RICHTINGEN": True, "REKEN_THREADS": 1,
                      "UITVOERMAP": str(self.root / "processing")}
        with patch.object(algorithm, "_load_engine", return_value=engine), \
                patch.object(algorithm, "_create_qgis_project_with_retries", side_effect=RuntimeError("layout failure")):
            result = algorithm.processAlgorithm(parameters, QgsProcessingContext(), QgsProcessingFeedback())
        self.assertEqual(captured["stations"], {"S2"})
        self.assertEqual(captured["retired"], {"S1", "N_old"})
        self.assertEqual(captured["excluded_areas"], [rules["N_old"]])
        self.assertEqual([item["name"] for item in captured["pinned"]], ["N_keep"])
        self.assertEqual({str(f["Station"]) for f in stations.getFeatures()}, {"S1", "S2"})
        scope_source = QgsVectorLayer(str(self.root / "processing" / "scope_stations_bron.gpkg"), "scope inventory", "ogr")
        self.assertTrue(scope_source.isValid())
        self.assertEqual({str(f["Stationsnaa"]) for f in scope_source.getFeatures()}, {"S1", "S2"})
        self.assertFalse(result["PRESENTATION_COMPLETE"])
        self.assertTrue(Path(result["QGIS_PROJECT"]).is_file())


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(WorkflowRegressions))
    print("WORKFLOW_REGRESSIONS_OK" if result.wasSuccessful() else "WORKFLOW_REGRESSIONS_FAILED", flush=True)
    os._exit(0 if result.wasSuccessful() else 1)
