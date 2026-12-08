"""Generate an independent trench review layer from the prepared design."""

import re
from pathlib import Path
from uuid import uuid4

from qgis.PyQt.QtGui import QColor
from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsGeometry,
    QgsProcessingException,
    QgsProject,
    QgsVectorFileWriter,
    QgsVectorLayer,
)

_LAYER_NAME = "sleuven_genood"
_DISPLAY_NAME = "Sleuven geknipt/genood (voor clustering)"


def _source_layer(project, uri, description):
    layer = next((layer for layer in project.mapLayers().values()
                  if isinstance(layer, QgsVectorLayer) and layer.source() == uri), None)
    if layer is None:
        layer = QgsVectorLayer(uri, description, "ogr")
    if not layer.isValid() or not layer.crs().isValid():
        raise QgsProcessingException(f"De laag {description} kan niet met een geldig CRS worden geopend.")
    return layer


def _network_inputs(state, project):
    from shapely import force_2d, from_wkb
    from shapely.ops import unary_union

    from .algorithms.laagspanning_clustering_tool import LaagspanningClusteringAlgorithm

    values = state["values"]
    algorithm = LaagspanningClusteringAlgorithm()
    rd = QgsCoordinateReferenceSystem("EPSG:28992")

    def imported(key, title):
        return _source_layer(project, f"{state['import_gpkg']}|layername={values[key]}", title)

    def geometry(layer, function_filter=None):
        index, terms = None, ()
        if function_filter is not None:
            name, words = function_filter
            index = algorithm._function_field_index(layer, name, layer.name())
            terms = algorithm._function_terms(words)
        tests = [re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE) for term in terms]
        transform = QgsCoordinateTransform(layer.crs(), rd, project) if layer.crs() != rd else None
        for feat in layer.getFeatures():
            if index is not None and tests and not any(regex.search(str(feat[index])) for regex in tests):
                continue
            if not feat.hasGeometry() or feat.geometry().isEmpty():
                continue
            shape = QgsGeometry(feat.geometry())
            shape.convertToStraightSegment()
            if transform is not None:
                shape.transform(transform)
            yield force_2d(from_wkb(bytes(shape.asWkb())))

    boundary = None
    if state.get("plan_gpkg"):
        plan = _source_layer(project, f"{state['plan_gpkg']}|layername=plangebied", "Plangebied")
        boundary = unary_union([shape.buffer(0) for shape in geometry(plan)])
        if boundary.is_empty:
            raise QgsProcessingException("Het plangebied voor de sleuvenlaag is leeg of ongeldig.")

    origin = [
        (imported("layer_main_cables", "LS-kabels"), "main", 1.0),
    ]
    if values.get("layer_connection_cables"):
        origin.append((imported("layer_connection_cables", "Aansluitkabels"), "connection", 0.0))
    if state.get("repair_trenches"):
        origin.append((_source_layer(project, state["repair_trenches"], "Getekende verbindingssleuven"), None, 1.0))

    cables = []
    factors = []
    for layer, role, factor in origin:
        function_filter = (values.get(f"field_{role}_function", ""),
                           values.get(f"{role}_function_words", "")) if role else None
        for shape in geometry(layer, function_filter):
            if boundary is not None and not values.get("allow_external_routes", False):
                shape = shape.intersection(boundary)
            if not shape.is_empty:
                cables.append(shape)
                factors.append(factor)

    points = _source_layer(
        project, f"{state['points_gpkg']}|layername={state.get('points_layer') or Path(state['points_gpkg']).stem}",
        "LS-aansluitingen ontwerpstroom",
    )
    stations = imported("layer_stations", "Bestaande stations")
    terminal_boundary = boundary.buffer(0.05) if boundary is not None and values.get("only_plan") else None

    def terminals(layer):
        return [shape for shape in geometry(layer)
                if shape.geom_type == "Point" and (terminal_boundary is None or terminal_boundary.covers(shape))]

    return cables, factors, terminals(points), terminals(stations)


def open_or_create_prepared_trenches(state, *, project=None, progress=None):
    """Open or create the editable GeoPackage preview; do not alter design input.

    The working project must be open. It includes physical main and connection
    cables and any approved repair links, but not links inferred by clustering.
    A later invocation opens the same layer and never overwrites user edits.
    """
    project = project if project is not None else QgsProject.instance()
    progress = progress or (lambda *_: None)
    work_path = state.get("work_project") if state else None
    if not (work_path and project.fileName() and Path(work_path).resolve() == Path(project.fileName()).resolve()):
        raise QgsProcessingException("Open eerst het voorbereide QGIS-werkproject van stap 2.")

    path = Path(state["result_dir"]) / "sleuven_voor_clustering.gpkg"
    uri = f"{path}|layername={_LAYER_NAME}"
    if path.exists():
        layer = _source_layer(project, uri, _DISPLAY_NAME)
    else:
        try:
            from .algorithms.laagspanning_clustering_lib.network_noding import (
                CRS_RD, gpd, node_cable_network,
            )
        except ImportError as exc:
            raise QgsProcessingException(f"De sleuvenrekenomgeving ontbreekt: {exc}") from exc
        progress(10, "Kabels, aansluitingen en stations lezen")
        cables, factors, points, stations = _network_inputs(state, project)
        if not cables:
            raise QgsProcessingException("Geen bruikbare kabels voor de sleuvenlaag gevonden.")
        progress(40, "Sleuven op kruisingen en knooppunten knippen")
        result = node_cable_network(
            gpd.GeoDataFrame({"Rekenfactor": factors}, geometry=cables, crs=CRS_RD),
            gpd.GeoDataFrame(geometry=points, crs=CRS_RD),
            gpd.GeoDataFrame(geometry=stations, crs=CRS_RD),
            state["values"].get("node_tolerance", 1.0),
        )
        progress(85, "Sleuvenlaag opslaan")
        # Write to a unique sibling first; a failed write cannot leave a
        # partial GeoPackage where the next click expects an editable result.
        staging = path.with_name(f".sleuven_{uuid4().hex}.gpkg")
        try:
            result.to_file(staging, layer=_LAYER_NAME, driver="GPKG", index=False)
            if path.exists():
                raise QgsProcessingException("De sleuvenlaag is tegelijk door een andere actie gemaakt. Open deze opnieuw.")
            staging.rename(path)
        finally:
            staging.unlink(missing_ok=True)
        layer = _source_layer(project, uri, _DISPLAY_NAME)
        symbol = layer.renderer().symbol()
        symbol.setColor(QColor("#a15c14"))
        symbol.setWidth(0.55)

    layer.setCustomProperty("LSNetontwerp/prepared_trenches", True)
    metadata = layer.metadata()
    metadata.setAbstract(
        "Genode kabelgeometrie voor controle en bewerking vóór clustering. "
        "Dit is een aparte werklaag. Clustering houdt de oorspronkelijke "
        "kabelbronnen en historische kabelgroepen aan."
    )
    layer.setMetadata(metadata)
    if project.mapLayer(layer.id()) is None:
        project.addMapLayer(layer)
        if not project.write():
            project.removeMapLayer(layer.id())
            raise QgsProcessingException(
                "De sleuvenlaag is opgeslagen maar kon niet in het QGIS-werkproject worden vastgelegd."
            )
    else:
        node = project.layerTreeRoot().findLayer(layer.id())
        if node is not None:
            node.setItemVisibilityChecked(True)
    progress(100, "Sleuvenlaag gereed")
    return layer
