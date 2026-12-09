"""Opt-in full prepare benchmark with live PDOK capture or identical raw replay.

The recorded source contains every raw feature returned for the requested tile
rectangles, including the neighbor buffer. It is not the classified housing
output. Only the data source factory is replaced in replay mode; XML/Excel
import, neighborhood classification, Kader calculation and Scope remain real.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time
import traceback

from test_performance_integration import (
    Timings, compare_feature_tables, compare_housing_tables, original_hashes,
    product_code_hashes, sha256,
)


class RawBagCapture:
    def __init__(self, layer):
        self.layer = layer
        self.features = {}
        self.requests = []

    def __getattr__(self, key):
        return getattr(self.layer, key)

    def getFeatures(self, request):
        from qgis.core import QgsFeature
        self.requests.append(request.filterRect().toString(8))
        for feature in self.layer.getFeatures(request):
            self.features[feature.id()] = QgsFeature(feature)
            yield feature

    def save(self, folder):
        from qgis.core import QgsProject, QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes
        fields = self.layer.fields()
        memory = QgsVectorLayer(QgsWkbTypes.displayString(self.layer.wkbType()) +
            "?crs=" + self.layer.crs().authid(), "raw_bag", "memory")
        assert memory.dataProvider().addAttributes(list(fields))
        memory.updateFields()
        assert memory.dataProvider().addFeatures(list(self.features.values()))[0]
        path = folder / "raw_bag.gpkg"
        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName, options.layerName = "GPKG", "raw_bag"
        error, message, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(
            memory, str(path), QgsProject.instance().transformContext(), options)
        assert error == QgsVectorFileWriter.NoError, message
        manifest = {"field_names": fields.names(), "count": len(self.features),
                    "requested_rectangles": self.requests,
                    "source": "raw live PDOK WFS query responses, including requested neighbor buffers",
                    "sha256": sha256(path)}
        (folder / "raw_bag.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest


def raw_bag_replay(folder):
    from qgis.core import QgsFeature, QgsVectorLayer, QgsWkbTypes
    manifest = json.loads((folder / "raw_bag.json").read_text())
    path = folder / "raw_bag.gpkg"
    assert sha256(path) == manifest["sha256"]
    saved = QgsVectorLayer(str(path) + "|layername=raw_bag", "raw", "ogr")
    assert saved.isValid() and saved.featureCount() == manifest["count"]
    # GPKG supplies an extra fid column. Restore the original WFS schema, so
    # replay never changes which fields are classified or written downstream.
    fields = [saved.fields().field(name) for name in manifest["field_names"]]
    memory = QgsVectorLayer(QgsWkbTypes.displayString(saved.wkbType()) +
        "?crs=" + saved.crs().authid(), "raw_bag_replay", "memory")
    assert memory.dataProvider().addAttributes(fields)
    memory.updateFields()
    records = []
    for source in saved.getFeatures():
        record = QgsFeature(memory.fields())
        record.setGeometry(source.geometry())
        record.setAttributes([source[name] for name in manifest["field_names"]])
        records.append(record)
    assert memory.dataProvider().addFeatures(records)[0]
    memory.dataProvider().createSpatialIndex()
    return memory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin-root", type=Path, required=True)
    parser.add_argument("--source-state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--raw-bag-replay", type=Path)
    parser.add_argument("--compare-report", type=Path)
    args = parser.parse_args()
    args.plugin_root, args.source_state, args.output = [path.resolve() for path in
        (args.plugin_root, args.source_state, args.output)]
    if args.output.exists():
        raise ValueError("Gebruik een nieuwe uitvoermap.")
    source = json.loads(args.source_state.read_text())
    original_root = Path(source["result_dir"]).resolve()
    if args.output == original_root or original_root in args.output.parents:
        raise ValueError("Bewaar de meting buiten het originele resultaat.")
    before = original_hashes(original_root)
    args.output.mkdir(parents=True)
    sys.path.insert(0, str(args.plugin_root))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from qgis.core import QgsApplication, QgsProject, QgsVectorLayer, Qgis
    app = QgsApplication([], False)
    app.initQgis()
    app.setOrganizationName("TechbasePerformancePrepare")
    app.setApplicationName("Isolated")
    from ls_netontwerp_wizard.plugin import WorkflowRunner
    from ls_netontwerp_wizard.test_den_dungen_scope_integration import configure_environment_network
    configure_environment_network()
    values = source["values"]
    values.update(output=str(args.output / "generated"), open_project=False,
                  use_3dbag=False, auto_cpu_threads=False, cpu_threads=4)
    source_hashes = {key: sha256(values[key]) for key in ("xml", "excel")}
    code_before = product_code_hashes(args.plugin_root)
    replay_before = sha256(args.raw_bag_replay / "raw_bag.gpkg") if args.raw_bag_replay else None
    calculation_settings = {key: value for key, value in values.items() if key != "output"}
    timing = Timings(args.output, False)
    runner = WorkflowRunner(values, timing.progress)
    phases, captures = {}, []
    original_run = runner._run_algorithm
    original_algorithm = runner._algorithm
    def algorithm(key):
        result = original_algorithm(key)
        if hasattr(result, "create_pdok_panden_layer"):
            original_factory = result.create_pdok_panden_layer
            def source_factory():
                if args.raw_bag_replay:
                    return raw_bag_replay(args.raw_bag_replay.resolve())
                capture = RawBagCapture(original_factory())
                captures.append(capture)
                return capture
            result.create_pdok_panden_layer = source_factory
        return result
    def run_algorithm(key, *positional, **keywords):
        started = time.perf_counter()
        try:
            return original_run(key, *positional, **keywords)
        finally:
            phases[key] = phases.get(key, 0.0) + time.perf_counter() - started
            print(f"PREPARE_PHASE {key}: {phases[key]:.6f}s", flush=True)
    runner._algorithm, runner._run_algorithm = algorithm, run_algorithm
    report = {"plugin_root": str(args.plugin_root), "qgis": Qgis.QGIS_VERSION,
              "bag_input": "raw captured PDOK replay; live network excluded" if args.raw_bag_replay else "live PDOK with raw response capture",
              "raw_bag_replay": str(args.raw_bag_replay) if args.raw_bag_replay else "",
              "source_state": str(args.source_state), "threads": 4, "phases": phases,
              "settings": values, "calculation_settings": calculation_settings,
              "source_hashes": source_hashes, "product_code_hashes": code_before,
              "raw_bag_replay_sha256": replay_before}
    exit_code = 1
    try:
        started = time.perf_counter()
        state = runner.prepare()
        report["elapsed_seconds"] = time.perf_counter() - started
        report["state"] = {key: state[key] for key in ("result_dir", "work_project", "points_gpkg", "points_layer", "housing_gpkg", "import_gpkg", "state_file")}
        points = QgsVectorLayer(state["points_gpkg"] + "|layername=" + state["points_layer"], "points", "ogr")
        assert points.isValid()
        currents = [float(feature["Hoogste Trafo"]) for feature in points.getFeatures()]
        assert len(currents) == 2763 and min(currents) > 0
        assert QgsProject.instance().layoutManager().layoutByName("Scope") is not None
        report["validation"] = {"connections": len(currents), "positive_currents": len(currents),
                                "sum_current_a": sum(currents), "scope_layout_present": True}
        if captures:
            assert len(captures) == 1
            report["raw_bag_capture"] = captures[0].save(args.output)
        if args.compare_report:
            reference = json.loads(args.compare_report.read_text())
            assert reference["calculation_settings"] == calculation_settings, "Berekeningsinstellingen verschillen"
            assert reference["source_hashes"] == source_hashes, "XML/Excel-invoer verschilt"
            assert reference["raw_bag_replay_sha256"] == replay_before, "Ruwe BAG-invoer verschilt"
            report["same_settings_and_inputs_as_reference"] = True
            report["comparison"] = {}
            for key in ("points_gpkg", "housing_gpkg", "import_gpkg"):
                compare = compare_housing_tables if key == "housing_gpkg" else compare_feature_tables
                compared = compare(reference["state"][key], state[key])
                report["comparison"][key] = compared
                assert compared["equal"], (key, compared)
        report["status"] = "passed"
        exit_code = 0
    except Exception:
        report["status"] = "failed"
        report["traceback"] = traceback.format_exc()
        print(report["traceback"], flush=True)
    finally:
        failures = []
        try:
            report["original_files_unchanged"] = original_hashes(original_root) == before
            report["original_files_checked"] = len(before)
            report["xml_excel_unchanged"] = {key: sha256(values[key]) for key in source_hashes} == source_hashes
            report["product_code_unchanged_during_run"] = product_code_hashes(args.plugin_root) == code_before
            report["raw_bag_replay_unchanged"] = (not args.raw_bag_replay or
                sha256(args.raw_bag_replay / "raw_bag.gpkg") == replay_before)
            for key in ("original_files_unchanged", "xml_excel_unchanged",
                        "product_code_unchanged_during_run", "raw_bag_replay_unchanged"):
                if not report[key]:
                    failures.append(key)
        except Exception:
            failures.append(traceback.format_exc())
        if failures:
            report["audit_failures"], report["status"], exit_code = failures, "failed", 1
        report["progress_callback_calls"] = timing.progress_calls
        timing.save(force=True)
        (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({key: value for key, value in report.items()
                         if key not in ("settings", "calculation_settings", "product_code_hashes")},
                        ensure_ascii=False), flush=True)
        QgsProject.instance().clear()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(exit_code)


if __name__ == "__main__":
    main()
