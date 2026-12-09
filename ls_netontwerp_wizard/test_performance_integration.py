"""Opt-in native-QGIS performance/equivalence run on copied prepared inputs.

This runs the real plugin WorkflowRunner, including normal optimizations,
validation, layouts and exports. It never opens the supplied original project.
Run old and new plugin roots in separate fresh processes with identical options.
``--offline-background`` disables the online tile mosaic for a repeatable local
comparison. It leaves all calculations, vector drawing, layouts and exports
intact and records this limitation explicitly in the report.
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
from pathlib import Path
import pickle
import runpy
import shutil
import sqlite3
import sys
import tempfile
import time
import traceback
from threading import RLock


def install_offline_network_guard(audit_file):
    """Prevent Python and QGIS HTTP requests, including native XYZ rendering.

    The guard is used only by the explicit local integration mode. Attempts
    are recorded without URLs, coordinates or project data. The ordinary
    calculations and QGIS project worker are not replaced.
    """
    import socket
    from qgis.PyQt.QtCore import QUrl
    from qgis.core import QgsNetworkAccessManager

    audit_file = Path(audit_file)
    audit_file.write_text("", encoding="utf-8")

    def record(kind):
        with audit_file.open("a", encoding="utf-8") as stream:
            stream.write(kind + "\n")

    def preprocess(request):
        if request.url().scheme().casefold() not in ("", "file", "data", "qrc", "about"):
            record("qgis_external_request_blocked")
            request.setUrl(QUrl())

    def audit(event, arguments):
        if event == "socket.getaddrinfo":
            record("python_dns_request_blocked")
            raise PermissionError("Online requests are disabled in this integration test")
        if event == "socket.connect" and arguments[0].family in (socket.AF_INET, socket.AF_INET6):
            record("python_external_connection_blocked")
            raise PermissionError("Online requests are disabled in this integration test")

    processor = QgsNetworkAccessManager.setRequestPreprocessor(preprocess)
    sys.addaudithook(audit)
    return processor


def offline_project_worker():
    """Run the unmodified project worker with outbound requests disabled."""
    arguments = sys.argv[2:]
    if arguments[0] == "-u":
        arguments = arguments[1:]
    script, output = arguments[:2]
    assert Path(script).name == "qgis_project_runner.py"
    # Register the static request preprocessor before the real worker creates
    # its own QgsApplication. An existing application would invalidate the
    # worker's isolation check, even in this separate Python process.
    install_offline_network_guard(Path(output) / "offline_worker_network.log")
    sys.argv = arguments
    runpy.run_path(script, run_name="__main__")


def sha256(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(data)
    return value.hexdigest()


def original_hashes(folder):
    return {str(p.relative_to(folder)): sha256(p) for p in sorted(folder.rglob("*"))
            if p.is_file() and not p.name.endswith(("-shm", "-wal"))}


def osm_cache_signature():
    cache = Path(tempfile.gettempdir()) / "laagspanning_clustering_osm_tiles"
    files = {str(path.relative_to(cache)): sha256(path) for path in sorted(cache.rglob("*.png"))}
    payload = json.dumps(files, sort_keys=True).encode("utf-8")
    return {"tiles": len(files), "content_signature": hashlib.sha256(payload).hexdigest()}


def product_code_hashes(root):
    plugin = root / "ls_netontwerp_wizard"
    return {str(path.relative_to(root)): sha256(path) for path in sorted(plugin.rglob("*.py"))
            if not path.name.startswith("test_")}


def copy_prepared_state(source_file, output):
    source = json.loads(source_file.read_text(encoding="utf-8"))
    source_root = Path(source["result_dir"]).resolve()
    if output.exists():
        raise ValueError("Gebruik een nieuwe uitvoermap; eerdere meetresultaten worden niet overschreven.")
    if output == source_root or source_root in output.parents:
        raise ValueError("De uitvoer moet buiten de originele resultaatmap staan.")
    output.mkdir(parents=True)
    state = json.loads(json.dumps(source))
    state.update(result_dir=str(output), work_project=str(output / "LS_netontwerp_werkproject.qgz"),
                 clustering_dir=str(output / "05_clustering"), scope_template="",
                 state_file=str(output / "ls_netontwerp_workflow.json"),
                 status="ontwerpstroom_controleren", final_project="", warnings=[])
    for key in ("import_gpkg", "housing_gpkg", "points_gpkg", "plan_gpkg"):
        if source.get(key):
            original = Path(source[key])
            target = output / original.name
            shutil.copy2(original, target)
            state[key] = str(target)
    for key in ("repair_trenches", "neighborhood_uri"):
        uri = str(source.get(key, ""))
        if uri:
            filename, separator, options = uri.partition("|")
            original = Path(filename)
            target = output / original.name
            shutil.copy2(original, target)
            state[key] = str(target) + (separator + options if separator else "")
    state["values"].update(output=str(output), open_project=False,
        plan=(state["plan_gpkg"] + "|layername=plangebied") if state.get("plan_gpkg") else "",
        neighborhood=state.get("neighborhood_uri", ""))
    return state


class Timings:
    """Low-overhead observational wrappers; no numerical results are replaced."""
    def __init__(self, output, capture):
        self.output, self.capture = output, capture
        self.stats, self.events = {}, []
        self.started = time.perf_counter()
        self.lock = RLock()
        self.last_saved = 0.0
        self.progress_calls = 0
        self.last_message, self.last_percent = None, None

    def save(self, force=False):
        with self.lock:
            now = time.perf_counter()
            if not force and now - self.last_saved < .5:
                return
            data = {"elapsed_seconds": time.perf_counter() - self.started,
                    "functions": self.stats, "events": self.events,
                    "progress_callback_calls": self.progress_calls}
            pending = self.output / "timings.pending.json"
            pending.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            pending.replace(self.output / "timings.json")
            self.last_saved = now

    def progress(self, percent, message):
        self.progress_calls += 1
        if message == self.last_message and self.last_percent is not None and abs(percent - self.last_percent) < 1:
            return
        elapsed = time.perf_counter() - self.started
        self.events.append({"seconds": elapsed, "percent": percent, "message": str(message)})
        print(f"[{elapsed:8.2f}s] {percent:5.1f}% {message}", flush=True)
        self.last_message, self.last_percent = message, percent
        self.save()

    def wrap(self, owner, name, key=None, engine=None):
        original = getattr(owner, name, None)
        if not callable(original):
            return
        key = key or name
        @functools.wraps(original)
        def timed(*args, **kwargs):
            if self.capture and name == "solve_greedy_voronoi_connected_assignment":
                path = self.output / "solver_input.pkl"
                if not path.exists():
                    settings = {k: v for k, v in vars(engine).items()
                                if k.isupper() and isinstance(v, (str, bool, int, float, type(None)))}
                    with path.open("wb") as stream:
                        pickle.dump({"function": name, "args": args, "kwargs": kwargs,
                                     "settings": settings}, stream, protocol=pickle.HIGHEST_PROTOCOL)
                    print(f"SOLVER_CAPTURE {path}", flush=True)
            started = time.perf_counter()
            try:
                return original(*args, **kwargs)
            finally:
                elapsed = time.perf_counter() - started
                with self.lock:
                    stat = self.stats.setdefault(key, {"calls": 0, "seconds": 0.0, "max_seconds": 0.0})
                    stat["calls"] += 1
                    stat["seconds"] += elapsed
                    stat["max_seconds"] = max(stat["max_seconds"], elapsed)
                    if key.endswith("dijkstra"):
                        indices = kwargs.get("indices")
                        if indices is not None:
                            import numpy as np
                            stat["source_rows"] = stat.get("source_rows", 0) + int(np.asarray(indices).size)
                    if elapsed >= .2 and not key.endswith("dijkstra"):
                        print(f"TIMING {key}: {elapsed:.3f}s", flush=True)
                        self.save()
        setattr(owner, name, timed)

    def instrument_engine(self, engine):
        for name in ("main", "extract_design_current", "make_equipment_network_links",
                     "make_apartment_trenches", "make_missing_connection_links",
                     "node_cable_network", "build_network", "network_distance_matrix",
                     "solve_facility_selection", "solve_fixed_assignment",
                     "solve_cable_connected_assignment", "solve_greedy_voronoi_connected_assignment",
                     "build_exclusive_routes", "make_cable_based_cluster_polygons",
                     "partition_cluster_overlaps", "transfer_unanchored_area_fragments",
                     "write_layers", "osm_tile_background", "make_map"):
            self.wrap(engine, name, engine=engine)
        return engine


def validate_result(result, state):
    from qgis.core import QgsProject, QgsVectorLayer
    assert result["presentation_complete"], result
    for key in ("project", "geopackage", "pdf", "png"):
        path = Path(result[key])
        assert path.is_file() and path.stat().st_size > 0, (key, path)
    points = QgsVectorLayer(result["geopackage"] + "|layername=aansluitingen_geclusterd", "points", "ogr")
    stations = QgsVectorLayer(result["geopackage"] + "|layername=stations_ontwerp", "stations", "ogr")
    assert points.isValid() and stations.isValid()
    features, station_features = list(points.getFeatures()), list(stations.getFeatures())
    source = QgsVectorLayer(state["points_gpkg"] + "|layername=" + state["points_layer"], "source", "ogr")
    expected = {str(f["id"]): f for f in source.getFeatures()}
    assert set(expected) == {str(f["Orig_ID"]) for f in features}
    for feature in features:
        original = expected[str(feature["Orig_ID"])]
        assert float(original[state["values"]["field_design_current"]]) == float(feature["Ontwerp_A"])
        assert str(original["master_asset_id"]) == str(feature["Master_asset_id"])
        assert original.geometry().equals(feature.geometry())
    assert len({str(f["Orig_ID"]) for f in features}) == len(features)
    assert all(float(f["Belast_A"]) <= float(f["Max_A"]) + 1e-5 for f in station_features)
    assert all(float(f["Route_m"]) <= float(state["values"]["max_route"]) + 1e-5 for f in features)
    project = QgsProject.instance()
    assert project.read(result["project"])
    invalid = [layer.name() for layer in project.mapLayers().values()
               if isinstance(layer, QgsVectorLayer) and not layer.isValid()]
    assert not invalid, invalid
    layouts = [layout.name() for layout in project.layoutManager().layouts()]
    assert {"Clustering overzicht", "Scope"}.issubset(layouts)
    return {"connections": len(features), "stations": len(station_features),
            "sum_current_a": sum(float(f["Ontwerp_A"]) for f in features),
            "max_route_m": max(float(f["Route_m"]) for f in features),
            "max_utilization_percent": max(float(f["Benut_pct"]) for f in station_features),
            "unique_source_ids": True, "capacity_limits_passed": True,
            "source_ids_currents_assets_and_geometry_preserved": True,
            "route_limits_passed": True, "all_vector_layers_valid": True, "layouts": layouts}


def feature_table_contents(path):
    with sqlite3.connect("file:" + str(Path(path).resolve()) + "?mode=ro", uri=True) as db:
        tables = [row[0] for row in db.execute(
            "SELECT table_name FROM gpkg_contents WHERE data_type='features' ORDER BY table_name")]
        result = {}
        for name in tables:
            quoted = '"' + name.replace('"', '""') + '"'
            schema = list(db.execute("PRAGMA table_info(" + quoted + ")"))
            result[name] = (schema, list(db.execute("SELECT * FROM " + quoted + " ORDER BY 1")))
        return result


def compare_feature_tables(first, second):
    """Compare all feature schemas and values, including stored geometry bytes."""
    old, new = feature_table_contents(first), feature_table_contents(second)
    differences = [name for name in sorted(set(old) | set(new)) if old.get(name) != new.get(name)]
    return {"equal": not differences, "different_tables": differences,
            "tables": {name: len(value[1]) for name, value in new.items()},
            "comparison": "every feature table: exact schema, row IDs, all attributes and geometry bytes"}


def compare_housing_tables(first, second):
    """Allow only the documented parallel tile-completion order to differ.

    Every original attribute and geometry remains exact. Duplicated BAG keys
    stay as separate rows, so canonicalization cannot hide dropped features.
    """
    old, new = feature_table_contents(first), feature_table_contents(second)
    differences, tables = [], {}
    for name in sorted(set(old) | set(new)):
        if name not in old or name not in new:
            differences.append(name)
            continue
        schema, rows = old[name]
        new_schema, new_rows = new[name]
        names = [column[1] for column in schema]
        stable_name = next((field for field in names if field.casefold() == "identificatie"), None)
        assert stable_name is not None, "Woningtypen missen de stabiele BAG-identificatie"
        fid_indices = {index for index, column in enumerate(schema)
                       if column[1].casefold() == "fid" and column[5] == 1}
        assert len(fid_indices) == 1, "Onverwachte interne FID-kolom in woningtypen"
        columns = [index for index in range(len(schema)) if index not in fid_indices]
        key_index = columns.index(names.index(stable_name))
        def canonical(records):
            values = [tuple(row[index] for index in columns) for row in records]
            return sorted(values, key=lambda row: (str(row[key_index]), repr(row)))
        equal = schema == new_schema and canonical(rows) == canonical(new_rows)
        if not equal:
            differences.append(name)
        tables[name] = {"features": len(new_rows), "stable_key": stable_name,
                        "internal_fids_and_order_equal": old[name] == new[name]}
    return {"equal": not differences, "different_tables": differences, "tables": tables,
            "comparison": "exact schema and every attribute/geometry keyed by BAG-identificatie; only generated FID/insertion order may differ"}


def png_pixels(path):
    from PIL import Image
    with Image.open(path) as source:
        dpi = source.info.get("dpi")
        image = source.convert("RGBA")
        digest = hashlib.sha256()
        # Bound temporary byte buffers while verifying the full 600-dpi image.
        for top in range(0, image.height, 128):
            digest.update(image.crop((0, top, image.width, min(top + 128, image.height))).tobytes())
        return {"size": list(image.size), "dpi": list(dpi) if dpi else None,
                "rgba_pixel_sha256": digest.hexdigest()}


def compare_png_pixels(first, second):
    old, new = png_pixels(first), png_pixels(second)
    return {"equal": old == new, "baseline": old, "candidate": new,
            "comparison": "every decoded RGBA pixel, image dimensions and DPI"}


def independent_network_validation(gpkg):
    """Validate stored linework without calling the production routing functions."""
    import geopandas as gpd
    import networkx as nx
    import numpy as np
    from scipy.spatial import cKDTree
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    frames = {name: gpd.read_file(gpkg, layer=name) for name in
              ("aansluitingen_geclusterd", "stations_ontwerp", "cluster_kabelroutes", "sleuven_genood")}
    points, stations, routes, trenches = [frames[name] for name in frames]
    def parts(geometry):
        if geometry is None or geometry.is_empty:
            return
        if geometry.geom_type == "LineString":
            yield geometry
        elif hasattr(geometry, "geoms"):
            for part in geometry.geoms:
                yield from parts(part)
    def segments(geometry):
        for line in parts(geometry):
            for first, second in zip(line.coords[:-1], line.coords[1:]):
                left, right = tuple(np.round(first[:2], 1)), tuple(np.round(second[:2], 1))
                if left != right:
                    yield left, right
    all_nodes, physical_edges = set(), set()
    for geometry in trenches.geometry:
        for left, right in segments(geometry):
            all_nodes.update((left, right))
        for line in parts(geometry):
            for first, second in zip(line.coords[:-1], line.coords[1:]):
                physical_edges.add(tuple(sorted((tuple(first[:2]), tuple(second[:2])))))
    node_list = sorted(all_nodes)
    tree = cKDTree(node_list)
    physical_lines = physical_tree = None
    shared = outside = 0.0
    checked = 0
    unreachable = []
    for index, row in routes.iterrows():
        for line in parts(row.geometry):
            for first, second in zip(line.coords[:-1], line.coords[1:]):
                edge = tuple(sorted((tuple(first[:2]), tuple(second[:2]))))
                if edge in physical_edges:
                    continue
                if physical_tree is None:
                    physical_lines = [LineString(edge) for edge in physical_edges]
                    physical_tree = STRtree(physical_lines)
                segment = LineString(edge)
                nearby = physical_tree.query(segment, predicate="dwithin", distance=1e-7)
                if len(nearby):
                    nearby_union = unary_union([physical_lines[int(index)] for index in nearby])
                    outside += float(segment.difference(nearby_union.buffer(1e-7)).length)
                else:
                    outside += float(segment.length)
        for later in routes.geometry.iloc[index + 1:]:
            shared += float(row.geometry.intersection(later).length)
        station = stations.loc[stations.Cluster == row.Cluster].iloc[0]
        anchor = (round(float(station.Net_X), 1), round(float(station.Net_Y), 1))
        graph = nx.Graph()
        graph.add_node(anchor)
        graph.add_edges_from(segments(row.geometry))
        component = nx.node_connected_component(graph, anchor)
        selected = points.loc[points.Cluster == row.Cluster]
        assert abs(float(selected.Ontwerp_A.sum()) - float(station.Belast_A)) < 1e-7
        for point in selected.itertuples():
            candidates = tree.query_ball_point((point.geometry.x, point.geometry.y), float(point.Snap_m) + 1e-6)
            if not any(node_list[index] in component for index in candidates):
                unreachable.append(str(point.Orig_ID))
            checked += 1
    assert checked == len(points), (checked, len(points))
    assert not unreachable, unreachable
    assert shared < 1e-6, shared
    assert outside < 1e-5, outside
    return {"connections_checked": checked, "unreachable": unreachable,
            "shared_route_m": shared, "route_outside_network_m": outside,
            "method": "independent graphs from stored route vertices; station anchors and original snap distances"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin-root", type=Path, required=True)
    parser.add_argument("--source-state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--capture-solver", action="store_true")
    parser.add_argument("--observe-functions", action="store_true")
    parser.add_argument("--compare-output", type=Path)
    parser.add_argument("--compare-map", type=Path)
    parser.add_argument("--offline-background", action="store_true",
                        help="Do not request online map tiles; compare the local vector maps only")
    args = parser.parse_args()
    args.plugin_root, args.source_state, args.output = [p.resolve() for p in
        (args.plugin_root, args.source_state, args.output)]
    sys.path.insert(0, str(args.plugin_root))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from qgis.core import QgsApplication, QgsProject, Qgis
    app = QgsApplication([], False)
    app.initQgis()
    app.setOrganizationName("TechbasePerformanceValidation")
    app.setApplicationName("Isolated")
    from ls_netontwerp_wizard.plugin import WorkflowRunner
    from ls_netontwerp_wizard.test_den_dungen_scope_integration import configure_environment_network
    from ls_netontwerp_wizard import automatic_clustering_optimization
    if not args.offline_background:
        configure_environment_network()
    original_root = Path(json.loads(args.source_state.read_text())["result_dir"]).resolve()
    before = original_hashes(original_root)
    state = copy_prepared_state(args.source_state, args.output)
    if args.offline_background:
        install_offline_network_guard(args.output / "offline_main_network.log")
    cache_before = osm_cache_signature()
    code_before = product_code_hashes(args.plugin_root)
    timing = Timings(args.output, args.capture_solver)
    observe = args.observe_functions or args.capture_solver
    if observe:
        timing.wrap(automatic_clustering_optimization, "dijkstra", key="optimized.dijkstra")
    runner = WorkflowRunner(state["values"], timing.progress)
    runner._initialize_work_project(args.output)
    original_algorithm = runner._algorithm
    offline_background_calls = []
    def observed_algorithm(key):
        algorithm = original_algorithm(key)
        if key == "clustering" and (observe or args.offline_background):
            loader = algorithm._load_engine
            def observed_engine():
                engine = loader()
                if args.offline_background:
                    def local_map_only(*_args, **_kwargs):
                        offline_background_calls.append(True)
                        engine.log("Lokale integratietest: online kaartachtergrond uitgeschakeld.")
                        return None
                    engine.osm_tile_background = local_map_only
                return timing.instrument_engine(engine) if observe else engine
            algorithm._load_engine = observed_engine
            if args.offline_background:
                original_command = algorithm._qgis_python_command
                algorithm._qgis_python_command = lambda: [
                    *original_command(), "-u", str(Path(__file__).resolve()), "--offline-worker"
                ]
        if key == "clustering" and observe:
            timing.wrap(algorithm, "_write_clean_source", key="processing.input_snapshots")
            timing.wrap(algorithm, "_create_qgis_project_with_retries", key="processing.project_exports")
        return algorithm
    runner._algorithm = observed_algorithm
    report = {"plugin_root": str(args.plugin_root), "qgis": Qgis.QGIS_VERSION,
              "source_state": str(args.source_state), "threads": state["values"].get("cpu_threads"),
              "input_mode": "copied prepared inputs and cached BAG; default new work Scope",
              "online_map_background": not args.offline_background,
              "observational_timers": observe, "settings": state["values"],
              "osm_cache_before": cache_before, "product_code_hashes": code_before}
    exit_code = 1
    try:
        started = time.perf_counter()
        result = runner.cluster(state)
        report["elapsed_seconds"] = time.perf_counter() - started
        report["result"] = result
        if args.offline_background:
            assert offline_background_calls, "The requested local map background was not used"
        report["validation"] = validate_result(result, state)
        report["network_validation"] = independent_network_validation(result["geopackage"])
        if args.compare_output:
            report["comparison"] = compare_feature_tables(args.compare_output, result["geopackage"])
            assert report["comparison"]["equal"], report["comparison"]
        if args.compare_map:
            report["map_comparison"] = compare_png_pixels(args.compare_map, result["png"])
            assert report["map_comparison"]["equal"], report["map_comparison"]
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
            report["product_code_unchanged_during_run"] = product_code_hashes(args.plugin_root) == code_before
            report["osm_cache_after"] = osm_cache_signature()
            for key in ("original_files_unchanged", "product_code_unchanged_during_run"):
                if not report[key]:
                    failures.append(key)
        except Exception:
            failures.append(traceback.format_exc())
        if failures:
            report["audit_failures"], report["status"], exit_code = failures, "failed", 1
        report["progress_callback_calls"] = timing.progress_calls
        report["offline_background_calls"] = len(offline_background_calls)
        if args.offline_background:
            reports = list(args.output.rglob("offline_*_network.log"))
            report["offline_network_guards"] = {
                str(path.relative_to(args.output)): path.read_text().splitlines() for path in reports
            }
            report["external_network_requests_prevented"] = sum(
                len(lines) for lines in report["offline_network_guards"].values())
            if not any(path.name == "offline_worker_network.log" for path in reports):
                report["status"], exit_code = "failed", 1
                report.setdefault("audit_failures", []).append("Offline worker guard was not installed")
        timing.save(force=True)
        (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in report.items() if k not in ("settings", "product_code_hashes")}, ensure_ascii=False), flush=True)
        QgsProject.instance().clear()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(exit_code)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--offline-worker"]:
        offline_project_worker()
    else:
        main()
