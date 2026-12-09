"""Native settings saves must preserve a usable previous project on failure."""
import copy
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from qgis.PyQt import sip
from qgis.core import QgsProject, QgsVectorFileWriter
from ls_netontwerp_wizard import clustering_options
from ls_netontwerp_wizard.clustering_options import save_options
from ls_netontwerp_wizard.test_plan_snapshot_reuse import APP, PlanSnapshotTests
from ls_netontwerp_wizard.workflow import WorkflowRunner


class OptionsRecoveryTests(unittest.TestCase):
    setUp = PlanSnapshotTests.setUp
    tearDown = PlanSnapshotTests.tearDown
    save = PlanSnapshotTests.save
    saved_layer = PlanSnapshotTests.saved_layer

    def snapshot(self):
        files = [self.root / "ls_netontwerp_workflow.json", self.root / "work.qgz",
                 self.root / "work.qgz~", self.root / "points.gpkg"]
        files.extend(self.root.glob("02_plangebied_*.gpkg"))
        return {
            "files": {str(path): path.read_bytes() if path.exists() else None for path in files},
            "layers": [node.layerId() for node in self.project.layerTreeRoot().findLayers()],
            "properties": {layer.id(): {
                key: (key in layer.customPropertyKeys(), layer.customProperty(key))
                for key in ("LSNetontwerp/plan_layer", "LSNetontwerp/workflow_layer")}
                for layer in self.project.mapLayers().values()},
            "entries": {key: self.project.readEntry("LSNetontwerp", key)
                        for key in ("state_file", "fase", "station_rules")},
            "dirty": self.project.isDirty(),
            "title": self.project.title(),
            "state": copy.deepcopy(self.state),
        }

    def assert_preserved(self, before):
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(list(self.root.glob(".ls_settings_backup_*")))
        self.assertFalse(list(self.root.glob(".ls_netontwerp_workflow_*.tmp")))

    def change_plan(self):
        feature = next(self.plan.getFeatures())
        self.assertTrue(self.plan.dataProvider().changeAttributeValues({feature.id(): {0: "changed"}}))

    def test_json_replace_failure_preserves_pending_edits_and_retry(self):
        old_plan = self.save()
        self.change_plan()
        self.project.setTitle("Nog niet opgeslagen titel")
        self.assertTrue(self.points.startEditing())
        point = next(self.points.getFeatures())
        self.assertTrue(self.points.changeAttributeValue(
            point.id(), self.points.fields().lookupField("stroom"), "42"))
        self.points.selectByIds([point.id()])
        self.project.setDirty(True)
        before = self.snapshot()
        replace = os.replace

        def fail_json(source, target):
            if Path(source).name.startswith(".ls_netontwerp_workflow_"):
                raise PermissionError("JSON is vergrendeld")
            return replace(source, target)

        with patch.object(clustering_options.os, "replace", side_effect=fail_json):
            with self.assertRaisesRegex(RuntimeError, "vorige instellingen.*behouden"):
                self.save()
        self.assert_preserved(before)
        self.assertTrue(self.points.isEditable())
        self.assertEqual(self.points.selectedFeatureIds(), [point.id()])
        self.assertEqual(next(self.points.getFeatures())["stroom"], "42")
        self.points.rollBack()
        fresh = self.save()
        self.assertNotEqual(fresh, old_plan)
        self.assertTrue(old_plan.exists())
        self.assertEqual(json.loads(Path(self.state["state_file"]).read_text())["plan_gpkg"], str(fresh))

    def test_project_failure_restores_even_a_partly_replaced_qgz(self):
        self.save()
        self.change_plan()
        before = self.snapshot()

        def fail_project():
            Path(self.project.fileName()).write_bytes(b"incomplete project")
            Path(self.project.fileName() + "~").write_bytes(b"incomplete backup")
            return False

        with patch.object(self.project, "write", side_effect=fail_project):
            with self.assertRaisesRegex(RuntimeError, "vorige instellingen.*behouden"):
                self.save()
        self.assert_preserved(before)
        fresh = self.save()
        project_file = self.project.fileName()
        self.project.clear()
        self.assertTrue(self.project.read(project_file))
        loaded = WorkflowRunner._project_layer_by_source(WorkflowRunner._layer(fresh, "plangebied"))
        self.assertIsNotNone(loaded)
        self.assertTrue(loaded.customProperty("LSNetontwerp/plan_layer"))

    def test_clearing_or_reusing_scope_cannot_publish_failed_settings(self):
        original = self.save()
        active = WorkflowRunner._project_layer_by_source(WorkflowRunner._layer(original, "plangebied"))
        for plan in (None, active):
            with self.subTest(clear=plan is None):
                values = dict(self.state["values"], max_route=950)
                before = self.snapshot()
                with patch.object(self.project, "write", return_value=False):
                    with self.assertRaisesRegex(RuntimeError, "niet opgeslagen"):
                        save_options(self.state, values, plan)
                self.assert_preserved(before)
        self.assertEqual(self.save(active), original)

    def test_first_failed_save_leaves_no_half_created_project_or_scope(self):
        before = self.snapshot()
        with patch.object(self.project, "write", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "niet opgeslagen"):
                self.save()
        self.assert_preserved(before)
        self.assertTrue(self.save().is_file())

    def test_partial_scope_export_is_removed_without_touching_existing_sources(self):
        self.save()
        self.change_plan()
        before = self.snapshot()

        def fail_export(layer, destination, context, options):
            Path(destination).write_bytes(b"incomplete GeoPackage")
            Path(destination + "-journal").write_bytes(b"journal")
            return (QgsVectorFileWriter.ErrCreateDataSource, "schijf vol", "", "")

        with patch.object(QgsVectorFileWriter, "writeAsVectorFormatV3", side_effect=fail_export):
            with self.assertRaisesRegex(RuntimeError, "schijf vol"):
                self.save()
        self.assert_preserved(before)
        self.assertFalse(list(self.root.glob("*-journal")))

    def test_failure_before_layer_registration_closes_new_provider(self):
        self.save()
        self.change_plan()
        before = self.snapshot()
        layers = []

        def fail_style(layer):
            layers.append(layer)
            raise RuntimeError("Opmaakfout vóór laagregistratie")

        with patch.object(WorkflowRunner, "_style_plan_area", side_effect=fail_style):
            with self.assertRaisesRegex(RuntimeError, "Opmaakfout"):
                self.save()
        self.assertEqual(len(layers), 1)
        self.assertTrue(sip.isdeleted(layers[0]))
        self.assert_preserved(before)

    def test_failed_rollback_names_and_keeps_recovery_copy(self):
        self.save()
        self.change_plan()
        original = Path(self.state["state_file"]).read_bytes()
        replace = os.replace

        def fail_restore(source, target):
            if (Path(source).name.startswith(".ls_settings_backup_") and
                    Path(target).name == "ls_netontwerp_workflow.json"):
                raise PermissionError("herstelbestand is vergrendeld")
            return replace(source, target)

        with patch.object(self.project, "write", return_value=False), \
                patch.object(clustering_options.os, "replace", side_effect=fail_restore):
            with self.assertRaisesRegex(RuntimeError, "niet volledig.*Herstelkopieën") as caught:
                self.save()
        copies = list(self.root.glob(".ls_settings_backup_*.json"))
        self.assertEqual(len(copies), 1)
        self.assertEqual(copies[0].read_bytes(), original)
        self.assertIn(str(copies[0]), str(caught.exception))
        self.assertTrue(self.project.isDirty())

    def test_one_failed_property_restore_does_not_skip_other_recovery(self):
        original = self.save()
        self.change_plan()
        active = WorkflowRunner._project_layer_by_source(WorkflowRunner._layer(original, "plangebied"))
        before = self.snapshot()
        set_property = active.setCustomProperty

        def fail_plan_flag(key, value):
            if key == "LSNetontwerp/plan_layer" and value is True:
                raise RuntimeError("planvlag kan niet worden hersteld")
            return set_property(key, value)

        with patch.object(active, "setCustomProperty", side_effect=fail_plan_flag), \
                patch.object(self.project, "write", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "niet volledig.*planvlag"):
                self.save()
        after = self.snapshot()
        self.assertEqual(after["files"], before["files"])
        self.assertEqual(after["entries"], before["entries"])
        self.assertEqual(after["layers"], before["layers"])
        self.assertTrue(self.project.isDirty())

    def test_failed_layer_removal_keeps_its_live_provider_and_file(self):
        self.save()
        self.change_plan()
        before = self.snapshot()
        with patch.object(self.project, "removeMapLayer", side_effect=RuntimeError("laag is bezet")), \
                patch.object(self.project, "write", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "niet volledig.*laag is bezet"):
                self.save()
        added = set(self.project.mapLayers()) - set(before["properties"])
        self.assertEqual(len(added), 1)
        layer = self.project.mapLayer(added.pop())
        self.assertFalse(sip.isdeleted(layer))
        self.assertTrue(layer.isValid())
        self.assertTrue(Path(layer.source().split("|", 1)[0]).is_file())
        self.assertGreater(layer.featureCount(), 0)
        self.assertEqual((self.root / "ls_netontwerp_workflow.json").read_bytes(),
                         before["files"][str(self.root / "ls_netontwerp_workflow.json")])
        self.assertTrue(self.project.isDirty())


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(OptionsRecoveryTests))
    QgsProject.instance().clear()
    os._exit(0 if result.wasSuccessful() else 1)
