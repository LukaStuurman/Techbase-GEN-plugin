"""Native QGIS regression: independent scope boundaries, filters and templates."""
import json
import os
from pathlib import Path
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt.QtCore import QVariant
from qgis.core import (QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform,
                       QgsFeature, QgsField, QgsGeometry, QgsLayoutExporter, QgsLayoutItemLabel,
                       QgsLayoutPoint, QgsLayoutSize, QgsProject, QgsReadWriteContext, QgsRectangle,
                       QgsVectorLayer)

from ls_netontwerp_wizard.test_scope_workflow import persist
from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib.scope_layout import (
    _scope_table_colors, add_scope_layout, update_scope_presentation)


def polygon(project, wkt, name):
    layer = QgsVectorLayer("Polygon?crs=EPSG:28992", name, "memory")
    feature = QgsFeature()
    feature.setGeometry(QgsGeometry.fromWkt(wkt))
    assert layer.dataProvider().addFeatures([feature])[0]
    layer.updateExtents()
    project.addMapLayer(layer)
    return layer


def role(layout, name):
    return next(layer for layer in layout.itemById("scopekaart").layers()
                if layer.customProperty("LSNetontwerp/scope_role", "") == name)


def names(layout):
    return {str(feature["Station"]) for feature in role(layout, "stations").getFeatures()}


def palette_transfer(project, root, *, linked):
    """The new design's palette must not recolor the existing-situation Scope."""
    directory = root / ("palette_mixed" if linked else "palette_unlinked")
    directory.mkdir()
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
    points = persist(project, directory / "points.gpkg", "points", [
        QgsField("Station", QVariant.String), QgsField("Ontwerp_A", QVariant.Double)], [
        (155000, 463000, ["A" if linked else None, 10.]),
        (155010, 463010, [None, 20.])])
    stations = persist(project, directory / "stations.gpkg", "stations", [
        QgsField("Station", QVariant.String), QgsField("KVA", QVariant.Double)], [
        (155000, 463005, ["A", 400.]), (155010, 463005, ["B", 630.]),
        (155020, 463005, ["C", 400.])])
    loaded = {"aansluitingen_geclusterd": points, "stations_ontwerp": stations}
    before = add_scope_layout(project, None, loaded, directory / "work", {},
                              context={"current_field": "Ontwerp_A"}, work_scope=True)
    before_colors = _scope_table_colors(role(before, "connections"), role(before, "stations"))
    assert set(before_colors) == {"A", "B", "C"}, before_colors
    assert json.loads(before.customProperty("LSNetontwerp/scope_station_colors")) == before_colors
    template = directory / "work" / "scope.qpt"
    final_project = QgsProject()
    final_project.setCrs(project.crs())
    final = add_scope_layout(final_project, None, loaded, directory / "result",
                             {"A": (0, 0, 255), "B": (0, 255, 0), "C": (255, 0, 0)},
                             context={"scope_template": str(template)})
    after_colors = _scope_table_colors(role(final, "connections"), role(final, "stations"))
    assert after_colors == before_colors, (linked, before_colors, after_colors)
    final_project.clear()
    project.clear()


def main():
    app = QgsApplication([], False)
    app.initQgis()
    project = QgsProject.instance()
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        root = Path(temporary)
        points = persist(project, root / "points.gpkg", "points", [
            QgsField("Station", QVariant.String), QgsField("Ontwerp_A", QVariant.Double)],
            [(155001, 463001, [name, 8.7]) for name in ("Inside", "Outside", "Boundary", "Hole", "Missing")])
        stations = persist(project, root / "stations.gpkg", "stations", [
            QgsField("Station", QVariant.String), QgsField("KVA", QVariant.Double)], [
            (155001, 463001, ["Inside", 400.]), (155020, 463005, ["Outside", 630.]),
            (155000, 463005, ["Boundary", 400.]), (155005, 463005, ["Hole", 400.])])
        plan = polygon(project, "POLYGON ((155000 463000,155010 463000,155010 463010,155000 463010,155000 463000),"
                                "(155003 463003,155003 463007,155007 463007,155007 463003,155003 463003))", "Plangebied")
        neighborhood = polygon(project, "POLYGON ((154990 462990,155015 462990,155015 463015,154990 463015,154990 462990))", "Andere buurt")
        loaded = {"aansluitingen_geclusterd": points, "stations_ontwerp": stations,
                  "plangebied": plan, "buurtgebied": neighborhood}
        scope = add_scope_layout(project, None, loaded, root / "work", {}, context={"current_field": "Ontwerp_A"}, work_scope=True)
        assert names(scope) == {"Inside", "Outside", "Boundary", "Hole"}
        assert role(scope, "boundary").extent() != role(scope, "neighborhood").extent()
        original_geometry = [bytes(feature.geometry().asWkb()) for feature in stations.getFeatures()]
        result = update_scope_presentation(project, scope, hide_stations_outside_scope=True)
        assert result["visible_stations"] == 2 and result["hidden_stations"] == 2, result
        assert names(scope) == {"Inside", "Boundary"}, names(scope)
        table = scope.itemById("scope_stationsoverzicht").text()
        assert "<td>Outside</td>" not in table and "<td>Hole</td>" not in table
        assert "<td>Missing</td>" in table
        assert "Geen station gekoppeld" not in table
        assert stations.featureCount() == 4 and not stations.subsetString()
        assert points.featureCount() == 5
        assert [bytes(feature.geometry().asWkb()) for feature in stations.getFeatures()] == original_geometry
        update_scope_presentation(project, scope, hide_stations_outside_scope=False)
        assert names(scope) == {"Inside", "Outside", "Boundary", "Hole"}
        assert "<td>Outside</td>" in scope.itemById("scope_stationsoverzicht").text()

        # A polygon in a different CRS must use its geometry, not an RD bbox.
        geographic = QgsVectorLayer("Polygon?crs=EPSG:4326", "Scope WGS84", "memory")
        transform = QgsCoordinateTransform(plan.crs(), geographic.crs(), project)
        for feature in plan.getFeatures():
            copy = QgsFeature(feature)
            geometry = QgsGeometry(feature.geometry())
            geometry.transform(transform)
            copy.setGeometry(geometry)
            assert geographic.dataProvider().addFeatures([copy])[0]
        geographic.updateExtents()
        result = update_scope_presentation(project, scope, hide_stations_outside_scope=True, scope_layer=geographic)
        assert "Inside" in names(scope) and "Outside" not in names(scope) and "Hole" not in names(scope), names(scope)
        update_scope_presentation(project, scope, hide_stations_outside_scope=True, scope_layer=role(scope, "boundary"))

        # Editing the real print layout survives a source refresh and transfer.
        title = scope.itemById("stationsoverzicht_titel")
        title.setText("Den Dungen – mijn scope")
        title.attemptMove(QgsLayoutPoint(322, 20))
        custom = QgsLayoutItemLabel(scope)
        custom.setId("user_note")
        custom.setText("Gebruikersnotitie behouden")
        custom.attemptMove(QgsLayoutPoint(325, 190))
        custom.attemptResize(QgsLayoutSize(80, 8))
        scope.addLayoutItem(custom)
        map_item = scope.itemById("scopekaart")
        map_item.setMapRotation(17)
        map_item.zoomToExtent(QgsRectangle(154985, 462985, 155025, 463020))
        expected_extent = QgsRectangle(map_item.extent())
        expected_scale = map_item.scale()
        context = {"current_field": "Ontwerp_A", "hide_stations_outside_scope": True}
        assert add_scope_layout(project, None, loaded, root / "work", {}, context=context, work_scope=True) is scope
        assert scope.itemById("user_note").text() == "Gebruikersnotitie behouden"
        assert scope.itemById("stationsoverzicht_titel").text() == "Den Dungen – mijn scope"
        assert scope.itemById("stationsoverzicht_titel").positionWithUnits().x() == 322
        assert abs(scope.itemById("scopekaart").mapRotation() - 17) < 1e-8
        assert abs(scope.itemById("scopekaart").scale() - expected_scale) < 1e-5
        assert scope.itemById("scopekaart").extent().toString(5) == expected_extent.toString(5)
        assert names(scope) == {"Inside", "Boundary"}
        template = root / "saved_scope.qpt"
        assert scope.saveAsTemplate(str(template), QgsReadWriteContext())
        assert project.write(str(root / "work.qgz"))
        project.clear()
        assert project.read(str(root / "work.qgz"))
        scope = project.layoutManager().layoutByName("Scope")
        assert names(scope) == {"Inside", "Boundary"}
        from ls_netontwerp_wizard.layout_repairs import repair_scope_layouts
        scope.setCustomProperty("LSNetontwerp/scope_station_extent_pending", True)
        repair_scope_layouts(project)
        assert names(scope) == {"Inside", "Boundary"}
        assert scope.itemById("scopekaart").extent().toString(5) == expected_extent.toString(5)
        update_scope_presentation(project, scope, hide_stations_outside_scope=False)
        assert names(scope) == {"Inside", "Outside", "Boundary", "Hole"}

        result_project = QgsProject()
        result_project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        points = QgsVectorLayer(f"{root / 'points.gpkg'}|layername=points", "points", "ogr")
        stations = QgsVectorLayer(f"{root / 'stations.gpkg'}|layername=stations", "stations", "ogr")
        # Use persistent, independent boundaries from the saved work project.
        loaded = {"aansluitingen_geclusterd": points, "stations_ontwerp": stations,
                  "plangebied": role(scope, "boundary"), "buurtgebied": role(scope, "neighborhood")}
        final = add_scope_layout(result_project, None, loaded, root / "result", {},
                                 context={"scope_template": str(template), "hide_stations_outside_scope": True})
        assert final.itemById("user_note").text() == "Gebruikersnotitie behouden"
        assert final.itemById("stationsoverzicht_titel").text() == "Den Dungen – mijn scope"
        assert abs(final.itemById("scopekaart").mapRotation() - 17) < 1e-8
        assert abs(final.itemById("scopekaart").scale() - expected_scale) < 1e-5
        assert final.itemById("scopekaart").extent().toString(5) == expected_extent.toString(5)
        assert names(final) == {"Inside", "Boundary"}
        final_layers = final.itemById("scopekaart").layers()
        assert len({layer.id() for layer in final_layers}) == len(final_layers)
        assert final.itemById("legenda").model().rootGroup().findLayer(role(final, "neighborhood").id()) is not None
        assert result_project.write(str(root / "result.qgz"))
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = 72
        assert QgsLayoutExporter(final).exportToImage(str(root / "scope.png"), settings) == QgsLayoutExporter.Success
        assert (root / "scope.png").stat().st_size > 10000
        update_scope_presentation(result_project, final, hide_stations_outside_scope=False, neighborhood=None)
        assert names(final) == {"Inside", "Outside", "Boundary", "Hole"}
        assert not any(layer.customProperty("LSNetontwerp/scope_role", "") == "neighborhood" for layer in final.itemById("scopekaart").layers())
        assert not any(layer.customProperty("LSNetontwerp/scope_role", "") == "neighborhood" for layer in result_project.mapLayers().values())
        # A remembered inventory must not resurrect stations deleted in the
        # source; it only prevents display zoom/filter from pruning candidates.
        outside = next(feature.id() for feature in stations.getFeatures() if feature["Station"] == "Outside")
        assert stations.dataProvider().deleteFeatures([outside])
        add_scope_layout(result_project, None, loaded, root / "result", {},
                         context={"hide_stations_outside_scope": False}, work_scope=True)
        assert names(final) == {"Inside", "Boundary", "Hole"}
        assert "Outside" not in json.loads(final.customProperty("LSNetontwerp/scope_station_inventory"))["names"]
        result_project.clear()
        project.clear()
        palette_transfer(project, root, linked=False)
        palette_transfer(project, root, linked=True)
    print("SCOPE_PRESENTATION_OK (native QGIS; polygon holes, boundaries, CRS, reversible persisted filter, table, independent neighborhood, edited template/palette transfer and PNG render)", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
