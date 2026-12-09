"""Exercise native event-loop reentry and busy window closure without a solver."""
import faulthandler
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from qgis.core import QgsApplication, QgsProcessingFeedback, QgsProject
    from qgis.PyQt.QtCore import QTimer, Qt
    from qgis.PyQt.QtTest import QTest
    from qgis.PyQt.QtWidgets import QMessageBox
    from ls_netontwerp_wizard.clustering_options import ClusteringOptionsDialog
    from ls_netontwerp_wizard.dashboard_warning_dialog import LSNetontwerpDashboardDialog
    from ls_netontwerp_wizard.test_guided_cluster_editing import fixture
    from ls_netontwerp_wizard.workflow import WorkflowRunner

    faulthandler.dump_traceback_later(90, exit=True)
    app = QgsApplication([], False)
    app.initQgis()
    escape_key = Qt.Key.Key_Escape if hasattr(Qt, "Key") else Qt.Key_Escape
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        root = Path(folder)
        points, stations, *_ = fixture(root)
        host = LSNetontwerpDashboardDialog(None)
        host.show()
        app.processEvents()
        events = []
        errors = []
        finished = []
        host.finished.connect(lambda *_: finished.append(True))
        values = {"xml": __file__, "excel": __file__, "output": str(root),
                  "plan": "", "neighborhood": "", "use_3dbag": False}
        state = {"values": values, "work_project": str(root / "project.qgz"),
                 "clustering_dir": str(root)}

        def guarded_event(callback):
            def execute():
                try:
                    callback()
                except BaseException as exc:
                    errors.append(exc)
            QTimer.singleShot(0, execute)

        def assert_window_kept():
            assert host.close() is False
            QTest.keyClick(host, escape_key)
            assert host.isVisible() and not finished

        def try_reentry():
            events.append("reentry")
            assert host._workflow_active
            assert not host.run_button.isEnabled()
            assert not host.xml_edit.isEnabled()
            assert not host._dashboard_sync_timer.isActive()
            assert all(not button.isEnabled() for button, _ in host._dashboard_mirrors)
            assert host.progress_cancel_button.isEnabled()
            assert host.progress_details_toggle.isEnabled()
            host.progress_details_toggle.setChecked(True)
            assert host.progress_details.isEnabled()
            assert_window_kept()
            assert "stopknop" in host.progress_summary.text()
            host.run_preparation()
            host.run_clustering()
            host.open_clustering_options()
            with patch.object(host, "_layer_from_combo") as lookup:
                host.run_value_edit()
                host.run_station_edit()
                lookup.assert_not_called()

        def prepared(runner):
            assert host._workflow_active
            runner.progress(50, "Ontwerpstroom gereed")
            return state

        host.network_refresh_button.setEnabled(False)
        host.edit_values_button.setEnabled(False)
        with patch.object(host, "values", return_value=values), \
             patch.object(host, "_save_settings"), \
             patch.object(host, "_refresh_zero_current_count", return_value=0), \
             patch.object(WorkflowRunner, "prepare", autospec=True, side_effect=prepared) as prepare, \
             patch.object(WorkflowRunner, "cluster") as cluster, \
             patch.object(QMessageBox, "information"):
            guarded_event(try_reentry)
            host.run_preparation()
            prepare.assert_called_once()
            cluster.assert_not_called()
        assert not errors, errors
        assert events == ["reentry"]
        assert not host._workflow_active and host._dashboard_sync_timer.isActive()
        assert host.run_button.isEnabled() and host.xml_edit.isEnabled()
        assert host.edit_values_button.isEnabled() and host.cluster_button.isEnabled()
        assert host.station_names_button.isEnabled() and host.new_buildings_button.isEnabled()
        assert not host.network_refresh_button.isEnabled()

        # A failed run restores intentionally unavailable tools, rather than
        # making all correction buttons active indiscriminately.
        host.prepared_state = state
        host.station_names_button.setEnabled(False)
        host.edit_values_button.setEnabled(False)
        controls = [host.run_button, host.edit_values_button,
                    host.station_names_button, host.new_buildings_button,
                    host.cluster_button, host.xml_edit]
        before = [widget.isEnabled() for widget in controls]
        with patch.object(WorkflowRunner, "cluster", side_effect=RuntimeError("Voorstel geweigerd")) as cluster, \
             patch.object(QMessageBox, "critical") as critical:
            guarded_event(try_reentry)
            host.run_clustering()
            cluster.assert_called_once()
            critical.assert_called_once()
        assert not errors, errors
        assert [widget.isEnabled() for widget in controls] == before
        assert not host._workflow_active and host._dashboard_sync_timer.isActive()

        # A failure during setup must release the guard and dashboard timer too.
        with patch.object(host, "findChildren", side_effect=RuntimeError("Widget verwijderd")):
            try:
                host.run_clustering()
            except RuntimeError as exc:
                assert str(exc) == "Widget verwijderd"
            else:
                raise AssertionError("Expected the injected setup failure")
        assert not host._workflow_active and host._dashboard_sync_timer.isActive()
        assert [widget.isEnabled() for widget in controls] == before

        # Cancellation remains reachable while a workflow owns the UI.
        def cancelled(runner, _state):
            assert host.progress_cancel_button.isEnabled()
            host.progress_cancel_button.click()
            assert not host.progress_cancel_button.isEnabled()
            assert_window_kept()
            assert "annulering wordt verwerkt" in host.progress_summary.text()
            runner.progress(12, "Berekening onderbreken")
            raise AssertionError("Canceled progress must stop the workflow")

        with patch.object(WorkflowRunner, "cluster", autospec=True, side_effect=cancelled), \
             patch.object(QMessageBox, "critical") as critical:
            host.run_clustering()
            assert "Geannuleerd door gebruiker" in critical.call_args.args[2]
        assert not host._workflow_active
        assert [widget.isEnabled() for widget in controls] == before

        # The outer guard also covers the dashboard's 3DBAG precheck, before
        # progress has even been created and before the base hook is entered.
        checks = []
        def check_3dbag():
            checks.append(True)
            assert host._workflow_active
            host.run_preparation()
            assert_window_kept()
            return True, ""

        with patch.object(host, "values", return_value={**values, "use_3dbag": True}), \
             patch.object(host, "_save_settings"), \
             patch.object(host, "_three_d_bag_server_status", side_effect=check_3dbag), \
             patch.object(host, "_refresh_zero_current_count", return_value=0), \
             patch.object(WorkflowRunner, "prepare", return_value=state) as prepare, \
             patch.object(QMessageBox, "information"):
            host.run_preparation()
            assert checks == [True]
            prepare.assert_called_once()

        # A progress-finalization failure must release both the options guard
        # and the outer workflow guard, including the native enabled flags.
        host.prepared_state = {**state, "points_gpkg": str(root / "result.gpkg"),
                               "points_layer": "aansluitingen_geclusterd"}
        options = ClusteringOptionsDialog(host)
        options.show()
        app.processEvents()
        recovery_enabled = [widget.isEnabled() for widget in controls]
        def recovered(_runner, _state):
            assert options._recovering and host._workflow_active
            assert options.close() is False
            QTest.keyClick(options, escape_key)
            assert options.isVisible()
            assert_window_kept()
            return str(root / "recovered.qgz")
        with patch.object(WorkflowRunner, "recover_project", autospec=True, side_effect=recovered), \
             patch.object(host, "_finish_progress", side_effect=RuntimeError("Afronding geweigerd")):
            try:
                options.recover()
            except RuntimeError as exc:
                assert str(exc) == "Afronding geweigerd"
            else:
                raise AssertionError("Expected the injected finalization failure")
        assert not options._recovering and not host._workflow_active
        assert host._dashboard_sync_timer.isActive()
        assert [widget.isEnabled() for widget in controls] == recovery_enabled
        options.show()
        assert options.close() is True

        # Closing the host must not destroy an embedded editor or trigger the
        # finished/stop connections while its existing worker is still active.
        host._open_visual_cluster_editor("result", "move")
        editor = host._dashboard_visual_cluster_dialog
        guide = editor.guide
        points.selectByIds([4])
        guide.target_combo.setCurrentIndex(guide.target_combo.findData(2))
        def editor_running():
            assert_window_kept()
            host.show_home_page()
            assert host._dashboard_visual_cluster_dialog is editor
            assert host.page_stack.currentWidget() is editor
            assert points.selectedFeatureIds() == [4]
            with patch.object(WorkflowRunner, "cluster") as cluster:
                host.run_clustering()
                cluster.assert_not_called()
            guide.progress(88, "Wijziging opslaan")
            assert_window_kept()
            assert "opgeslagen" in guide.progress_label.text()
            assert not guide.cancel.isEnabled()
        guide.run_task(editor_running)
        assert not guide.failed and not guide.busy

        management = host.cluster_management_page
        management.feedback = QgsProcessingFeedback()
        management.cancel.setEnabled(True)
        host.page_stack.setCurrentWidget(management)
        assert_window_kept()
        assert not management.feedback.isCanceled()
        assert "Bewerking stoppen" in management.status.text()
        management.stop()
        assert management.feedback.isCanceled()
        assert_window_kept()
        management.feedback = None

        host._active_feedback = QgsProcessingFeedback()
        host.page_stack.setCurrentWidget(host.manual_page)
        assert_window_kept()
        assert not host._active_feedback.isCanceled()
        assert "correctie loopt nog" in host.manual_progress_summary.text()
        host._active_feedback = None
        assert host.close() is True
        assert not host.isVisible() and finished == [True]
        QgsProject.instance().clear()
    print("WORKFLOW_INTERACTION_GUARD_OK (native callback reentry, dashboard timer, state restoration, cancellation, precheck, recovery finalization failure, host/editor/management/classic close and Escape)", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
