"""Native Qt regressions for repeated selections and closing an active editor."""
import faulthandler
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from qgis.core import QgsApplication, QgsProject
    from qgis.PyQt.QtCore import Qt, QVariant
    from qgis.PyQt.QtTest import QTest
    from qgis.PyQt.QtWidgets import QPushButton
    from ls_netontwerp_wizard.cluster_paint_dialog import VisueleClusterEditorDialog
    from ls_netontwerp_wizard.test_guided_cluster_editing import fixture, memory, save

    faulthandler.dump_traceback_later(60, exit=True)
    app = QgsApplication([], False)
    app.initQgis()
    escape_key = Qt.Key.Key_Escape if hasattr(Qt, "Key") else Qt.Key_Escape
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        points, stations, *_ = fixture(Path(folder))
        source = memory("LS-aansluitingen ontwerpstroom", "Point",
            [("GebiedLabel", QVariant.String), ("Hoogste Trafo", QVariant.Double)],
            [({"GebiedLabel": "H-01", "Hoogste Trafo": 10}, "POINT(5 0)"),
             ({"GebiedLabel": "", "Hoogste Trafo": 20}, "POINT(10 0)")])
        source_stations = memory("Bestaande stations (bron)", "Point",
            [("Station", QVariant.String), ("trafo_power", QVariant.Double)],
            [({"Station": "H-01", "trafo_power": 630}, "POINT(0 0)")])
        QgsProject.instance().addMapLayers([source, source_stations])
        editor = VisueleClusterEditorDialog(None)
        guide = editor.guide
        editor.show()
        app.processEvents()
        assert editor.mode == "result" and editor.source_connections is source
        assert editor.auto_reroute.isChecked()

        # A previous preparation source can remain loaded in the result project.
        # Neither selection changes nor target changes need its full features.
        with patch.object(source, "getFeatures", wraps=source.getFeatures) as scans:
            for index in range(10):
                points.selectByIds([2 if index % 2 else 4])
            guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))
            guide.target_combo.setCurrentIndex(guide.target_combo.findData(1))
            guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))
            assert scans.call_count == 0, scans.call_count

        points.selectByIds([5, 6])
        assert not guide.commit.isEnabled()
        assert "Geen verplaatsing nodig" in editor.preview_label.text()
        assert "Alle 2 geselecteerde" in editor.preview_label.text()
        assert "Kies een ander doelstation" in editor.preview_label.text()
        with patch.object(editor, "apply_change") as apply:
            guide.commit.click()
            guide.execute()
            apply.assert_not_called()

        points.selectByIds([4, 5])
        preview = editor.preview_label.text()
        assert "1 aansluitingen naar S2" in preview
        assert "1 geselecteerde aansluiting(en) horen al bij S2" in preview
        assert "Toegevoegde ontwerpstroom: 25.0 A" in preview
        assert "70.0 / 80.0" in preview and guide.commit.isEnabled()
        assert set(points.selectedFeatureIds()) == {4, 5}

        guide.choose_action("merge")
        assert "4 aansluitingen naar S2" in editor.preview_label.text()
        assert "120.0 / 80.0" in editor.preview_label.text()
        assert guide._capacity_blocked and guide.commit.isEnabled()
        assert guide.commit.text() == "Controleer wijziging"
        guide.choose_action("move")
        points.removeSelection()
        assert not guide.commit.isEnabled()
        assert "Selecteer eerst één of meer aansluitingen" in editor.preview_label.text()

        # The result optimization must not leave the preparation view stale.
        editor.refresh_layers("prepare")
        assert editor.mode == "prepare"
        assert editor.pre_cluster_combo.findText("H-01") >= 0
        assert "1 van 2" in editor.pre_coverage_label.text()
        source_ids = [feature.id() for feature in source.getFeatures()]
        field = source.fields().lookupField("GebiedLabel")
        assert source.dataProvider().changeAttributeValues({fid: {field: "H-02"} for fid in source_ids})
        source.selectByIds(source_ids)
        assert editor.pre_cluster_combo.findText("H-02") >= 0
        assert editor.pre_cluster_combo.findText("H-01") < 0
        assert "2 van 2" in editor.pre_coverage_label.text()

        # Fixing a missing/corrupt scope must immediately recover the preview,
        # without reopening the editor or losing the user's current selection.
        plan_file = Path(folder) / "plan.gpkg"
        plan = memory("Plangebied", "Polygon", [],
            [({}, "POLYGON((-1 -2,8 -2,8 2,-1 2,-1 -2))")])
        save(plan, plan_file, "plangebied")
        editor._host = SimpleNamespace(prepared_state={
            "plan_gpkg": str(plan_file), "values": {"only_plan": True}})
        guide.choose_action("new")
        source.selectByIds(source_ids)
        guide.refresh_preview()
        assert guide.commit.isEnabled() and not guide.scope_error
        assert len(guide.relevant_features(source, list(source.getFeatures()))) == 1
        before = plan_file.stat()
        held_file = Path(folder) / "plan-held.gpkg"
        plan_file.rename(held_file)
        guide.refresh_preview()
        assert not guide.commit.isEnabled() and "ontbreekt" in guide.scope_error
        assert guide._scope_ids is None

        # A replacement may retain the file timestamp. The failed check must
        # invalidate the former geometry membership, not only its error text.
        wider = memory("Plangebied", "Polygon", [],
            [({}, "POLYGON((-1 -2,12 -2,12 2,-1 2,-1 -2))")])
        save(wider, plan_file, "plangebied")
        os.utime(plan_file, ns=(before.st_atime_ns, before.st_mtime_ns))
        guide.refresh_preview()
        assert guide.commit.isEnabled() and not guide.scope_error
        assert len(guide.relevant_features(source, list(source.getFeatures()))) == 2
        assert set(source.selectedFeatureIds()) == set(source_ids)

        valid_file = Path(folder) / "plan-valid.gpkg"
        plan_file.rename(valid_file)
        plan_file.write_text("Dit is geen vectorbestand", encoding="utf-8")
        guide.refresh_preview()
        assert not guide.commit.isEnabled() and "kan niet worden gelezen" in guide.scope_error
        plan_file.unlink()
        valid_file.rename(plan_file)
        guide.refresh_preview()
        assert guide.commit.isEnabled() and not guide.scope_error
        plan_file.rename(valid_file)
        guide.refresh_preview()
        assert not guide.commit.isEnabled() and guide.scope_error
        editor._host.prepared_state["values"]["only_plan"] = False
        guide.refresh_preview()
        assert guide.commit.isEnabled() and not guide.scope_error
        assert set(source.selectedFeatureIds()) == set(source_ids)
        del editor._host
        editor.refresh_layers("result")
        guide.choose_action("move")

        def prepare_move():
            points.selectByIds([4])
            guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))

        prepare_move()
        closed = []
        editor.finished.connect(lambda *_: closed.append(True))

        # Return in a chosen target or another input confirms only that input;
        # it must not bubble into the unrelated default Close/apply button.
        button_clicks = []
        for button in editor.findChildren(QPushButton):
            button.clicked.connect(lambda _checked=False, b=button: button_clicks.append(b.text()))
        for widget in (guide.target_combo, guide.cluster_combo):
            widget.setFocus()
            app.processEvents()
            assert app.focusWidget() is widget
            QTest.keyClick(app.focusWidget(), getattr(Qt, "Key", Qt).Key_Return)
            assert editor.isVisible() and not closed and not button_clicks
            assert points.selectedFeatureIds() == [4] and stations.selectedFeatureIds() == [2]

        def close_during_save():
            assert guide.busy and guide.cancel.isEnabled()
            assert editor.close() is False
            QTest.keyClick(editor, escape_key)
            assert editor.isVisible() and not closed
            assert "Berekening annuleren" in guide.progress_label.text()
            assert points.selectedFeatureIds() == [4]
            guide.progress(88, "Wijziging opslaan")
            assert not guide.cancel.isEnabled()
            assert editor.close() is False
            QTest.keyClick(editor, escape_key)
            assert "opgeslagen" in guide.progress_label.text()
            assert editor.isVisible() and not closed

        guide.run_task(close_during_save)
        assert not guide.failed and not guide.busy
        assert guide.cancel.isHidden()
        prepare_move()

        def close_during_cancel():
            guide.cancel.click()
            assert guide.feedback.isCanceled() and not guide.cancel.isEnabled()
            assert editor.close() is False
            QTest.keyClick(editor, escape_key)
            assert editor.isVisible() and not closed
            assert "annulering wordt verwerkt" in guide.progress_label.text()
            raise RuntimeError("Geannuleerd door gebruiker")

        guide.run_task(close_during_cancel)
        assert guide.failed and not guide.busy
        assert points.selectedFeatureIds() == [4]
        close_button = next(button for button in editor.findChildren(QPushButton) if button.text() == "Sluiten")
        close_button.setFocus()
        app.processEvents()
        QTest.keyClick(app.focusWidget(), getattr(Qt, "Key", Qt).Key_Return)
        assert not editor.isVisible()
        assert closed == [True]
        QgsProject.instance().clear()
    print("CLUSTER_EDITOR_INTERACTION_OK (zero hidden preparation scans, live preparation refresh, recoverable missing/corrupt scope, clear no-op/mixed selection, input Return, busy close/Escape/cancel/save)", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
