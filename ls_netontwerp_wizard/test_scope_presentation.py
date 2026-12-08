"""Native QGIS test: the same edited Scope survives a result-project rebuild."""
import json
import os
from pathlib import Path
import tempfile

from test_scope_workflow import persist
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtWidgets import QDialog, QWidget
from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField,
                       QgsGeometry, QgsLayoutItemLabel, QgsLayoutPoint, QgsProject,
                       QgsRectangle, QgsVectorLayer)
from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib.scope_layout import (
    add_scope_layout, _extent_key)
from ls_netontwerp_wizard.scope_options import ScopeOptionsDialog
from ls_netontwerp_wizard.workflow import WorkflowRunner


def polygon(wkt):
    result = QgsVectorLayer("Polygon?crs=EPSG:28992", "Polygoon", "memory")
    f = QgsFeature()
    f.setGeometry(QgsGeometry.fromWkt(wkt))
    assert result.dataProvider().addFeatures([f])[0]
    result.updateExtents()
    return result


def roles(scope):
    return {layer.customProperty("LSNetontwerp/scope_role", ""): layer
            for layer in scope.itemById("scopekaart").layers()}


def station_names(scope):
    return {f["Station"] for f in roles(scope)["stations"].getFeatures()}


def main():
    app = QgsApplication([], False)
    app.initQgis()
    project = QgsProject.instance()
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        work = root / "work.qgz"
        project.setFileName(str(work))
        point_rows = [
            (155001, 463001, ["A", 15.0]),
            (155009, 463009, ["Buiten", 10.0]),
        ]
        point_fields = [QgsField("Station", QVariant.String), QgsField("Hoogste Trafo", QVariant.Double)]
        persist(project, root / "points.gpkg", "points", point_fields, point_rows)
        station_rows = [
            (155001, 463001, ["A", 630.0]), (155010, 463002, ["Grens", 400.0]),
            (155015, 463015, ["Buiten", 400.0]),
        ]
        station_fields = [QgsField("Station", QVariant.String), QgsField("KVA", QVariant.Double)]
        source_stations = persist(project, root / "import.gpkg", "stations", station_fields, station_rows)
        state = {"values": {"layer_stations": "stations", "field_station_name": "Station"},
                 "points_gpkg": str(root / "points.gpkg"), "points_layer": "points",
                 "import_gpkg": str(root / "import.gpkg"), "work_project": str(work),
                 "result_dir": str(root), "status": "ontwerpstroom_controleren"}
        scope_layer = polygon("POLYGON ((155000 463000,155010 463000,155010 463010,155000 463010,155000 463000))")
        neighborhood = polygon("POLYGON ((155000 463000,155020 463000,155020 463020,155000 463020,155000 463000))")
        assert WorkflowRunner.refresh_work_scope(state)
        scope_layer.setName("Aparte scope")
        neighborhood.setName("Aparte buurt")
        project.addMapLayers([scope_layer, neighborhood])
        host = QWidget()
        host.prepared_state = state
        settings = ScopeOptionsDialog(host)
        settings.plan.setCurrentIndex(settings.plan.findText("Aparte scope"))
        settings.neighborhood.setCurrentIndex(settings.neighborhood.findText("Aparte buurt"))
        settings.hide.setChecked(True)
        settings.save()
        accepted = getattr(QDialog, "DialogCode", QDialog).Accepted
        assert settings.result() == accepted, settings.status.text()
        state = host.prepared_state
        scope = project.layoutManager().layoutByName("Scope")
        assert scope is not None
        assert station_names(scope) == {"A", "Grens"}, station_names(scope)
        assert roles(scope)["boundary"].extent().width() == 10
        assert roles(scope)["neighborhood"].extent().width() == 20
        assert '<td>Buiten</td>' not in scope.itemById("scope_stationsoverzicht").text()
        assert source_stations.featureCount() == 3
        assert roles(scope)["connections"].featureCount() == 2

        scope.itemById("stationsoverzicht_titel").setText("Mijn Scope-titel")
        label = QgsLayoutItemLabel(scope)
        label.setId("eigen_opmerking")
        label.setText("Meenemen naar resultaat")
        scope.addLayoutItem(label)
        label.attemptMove(QgsLayoutPoint(32, 24))
        scope.itemById("scopekaart").zoomToExtent(QgsRectangle(154850, 462850, 155130, 463110))
        edited_extent = _extent_key(scope.itemById("scopekaart"))
        assert WorkflowRunner.refresh_work_scope(state)
        assert _extent_key(scope.itemById("scopekaart")) == edited_extent
        assert station_names(scope) == {"A", "Grens"}
        result_dir = root / "result"
        WorkflowRunner._stage_scope_presentation(state, result_dir)
        options = json.loads((result_dir / "scope_voorbereiding.json").read_text())
        options["stations_uri"] = f"{root / 'import.gpkg'}|layername=stations"
        assert options["hide_outside_stations"]
        (result_dir / "scope_invoer.json").write_text(json.dumps(options), encoding="utf-8")
        project.clear()
        project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        points = persist(project, root / "clustered.gpkg", "points", point_fields, [
            (155001, 463001, ["GewijzigdNaClustering", 99.0]),
        ])
        stations = persist(project, root / "optimized.gpkg", "stations", station_fields, [
            (155001, 463001, ["GewijzigdNaClustering", 123.0]),
        ])
        final = add_scope_layout(project, None, {"aansluitingen_geclusterd": points,
            "stations_ontwerp": stations}, result_dir, {}, context=options)
        assert station_names(final) == {"A", "Grens"}
        assert _extent_key(final.itemById("scopekaart")) == edited_extent
        assert final.itemById("stationsoverzicht_titel").text() == "Mijn Scope-titel"
        assert final.itemById("eigen_opmerking").text() == "Meenemen naar resultaat"
        assert final.itemById("eigen_opmerking").positionWithUnits().x() == 32
        assert roles(final)["neighborhood"].extent().width() == 20
        assert {f["Station"] for f in roles(final)["connections"].getFeatures()} == {"A", "Buiten"}
        result_path = result_dir / "result.qgz"
        assert project.write(str(result_path))
        project.clear()
        assert project.read(str(result_path))
        reopened = project.layoutManager().layoutByName("Scope")
        assert station_names(reopened) == {"A", "Grens"}
        assert roles(reopened)["boundary"].isValid() and roles(reopened)["neighborhood"].isValid()
        assert reopened.itemById("eigen_opmerking").text() == "Meenemen naar resultaat"
        host.prepared_state = dict(state, clustering_dir=str(result_dir), final_project=str(result_path))
        result_options = ScopeOptionsDialog(host, result=True)
        result_options.hide.setChecked(False)
        result_options.save()
        assert result_options.result() == accepted, result_options.status.text()
        assert station_names(reopened) == {"A", "Buiten", "Grens"}
        assert roles(reopened)["neighborhood"].extent().width() == 20
        assert _extent_key(reopened.itemById("scopekaart")) == edited_extent
        assert host.prepared_state["scope_hide_outside_stations"] is True
        project.clear()
    print("SCOPE_PRESENTATION_OK (layout, draw extent, polygon, neighborhood, filtered stations and project reopen)", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
