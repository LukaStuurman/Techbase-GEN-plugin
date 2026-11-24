"""Native regression for early Scope, station linking and incomplete outputs."""
import os
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt.QtCore import QVariant
from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsExpression, QgsFeature,
                       QgsField, QgsGeometry, QgsPointXY, QgsProject,
                       QgsVectorFileWriter, QgsVectorLayer)


def persist(project, path, table, fields, rows):
    layer = QgsVectorLayer("Point?crs=EPSG:28992", table, "memory")
    layer.dataProvider().addAttributes(fields)
    layer.updateFields()
    features = []
    for x, y, values in rows:
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
        feature.setAttributes(values)
        features.append(feature)
    assert layer.dataProvider().addFeatures(features)[0]
    layer.updateExtents()
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName, options.layerName = "GPKG", table
    assert QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(path), project.transformContext(), options)[0] == QgsVectorFileWriter.NoError
    saved = QgsVectorLayer(f"{path}|layername={table}", table, "ogr")
    assert saved.isValid()
    project.addMapLayer(saved)
    return saved


def main():
    app = QgsApplication([], False)
    app.initQgis()
    from ls_netontwerp_wizard.workflow import WorkflowRunner
    from ls_netontwerp_wizard.connection_sources import assign_station
    project = QgsProject.instance()
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        work = root / "work.qgz"
        project.setFileName(str(work))
        points = persist(project, root / "points.gpkg", "points", [
            QgsField("Master_asset_id", QVariant.String),
            QgsField("Hoogste Trafo", QVariant.Double),
        ], [(155000, 463000, ["asset-1", 8.7]), (155020, 463000, ["asset-2", 5.8])])
        persist(project, root / "import.gpkg", "stations",
                [QgsField("Station", QVariant.String), QgsField("trafo_power", QVariant.String),
                 QgsField("KVA", QVariant.Double)],
                [(155010, 463010, ["S1", "630 kVA", 100.]),
                 (155030, 463010, ["S2", "onbekend", 400.])])
        state = {"result_dir": str(root), "work_project": str(work),
                 "points_gpkg": str(root / "points.gpkg"), "points_layer": "points",
                 "import_gpkg": str(root / "import.gpkg"), "status": "ontwerpstroom_controleren",
                 "values": {"layer_stations": "stations", "field_station_name": "Station",
                            "field_design_current": "Hoogste Trafo", "field_station_capacity": "trafo_power", "only_plan": False}}
        assert WorkflowRunner.refresh_work_scope(state)
        scope = project.layoutManager().layoutByName("Scope")
        assert scope is not None and Path(state["scope_template"]).is_file()
        assert scope.itemById("scope_stationsoverzicht") is not None

        def snapshot():
            return next(layer for layer in scope.itemById("scopekaart").layers()
                        if layer.customProperty("LSNetontwerp/scope_role", "") == "connections")

        def station_snapshot():
            return next(layer for layer in scope.itemById("scopekaart").layers()
                        if layer.customProperty("LSNetontwerp/scope_role", "") == "stations")

        def labels(layer):
            settings = layer.labeling().settings()
            assert settings.isExpression
            expression = QgsExpression(settings.fieldName)
            context = layer.createExpressionContext()
            result = {}
            for feature in layer.getFeatures():
                context.setFeature(feature)
                result[feature["Station"]] = expression.evaluate(context)
                assert not expression.hasEvalError(), expression.evalErrorString()
            return result

        assert labels(station_snapshot()) == {"S1": "S1\n630 kVA", "S2": "S2\nkVA onbekend"}
        assert '<th>kVA</th>' in scope.itemById("scope_stationsoverzicht").text()
        assert '<td>S1</td><td>630</td>' in scope.itemById("scope_stationsoverzicht").text()
        assert '<td>S2</td><td>Onbekend</td>' in scope.itemById("scope_stationsoverzicht").text()

        from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib.scope_layout import (
            _pastel, _scope_table_colors, ensure_scope_station_table, SCOPE_TABLE_HEADER)
        def rendered_rows(layout):
            table = layout.itemById("scope_stationsoverzicht")
            rendered = QgsExpression.replaceExpressionText(table.text(), layout.createExpressionContext())
            assert "[%" not in rendered, rendered
            assert SCOPE_TABLE_HEADER in rendered
            rows = {}
            for color, data in re.findall(r'<tr style="background-color:(#[0-9a-f]{6})">(.*?)</tr>', rendered):
                cells = re.findall(r'<td>(.*?)</td>', data)
                if cells:
                    assert len(cells) == 7, cells
                    rows[cells[1]] = (color, cells)
            return rows

        def fmt(number):
            return QgsExpression(f"format_number({number!r}, 1)").evaluate()

        before_rows = rendered_rows(scope)
        assert before_rows["S1"][1] == ["1", "S1", "630", "0", fmt(0), fmt(630/.69), fmt(0)], before_rows
        assert before_rows["S2"][1] == ["2", "S2", "Onbekend", "0", fmt(0), "—", "—"], before_rows
        assert before_rows["Geen station gekoppeld"][1][2:] == ["—", "2", fmt(14.5), "—", "—"], before_rows
        for name, color in _scope_table_colors(snapshot(), station_snapshot()).items():
            assert before_rows[name][0] == _pastel(color), before_rows
        # Migrate an existing generated table, without replacing snapshot layers.
        old_table = scope.itemById("scope_stationsoverzicht")
        old_table.setText('<table><tr><th>Station</th><th>kVA</th><th>Aantal</th><th>Ontwerp A</th></tr></table>')
        scope.removeCustomProperty("LSNetontwerp/scope_table_version")
        assert ensure_scope_station_table(scope, snapshot(), station_snapshot())
        assert rendered_rows(scope) == before_rows
        assert not ensure_scope_station_table(scope, snapshot(), station_snapshot())
        # Explicit overrides follow the current project rules, never stale source KVA.
        state["station_rules"] = {"S1": {"capacity_override": True, "kva": 400}}
        project.writeEntry("LSNetontwerp", "station_rules", json.dumps(state["station_rules"]))
        assert WorkflowRunner.refresh_work_scope(state)
        assert labels(station_snapshot())["S1"] == "S1\n400 kVA"
        assert rendered_rows(scope)["S1"][1][5] == fmt(400/.69)
        state["station_rules"] = {}
        project.writeEntry("LSNetontwerp", "station_rules", "{}")
        assert WorkflowRunner.refresh_work_scope(state)
        assert labels(station_snapshot())["S1"] == "S1\n630 kVA"
        first = snapshot()
        assert first.featureCount() == 2
        assert sorted(round(float(f["Ontwerp_A"]), 1) for f in first.getFeatures()) == [5.8, 8.7]
        assert all(not f["Station"] for f in first.getFeatures())
        fid = next(points.getFeatures()).id()
        points.selectByIds([fid])
        assert assign_station(points, "S1") == 1
        assert WorkflowRunner.refresh_work_scope(state, points)
        assert project.layoutManager().layoutByName("Scope") == scope
        assert [layout.name() for layout in project.layoutManager().layouts()] == ["Scope"]
        assert sum(bool(layer.customProperty("LSNetontwerp/scope_snapshot", False))
                   for layer in project.mapLayers().values()) == 2
        assert "S1" in [f["Station"] for f in snapshot().getFeatures()]
        assert "S1" in scope.itemById("scope_stationsoverzicht").text()
        assert labels(station_snapshot())["S1"] == "S1\n630 kVA"
        row = rendered_rows(scope)["S1"]
        assert row[1][3:] == ["1", fmt(8.7), fmt(630/.69), fmt(8.7/(630/.69)*100)], row
        assert row[0] == _pastel(_scope_table_colors(snapshot(), station_snapshot())["S1"])
        # A later coupling must replace the earlier assignment, not add a second layout.
        points.selectByIds([fid])
        assert assign_station(points, "S2") == 1
        assert WorkflowRunner.refresh_work_scope(state, points)
        assert "S2" in [f["Station"] for f in snapshot().getFeatures()]
        assert "S1" not in [f["Station"] for f in snapshot().getFeatures()]
        assert work.is_file()
        algorithm = WorkflowRunner(state["values"], lambda *_: None)._algorithm("clustering")
        assert set(algorithm._missing_map_artifacts(root)) == {"clustering_overzicht.png", "clustering_overzicht.pdf"}
        (root / "clustering_overzicht.pdf").write_bytes(b"not a PDF" * 100)
        assert "clustering_overzicht.pdf" in algorithm._missing_map_artifacts(root)
        # A syntactically valid QPT/QGZ is not a complete result without Scope.
        fake_project = root / "fake.qgz"
        template = root / "clustering_overzicht.qpt"
        template.write_text("<Layout>" + " " * 600 + "</Layout>", encoding="utf-8")
        with zipfile.ZipFile(fake_project, "w") as archive:
            archive.writestr("fake.qgs", '<qgis><datasource>clustering_ontwerp.gpkg</datasource><Layouts><Layout name="Clustering overzicht"/></Layouts>' + " " * 600 + "</qgis>")
        assert not algorithm._project_artifacts_valid(fake_project, template)
        # Older/custom workprojects need not keep the original input layers
        # in the tree. Their valid persisted sources still update the Scope.
        expected = [(str(f["Master_asset_id"]), str(f["Station"]), float(f["Ontwerp_A"]))
                    for f in snapshot().getFeatures()]
        station_layer = WorkflowRunner._project_layer_by_source(f"{root / 'import.gpkg'}|layername=stations")
        project.removeMapLayers([points.id(), station_layer.id()])
        assert WorkflowRunner.refresh_work_scope(state)
        assert project.layoutManager().layoutByName("Scope") == scope
        assert [(str(f["Master_asset_id"]), str(f["Station"]), float(f["Ontwerp_A"]))
                for f in snapshot().getFeatures()] == expected
        assert sum(bool(layer.customProperty("LSNetontwerp/scope_snapshot", False))
                   for layer in project.mapLayers().values()) == 2
        project.clear()
        # A selected alternative current must remain identical in the work
        # Scope and the frozen result, even if Hoogste Trafo is also present.
        from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib.scope_layout import add_scope_layout
        project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        current_points = persist(project, root / "current_points.gpkg", "current_points", [
            QgsField("Station", QVariant.String), QgsField("Hoogste Trafo", QVariant.Double),
            QgsField("Ontwerp_A", QVariant.Double), QgsField("Kabelstroom", QVariant.String),
        ], [(155000, 463000, ["S1", 100., 7.5, "7,5"]),
            (155020, 463000, ["S1", 200., 1234.5, "1.234,5"])])
        current_stations = persist(project, root / "current_stations.gpkg", "current_stations",
            [QgsField("Station", QVariant.String), QgsField("KVA", QVariant.Double),
             QgsField("trafo_power", QVariant.String)], [(155010, 463010, ["S1", 630., "400 kVA"])])
        loaded = {"aansluitingen_geclusterd": current_points, "stations_ontwerp": current_stations}
        frozen = add_scope_layout(project, None, loaded, root / "frozen", {})
        frozen_points = next(layer for layer in frozen.itemById("scopekaart").layers()
                             if layer.customProperty("LSNetontwerp/scope_role", "") == "connections")
        assert [float(f["Ontwerp_A"]) for f in frozen_points.getFeatures()] == [7.5, 1234.5]
        frozen_stations = next(layer for layer in frozen.itemById("scopekaart").layers()
                               if layer.customProperty("LSNetontwerp/scope_role", "") == "stations")
        assert labels(frozen_stations)["S1"] == "S1\n630 kVA"
        assert '<td>S1</td><td>630</td>' in frozen.itemById("scope_stationsoverzicht").text()
        assert rendered_rows(frozen)["S1"][1][3:] == ["2", fmt(1242.), fmt(630/.69), fmt(1242./(630/.69)*100)]
        editable = add_scope_layout(project, None, loaded, root / "editable", {},
                                    context={"current_field": "Kabelstroom"}, work_scope=True)
        editable_points = next(layer for layer in editable.itemById("scopekaart").layers()
                               if layer.customProperty("LSNetontwerp/scope_role", "") == "connections")
        assert [float(f["Ontwerp_A"]) for f in editable_points.getFeatures()] == [7.5, 1234.5]
        project.clear()
    print("SCOPE_WORKFLOW_TEST_OK (early scope, repeated station linking, persisted inputs outside layer tree, artifact validation)", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
