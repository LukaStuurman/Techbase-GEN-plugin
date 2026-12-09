"""Opt-in native QGIS integration checks on a copy of the Den Dungen result.

This is deliberately not a synthetic unit test or a full clustering rerun.
Supply the existing clustering_ontwerp.gpkg from the Den Dungen validation and
an independent, writable work directory. Every scenario creates a fresh copy
and a new QGZ; the original project and its absolute references are never read.

Example (with the runtime's numerical dependencies on PYTHONPATH):
    QT_QPA_PLATFORM=offscreen /usr/bin/python3 -B \
      ls_netontwerp_wizard/test_cluster_editing_integration.py \
      --source /path/to/05_clustering/clustering_ontwerp.gpkg \
      --workdir /path/to/independent-validation

The JSON report records timings, actual diagnostics and source-file hashes.
Qt dialogs are real widgets; the explicit Yes/No answers in the override test
are delivered to the real QMessageBox through a QTimer. No engine, provider,
worker, apply, undo, or confirmation implementation is mocked.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import time
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("LS_NETONTWERP_THREADS", "2")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

TABLES = {
    "connections": "aansluitingen_geclusterd",
    "stations": "stations_ontwerp",
    "areas": "clustergebieden",
    "routes": "cluster_kabelroutes",
    "cables": "sleuven_genood",
    "plan": "plangebied",
}
LAYER_NAMES = {
    "connections": "Aansluitingen geclusterd",
    "stations": "Stations ontwerp",
    "areas": "Clustergebieden",
    "routes": "Kabelroutes per cluster",
    "cables": "Sleuven geknipt/genood",
    "plan": "Plangebied",
}
DERIVED_CONNECTION_FIELDS = {
    "Cluster", "Stat_type", "Stat_KVA", "Max_A", "Clust_A", "Benut_pct",
    "Route_m", "Snap_m",
}
ALL_OVERRIDES = {"station_capacity", "max_route", "shared_routes", "cluster_exclaves"}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_frames(path):
    import geopandas as gpd
    result = {}
    for key, table in TABLES.items():
        frame = gpd.read_file(path, layer=table, fid_as_index=True)
        frame["__src_fid"] = frame.index.astype(int)
        result[key] = frame.reset_index(drop=True)
    return result


def semantic_snapshot(path):
    """Hash feature values independently of SQLite layout and GPKG envelopes."""
    import shapely
    digest = {}
    with sqlite3.connect(f"file:{Path(path)}?mode=ro", uri=True) as db:
        geometry_columns = dict(db.execute(
            "SELECT table_name,column_name FROM gpkg_geometry_columns"
        ))
        for table, geom_column in sorted(geometry_columns.items()):
            quote = '"' + table.replace('"', '""') + '"'
            schema = db.execute(f"PRAGMA table_info({quote})").fetchall()
            columns = [row[1] for row in schema]
            primary = next(row[1] for row in schema if row[5])
            geom_index = columns.index(geom_column)
            checksum = hashlib.sha256(json.dumps(schema).encode())
            count = 0
            select_columns = ",".join('"' + name.replace('"', '""') + '"' for name in columns)
            for record in db.execute(f'SELECT {select_columns} FROM {quote} ORDER BY "{primary}"'):
                values = list(record)
                blob = values[geom_index]
                if blob is not None:
                    blob = bytes(blob)
                    if blob[:2] == b"GP":
                        envelope = {0: 0, 1: 4, 2: 6, 3: 6, 4: 8}[(blob[3] >> 1) & 7]
                        blob = blob[8 + 8 * envelope:]
                    values[geom_index] = shapely.normalize(shapely.from_wkb(blob)).wkb_hex
                checksum.update(json.dumps(values, ensure_ascii=False, default=str).encode())
                count += 1
            digest[table] = {"sha256": checksum.hexdigest(), "count": count, "fields": columns}
    return digest


def overlap_lengths(routes):
    result = {}
    rows = list(routes.itertuples())
    for first, a in enumerate(rows):
        for b in rows[first + 1:]:
            length = float(a.geometry.intersection(b.geometry).length)
            if length > .01:
                result[" / ".join(sorted((str(a.Cluster), str(b.Cluster))))] = length
    return result


def assert_route_connected(geometry, station_point, members):
    """Rebuild connectivity from result linework, without an engine helper."""
    import networkx as nx
    import numpy as np
    from scipy.spatial import cKDTree
    graph = nx.Graph()
    parts = [geometry] if geometry.geom_type == "LineString" else list(geometry.geoms)
    for part in parts:
        # Use the network's documented decimetre precision. NumPy's vector
        # rounding keeps half-decimetre junctions consistent with the source
        # network; Python's scalar round can split those same junctions.
        coordinates = [tuple(row[:2]) for row in np.round(np.asarray(part.coords, dtype=float), 1)]
        graph.add_edges_from(zip(coordinates[:-1], coordinates[1:]))
    require(bool(graph), "A changed cluster has no physical route edges.")
    nodes = list(graph)
    tree = cKDTree(np.asarray(nodes))
    station_distance, station_index = tree.query([station_point.x, station_point.y])
    require(station_distance <= .21, "The actual station has no vertex on its result route.")
    reachable = nx.node_connected_component(graph, nodes[int(station_index)])
    for member in members.itertuples():
        distance, index = tree.query([member.geometry.x, member.geometry.y])
        require(distance <= .21 and nodes[int(index)] in reachable,
                f"Connection {member.Index} is missing from its station's connected route.")
    return len(members)


def assert_diagnostics(diagnostics, selected, expected_code=None):
    from shapely import wkt
    issues = diagnostics.get("issues", [])
    require(bool(issues), "The failed operation supplied no structured diagnosis.")
    if expected_code:
        require(any(item.get("code") == expected_code for item in issues),
                f"Expected {expected_code}; got {[item.get('code') for item in issues]}")
    reported_ids = set()
    for issue in issues:
        for field in ("code", "rule", "message", "location", "remedy"):
            require(bool(issue.get(field)), f"The diagnosis lacks {field}: {issue}")
        require(issue.get("crs") == "EPSG:28992", "Diagnostic geometry has no explicit RD CRS.")
        require(bool(issue.get("geometry_wkt")), "The diagnosis cannot be located on the map.")
        require(not wkt.loads(issue["geometry_wkt"]).is_empty, "Empty diagnostic geometry.")
        reported_ids.update(map(int, issue.get("connection_ids", [])))
    require(set(selected).issubset(reported_ids), "Diagnostic IDs lost the selected source FIDs.")


def validate_applied(before, after, ids, target, summary):
    """Check observable design invariants without reusing the routing algorithm."""
    import numpy as np
    import pandas as pd
    from shapely.ops import unary_union

    old = before["connections"].set_index("__src_fid").sort_index()
    new = after["connections"].set_index("__src_fid").sort_index()
    require(old.index.equals(new.index), "An original connection disappeared or was duplicated.")
    require(len(new) == 2763, "This test expects the complete 2,763-point Den Dungen result.")
    stable = [name for name in old.columns
              if name not in DERIVED_CONNECTION_FIELDS | {"geometry"}]
    pd.testing.assert_frame_equal(old[stable], new[stable], check_dtype=False)
    require(all(a.equals_exact(b, 1e-8) for a, b in zip(old.geometry, new.geometry)),
            "Moving a cluster assignment changed connection coordinates.")
    changed_ids = set(new.index[new.Cluster.astype(str) != old.Cluster.astype(str)])
    require(changed_ids == set(ids), f"Unexpected changed connection IDs: {changed_ids}")
    require(set(new.loc[list(ids), "Cluster"].astype(str)) == {target}, "Move was not applied.")

    old_stations = before["stations"].set_index("Cluster")
    stations = after["stations"].set_index("Cluster")
    require(set(stations.index) == set(old_stations.index) and len(stations) == 63,
            "A move-only edit added or removed a station.")
    for name in stations.index:
        members = new[new.Cluster.astype(str) == str(name)]
        require(int(stations.loc[name, "Aantal"]) == len(members), f"Wrong point count for {name}")
        require(abs(float(stations.loc[name, "Belast_A"]) - float(members.Ontwerp_A.sum())) < 1e-6,
                f"Wrong station current for {name}")
        require(stations.loc[name].geometry.equals_exact(old_stations.loc[name].geometry, 1e-8),
                f"Unexpected relocation of station {name}")
    require(abs(float(new.Ontwerp_A.sum()) - float(old.Ontwerp_A.sum())) < 1e-7,
            "The move changed the total design current.")
    require(np.isfinite(new.Route_m.to_numpy(dtype=float)).all(), "A route distance is non-finite.")
    require((new.Route_m.to_numpy(dtype=float) >= 0).all(), "A route distance is negative.")
    if "max_route" not in summary.get("applied_overrides", []):
        require(float(new.Route_m.max()) <= 850 + 1e-6, "Unapproved maximum-route violation.")
    if "station_capacity" not in summary.get("applied_overrides", []):
        require((stations.Belast_A <= stations.Max_A + 1e-6).all(), "Unapproved capacity violation.")

    old_routes = before["routes"].set_index("Cluster")
    routes = after["routes"].set_index("Cluster")
    changed_routes = sorted(name for name in routes.index
                            if not routes.loc[name].geometry.equals(old_routes.loc[name].geometry))
    require(set(changed_routes).issubset(set(summary.get("rerouted_clusters", []))),
            "The summary did not disclose all changed cluster routes.")
    line = routes.loc[target].geometry
    distances = [float(line.distance(new.loc[fid].geometry)) for fid in ids]
    require(max(distances) <= .21,
            "The target route does not reach the moved connection's real network position.")
    require(float(line.distance(stations.loc[target].geometry)) <= .21,
            "The target route does not reach the actual target station.")
    connected_points = sum(assert_route_connected(
        routes.loc[name].geometry, stations.loc[name].geometry,
        new[new.Cluster.astype(str) == str(name)],
    ) for name in changed_routes)
    # A missing real connection must never be replaced by a straight helper
    # line. Check all changed linework against the physical source cable layer.
    network = unary_union(before["cables"].geometry.tolist()).buffer(.21)
    off_network = {
        name: float(routes.loc[name].geometry.difference(network).length)
        for name in changed_routes
    }
    require(max(off_network.values(), default=0) < .01,
            f"A changed route contains invented off-network segments: {off_network}")
    overlaps = overlap_lengths(after["routes"])
    if "shared_routes" not in summary.get("applied_overrides", []):
        require(not overlaps, f"Unapproved overlapping reserved routes: {overlaps}")
    require(not summary.get("used_forced_direct_routes", False), "A fictitious direct-route fallback was used.")
    return {
        "connections": len(new), "stations": len(stations),
        "load_a": float(new.Ontwerp_A.sum()), "changed_ids": sorted(changed_ids),
        "changed_routes": changed_routes, "maximum_route_m": float(new.Route_m.max()),
        "points_on_connected_changed_routes": connected_points,
        "moved_connection_distance_to_route_m": distances,
        "off_network_lengths_m": off_network, "overlap_lengths_m": overlaps,
    }


class NativeIntegration:
    def __init__(self, source, workdir):
        self.source = Path(source).resolve(strict=True)
        self.root = Path(workdir).resolve()
        require(self.source.suffix.lower() == ".gpkg", "Supply the result GeoPackage.")
        require(self.source.parent != self.root and self.root not in self.source.parents
                and self.source.parent not in self.root.parents,
                "The work directory must be separate from the original result directory.")
        self.root.mkdir(parents=True, exist_ok=True)
        self.original_hashes = {str(path): sha256(path) for path in self.source.parent.iterdir()
                                if path.is_file()}
        self.report = {"source": str(self.source), "workdir": str(self.root),
                       "source_hashes_before": self.original_hashes, "cases": {}, "status": "running"}
        self.host = None
        self.layers = {}
        self.frames = read_frames(self.source)
        self.report["baseline"] = {
            "connections": len(self.frames["connections"]),
            "stations": len(self.frames["stations"]),
            "cable_features": len(self.frames["cables"]),
            "load_a": float(self.frames["connections"].Ontwerp_A.sum()),
            "overlap_lengths_m": overlap_lengths(self.frames["routes"]),
        }
        require(not self.report["baseline"]["overlap_lengths_m"], "Unexpected baseline route overlaps.")

    def save_report(self):
        (self.root / "integration_report.json").write_text(
            json.dumps(self.report, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
        )

    def check_originals(self):
        after = {str(path): sha256(path) for path in self.source.parent.iterdir() if path.is_file()}
        self.report["originals_unchanged"] = after == self.original_hashes
        self.report["source_hashes_after"] = after
        require(after == self.original_hashes, "An original design file was changed.")

    def close_case(self):
        from qgis.core import QgsApplication, QgsProject
        if self.host is not None:
            self.host.close()
            self.host.deleteLater()
            self.host = None
        self.layers = {}
        QgsProject.instance().clear()
        QgsApplication.processEvents()
        gc.collect()

    def case(self, name):
        from qgis.core import QgsCoordinateReferenceSystem, QgsProject, QgsVectorLayer
        self.close_case()
        folder = self.root / name
        folder.mkdir(exist_ok=False)
        path = folder / "clustering_ontwerp.gpkg"
        shutil.copy2(self.source, path)
        require(sha256(path) == self.original_hashes[str(self.source)], "Initial copy is not byte-identical.")
        project = QgsProject.instance()
        project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        project.setFileName(str(folder / "project.qgz"))
        project.writeEntry("LSNetontwerp", "station_rules", "{}")
        for key, table in TABLES.items():
            layer = QgsVectorLayer(f"{path}|layername={table}", LAYER_NAMES[key], "ogr")
            require(layer.isValid(), f"Cannot open the native {key} layer.")
            project.addMapLayer(layer)
            self.layers[key] = layer
        require(not project.readEntry("LSNetontwerp", "state_file", "")[0],
                "An original workflow state reference leaked into the test project.")
        for layer in project.mapLayers().values():
            require(Path(layer.source().split("|", 1)[0]).resolve().is_relative_to(folder),
                    f"A layer points outside the safe copy: {layer.source()}")
        require(project.write(), "Could not save the independent native project.")
        return folder, path

    def page(self):
        from ls_netontwerp_wizard.dialog import LSNetontwerpDialog
        from qgis.core import QgsApplication
        self.host = LSNetontwerpDialog(None)
        self.host.prepared_state = None
        page = self.host.cluster_management_page
        page.refresh()
        self.host.page_stack.setCurrentWidget(page)
        self.host.resize(1180, 1000)
        self.host.show()
        QgsApplication.processEvents()
        require(page.layers == self.layers, "The UI did not resolve the six cloned result layers.")
        require(page.auto_reroute.isChecked(), "Automatic routing is not the default.")
        return page

    def queue_move(self, page, ids, target):
        page.layers["connections"].selectByIds(list(ids))
        index = page.target.findData(target)
        require(index >= 0, f"Target {target} missing from the actual UI.")
        page.target.setCurrentIndex(index)
        page.queue_move()
        require(page.operations() == [{"kind": "move", "point_ids": list(ids), "target": target}]
                or (len(page.operations()) == 1
                    and page.operations()[0]["kind"] == "move"
                    and set(page.operations()[0]["point_ids"]) == set(ids)
                    and page.operations()[0]["target"] == target),
                page.status.text())

    def capture(self, page, folder, name):
        from qgis.core import QgsApplication
        QgsApplication.processEvents()
        page.edit_feedback.setMinimumWidth(950)
        page.edit_feedback.adjustSize()
        require(page.edit_feedback.grab().save(str(folder / f"{name}.png")), "Could not capture feedback.")

    def summary(self, folder):
        files = sorted((folder / "handmatige_correcties").glob("sessie_samenvatting_*.json"))
        require(bool(files), "The native worker produced no persistent summary.")
        return json.loads(files[-1].read_text(encoding="utf-8"))

    def verify_undo(self, page, path, original):
        from ls_netontwerp_wizard.cluster_editing_feedback import read_project_diagnostics_state
        from qgis.core import QgsProject
        start = time.monotonic()
        page.undo_button.click()
        require("ongedaan" in page.status.text(), page.status.text())
        require(semantic_snapshot(path) == original,
                "Undo did not restore all original feature attributes, IDs and geometries.")
        require(not read_project_diagnostics_state(), "Undo left an applied deviation in the project.")
        require(not QgsProject.instance().readEntry("LSNetontwerp", "batch_undo", "")[0],
                "Undo record was not consumed.")
        return time.monotonic() - start

    def positive(self, ids=(1228,), target="N-23"):
        folder, path = self.case("positive")
        original = semantic_snapshot(path)
        page = self.page()
        self.queue_move(page, ids, target)
        start = time.monotonic()
        page.apply_button.click()
        seconds = time.monotonic() - start
        require(page.queue.count() == 0, page.status.text())
        summary = self.summary(folder)
        require(summary.get("applied") is True, "The successful worker result was not applied.")
        invariants = validate_applied(self.frames, read_frames(path), ids, target, summary)
        require(not summary.get("applied_overrides"), "A standard move silently used an override.")
        after_snapshot = semantic_snapshot(path)
        for table, content in original.items():
            if table not in {TABLES[key] for key in ("connections", "stations", "areas", "routes")}:
                require(after_snapshot[table] == content, f"The edit modified unrelated table {table}.")
        applied_status = page.status.text()
        undo_seconds = self.verify_undo(page, path, original)
        self.report["cases"]["positive"] = {
            "seconds": seconds, "undo_seconds": undo_seconds,
            "status": applied_status, "summary": summary, "invariants": invariants,
            "undo_exact": True,
            "project": str(folder / "project.qgz"),
        }

    def blocked(self):
        from ls_netontwerp_wizard.batch_editing import ClusterBatchError, run_batch
        from qgis.core import QgsProcessingFeedback
        folder, path = self.case("network_disconnected")
        original = semantic_snapshot(path)
        start = time.monotonic()
        try:
            run_batch(self.layers, [{"kind": "move", "point_ids": [1915], "target": "N-32"}],
                      folder / "hard_check", 850, False, QgsProcessingFeedback(), {},
                      auto_reroute=True, override_checks=ALL_OVERRIDES)
        except ClusterBatchError as exc:
            diagnostics = exc.diagnostics
        else:
            raise AssertionError("All overrides bypassed a physically disconnected network.")
        seconds = time.monotonic() - start
        assert_diagnostics(diagnostics, [1915], "network_disconnected")
        require(all(not issue["can_override"] for issue in diagnostics["issues"]
                    if issue["code"] == "network_disconnected"), "A physical disconnection was overrideable.")
        require(semantic_snapshot(path) == original, "A failed batch changed the copied design.")
        page = self.page()
        page.edit_feedback.set_diagnostics(diagnostics)
        require(not page.edit_feedback.override_button.isVisible(), "The UI offers to override a missing real route.")
        require(page.edit_feedback.map_button.isEnabled(), "The hard failure cannot be located on the map.")
        self.capture(page, folder, "blocked_feedback")
        self.report["cases"]["network_disconnected"] = {
            "seconds": seconds, "diagnostics": diagnostics, "unchanged": True,
            "all_overrides_rejected": True,
        }

    def route_conflict(self):
        folder, path = self.case("reserved_route_conflict")
        original = semantic_snapshot(path)
        page = self.page()
        self.queue_move(page, [701], "N-19")
        start = time.monotonic()
        page.apply_button.click()
        seconds = time.monotonic() - start
        diagnostics = page.edit_feedback.diagnostics
        assert_diagnostics(diagnostics, [701], "route_conflict")
        require(page.queue.count() == 1, "The failed move silently cleared the user proposal.")
        require(semantic_snapshot(path) == original, "A reserved-route conflict changed the design.")
        require(page.edit_feedback.override_button.isVisible(), "No deliberate exception action is offered.")
        require(int(diagnostics.get("routing_attempts", 0)) > 0, "Automatic routing made no attempt.")
        self.capture(page, folder, "reserved_route_feedback")
        self.report["cases"]["reserved_route_conflict"] = {
            "seconds": seconds, "diagnostics": diagnostics, "unchanged": True,
            "status": page.status.text(),
        }

    def answer_confirmation(self, button):
        """Click a real QMessageBox; capture the wording the test accepted."""
        from qgis.PyQt.QtCore import QTimer
        from qgis.PyQt.QtWidgets import QApplication, QMessageBox
        observed = []

        def answer():
            dialog = QApplication.activeModalWidget()
            if isinstance(dialog, QMessageBox):
                observed.append(dialog.text())
                dialog.button(button).click()
            else:
                # The modal loop must be reached before the single-shot fires.
                # If not, record the unexpected widget and avoid hanging.
                observed.append(f"Unexpected modal: {type(dialog).__name__}")
                if dialog is not None:
                    dialog.reject()
        QTimer.singleShot(100, answer)
        return observed

    def capacity(self):
        from ls_netontwerp_wizard.cluster_editing_feedback import (
            load_project_diagnostics, read_project_diagnostics_state,
        )
        from qgis.PyQt.QtWidgets import QMessageBox
        from qgis.core import QgsProject
        folder, path = self.case("capacity_override")
        original = semantic_snapshot(path)
        page = self.page()
        self.queue_move(page, [778, 463], "044.521")
        start = time.monotonic()
        page.apply_button.click()
        strict_seconds = time.monotonic() - start
        diagnostics = page.edit_feedback.diagnostics
        assert_diagnostics(diagnostics, [778, 463], "station_capacity")
        require(semantic_snapshot(path) == original, "A rejected overload changed the design.")
        require(page.edit_feedback.override_checks() == ["station_capacity"], "Unexpected exceptions offered.")
        self.capture(page, folder, "capacity_blocked")
        buttons = getattr(QMessageBox, "StandardButton", QMessageBox)
        refused = self.answer_confirmation(buttons.No)
        page.edit_feedback.override_button.click()
        require(refused and "bewuste afwijkingen" in refused[0], "The real confirmation was not shown.")
        require(semantic_snapshot(path) == original, "Choosing No still applied an overload.")
        require(not read_project_diagnostics_state(), "Choosing No persisted an exception.")
        accepted = self.answer_confirmation(buttons.Yes)
        start = time.monotonic()
        page.edit_feedback.override_button.click()
        accepted_seconds = time.monotonic() - start
        require(accepted and "bewuste afwijkingen" in accepted[0], "No explicit confirmation was accepted.")
        require(page.queue.count() == 0, page.status.text())
        summary = self.summary(folder)
        require(summary.get("applied_overrides") == ["station_capacity"],
                f"Unexpected silently granted exceptions: {summary.get('applied_overrides')}")
        invariants = validate_applied(self.frames, read_frames(path), [778, 463], "044.521", summary)
        persisted = load_project_diagnostics(page.layers)
        require(persisted.get("applied_overrides") == ["station_capacity"], "The deviation was not persisted.")
        require(page.edit_feedback.applied, "Applied deviation is not visible in the actual page.")
        require("bewuste afwijkingen" in page.status.text(), page.status.text())
        self.capture(page, folder, "capacity_applied")
        applied_status = page.status.text()
        require(QgsProject.instance().write(), "Failed to save the applied exception.")
        # Reopen the actual new QGZ, with fresh providers and widgets. Both the
        # visible deviation and the native undo record must survive reopening.
        self.close_case()
        require(QgsProject.instance().read(str(folder / "project.qgz")), "Failed to reopen the new project.")
        self.layers = {key: QgsProject.instance().mapLayersByName(name)[0]
                       for key, name in LAYER_NAMES.items()}
        page = self.page()
        reopened = load_project_diagnostics(page.layers)
        require(reopened.get("applied_overrides") == ["station_capacity"], "Reopening lost the deviation.")
        require(page.edit_feedback.applied and not page.edit_feedback.isHidden(),
                "Reopening hid the applied deviation.")
        self.capture(page, folder, "capacity_reopened")
        undo_seconds = self.verify_undo(page, path, original)
        self.report["cases"]["capacity_override"] = {
            "strict_seconds": strict_seconds, "accepted_seconds": accepted_seconds,
            "undo_seconds": undo_seconds, "rejected_confirmation_unchanged": True,
            "confirmation": accepted[0], "status": applied_status, "summary": summary,
            "invariants": invariants, "persisted_after_reopen": True, "undo_exact": True,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--scenarios", default="positive,capacity,blocked,route_conflict",
                        help="Comma-separated: positive,capacity,blocked,route_conflict")
    parser.add_argument("--positive-fid", type=int, default=1228)
    parser.add_argument("--positive-target", default="N-23")
    args = parser.parse_args(argv)
    from qgis.PyQt.QtCore import QSettings
    from qgis.core import Qgis, QgsApplication
    # Do not inherit settings which can restore the original workflow path.
    QgsApplication.setOrganizationName("TechbaseIntegration")
    QgsApplication.setApplicationName("ClusterEditingIsolated")
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(args.workdir / "settings"))
    app = QgsApplication([], False)
    app.initQgis()
    run = NativeIntegration(args.source, args.workdir)
    run.report["runtime"] = {"qgis": Qgis.QGIS_VERSION, "python": sys.version,
                             "qt_platform": os.environ.get("QT_QPA_PLATFORM", "")}
    start = time.monotonic()
    try:
        for scenario in args.scenarios.split(","):
            require(scenario in {"positive", "capacity", "blocked", "route_conflict"},
                    f"Unknown integration scenario: {scenario}")
            print(f"START {scenario}", flush=True)
            if scenario == "positive":
                run.positive((args.positive_fid,), args.positive_target)
            else:
                getattr(run, scenario)()
            run.check_originals()
            run.save_report()
            print(f"PASS {scenario}", flush=True)
        run.report["status"] = "passed"
    except BaseException as exc:
        run.report["status"] = "failed"
        run.report["error"] = str(exc)
        run.report["traceback"] = traceback.format_exc()
        raise
    finally:
        run.close_case()
        run.report["total_seconds"] = time.monotonic() - start
        try:
            run.check_originals()
        finally:
            run.save_report()
        app.exitQgis()
    print(json.dumps({"report": str(run.root / "integration_report.json"),
                      "status": run.report["status"], "seconds": run.report["total_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
