"""Native QGIS/Qt regressions for failed Scope writes and delayed editor close."""
import hashlib
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import UUID

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QCoreApplication, QEvent
from qgis.PyQt.QtWidgets import QWidget
from qgis.core import QgsApplication, QgsLayoutItemLabel, QgsPrintLayout

from ls_netontwerp_wizard.test_scope_controls_ui import ScopeControls
from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib import scope_layout


class ScopeFailurePaths(unittest.TestCase):
    setUp = ScopeControls.setUp
    settle = staticmethod(ScopeControls.settle)
    polygon = staticmethod(ScopeControls.polygon)
    layout = ScopeControls.layout
    scope_stations = ScopeControls.scope_stations

    def tearDown(self):
        if not sip.isdeleted(self.host):
            self.host.close()
            self.host.deleteLater()
        self.project.clear()
        self.settle()
        self.temp.cleanup()

    def test_failed_neighborhood_write_restores_filter_and_layout(self):
        layout = self.layout()
        stations = self.scope_stations()
        original_names = {feature["Station"] for feature in stations.getFeatures()}
        original_subset = stations.subsetString()
        original_colors = layout.customProperty("LSNetontwerp/scope_station_colors")
        original_table = layout.itemById("scope_stationsoverzicht").text()
        original_extent = layout.itemById("scopekaart").extent().toString(8)
        original_layer_ids = set(self.project.mapLayers())
        original_source = hashlib.sha256((self.root / "import.gpkg").read_bytes()).hexdigest()
        connection = next(layer for layer in layout.itemById("scopekaart").layers()
                          if layer.customProperty("LSNetontwerp/scope_role") == "connections")
        folder = Path(connection.source().split("|")[0]).parent
        blocker = folder / "scope_buurtgebied_deadbeef.gpkg"
        blocker.mkdir()
        (blocker / "keep.txt").write_text("existing directory", encoding="utf-8")
        # A real native OGR write fails on an existing nonempty directory. Only
        # the random output name is fixed, not QGIS, geometry or persistence.
        with patch.object(scope_layout, "uuid4", return_value=UUID("deadbeef-0000-0000-0000-000000000000")):
            with self.assertRaises(RuntimeError):
                scope_layout.update_scope_presentation(
                    self.project, layout, hide_stations_outside_scope=True,
                    neighborhood=self.neighborhood)
        self.assertEqual(self.scope_stations().subsetString(), original_subset)
        self.assertEqual({feature["Station"] for feature in self.scope_stations().getFeatures()}, original_names)
        self.assertEqual(layout.customProperty("LSNetontwerp/scope_station_colors"), original_colors)
        self.assertEqual(layout.itemById("scope_stationsoverzicht").text(), original_table)
        self.assertEqual(layout.itemById("scopekaart").extent().toString(8), original_extent)
        self.assertEqual(set(self.project.mapLayers()), original_layer_ids)
        self.assertEqual(hashlib.sha256((self.root / "import.gpkg").read_bytes()).hexdigest(), original_source)
        self.assertEqual((blocker / "keep.txt").read_text(), "existing directory")

    def test_missing_neighborhood_does_not_add_orphan_snapshots(self):
        layout = self.layout()
        original_layer_ids = set(self.project.mapLayers())
        original_map_ids = [layer.id() for layer in layout.itemById("scopekaart").layers()]
        original_files = set((self.root / "04_scope").glob("*.gpkg"))
        with self.assertRaises(RuntimeError):
            scope_layout.add_scope_layout(
                self.project, None,
                {"aansluitingen_geclusterd": self.points, "stations_ontwerp": self.stations,
                 "plangebied": self.host.scope_page._scope_layer(layout)},
                self.root / "04_scope", {},
                context={"current_field": "Hoogste Trafo", "neighborhood_uri": str(self.root / "missing.gpkg")},
                work_scope=True)
        self.assertEqual(set(self.project.mapLayers()), original_layer_ids)
        self.assertEqual([layer.id() for layer in layout.itemById("scopekaart").layers()], original_map_ids)
        self.assertEqual(set((self.root / "04_scope").glob("*.gpkg")), original_files)

    def test_delayed_editor_close_does_not_save_other_project(self):
        page = self.host.scope_page
        window = QWidget()
        page._designer_window = window
        page._designer_layout = self.layout()
        window.installEventFilter(page)
        window.show()
        self.settle()
        window.close()
        # The close callback is queued. Switch the real singleton project
        # before Qt processes it, reproducing a user opening another project.
        self.project.clear()
        other_dir = self.root / "other"
        other_dir.mkdir()
        other = other_dir / "other.qgz"
        layout = QgsPrintLayout(self.project)
        layout.initializeDefaults()
        layout.setName("Scope")
        title = QgsLayoutItemLabel(layout)
        title.setText("Untouched new project")
        layout.addLayoutItem(title)
        self.project.layoutManager().addLayout(layout)
        self.assertTrue(self.project.write(str(other)))
        untouched_template = other_dir / "scope.qpt"
        untouched_template.write_text("existing custom template", encoding="utf-8")
        project_hash = hashlib.sha256(other.read_bytes()).hexdigest()
        self.settle()
        self.assertEqual(untouched_template.read_text(), "existing custom template")
        self.assertEqual(hashlib.sha256(other.read_bytes()).hexdigest(), project_hash)
        window.deleteLater()

    def test_editor_close_saves_its_live_layout_after_save_as(self):
        page = self.host.scope_page
        layout = self.layout()
        window = QWidget()
        page._designer_window = window
        page._designer_layout = layout
        window.installEventFilter(page)
        window.show()
        self.settle()
        target = self.root / "saved_as"
        target.mkdir()
        project_path = target / "saved.qgz"
        self.assertTrue(self.project.write(str(project_path)))
        layout.itemById("stationsoverzicht_titel").setText("Saved editor changes")
        window.close()
        self.settle()
        self.assertIn("Saved editor changes", (target / "scope.qpt").read_text())
        self.project.clear()
        self.assertTrue(self.project.read(str(project_path)))
        self.assertEqual(self.layout().itemById("stationsoverzicht_titel").text(), "Saved editor changes")
        window.deleteLater()

    def test_pending_editor_save_ignores_destroyed_plugin_page(self):
        page = self.host.scope_page
        layout = self.layout()
        template = Path(self.state["scope_template"])
        template.write_text("keep the saved template", encoding="utf-8")
        self.host.deleteLater()
        deferred_delete = getattr(QEvent, "Type", QEvent).DeferredDelete
        QCoreApplication.sendPostedEvents(None, deferred_delete)
        self.assertTrue(sip.isdeleted(page))
        # Equivalent to the callback already captured by QTimer before the
        # native parent window was deleted; the project itself is still open.
        page._save_designer_changes(layout)
        self.assertEqual(template.read_text(), "keep the saved template")


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ScopeFailurePaths))
    os._exit(0 if result.wasSuccessful() else 1)
