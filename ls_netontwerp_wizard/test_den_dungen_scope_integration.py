"""Reproducible, real-QGIS integration checks using the supplied Den Dungen data.

Run with the QGIS Python interpreter, for example::

    QT_QPA_PLATFORM=offscreen /usr/bin/python3 \
        ls_netontwerp_wizard/test_den_dungen_scope_integration.py \
        --workdir /tmp/den-dungen-scope --phase prepare

The original XLSX and zipped XML are read from ``test bestanden``. Generated
projects, extracted input, logs and rendered layouts stay outside the repository.
The preparation phase performs the real XML/Excel import and live BAG requests;
it deliberately does not substitute mocked layers or algorithms.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
if Path("/usr/share/qgis/python/plugins").is_dir():
    sys.path.insert(0, "/usr/share/qgis/python/plugins")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def log(message):
    print(message, flush=True)


def configure_environment_network():
    """Use the already configured HTTP proxy in native QGIS worker threads."""
    from urllib.parse import urlparse
    from qgis.core import QgsNetworkAccessManager, QgsSettings
    configured = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if configured:
        proxy = urlparse(configured)
        if proxy.scheme == "http" and proxy.hostname:
            settings = QgsSettings()
            settings.setValue("proxy/proxyEnabled", True)
            settings.setValue("proxy/proxyType", "HttpProxy")
            settings.setValue("proxy/proxyHost", proxy.hostname)
            settings.setValue("proxy/proxyPort", proxy.port or 80)
            if proxy.username:
                settings.setValue("proxy/proxyUser", proxy.username)
            if proxy.password:
                settings.setValue("proxy/proxyPassword", proxy.password)
            QgsNetworkAccessManager.instance().setupDefaultProxyAndCache()
    QgsNetworkAccessManager.setTimeout(30000)


def input_files(work):
    source = ROOT / "test bestanden"
    excel = source / "Den Dungen.xlsx"
    xml = work / "Den Dungen.xml"
    if not xml.exists():
        with zipfile.ZipFile(source / "Den Dungen.xml.zip") as archive:
            with archive.open("Den Dungen.xml") as incoming, xml.open("wb") as output:
                import shutil
                shutil.copyfileobj(incoming, output)
    assert sha256(excel) == "f337a44e88ecbe7557cfe707d7dfd897ac13e7d8f90f4689b89b83f5155d879e"
    assert sha256(xml) == "b166c8f4902259d6a1ee890381080f82a51ab356f3615ef6494856ed5af25c0f"
    return xml, excel


def layer_counts(gpkg):
    from osgeo import ogr
    database = ogr.Open(str(gpkg))
    if database is None:
        return {}
    return {database.GetLayerByIndex(i).GetName(): database.GetLayerByIndex(i).GetFeatureCount()
            for i in range(database.GetLayerCount())}


def prepare(work, report):
    from qgis.core import QgsSettings
    from ls_netontwerp_wizard.dialog import LSNetontwerpDialog
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    xml, excel = input_files(work)
    dialog = LSNetontwerpDialog()
    dialog.framework_combo.setCurrentIndex(dialog.framework_combo.findData("2.0"))
    values = dialog.values()
    dialog.close()
    values.update(xml=str(xml), excel=str(excel), plan="", output=str(work / "full_workflow"),
                  open_project=False, only_plan=False, use_3dbag=False,
                  auto_cpu_threads=False, cpu_threads=4)
    # Keep unavailable live services from hanging the integration process forever.
    QgsSettings().setValue("/qgis/networkAndProxy/networkTimeout", 30000)
    last_message = [None]

    def progress(percent, message):
        if message != last_message[0]:
            log(f"{percent:5.1f}% {message}")
            last_message[0] = message

    report["prepare_values"] = values
    try:
        state = WorkflowRunner(values, progress).prepare()
        report["state_file"] = state["state_file"]
        (work / "prepared_state_path.txt").write_text(state["state_file"], encoding="utf-8")
        return state
    finally:
        report["imports"] = {str(path): layer_counts(path)
                             for path in (work / "full_workflow").glob("*/01_gen_import.gpkg")}


def load_state(work, explicit):
    from qgis.core import QgsProject
    state_path = Path(explicit) if explicit else Path((work / "prepared_state_path.txt").read_text().strip())
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert QgsProject.instance().read(state["work_project"]), state["work_project"]
    return state


def assert_real_design_data(state, report):
    import math
    from collections import Counter
    from qgis.core import QgsVectorLayer, QgsVariantUtils
    points = QgsVectorLayer(f"{state['points_gpkg']}|layername={state['points_layer']}", "points", "ogr")
    housing_path = Path(state["housing_gpkg"])
    housing = QgsVectorLayer(f"{housing_path}|layername={housing_path.stem}", "housing", "ogr")
    assert points.isValid() and housing.isValid()
    assert points.featureCount() == 2763
    assert housing.featureCount() > 0, "The live BAG result must not silently be empty"
    currents = [feature["Hoogste Trafo"] for feature in points.getFeatures()]
    assert all(not QgsVariantUtils.isNull(value) and math.isfinite(float(value)) and float(value) > 0
               for value in currents)
    report["data"] = {"connections": len(currents), "positive_currents": len(currents),
                      "sum_current_a": round(sum(map(float, currents)), 4),
                      "min_current_a": min(currents), "max_current_a": max(currents),
                      "bag_buildings": housing.featureCount(),
                      "housing_types": dict(Counter(str(f["Woningtype"]) for f in housing.getFeatures()))}
    log(json.dumps(report["data"], ensure_ascii=False))


def link_stations(work, state, report):
    from collections import Counter
    from qgis.core import QgsProject, QgsVectorLayer, QgsVariantUtils
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    from ls_netontwerp_wizard.schema_linking import build_mapping, compare_connections, attach_connection_cables, read_tables
    from ls_netontwerp_wizard.schema_link_io import (connection_records, station_records,
        connection_cable_records, apply_proposal)
    xml, excel = input_files(work)
    points_uri = f"{state['points_gpkg']}|layername={state['points_layer']}"
    points = WorkflowRunner._project_layer_by_source(points_uri)
    assert points is not None and points.isValid()
    stations = QgsVectorLayer(f"{state['import_gpkg']}|layername={state['values']['layer_stations']}", "stations", "ogr")
    cables = QgsVectorLayer(f"{state['import_gpkg']}|layername={state['values']['layer_connection_cables']}", "cables", "ogr")
    try:
        read_tables(str(excel))
    except ValueError as exc:
        if "ontbreekt" not in str(exc):
            raise
        report["automatic_station_linking"] = {"status": "unavailable_input", "reason": str(exc)}
        manual_station_linking(work, state, report, points, stations)
        return
    records, digest = connection_records(points, "master_asset_id", "Kabel Subgroep")
    records = attach_connection_cables(records, connection_cable_records(cables))
    log("Stations herleiden via de echte XML/Excel-objectrelaties")
    mapping = build_mapping(str(xml), str(excel))
    proposal = compare_connections(mapping, records, station_records(stations))
    proposal["layer_hash"] = digest
    applied = apply_proposal(points, proposal, "master_asset_id", reference_only=False, replace=True)
    assert applied > 0
    assert WorkflowRunner.refresh_work_scope(state, points)
    scope = QgsProject.instance().layoutManager().layoutByName("Scope")
    snapshot = next(layer for layer in scope.itemById("scopekaart").layers()
                    if layer.customProperty("LSNetontwerp/scope_role", "") == "connections")
    def normalized(value):
        return "" if QgsVariantUtils.isNull(value) else str(value)
    expected = Counter(normalized(feature["Station"]) for feature in points.getFeatures())
    actual = Counter(normalized(feature["Station"]) for feature in snapshot.getFeatures())
    assert actual == expected, (actual, expected)
    assert sum(count for name, count in actual.items() if name) == applied
    report["station_linking"] = {"applied": applied, "summary": proposal["summary"],
                                 "source_and_scope_counts_identical": True,
                                 "reference_csv": False, "dxf": False}
    log(json.dumps(report["station_linking"], ensure_ascii=False))
    export_scope(work, state, report, "after_station_linking")


def manual_station_linking(work, state, report, points, stations):
    """Exercise real station edits and restore them; never invent source topology."""
    from qgis.core import QgsProject, QgsVariantUtils
    from ls_netontwerp_wizard.connection_sources import assign_station
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    station = next(feature for feature in stations.getFeatures() if feature["Station"] == "044.514")
    selected = sorted(points.getFeatures(), key=lambda feature: feature.geometry().distance(station.geometry()))[:3]
    had_station = points.fields().lookupField("Station") >= 0
    before = {feature.id(): feature["Station"] if had_station else None for feature in selected}
    try:
        points.selectByIds(list(before))
        assert assign_station(points, station["Station"]) == 3
        assert WorkflowRunner.refresh_work_scope(state, points)
        scope = QgsProject.instance().layoutManager().layoutByName("Scope")
        snapshot = next(layer for layer in scope.itemById("scopekaart").layers()
                        if layer.customProperty("LSNetontwerp/scope_role", "") == "connections")
        assert sum(feature["Station"] == station["Station"] for feature in snapshot.getFeatures()) == 3
        assert "044.514" in scope.itemById("scope_stationsoverzicht").text()
        export_scope(work, state, report, "after_station_linking")
        points.selectByIds([selected[0].id()])
        assert assign_station(points, "044.504") == 1
        assert WorkflowRunner.refresh_work_scope(state, points)
        snapshot = next(layer for layer in scope.itemById("scopekaart").layers()
                        if layer.customProperty("LSNetontwerp/scope_role", "") == "connections")
        assert sum(feature["Station"] == "044.514" for feature in snapshot.getFeatures()) == 2
        assert sum(feature["Station"] == "044.504" for feature in snapshot.getFeatures()) == 1
        report["station_linking"] = {"mode": "manual_test_edits_on_actual_features", "assigned": 3,
                                     "reassigned": 1, "scope_updated": True,
                                     "source_topology_validated": False, "restored_after_test": True}
        log(json.dumps(report["station_linking"], ensure_ascii=False))
    finally:
        assert points.startEditing()
        field = points.fields().lookupField("Station")
        for fid, original in before.items():
            assert points.changeAttributeValue(fid, field, original)
        assert points.commitChanges()
        points.removeSelection()
        assert WorkflowRunner.refresh_work_scope(state, points)


def precluster_trenches(work, state, report):
    from qgis.core import QgsFeature, QgsGeometry, QgsProject, QgsVectorLayer
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    from ls_netontwerp_wizard.network_repair import merged_cables
    assert state["status"] == "ontwerpstroom_controleren", state["status"]
    source_uri = f"{state['import_gpkg']}|layername={state['values']['layer_main_cables']}"
    source = QgsVectorLayer(source_uri, "original cable input", "ogr")
    assert source.isValid()
    originals = list(source.getFeatures())
    before_hash = sha256(state["import_gpkg"])
    layer = WorkflowRunner.ensure_precluster_trenches(state)
    assert layer.isValid() and not layer.readOnly()
    assert WorkflowRunner.ensure_precluster_trenches(state).id() == layer.id()
    initial_count = layer.featureCount()
    geometry = QgsGeometry(next(feature.geometry() for feature in originals if feature.geometry().length() > 5.0))
    assert WorkflowRunner.save_precluster_trench(state, geometry, source.crs()).id() == layer.id()
    assert layer.featureCount() == initial_count + 1
    # A test drawing follows one actual cable exactly. This exercises persistence
    # and routing input without inventing a missing electrical connection.
    merged = merged_cables(source_uri, state["repair_trenches"], state["values"]["field_main_function"])
    assert merged.featureCount() == source.featureCount() + layer.featureCount()
    merged_features = list(merged.getFeatures())
    assert merged.fields().names() == source.fields().names()
    for original, copy in zip(originals, merged_features):
        assert original.attributes() == copy.attributes()
        expected = QgsGeometry(original.geometry())
        expected.convertToMultiType()
        assert expected.equals(copy.geometry())
    assert sha256(state["import_gpkg"]) == before_hash
    # Real QGIS edit-buffer save, the same method called immediately by cluster().
    assert layer.startEditing()
    added = QgsFeature(layer.fields())
    added.setGeometry(geometry)
    added["Functie"] = "LS"
    assert layer.addFeature(added)
    WorkflowRunner._commit_precluster_trenches(state)
    assert not layer.isEditable() and layer.featureCount() == initial_count + 2
    WorkflowRunner._write_state(state)
    reloaded = QgsVectorLayer(state["repair_trenches"], "saved trenches", "ogr")
    assert reloaded.isValid() and reloaded.featureCount() == layer.featureCount()
    assert state["status"] == "ontwerpstroom_controleren"
    assert not (Path(state["clustering_dir"]) / "clustering_ontwerp.gpkg").exists()
    report["precluster_trenches"] = {"original_cables": source.featureCount(),
        "saved_trenches": reloaded.featureCount(), "new_test_drawings": 2,
        "test_geometry": "two drawings coincident with an actual cable, no invented missing connection",
        "routing_inputs_merged": True, "source_attributes_and_geometries_preserved": True,
        "source_file_hash_unchanged": True, "open_edits_committed": True,
        "no_clustering_required": True}
    log(json.dumps(report["precluster_trenches"], ensure_ascii=False))


def polygon_layer(name, rectangle):
    from qgis.core import QgsFeature, QgsGeometry, QgsVectorLayer
    layer = QgsVectorLayer("Polygon?crs=EPSG:28992", name, "memory")
    feature = QgsFeature(layer.fields())
    feature.setGeometry(QgsGeometry.fromRect(rectangle))
    assert layer.dataProvider().addFeatures([feature])[0]
    layer.updateExtents()
    return layer


def presentation(work, state, report):
    from qgis.core import (QgsExpression, QgsGeometry, QgsLayoutItemLabel, QgsLayoutPoint,
        QgsLayoutSize, QgsProject, QgsReadWriteContext, QgsRectangle, QgsVectorLayer)
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib.scope_layout import update_scope_presentation
    project = QgsProject.instance()
    original_hash = sha256(state["import_gpkg"])
    original_points_hash = sha256(state["points_gpkg"])
    original_stations = QgsVectorLayer(f"{state['import_gpkg']}|layername={state['values']['layer_stations']}", "source stations", "ogr")
    source_points = QgsVectorLayer(f"{state['points_gpkg']}|layername={state['points_layer']}", "source points", "ogr")
    full_extent = QgsRectangle(source_points.extent())
    full_extent.combineExtentWith(original_stations.extent())
    full_extent.grow(100)
    full_scope_input = polygon_layer("Integration test scope", full_extent)
    plan_path = work / "generated_test_scope.gpkg"
    runner = WorkflowRunner(state["values"], lambda *_: None)
    plan, plan_uri = runner._write_plan(full_scope_input, plan_path)
    plan.setName("Plangebied")
    runner._style_plan_area(plan)
    project.addMapLayer(plan)
    state["plan_gpkg"] = str(plan_path)
    state["values"]["plan"] = plan_uri
    state["values"]["only_plan"] = False
    neighborhood_extent = QgsRectangle(full_extent)
    neighborhood_extent.setXMinimum(full_extent.xMinimum() - 150)
    neighborhood_extent.setXMaximum(full_extent.xMaximum() - 90)
    neighborhood_extent.setYMinimum(full_extent.yMinimum() + 70)
    neighborhood_extent.setYMaximum(full_extent.yMaximum() + 110)
    neighborhood_input = polygon_layer("Integration test neighborhood", neighborhood_extent)
    neighborhood = WorkflowRunner.set_scope_neighborhood(state, neighborhood_input)
    assert neighborhood is not None and neighborhood.isValid()
    assert neighborhood.source() != plan.source()
    assert WorkflowRunner.refresh_work_scope(state)

    def layout_and_roles():
        layout = project.layoutManager().layoutByName("Scope")
        roles = {str(layer.customProperty("LSNetontwerp/scope_role", "")): layer
                 for layer in layout.itemById("scopekaart").layers()}
        return layout, roles

    scope, roles = layout_and_roles()
    assert {"connections", "stations", "boundary", "neighborhood"}.issubset(roles)
    assert not next(roles["boundary"].getFeatures()).geometry().equals(next(roles["neighborhood"].getFeatures()).geometry())
    original_snapshot_count = roles["stations"].featureCount()
    actual_station = next(f for f in original_stations.getFeatures() if f["Station"] == "044.514")
    location = actual_station.geometry().asPoint()
    # A true station is exactly on the left boundary, not just its bounding box.
    filter_rectangle = QgsRectangle(location.x(), location.y() - 450, location.x() + 600, location.y() + 450)
    filter_layer = polygon_layer("Generated station-filter test scope", filter_rectangle)
    filter_geometry = QgsGeometry.fromRect(filter_rectangle)
    expected_ids = {f.id() for f in roles["stations"].getFeatures() if filter_geometry.intersects(f.geometry())}
    assert 0 < len(expected_ids) < original_snapshot_count
    counts = update_scope_presentation(project, scope, hide_stations_outside_scope=True,
                                       scope_layer=filter_layer, adjust_extent=True)
    assert counts["visible_stations"] == len(expected_ids), counts
    assert {f.id() for f in roles["stations"].getFeatures()} == expected_ids
    assert any(f["Station"] == "044.514" for f in roles["stations"].getFeatures()), "Boundary station must remain visible"
    visible_names = {str(f["Station"]) for f in roles["stations"].getFeatures()}
    rendered_table = QgsExpression.replaceExpressionText(scope.itemById("scope_stationsoverzicht").text(), scope.createExpressionContext())
    assert "[%" not in rendered_table
    for feature in original_stations.getFeatures():
        name = str(feature["Station"])
        if name and name not in visible_names:
            assert f"<td>{name}</td>" not in rendered_table
    export_scope(work, state, report, "filtered_stations", refresh=False)
    assert roles["connections"].featureCount() == 2763
    restored = update_scope_presentation(project, scope, hide_stations_outside_scope=False,
                                         scope_layer=roles["boundary"], adjust_extent=True)
    assert restored["visible_stations"] == original_snapshot_count and restored["hidden_stations"] == 0
    removed = update_scope_presentation(project, scope, neighborhood=None, scope_layer=roles["boundary"])
    assert removed["neighborhood_uri"] == ""
    assert not any(layer.customProperty("LSNetontwerp/scope_role", "") == "neighborhood"
                   for layer in scope.itemById("scopekaart").layers())
    update_scope_presentation(project, scope, neighborhood=neighborhood, scope_layer=roles["boundary"])

    # Genuine layout edits survive both data refresh and final-project transfer.
    note = QgsLayoutItemLabel(scope)
    note.setId("integration_custom_note")
    note_text = "Den Dungen – handmatig aangepaste Scope"
    note.setText(note_text)
    note.attemptMove(QgsLayoutPoint(324.5, 263.0))
    note.attemptResize(QgsLayoutSize(86.0, 10.0))
    scope.addLayoutItem(note)
    title = scope.itemById("stationsoverzicht_titel")
    title.setText("Den Dungen – bestaande situatie")
    map_item = scope.itemById("scopekaart")
    map_item.setMapRotation(3.0)
    map_item.attemptMove(QgsLayoutPoint(16.0, 16.0))
    custom_extent = QgsRectangle(full_extent)
    custom_extent.grow(180)
    map_item.zoomToExtent(custom_extent)
    before_extent = map_item.extent().toString(8)
    state["values"]["hide_stations_outside_scope"] = True
    update_scope_presentation(project, scope, hide_stations_outside_scope=True,
                              scope_layer=roles["boundary"], adjust_extent=False)
    assert scope.saveAsTemplate(state["scope_template"], QgsReadWriteContext())
    assert WorkflowRunner.refresh_work_scope(state)
    scope, roles = layout_and_roles()
    assert scope.itemById("integration_custom_note").text() == note_text
    assert scope.itemById("stationsoverzicht_titel").text() == "Den Dungen – bestaande situatie"
    map_item = scope.itemById("scopekaart")
    assert map_item.mapRotation() == 3.0
    assert abs(map_item.positionWithUnits().x() - 16.0) < .001
    assert map_item.extent().toString(8) == before_extent
    assert roles["connections"].featureCount() == 2763
    assert roles["stations"].featureCount() == original_snapshot_count
    assert roles["boundary"].isValid() and roles["neighborhood"].isValid()
    assert sha256(state["import_gpkg"]) == original_hash
    assert sha256(state["points_gpkg"]) == original_points_hash
    report["presentation"] = {"test_polygon_source": "generated rectangles over real Den Dungen data; no user scope supplied",
        "station_filter_visible": counts["visible_stations"], "station_filter_hidden": counts["hidden_stations"],
        "boundary_station_visible": True, "station_table_filtered": True,
        "station_filter_reversible": True, "neighborhood_separate": True,
        "neighborhood_remove_and_restore": True, "layout_edits_preserved_on_refresh": True,
        "calculation_sources_unchanged": True, "source_connections": 2763}
    export_scope(work, state, report, "customized_before_clustering")
    log(json.dumps(report["presentation"], ensure_ascii=False))


def cluster_full_data(work, state, report):
    from qgis.core import QgsProject, QgsVectorLayer
    # Import the real plugin entrypoint so its normal workflow optimizations are
    # active, exactly as they are when opening the dashboard in QGIS Desktop.
    from ls_netontwerp_wizard.plugin import WorkflowRunner
    from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib.scope_layout import _scope_table_colors
    project = QgsProject.instance()
    original_scope = project.layoutManager().layoutByName("Scope")
    note = original_scope.itemById("integration_custom_note")
    assert note is not None, "Run the presentation phase first"
    expected_note = note.text()
    expected_extent = original_scope.itemById("scopekaart").extent().toString(8)
    original_roles = {str(layer.customProperty("LSNetontwerp/scope_role", "")): layer
                      for layer in original_scope.itemById("scopekaart").layers()}
    expected_palette = _scope_table_colors(original_roles["connections"], original_roles["stations"])
    last_message = [None]

    def progress(percent, message):
        if message != last_message[0]:
            log(f"{percent:5.1f}% {message}")
            last_message[0] = message

    started = time.monotonic()
    result = WorkflowRunner(state["values"], progress).cluster(state)
    report["clustering"] = {**result, "elapsed_seconds": round(time.monotonic() - started, 2)}
    assert result["presentation_complete"], result
    assert project.read(result["project"])
    bad_layers = [layer.name() for layer in project.mapLayers().values()
                  if isinstance(layer, QgsVectorLayer) and not layer.isValid()]
    assert not bad_layers, bad_layers
    scope = project.layoutManager().layoutByName("Scope")
    assert scope is not None
    assert scope.itemById("integration_custom_note").text() == expected_note
    assert scope.itemById("stationsoverzicht_titel").text() == "Den Dungen – bestaande situatie"
    map_item = scope.itemById("scopekaart")
    assert map_item.mapRotation() == 3.0
    assert abs(map_item.positionWithUnits().x() - 16.0) < .001
    assert map_item.extent().toString(8) == expected_extent
    roles = {str(layer.customProperty("LSNetontwerp/scope_role", "")): layer for layer in map_item.layers()}
    assert {"connections", "stations", "boundary", "neighborhood"}.issubset(roles)
    assert _scope_table_colors(roles["connections"], roles["stations"]) == expected_palette
    assert roles["connections"].featureCount() == 2763
    points = QgsVectorLayer(f"{result['geopackage']}|layername=aansluitingen_geclusterd", "clustered", "ogr")
    stations = QgsVectorLayer(f"{result['geopackage']}|layername=stations_ontwerp", "designed stations", "ogr")
    assert points.isValid() and stations.isValid()
    assert points.featureCount() == 2763
    features = list(points.getFeatures())
    route_max = max(float(feature["Route_m"]) for feature in features)
    load_sum = sum(float(feature["Ontwerp_A"]) for feature in features)
    assert route_max <= float(state["values"]["max_route"]) + 1e-5
    assert abs(load_sum - report["data"]["sum_current_a"]) < 1e-5
    for feature in stations.getFeatures():
        assert float(feature["Belast_A"]) <= float(feature["Max_A"]) + 1e-5
    report["clustering"].update({"points": points.featureCount(), "stations": stations.featureCount(),
        "max_route_m": route_max, "sum_current_a": round(load_sum, 4),
        "capacity_checks": True, "layout_edits_transferred": True,
        "station_palette_preserved": True,
        "scope_neighborhood_and_boundary_present": True, "all_vector_layers_valid": True,
        "layouts": [layout.name() for layout in project.layoutManager().layouts()]})
    export_scope(work, state, report, "after_clustering", refresh=False)
    (work / "final_project_path.txt").write_text(result["project"], encoding="utf-8")
    log(json.dumps(report["clustering"], ensure_ascii=False))


def recover_and_compare_palette(work, state, report):
    import re
    import shutil
    from qgis.core import QgsExpression, QgsProject
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib.scope_layout import _scope_table_colors
    project = QgsProject.instance()
    assert WorkflowRunner.refresh_work_scope(state)

    def palette():
        scope = project.layoutManager().layoutByName("Scope")
        roles = {str(layer.customProperty("LSNetontwerp/scope_role", "")): layer
                 for layer in scope.itemById("scopekaart").layers()}
        colors = _scope_table_colors(roles["connections"], roles["stations"])
        table = QgsExpression.replaceExpressionText(scope.itemById("scope_stationsoverzicht").text(), scope.createExpressionContext())
        table_colors = {}
        for color, row in re.findall(r'<tr style="background-color:(#[0-9a-f]{6})">(.*?)</tr>', table):
            cells = re.findall(r"<td>(.*?)</td>", row)
            if len(cells) >= 2:
                table_colors[cells[1]] = color
        return colors, table_colors

    before_colors, before_rows = palette()
    assert len(before_colors) >= 33, before_colors
    export_scope(work, state, report, "palette_before_recovery")
    output = Path(state["clustering_dir"])
    numerical_hash = sha256(output / "clustering_ontwerp.gpkg")
    shutil.copy2(state["scope_template"], output / "scope_werkopmaak.qpt")
    result = WorkflowRunner(state["values"], lambda percent, message: log(f"{percent:.1f}% {message}")).recover_project(state)
    assert sha256(output / "clustering_ontwerp.gpkg") == numerical_hash
    assert project.read(str(result))
    after_colors, after_rows = palette()
    assert after_colors == before_colors, (before_colors, after_colors)
    assert after_rows == before_rows, (before_rows, after_rows)
    scope = project.layoutManager().layoutByName("Scope")
    assert scope.itemById("integration_custom_note") is not None
    assert scope.itemById("scopekaart").mapRotation() == 3.0
    assert any(layer.providerType() == "wms" for layer in scope.itemById("scopekaart").layers())
    export_scope(work, state, report, "palette_after_recovery", refresh=False)
    report["palette_recovery"] = {"named_station_colors": len(before_colors),
        "table_row_colors": len(before_rows), "station_colors_identical": True,
        "table_colors_identical": True, "numerical_geopackage_sha256_unchanged": True,
        "numerical_clustering_repeated": False, "source_template": state["scope_template"],
        "result_template": str(output / "scope.qpt"), "result_project": str(result)}
    log(json.dumps(report["palette_recovery"], ensure_ascii=False))


def desktop_smoke(work, state_path):
    """Called by the real qgis --code process, with its native iface instance."""
    from qgis import utils
    from qgis.core import Qgis, QgsApplication, QgsLayoutPoint, QgsProject, QgsVectorLayer
    from qgis.PyQt.QtTest import QTest
    from ls_netontwerp_wizard import classFactory
    work = Path(work)
    report = {"qgis": Qgis.QGIS_VERSION, "runtime_executable": sys.executable,
              "real_iface_type": type(utils.iface).__name__, "projects": []}
    code = 0
    plugin = None
    try:
        configure_environment_network()
        iface = utils.iface
        assert iface is not None and type(iface).__name__ == "QgisInterface"
        state = json.loads(Path(state_path).read_text(encoding="utf-8"))
        paths = [("work", state["work_project"])]
        final_file = work / "final_project_path.txt"
        if final_file.exists():
            paths.append(("result", final_file.read_text().strip()))
        plugin = classFactory(iface)
        plugin.initGui()
        iface.mainWindow().resize(1440, 1000)
        iface.mainWindow().show()
        for kind, path in paths:
            assert iface.addProject(path), path
            QTest.qWait(500)
            project = QgsProject.instance()
            invalid = [layer.name() for layer in project.mapLayers().values()
                       if isinstance(layer, QgsVectorLayer) and not layer.isValid()]
            assert not invalid, invalid
            scope = project.layoutManager().layoutByName("Scope")
            assert scope is not None
            assert any(layer.providerType() == "wms" for layer in scope.itemById("scopekaart").layers()), "OpenStreetMap must remain in the Scope layer set"
            plugin.open_dialog()
            dialog = plugin.dialog
            dialog._restore_prepared_state()
            dialog.resize(1160, 860)
            dialog.show_network_page()
            if kind == "work":
                assert dialog.network_create_layer_button.isVisible() and dialog.network_create_layer_button.isEnabled()
                dialog.network_create_layer_button.click()
                assert dialog.prepared_state.get("repair_trenches")
            else:
                assert not dialog.network_create_layer_button.isVisible()
                assert dialog.network_refresh_button.isEnabled()
            dialog.show_scope_page()
            QTest.qWait(350)
            assert dialog.page_stack.currentWidget() is dialog.scope_page
            assert dialog.scope_page.open_button.isEnabled()
            assert dialog.scope_page.apply_button.isEnabled()
            assert dialog.grab().save(str(work / f"desktop_{kind}_scope_page.png"))
            # Use the product's actual action. It applies the page settings and
            # calls iface.openLayoutDesigner with the live project's Scope.
            dialog.scope_page.open_button.click()
            QTest.qWait(500)
            opened_window = dialog.scope_page._designer_window
            assert opened_window is not None and opened_window.isVisible(), dialog.scope_page.status.text()
            designer = iface.openLayoutDesigner(project.layoutManager().layoutByName("Scope"))
            assert designer is not None
            window = designer.window()
            window.resize(1440, 1000)
            window.show()
            designer.view().zoomFull()
            QTest.qWait(350)
            assert window.isVisible()
            native_note = designer.layout().itemById("integration_custom_note")
            assert native_note is not None
            edited_note = "Den Dungen – Scope aangepast in echte QGIS Desktop " + kind
            designer.layout().setSelectedItem(native_note)
            native_note.setText(edited_note)
            native_note.attemptMove(QgsLayoutPoint(324.5, 151.0))
            designer.layout().refresh()
            QTest.qWait(150)
            assert any(layer.providerType() == "wms" for layer in designer.layout().itemById("scopekaart").layers())
            assert window.grab().save(str(work / f"desktop_{kind}_layout_designer.png"))
            window.close()
            QTest.qWait(150)
            assert "opgeslagen" in dialog.scope_page.status.text().lower(), dialog.scope_page.status.text()
            template = (Path(dialog.prepared_state["scope_template"]) if dialog._is_precluster_work_project()
                        else Path(project.fileName()).parent / "scope.qpt")
            assert template.is_file() and edited_note in template.read_text(encoding="utf-8"), template
            dialog.hide()
            assert iface.mainWindow().grab().save(str(work / f"desktop_{kind}_main_window.png"))
            report["projects"].append({"kind": kind, "path": path,
                "vector_layers_valid": True, "scope_page_available": True,
                "native_layout_designer_opened": True, "custom_note_present": True,
                "native_designer_edit_saved_on_close": True, "saved_template": str(template),
                "network_page_phase_controls_correct": True})
            project.setDirty(False)
        report["status"] = "passed"
        log("DEN_DUNGEN_REAL_QGIS_DESKTOP_OK")
    except Exception:
        code = 1
        report["status"] = "failed"
        report["error"] = traceback.format_exc()
        log(report["error"])
    finally:
        (work / "report_desktop.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        sys.stdout.flush()
        os._exit(code)


def run_desktop(work, state_path):
    import shutil
    import subprocess
    executable = shutil.which("qgis")
    assert executable, "The native QGIS Desktop executable is required"
    bootstrap = work / "desktop_bootstrap.py"
    bootstrap.write_text(
        "import sys\nfrom pathlib import Path\nfrom qgis.PyQt.QtCore import QTimer\n"
        f"sys.path.insert(0, {str(ROOT)!r})\n"
        "from ls_netontwerp_wizard.test_den_dungen_scope_integration import desktop_smoke\n"
        f"QTimer.singleShot(800, lambda: desktop_smoke(Path({str(work)!r}), {str(state_path)!r}))\n",
        encoding="utf-8",
    )
    environment = os.environ.copy()
    # QGIS checks DISPLAY before Qt chooses its offscreen platform. The native
    # widgets are still rendered by Qt; no X server or iface replacement is used.
    if environment.get("QT_QPA_PLATFORM") == "offscreen":
        environment.setdefault("DISPLAY", ":0")
    with (work / "desktop.log").open("w", encoding="utf-8") as output:
        result = subprocess.run([executable, "--nologo", "--noversioncheck", "--noplugins", "--nocustomization",
            "--profiles-path", str(work / "desktop_profiles"), "--profile", "scope-integration",
            "--code", str(bootstrap)], cwd=ROOT, env=environment,
            stdout=output, stderr=subprocess.STDOUT, timeout=180)
    assert result.returncode == 0, (work / "desktop.log").read_text()[-5000:]
    return json.loads((work / "report_desktop.json").read_text(encoding="utf-8"))


def render_background(work, state, report):
    from qgis.core import QgsLayoutExporter, QgsProject
    scope = QgsProject.instance().layoutManager().layoutByName("Scope")
    assert scope is not None
    backgrounds = [layer for layer in scope.itemById("scopekaart").layers() if layer.providerType() == "wms"]
    assert backgrounds and all(layer.isValid() for layer in backgrounds)
    settings = QgsLayoutExporter.ImageExportSettings()
    settings.dpi = 110
    output = work / "scope_with_live_background.png"
    status = QgsLayoutExporter(scope).exportToImage(str(output), settings)
    assert status == QgsLayoutExporter.Success
    report["live_background"] = {"image": str(output), "bytes": output.stat().st_size,
        "backgrounds": [layer.name() for layer in backgrounds], "native_render_success": True,
        "visual_inspection_required": True}
    log(json.dumps(report["live_background"], ensure_ascii=False))


def export_scope(work, state, report, suffix="before_clustering", *, refresh=True):
    from qgis.core import QgsLayoutExporter, QgsProject, QgsVectorLayer
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    project = QgsProject.instance()
    if refresh:
        assert WorkflowRunner.refresh_work_scope(state)
    scope = project.layoutManager().layoutByName("Scope")
    assert scope is not None
    map_item = scope.itemById("scopekaart")
    assert map_item is not None
    snapshots = {str(layer.customProperty("LSNetontwerp/scope_role", "")): layer
                 for layer in map_item.layers() if layer.customProperty("LSNetontwerp/scope_snapshot", False)}
    assert {"connections", "stations"}.issubset(snapshots)
    details = {role: layer.featureCount() for role, layer in snapshots.items()}
    source = QgsVectorLayer(f"{state['points_gpkg']}|layername={state['points_layer']}", "source", "ogr")
    assert source.isValid()
    if not state["values"].get("only_plan"):
        assert details["connections"] == source.featureCount()
    assert scope.itemById("scope_stationsoverzicht") is not None
    # Validate vector rendering independently, restoring all original layer
    # references so the test cannot change a later saved template/background.
    original_layers = list(map_item.layers())
    output = work / f"scope_{suffix}.png"
    try:
        map_item.setLayers([layer for layer in original_layers if isinstance(layer, QgsVectorLayer)])
        exporter = QgsLayoutExporter(scope)
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = 110
        assert exporter.exportToImage(str(output), settings) == QgsLayoutExporter.Success
    finally:
        map_item.setLayers(original_layers)
    assert [layer.id() for layer in map_item.layers()] == [layer.id() for layer in original_layers]
    assert output.stat().st_size > 10000
    report[f"scope_{suffix}"] = {**details, "image": str(output), "bytes": output.stat().st_size,
                                "page_count": scope.pageCollection().pageCount()}
    log(json.dumps(report[f"scope_{suffix}"], ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--phase", choices=("prepare", "scope", "link", "trenches", "presentation", "cluster", "recover", "desktop", "background", "all"), default="all")
    parser.add_argument("--state", default="")
    args = parser.parse_args()
    work = args.workdir.resolve()
    assert not work.is_relative_to(ROOT), "Generated test output must stay outside the repository"
    work.mkdir(parents=True, exist_ok=True)
    if args.phase == "desktop":
        state_path = args.state or (work / "prepared_state_path.txt").read_text().strip()
        log(json.dumps(run_desktop(work, state_path), ensure_ascii=False))
        return
    from qgis.core import Qgis, QgsApplication, QgsProject
    app = QgsApplication([], False)
    app.initQgis()
    configure_environment_network()
    report = {"qgis": Qgis.QGIS_VERSION, "python": sys.version, "phase": args.phase,
              "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "source_data": "Original Den Dungen XML/XLSX from test bestanden",
              "synthetic_source_data": False, "live_3dbag": False}
    code = 0
    try:
        state = prepare(work, report) if args.phase in ("prepare", "all") else load_state(work, args.state)
        assert_real_design_data(state, report)
        if args.phase == "background":
            render_background(work, state, report)
        else:
            export_scope(work, state, report)
        if args.phase in ("link", "all"):
            link_stations(work, state, report)
        if args.phase in ("trenches", "all"):
            precluster_trenches(work, state, report)
        if args.phase in ("presentation", "all"):
            presentation(work, state, report)
        if args.phase in ("cluster", "all"):
            cluster_full_data(work, state, report)
        if args.phase == "recover":
            recover_and_compare_palette(work, state, report)
        report["status"] = "passed"
        log("DEN_DUNGEN_SCOPE_INTEGRATION_OK")
    except Exception:
        code = 1
        report["status"] = "failed"
        report["error"] = traceback.format_exc()
        log(report["error"])
    finally:
        report["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        (work / f"report_{args.phase}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        QgsProject.instance().clear()
        # QGIS/Qt providers may still own deferred objects on interpreter teardown.
        # Every assertion and output has already completed and been flushed here.
        sys.stdout.flush()
        os._exit(code)


if __name__ == "__main__":
    main()
