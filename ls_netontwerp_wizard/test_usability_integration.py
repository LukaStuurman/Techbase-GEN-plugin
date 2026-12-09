"""Opt-in repeat-use checks with native QGIS and copied Den Dungen data.

Run ``plans`` on a prepared workflow state to count saved plan snapshots after
ten identical saves and a real geometry change. Run ``edits`` on its clustering
result to apply and exactly undo the same valid move three times without closing
the project. ``currents`` recalculates the real connections three times, changing
one Kader 2.0 household-table rate and back in the same process. The original QGZ is never opened
and source hashes are audited.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback


def load_test_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def repeat_plan_saves(args, helpers):
    from qgis.core import QgsCoordinateReferenceSystem, QgsGeometry, QgsProject, QgsVectorLayer
    from ls_netontwerp_wizard.clustering_options import save_options
    from ls_netontwerp_wizard.workflow import WorkflowRunner

    folder = args.output / "plan_saves"
    state = helpers.copy_prepared_state(args.source_state, folder)
    project = QgsProject.instance()
    project.clear()
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
    project.setFileName(state["work_project"])
    plan = QgsVectorLayer(WorkflowRunner._layer(state["plan_gpkg"], "plangebied"), "Bronplangebied", "ogr")
    points = QgsVectorLayer(WorkflowRunner._layer(state["points_gpkg"], state["points_layer"]), "Aansluitingen", "ogr")
    assert plan.isValid() and points.isValid() and points.featureCount() == 2763
    project.addMapLayers([plan, points])
    assert project.write()
    original_geometry = QgsGeometry(next(plan.getFeatures()).geometry())
    baseline_layers = len(project.mapLayers())
    paths, durations = [], []
    for _ in range(args.rounds):
        started = time.perf_counter()
        state = save_options(state, state["values"], plan, False)
        durations.append(time.perf_counter() - started)
        paths.append(str(Path(state["plan_gpkg"]).resolve()))
        saved = QgsVectorLayer(WorkflowRunner._layer(state["plan_gpkg"], "plangebied"), "Check", "ogr")
        assert saved.isValid() and saved.featureCount() == plan.featureCount()
        assert next(saved.getFeatures()).geometry().equals(original_geometry)
    generated = sorted(folder.glob("02_plangebied_*.gpkg"))
    layer_growth = len(project.mapLayers()) - baseline_layers
    snapshot = paths[-1]
    assert json.loads(Path(state["state_file"]).read_text())["plan_gpkg"] == state["plan_gpkg"]
    assert project.write()
    project.clear()
    assert project.read(state["work_project"])
    assert all(layer.isValid() for layer in project.mapLayers().values())
    assert all(Path(layer.source().split("|", 1)[0]).resolve().is_relative_to(folder)
               for layer in project.mapLayers().values() if isinstance(layer, QgsVectorLayer))
    if args.expect_plan_reuse:
        assert len(set(paths)) == 1, "Identical saves did not reuse one snapshot"
        assert len(generated) <= 1, "Identical saves created extra GeoPackages"
        assert layer_growth <= 1, "Identical saves added duplicate project layers"

    # Edit the local source copy, never the supplied original. A cache must
    # observe this change even though the feature ID and count stay unchanged.
    source_path = folder / Path(json.loads(args.source_state.read_text())["plan_gpkg"]).name
    plan = QgsVectorLayer(WorkflowRunner._layer(source_path, "plangebied"), "Gewijzigd bronplangebied", "ogr")
    feature = next(plan.getFeatures())
    shifted = QgsGeometry(feature.geometry())
    shifted.translate(2.0, 0.0)
    assert plan.startEditing()
    assert plan.changeGeometry(feature.id(), shifted)
    assert plan.commitChanges()
    changed = save_options(state, state["values"], plan, False)
    changed_path = str(Path(changed["plan_gpkg"]).resolve())
    assert changed_path != snapshot, "An edited source reused the old snapshot"
    saved = QgsVectorLayer(WorkflowRunner._layer(changed["plan_gpkg"], "plangebied"), "Gewijzigde kopie", "ogr")
    assert next(saved.getFeatures()).geometry().equals(shifted)
    previous = QgsVectorLayer(WorkflowRunner._layer(snapshot, "plangebied"), "Vorige kopie", "ogr")
    assert next(previous.getFeatures()).geometry().equals(original_geometry)
    return {"status": "passed", "identical_saves": args.rounds,
            "distinct_snapshot_paths": len(set(paths)), "created_geopackages": len(generated),
            "project_layer_growth": layer_growth, "save_seconds": durations,
            "project_reopened": True, "source_change_refreshes_snapshot": True,
            "old_snapshot_preserved": True}


def repeat_edits(args):
    module = load_test_module(args.plugin_root / "ls_netontwerp_wizard/test_cluster_editing_integration.py",
                              "native_repeat_edit_support")
    source = json.loads(args.source_state.read_text())
    result = Path(source["clustering_dir"]) / "clustering_ontwerp.gpkg"
    if not result.exists():
        result = Path(source["result_dir"]) / "05_clustering/clustering_ontwerp.gpkg"
    run = module.NativeIntegration(result, args.output / "repeated_edits")
    folder, path = run.case("same_open_project")
    original = module.semantic_snapshot(path)
    page = run.page()
    cycles = []
    try:
        for index in range(args.rounds):
            run.queue_move(page, (1228,), "N-23")
            started = time.perf_counter()
            page.apply_button.click()
            seconds = time.perf_counter() - started
            module.require(page.queue.count() == 0, page.status.text())
            summary = run.summary(folder)
            module.require(summary.get("applied") is True, "The move was not applied")
            module.require(not summary.get("applied_overrides"), "An ordinary move used an exception")
            invariants = module.validate_applied(run.frames, module.read_frames(path), (1228,), "N-23", summary)
            undo_seconds = run.verify_undo(page, path, original)
            run.check_originals()
            cycles.append({"cycle": index + 1, "apply_seconds": seconds, "undo_seconds": undo_seconds,
                           "invariants": invariants, "undo_exact": True})
            print(f"REPEATED_EDIT {index + 1}: applied and exactly undone", flush=True)
    finally:
        run.close_case()
        run.check_originals()
    return {"status": "passed", "same_open_project_cycles": args.rounds, "cycles": cycles,
            "original_result_files_unchanged": True}


def repeat_currents(args, helpers):
    from qgis.core import QgsProcessingFeedback, QgsVectorLayer
    from ls_netontwerp_wizard.design_rate_profiles import K20_KEYS
    from ls_netontwerp_wizard.workflow import WorkflowRunner

    state = helpers.copy_prepared_state(args.source_state, args.output / "current_inputs")
    values = state["values"]
    runner = WorkflowRunner(values, lambda *_: None)
    points = QgsVectorLayer(runner._layer(state["import_gpkg"], values["layer_points"]), "Aansluitingen", "ogr")
    housing = QgsVectorLayer(runner._layer(state["housing_gpkg"], Path(state["housing_gpkg"]).stem), "Woningtypen", "ogr")
    assert points.isValid() and housing.isValid() and points.featureCount() == 2763
    fields = {"FLD_DOORLAAT": "field_passthrough", "FLD_GEBRUIK": "field_usage",
              "FLD_GAS": "field_gas", "FLD_WONINGTYPE": "field_building_type",
              "FLD_BOUWJAAR": "field_build_year"}
    options = {"VAL_1FASE_EXCEPTION": "one_phase_exception",
               "VAL_APPARTEMENT_ZONDER_DOORLAAT": "default_apartment",
               "VAL_BOUWJAAR_GRENS": "building_year_limit", "VAL_LIMIT_FASE": "phase_limit",
               "VAL_OPWEK_ZERO_IDS": "opwek_zero_ids", "VAL_OPWEK_ZERO_TEXT": "opwek_zero_text",
               "VAL_FALLBACK_LAAD": "fallback_laad"}
    tables = {key: values[key] for key in K20_KEYS if key in values}
    parameters = {"INPUT_LAYER": points, "INPUT_PANDEN": housing, "VAL_KADER": 2}
    parameters.update({target: values[source] for target, source in {**fields, **options}.items()})
    for key in ("woonhuis", "woonhuis_2022", "woonhuis_kabel", "woonhuis_kabel_2022",
                "woonhuis_opwek", "woonhuis_opwek_kabel", "amp", "type", "straat", "laad",
                "laad_kabel", "gas", "gas_kabel", "regex", "keywords"):
        parameters["MAT_" + key.upper()] = values["matrix_" + key]
    # Reuse one real processing algorithm instance to detect state leaking
    # between calculations. Each result gets its own normal GeoPackage sink.
    algorithm = runner._algorithm("current")
    summaries, snapshots, currents = [], [], []
    assert tables["k20_household"][:3] == ["1", "vrijstaand", "9.5"]
    changed_tables = json.loads(json.dumps(tables))
    changed_tables["k20_household"][2] = "10.5"
    for index, run_tables in enumerate((tables, changed_tables, tables), 1):
        output = args.output / f"current_{index}.gpkg"
        started = time.perf_counter()
        result = algorithm.processAlgorithm({**parameters, "VAL_K20_TABLES": json.dumps(run_tables), "OUTPUT": str(output)},
                                            runner.context, QgsProcessingFeedback())
        seconds = time.perf_counter() - started
        layer = QgsVectorLayer(result[algorithm.OUTPUT], "Resultaat", "ogr")
        assert layer.isValid() and layer.featureCount() == 2763
        records = list(layer.getFeatures())
        current = [float(feature["Hoogste Trafo"]) for feature in records]
        assert all(math.isfinite(value) and value > 0 for value in current)
        signature = (layer.fields().names(), [(feature.id(), feature.attributes(), bytes(feature.geometry().asWkb()))
                                             for feature in records])
        snapshots.append(signature)
        currents.append(current)
        summaries.append({"run": index, "framework": "2.0", "changed_household_rate": index == 2,
                          "seconds": seconds, "connections": len(current), "sum_current_a": sum(current)})
    assert snapshots[0] == snapshots[2], "Reverting settings did not exactly restore all output features"
    changed = sum(first != second for first, second in zip(currents[0], currents[1]))
    assert changed > 0, "Changing a Kader table did not affect any connection current"
    return {"status": "passed", "runs": summaries, "changed_current_connections": changed,
            "setting_change": {"table": "k20_household", "row": ["1", "vrijstaand"],
                               "column": "trafo", "from_a": 9.5, "to_a": 10.5},
            "reverted_settings_restore_exact_features": True,
            "same_algorithm_instance": True, "live_bag_fetch": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin-root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--source-state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scenario", choices=("plans", "edits", "currents"), required=True)
    parser.add_argument("--rounds", type=int, default=3, help="Repeat count for plans/edits; currents always tests three settings")
    parser.add_argument("--expect-plan-reuse", action="store_true")
    args = parser.parse_args()
    args.plugin_root, args.source_state, args.output = [path.resolve() for path in
        (args.plugin_root, args.source_state, args.output)]
    assert 1 <= args.rounds <= 20
    if args.scenario == "currents":
        args.rounds = 3
    source = json.loads(args.source_state.read_text())
    original_root = Path(source["result_dir"]).resolve()
    assert not args.output.exists(), "Use a new independent output directory"
    assert args.output != original_root and original_root not in args.output.parents
    helpers = load_test_module(Path(__file__).with_name("test_performance_integration.py"), "repeat_test_support")
    before = helpers.original_hashes(original_root)
    code_before = helpers.product_code_hashes(args.plugin_root)
    args.output.mkdir(parents=True)
    sys.path.insert(0, str(args.plugin_root))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")
    from qgis.PyQt.QtCore import QSettings
    from qgis.core import QgsApplication, QgsProject, Qgis
    QgsApplication.setOrganizationName("TechbaseRepeatUseValidation")
    QgsApplication.setApplicationName("Isolated")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(args.output / "settings"))
    app = QgsApplication([], False)
    app.initQgis()
    report = {"scenario": args.scenario, "plugin_root": str(args.plugin_root), "qgis": Qgis.QGIS_VERSION,
              "source_state": str(args.source_state), "rounds": args.rounds,
              "product_code_hashes": code_before, "status": "running"}
    exit_code = 1
    try:
        started = time.perf_counter()
        scenarios = {"plans": lambda: repeat_plan_saves(args, helpers),
                     "edits": lambda: repeat_edits(args),
                     "currents": lambda: repeat_currents(args, helpers)}
        report["result"] = scenarios[args.scenario]()
        report["seconds"] = time.perf_counter() - started
        report["status"], exit_code = "passed", 0
    except Exception:
        report["status"], report["traceback"] = "failed", traceback.format_exc()
        print(report["traceback"], flush=True)
    finally:
        QgsProject.instance().clear()
        report["original_files_checked"] = len(before)
        report["original_files_unchanged"] = helpers.original_hashes(original_root) == before
        report["product_code_unchanged_during_run"] = helpers.product_code_hashes(args.plugin_root) == code_before
        if not report["original_files_unchanged"] or not report["product_code_unchanged_during_run"]:
            report["status"], exit_code = "failed", 1
        (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
        print(json.dumps({key: value for key, value in report.items() if key != "product_code_hashes"},
                         ensure_ascii=False), flush=True)
    sys.stderr.flush()
    os._exit(exit_code)


if __name__ == "__main__":
    main()
