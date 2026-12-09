"""Native Qt regressions for repeated selections and closing an active editor."""
import faulthandler
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from qgis.core import QgsApplication, QgsProject
    from qgis.PyQt.QtCore import Qt, QVariant
    from qgis.PyQt.QtTest import QTest
    from ls_netontwerp_wizard.cluster_paint_dialog import VisueleClusterEditorDialog
    from ls_netontwerp_wizard.test_guided_cluster_editing import fixture, memory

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
        editor.refresh_layers("result")
        guide.choose_action("move")

        def prepare_move():
            points.selectByIds([4])
            guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))

        prepare_move()
        closed = []
        editor.finished.connect(lambda *_: closed.append(True))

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
        assert editor.close() is True and not editor.isVisible()
        assert closed == [True]
        QgsProject.instance().clear()
    print("CLUSTER_EDITOR_INTERACTION_OK (zero hidden preparation scans, live preparation refresh, clear no-op/mixed selection, busy close/Escape/cancel/save)", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
