"""Native Qt tests for explained failures, exact overrides and persistent audit."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from qgis.core import QgsApplication, QgsFeature, QgsProject, QgsGeometry, QgsCoordinateReferenceSystem
    from qgis.gui import QgsMapCanvas
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtTest import QTest
    from qgis.PyQt.QtWidgets import QMessageBox
    app = QgsApplication([], False)
    app.initQgis()
    captures = Path(sys.argv[sys.argv.index("--captures") + 1]) if "--captures" in sys.argv else None
    if captures:
        captures.mkdir(parents=True, exist_ok=True)
    from ls_netontwerp_wizard.cluster_editing_feedback import (
        ClusterEditingFeedback, DIAGNOSTICS_MARKER, allowed_overrides,
        load_project_diagnostics, parse_diagnostics, read_project_diagnostics_state,
        restore_project_diagnostics, save_project_diagnostics, show_issue_on_map,
    )
    from ls_netontwerp_wizard.cluster_paint_dialog import VisueleClusterEditorDialog
    from ls_netontwerp_wizard.test_guided_cluster_editing import fixture
    diagnostics = {"issues": [{
        "code": "shared_routes", "rule": "Sleuf uitsluitend voor één cluster",
        "message": "De route naar S2 deelt een kabeltak met S1.",
        "location": "Aansluiting 4 bij de kabeltak van S1",
        "remedy": "Verplaats de volledige tak of teken een aansluitende alternatieve sleuf.",
        "connection_ids": [4], "clusters": ["S1", "S2"],
        "geometry_wkt": "LINESTRING(20 0,30 0)", "crs": "EPSG:28992",
        "can_override": True, "override_check": "shared_routes",
    }], "auto_reroute": True, "routing_attempts": 4}

    class DiagnosticError(RuntimeError):
        def __init__(self):
            super().__init__("Een gereserveerde kabeltak blokkeert de verplaatsing.")
            self.diagnostics = deepcopy(diagnostics)

    assert parse_diagnostics(DiagnosticError())["issues"][0]["connection_ids"] == [4]
    encoded = DIAGNOSTICS_MARKER + json.dumps(diagnostics)
    assert allowed_overrides("Processing: " + encoded) == ["shared_routes"]
    assert not allowed_overrides("Een vrije tekstfout met ALLES TOESTAAN")
    assert not parse_diagnostics(DIAGNOSTICS_MARKER + "{kapot")
    hard = deepcopy(diagnostics)
    hard["issues"].append(dict(code="network_disconnected", can_override=False, rule="Verbonden netwerk"))
    assert not allowed_overrides(hard)
    unknown = deepcopy(diagnostics)
    unknown["issues"][0]["override_check"] = "skip_everything"
    assert not allowed_overrides(unknown)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        root = Path(temporary)
        points, stations, areas, routes, cables = fixture(root)
        layers = dict(connections=points, stations=stations, areas=areas, routes=routes, cables=cables)
        canvas = QgsMapCanvas()
        canvas.setDestinationCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
        canvas.setLayers(list(layers.values()))

        class Interface:
            def mapCanvas(self):
                return canvas

        iface = Interface()
        points.selectByIds([4])
        stations.selectByIds([2])
        assert show_issue_on_map(iface, layers, diagnostics["issues"][0])
        assert points.selectedFeatureIds() == [4] and stations.selectedFeatureIds() == [2]
        rd_point = QgsGeometry.fromWkt("POINT(25 0)")
        from qgis.core import QgsCoordinateTransform
        rd_point.transform(QgsCoordinateTransform(points.crs(), canvas.mapSettings().destinationCrs(), QgsProject.instance()))
        assert canvas.extent().contains(rd_point.asPoint())
        assert not show_issue_on_map(None, layers, diagnostics["issues"][0])

        card = ClusterEditingFeedback()
        card.set_diagnostics(diagnostics)
        assert not card.isHidden() and not card.override_button.isHidden()
        for label in ("Regel:", "Waarom:", "Waar:", "Oplossen:"):
            assert label in card.details.text()
        card.set_diagnostics(hard)
        assert card.override_button.isHidden() and card.issue_combo.count() == 2
        card.set_diagnostics(diagnostics, preview=True)
        assert "nog niet toegepast" in card.heading.text() and card.override_button.isHidden()
        card.set_diagnostics(diagnostics, applied=True)
        assert "Toegepast" in card.heading.text() and card.override_button.isHidden()

        editor = VisueleClusterEditorDialog(iface)
        guide = editor.guide
        editor.backup_edit.setText(str(root / "backups"))
        assert editor.auto_reroute.isChecked()
        assert guide.review_group.isAncestorOf(editor.auto_reroute)
        points.selectByIds([4])
        guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))
        captured = []

        def fail(_name, params, feedback=None):
            captured.append(dict(params))
            raise DiagnosticError()

        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
            guide.commit.click()
        assert guide.failed and editor._edit_failure_context is not None
        assert not guide.issue_feedback.isHidden()
        assert "niet toegepast" in editor.status_label.text()
        assert captured[-1]["SLEUVEN_AUTOMATISCH_AANPASSEN"] is True
        assert json.loads(captured[-1]["REGELUITZONDERINGEN"]) == []
        assert points.selectedFeatureIds() == [4]
        if captures:
            from qgis.PyQt.QtWidgets import QScrollArea
            editor.resize(1040, 900)
            editor.show()
            app.processEvents()
            for scroll in editor.findChildren(QScrollArea):
                if scroll.isAncestorOf(guide.issue_feedback):
                    scroll.ensureWidgetVisible(guide.issue_feedback)
            app.processEvents()
            assert editor.grab().save(str(captures / "cluster-probleem-uitleg.png"))

        def succeed(_name, params, feedback=None):
            captured.append(dict(params))
            return {"VERPLAATST_AANTAL": 1, "DOELSTATION": "S2", "DIAGNOSTIEK_JSON": json.dumps({
                "diagnostics": diagnostics, "applied_overrides": ["shared_routes"],
                "rerouted_clusters": ["S1", "S2"],
            })}

        yes = getattr(QMessageBox, "StandardButton", QMessageBox).Yes
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=succeed), \
             patch.object(QMessageBox, "question", return_value=yes):
            guide.issue_feedback.override_button.click()
        assert not guide.failed and "bewuste afwijkingen" in editor.status_label.text()
        assert json.loads(captured[-1]["REGELUITZONDERINGEN"]) == ["shared_routes"]
        assert captured[-1]["CONTROLE_MAX_ONTWERPSTROOM"]
        assert captured[-1]["CONTROLE_MAX_KABELLENGTE"]
        assert captured[-1]["CONTROLE_ROUTES_ANDERE_CLUSTERS"]
        assert captured[-1]["CONTROLE_GEDEELDE_ROUTES_VERTAKKINGEN"]
        assert not editor._active_edit_override_checks and not points.selectedFeatureIds()
        assert guide.issue_feedback.applied and guide.issue_feedback.override_button.isHidden()
        if captures:
            app.processEvents()
            assert editor.grab().save(str(captures / "cluster-bewuste-afwijking.png"))
        assert load_project_diagnostics(layers)["applied_overrides"] == ["shared_routes"]
        assert QgsProject.instance().write()
        project_path = QgsProject.instance().fileName()
        editor.close()
        canvas.setLayers([])
        QgsProject.instance().clear()
        assert QgsProject.instance().read(project_path)
        reopened = VisueleClusterEditorDialog(None)
        assert "Toegepast" in reopened.guide.issue_feedback.heading.text()
        assert not reopened.guide.issue_feedback.isHidden()
        reopened.close()
        QgsProject.instance().clear()

        # A stale warning can never authorize a different selection or network.
        (root / "second").mkdir()
        points, stations, areas, routes, cables = fixture(root / "second")
        editor = VisueleClusterEditorDialog(None)
        guide = editor.guide
        points.selectByIds([4])
        guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
            guide.commit.click()
        points.selectByIds([3])
        assert editor._edit_failure_context is None and guide.issue_feedback.isHidden()
        assert "Het voorstel is gewijzigd" in editor.status_label.text()
        assert "hieronder" not in editor.status_label.text() and not editor.status_label.toolTip()
        assert not editor.status_label.styleSheet()
        points.selectByIds([4])

        # A new target search must revoke a previous rule exception immediately.
        # Editable combos retain the old selected station until a result is
        # chosen; that old fid must not keep the old override card actionable.
        for typed in ("S1", "", "S2"):
            guide.target_combo.setCurrentIndex(0)
            guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))
            with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
                guide.commit.click()
            assert editor._edit_failure_context is not None
            search = guide.target_combo.lineEdit()
            search.selectAll()
            QTest.keyClick(search, Qt.Key_Backspace)
            QTest.keyClicks(search, typed)
            guide.target_combo.completer().popup().hide()
            assert stations.selectedFeatureIds() == [2]
            assert guide._target_searching and not guide.commit.isEnabled()
            assert editor._edit_failure_context is None and guide.issue_feedback.isHidden()
            assert "Controleer je nieuwe keuzes" in editor.status_label.text()
            assert "hieronder" not in editor.status_label.text() and not editor.status_label.toolTip()
            assert not editor.status_label.styleSheet()
            with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run") as dispatch, \
                 patch.object(QMessageBox, "question") as confirmation:
                guide.issue_feedback.override_button.click()
                editor._retry_edit_with_overrides(["shared_routes"])
                dispatch.assert_not_called()
                confirmation.assert_not_called()
            # Choosing a real result recovers the normal review flow, without
            # resurrecting the permission for a previous proposal.
            guide.target_combo.setCurrentIndex(0)
            guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))
            assert guide.commit.isEnabled() and editor._edit_failure_context is None

        # A map error or a current progress status has a different owner. A
        # later selection change must not replace it with the generic hint.
        for message, error in (("De probleemlocatie kon niet worden getoond.", True),
                               ("Wijziging opslaan", False)):
            with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
                guide.commit.click()
            editor._set_status(message, error)
            before_style = editor.status_label.styleSheet()
            points.selectByIds([3])
            assert editor._edit_failure_context is None and guide.issue_feedback.isHidden()
            assert editor.status_label.text() == message and editor.status_label.styleSheet() == before_style
            points.selectByIds([4])

        # Equal labels do not make two station features interchangeable.
        duplicate = QgsFeature(stations.getFeature(2))
        duplicate.setId(-1)
        duplicate.setAttribute("fid", None)
        ok, duplicates = stations.dataProvider().addFeatures([duplicate])
        assert ok
        duplicate_id = duplicates[0].id()
        guide.refresh_choices()
        guide.refresh_preview()
        assert guide.target_combo.itemText(guide.target_combo.findData(2)) == guide.target_combo.itemText(guide.target_combo.findData(duplicate_id))
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
            guide.commit.click()
        guide.target_combo.setCurrentIndex(guide.target_combo.findData(duplicate_id))
        assert editor._edit_failure_context is None and guide.issue_feedback.isHidden()
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
            guide.commit.click()
        search = guide.target_combo.lineEdit()
        search.selectAll()
        QTest.keyClicks(search, "S2")
        guide.target_combo.completer().popup().hide()
        assert stations.selectedFeatureIds() == [duplicate_id]
        assert guide._target_searching and not guide.commit.isEnabled()
        assert editor._edit_failure_context is None and guide.issue_feedback.isHidden()
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run") as dispatch, \
             patch.object(QMessageBox, "question") as confirmation:
            editor._retry_edit_with_overrides(["shared_routes"])
            dispatch.assert_not_called()
            confirmation.assert_not_called()
        assert stations.dataProvider().deleteFeatures([duplicate_id])
        guide.refresh_choices()
        guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))

        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
            guide.commit.click()
        assert editor._edit_failure_context is not None
        points.dataProvider().changeGeometryValues({4: QgsGeometry.fromWkt("POINT(31 0)")})
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run") as dispatch, \
             patch.object(QMessageBox, "question") as confirmation:
            guide.issue_feedback.override_button.click()
            dispatch.assert_not_called()
            confirmation.assert_not_called()
        assert "netwerk zijn gewijzigd" in editor.status_label.text()
        assert editor._edit_failure_context is None
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=fail):
            guide.commit.click()
        def mutate_during_confirmation(*_):
            points.dataProvider().changeGeometryValues({4: QgsGeometry.fromWkt("POINT(32 0)")})
            return yes
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run") as dispatch, \
             patch.object(QMessageBox, "question", side_effect=mutate_during_confirmation):
            guide.issue_feedback.override_button.click()
            dispatch.assert_not_called()
        assert "tijdens de bevestiging gewijzigd" in editor.status_label.text()
        assert not editor._active_edit_override_checks
        editor.close()

        # The existing classic correction page exposes the same default and
        # explanation, and cannot reuse permission after a parameter change.
        from ls_netontwerp_wizard.dialog import LSNetontwerpDialog
        classic = LSNetontwerpDialog()
        classic._show_classic_manual_page(False)
        points.selectByIds([4])
        stations.selectByIds([2])
        with patch("ls_netontwerp_wizard.dialog.processing.run", side_effect=fail):
            classic.run_manual_correction()
        assert classic.manual_auto_reroute.isChecked()
        assert not classic.manual_issue_feedback.isHidden()
        assert classic._manual_failure_signature is not None
        assert captured[-1]["SLEUVEN_AUTOMATISCH_AANPASSEN"]
        classic.manual_max_route.setValue(900)
        with patch("ls_netontwerp_wizard.dialog.processing.run") as dispatch:
            classic.manual_issue_feedback.override_button.click()
            dispatch.assert_not_called()
        assert "zijn gewijzigd" in classic.manual_status_label.text()
        classic.close()

        # Later valid edits retain earlier exceptions as historical audit;
        # undo can restore the exact previous audit entry.
        layers = dict(connections=points, stations=stations, areas=areas, routes=routes, cables=cables)
        restore_project_diagnostics("")
        save_project_diagnostics(layers, {"diagnostics": diagnostics, "applied_overrides": ["shared_routes"]})
        before = read_project_diagnostics_state()
        saved = save_project_diagnostics(layers, {"diagnostics": {"issues": []}, "applied_overrides": []})
        card.set_diagnostics(saved, applied=True)
        assert "Eerder" in card.heading.text() and "nog speelt" in card.details.text()
        restore_project_diagnostics(before)
        assert read_project_diagnostics_state() == before
        unrelated = dict(layers, connections=None)
        assert not load_project_diagnostics(unrelated)

        # A real new-cluster worker: failed capacity review retains the chosen
        # automatic location; accepting only that rule retries successfully.
        # A later renderer/audit failure must never delete the real new cluster.
        (root / "new_cluster").mkdir()
        points, stations, areas, routes, cables = fixture(root / "new_cluster")
        editor = VisueleClusterEditorDialog(None)
        guide = editor.guide
        editor.backup_edit.setText(str(root / "new_cluster" / "backups"))
        guide.choose_action("new")
        editor.new_cluster_kva.setValue(1)
        points.selectByIds([2, 3, 4])
        from qgis.core import QgsProcessingContext
        from ls_netontwerp_wizard.algorithms.handmatige_cluster_correctie_tool import HandmatigeClusterCorrectieAlgorithm
        def real_dispatch(_name, params, feedback=None):
            captured.append(dict(params))
            algorithm = HandmatigeClusterCorrectieAlgorithm()
            algorithm.initAlgorithm()
            context = QgsProcessingContext()
            context.setProject(QgsProject.instance())
            return algorithm.processAlgorithm(params, context, feedback)
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=real_dispatch):
            guide.commit.click()
        assert guide.failed and editor._new_station_geometry is not None, editor.status_label.text()
        assert editor._edit_failure_context is not None
        assert editor._edit_failure_context[0] == editor._edit_context_key()
        assert not editor._result_cluster_exists("H-01")
        assert guide.issue_feedback.override_checks() == ["station_capacity"]
        with patch("ls_netontwerp_wizard.cluster_paint_dialog.processing.run", side_effect=real_dispatch), \
             patch.object(QMessageBox, "question", return_value=yes), \
             patch.object(editor, "_add_cluster_renderer_category", side_effect=RuntimeError("kaartstijl niet beschikbaar")), \
             patch("ls_netontwerp_wizard.cluster_editing_feedback.save_project_diagnostics", side_effect=RuntimeError("projectaantekening niet beschikbaar")):
            guide.issue_feedback.override_button.click()
        assert not guide.failed, editor.status_label.text()
        assert json.loads(captured[-1]["REGELUITZONDERINGEN"]) == ["station_capacity"]
        assert editor._result_cluster_exists("H-01") and stations.featureCount() == 3
        assert all(points.getFeature(fid)["Cluster"] == "H-01" for fid in (2, 3, 4))
        assert points.getFeature(1)["Cluster"] == "S1"
        assert all(any(str(feature["Cluster"]) == "H-01" for feature in layer.getFeatures()) for layer in (areas, routes))
        assert "Gereed:" in editor.status_label.text() and "kaartstijl" in editor.status_label.text()
        assert "projectaantekening" in editor.status_label.text()
        editor.close()
        card.close()
        canvas.close()
        QgsProject.instance().clear()
    print("CLUSTER_EDITING_FEEDBACK_OK: structured failures, exact exceptions, map CRS, selections, typed/empty/duplicate targets, stale/modal guards, QGZ audit, preview/history, real new-cluster retry, postcommit preservation", flush=True)
    # QGIS GUI objects can outlive providers at Python teardown.
    import os
    os._exit(0)


if __name__ == "__main__":
    main()
