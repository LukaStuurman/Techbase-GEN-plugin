"""Persistent, independent view of the current station assignments."""
import hashlib
import html
import json
import math
import re
from pathlib import Path
from uuid import uuid4

from qgis.PyQt.QtCore import Qt, QVariant
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtXml import QDomDocument
from qgis.core import (Qgis, QgsCategorizedSymbolRenderer, QgsCoordinateTransform, QgsFeature, QgsField, QgsFillSymbol, QgsGeometry,
    QgsCoordinateReferenceSystem, QgsExpression, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap,
    QgsLayoutItemMapGrid, QgsLayoutItemPage, QgsLayoutPoint, QgsLayoutSize, QgsLegendStyle,
    QgsLineSymbol, QgsMarkerSymbol, QgsPalLayerSettings, QgsPrintLayout,
    QgsMessageLog, QgsProperty, QgsProviderRegistry, QgsReadWriteContext, QgsRectangle,
    QgsRendererCategory, QgsSymbolLayer, QgsTextBufferSettings, QgsTextFormat, QgsVectorFileWriter,
    QgsVectorLayer, QgsVectorLayerSimpleLabeling, QgsVariantUtils, QgsWkbTypes)

try:
    from .layout_style_utils import configure_layout_style, ensure_scope_connection_labels, ensure_connections_legend, map_grid_enum
    from ...scope_contrast_colors import choose_scope_colors
except ImportError:
    from layout_style_utils import configure_layout_style, ensure_scope_connection_labels, ensure_connections_legend, map_grid_enum
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from ls_netontwerp_wizard.scope_contrast_colors import choose_scope_colors


def text(value):
    return "" if QgsVariantUtils.isNull(value) else str(value).strip()


def field(layer, *names):
    fields = {item.name().casefold(): index for index, item in enumerate(layer.fields())}
    return next((fields[str(name).casefold()] for name in names
                 if name and str(name).casefold() in fields), -1)


def _context_layer(uri, name, manifest):
    """Resolve portable OGR sources against their manifest, keeping URI options."""
    registry = QgsProviderRegistry.instance()
    parts = registry.decodeUri("ogr", str(uri))
    path = parts.get("path", "")
    if path and not Path(path).is_absolute():
        parts["path"] = str((manifest.parent / path).resolve())
        uri = registry.encodeUri("ogr", parts) or uri
    return QgsVectorLayer(str(uri), name, "ogr")


def _station_capacity(source, feature, context, name, *, original):
    """Read kVA using the same priority as the clustering input.

    An explicit invalid source value stays unknown, rather than falling back
    to stale KVA/Max_A metadata. No capacity is invented for missing stations.
    """
    def positive(value, *, embedded=False, factor=1.0):
        try:
            raw = text(value)
            if embedded:
                matches = re.findall(r"[-+]?\d+(?:[.,]\d+)?", raw)
                if not matches:
                    return None
                raw = matches[-1]
            result = float(raw.replace(",", ".")) * factor
            return result if math.isfinite(result) and result > 0 else None
        except (TypeError, ValueError):
            return None

    if original:
        overrides = context.get("station_capacity_overrides") or {}
        if name in overrides:
            return positive(overrides[name])
        selected = context.get("station_capacity_field")
        if selected:
            index = field(source, selected)
            return positive(feature[index], embedded=True) if index >= 0 else None

    # Result stations have a canonical KVA column; older inputs may only have
    # Max_A or a textual capacity. This matches the automatic engine fallback.
    for names, factor, embedded in (
        (("KVA",), 1.0, False),
        (("Max_A",), 0.23 * 3.0, False),
        (("Status", "trafo_power", "Vermogen"), 1.0, True),
    ):
        index = field(source, *names)
        if index >= 0:
            value = positive(feature[index], embedded=embedded, factor=factor)
            if value is not None:
                return value
    return None


def _format_scope_kva(value):
    if QgsVariantUtils.isNull(value):
        return "Onbekend"
    return f"{float(value):.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _station_rows(project, source, target, context, linked_names, extent, *, original, extent_crs, boundary=None):
    """Keep source station types separate from the output's Bestaand/Nieuw status."""
    name_index = field(source, context.get("station_field", "Station"), "Station", "Cluster", "Stationsnaam", "Stationsnaa")
    type_index = field(source, "Type")
    rows = []
    for feature in source.getFeatures():
        kind = text(feature[type_index]).casefold() if type_index >= 0 else ""
        if kind in ("nieuw", "gepland", "new", "planned"):
            continue
        if not original and type_index >= 0 and kind != "bestaand":
            continue
        shape = QgsGeometry(feature.geometry())
        if shape.isEmpty():
            continue
        if source.crs() != target.crs():
            shape.transform(QgsCoordinateTransform(source.crs(), target.crs(), project))
        name = text(feature[name_index]) if name_index >= 0 else ""
        # Nearby existing stations also matter when they have no connection in
        # this selection. Linked stations outside the frame remain in scope.
        map_shape = QgsGeometry(shape)
        if target.crs() != extent_crs:
            map_shape.transform(QgsCoordinateTransform(target.crs(), extent_crs, project))
        if boundary is not None:
            if not boundary.intersects(shape):
                continue
        elif name not in linked_names and not extent.intersects(map_shape.boundingBox()):
            continue
        row = QgsFeature(target.fields())
        row.setGeometry(shape)
        row["Station"] = name
        if target.fields().lookupField("KVA") >= 0:
            row["KVA"] = _station_capacity(source, feature, context, name, original=original)
        rows.append(row)
    return rows


def ensure_scope_station_labels(stations):
    has_capacity = field(stations, "KVA") >= 0
    version = "2" if has_capacity else "1"
    if stations.customProperty("LSNetontwerp/scope_station_labels", "") == version and stations.labelsEnabled():
        return False
    settings = QgsPalLayerSettings()
    if has_capacity:
        settings.isExpression = True
        settings.fieldName = (
            'concat("Station", \'\\n\', CASE WHEN "KVA" IS NULL THEN \'kVA onbekend\' '
            'ELSE format_number("KVA", CASE WHEN round("KVA", 0) = "KVA" THEN 0 '
            'WHEN round("KVA", 1) = "KVA" THEN 1 ELSE 2 END) || \' kVA\' END)'
        )
    else:
        settings.fieldName = "Station"
    settings.enabled = True
    settings.scaleVisibility = False
    settings.displayAll = True
    settings.priority = 10
    settings.obstacle = False
    settings.zIndex = 100.0
    try:
        placement = settings.placementSettings()
        placement.setAllowDegradedPlacement(True)
        placement.setOverlapHandling(Qgis.LabelOverlapHandling.AllowOverlapAtNoCost)
        settings.setPlacementSettings(placement)
    except (AttributeError, TypeError):
        pass
    font = QFont("Arial", 8)
    font.setBold(True)
    text_format = QgsTextFormat()
    text_format.setFont(font)
    text_format.setSize(8.0)
    text_format.setSizeUnit(Qgis.RenderUnit.Points)
    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(.65)
    buffer.setSizeUnit(Qgis.RenderUnit.Millimeters)
    buffer.setColor(QColor("white"))
    text_format.setBuffer(buffer)
    settings.setFormat(text_format)
    stations.setLabeling(QgsVectorLayerSimpleLabeling(settings))
    stations.setLabelsEnabled(True)
    configure_layout_style(stations, label_scale=.7)
    stations.setCustomProperty("LSNetontwerp/scope_station_labels", version)
    return True


def _include_station_extent(map_item, stations):
    previous = map_item.extent()
    extent = QgsRectangle(previous)
    for feature in stations.getFeatures():
        if feature.hasGeometry() and not feature.geometry().isEmpty():
            shape = QgsGeometry(feature.geometry())
            if stations.crs() != map_item.crs():
                shape.transform(QgsCoordinateTransform(stations.crs(), map_item.crs(), map_item.layout().project()))
            extent.combineExtentWith(shape.boundingBox())
    if extent == previous:
        return False
    extent.grow(max(extent.width(), extent.height()) * .02)
    map_item.zoomToExtent(extent)
    return True


def repair_scope_station_snapshot(project, layout, points, stations):
    """Add missing original stations to an old snapshot; keep frozen positions."""
    if stations.customProperty("LSNetontwerp/scope_station_snapshot_version", "") == "2":
        return False
    map_item = layout.itemById("scopekaart")
    if map_item is None:
        return False
    if layout.customProperty("LSNetontwerp/scope_inside_only", False):
        return False
    linked_names = {text(feature["Station"]) for feature in points.getFeatures() if text(feature["Station"])}
    existing_names = {text(feature["Station"]) for feature in stations.getFeatures() if text(feature["Station"])}
    needs_source = stations.featureCount() == 0 or bool(linked_names - existing_names)
    path = QgsProviderRegistry.instance().decodeUri(points.providerType(), points.source()).get("path", "")
    manifest = Path(path).parent / "scope_invoer.json" if path else None

    def unavailable(message):
        if needs_source and layout.customProperty("LSNetontwerp/scope_station_warning", "") != message:
            layout.setCustomProperty("LSNetontwerp/scope_station_warning", message)
            QgsMessageLog.logMessage(message, "LS Netontwerp", Qgis.MessageLevel.Warning)
        return False

    if manifest is None or not manifest.exists():
        return unavailable("Bestaande Scope-stations konden niet worden hersteld: scope_invoer.json ontbreekt. De bevroren aansluitingen blijven behouden.")
    try:
        context = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return unavailable("Bestaande Scope-stations konden niet worden hersteld: de oorspronkelijke Scope-context is niet leesbaar.")
    uri = context.get("stations_uri")
    if not uri:
        return unavailable("Bestaande Scope-stations konden niet worden hersteld: de oorspronkelijke stationsbron is niet vastgelegd.")
    original = _context_layer(uri, "Scope stations bron", manifest)
    if not original.isValid():
        return unavailable("Bestaande Scope-stations konden niet worden hersteld: de oorspronkelijke stationsbron is niet beschikbaar.")
    candidates = _station_rows(project, original, stations, context, linked_names,
                               map_item.extent(), original=True, extent_crs=map_item.crs())
    existing_shapes = {bytes(feature.geometry().asWkb()) for feature in stations.getFeatures() if not text(feature["Station"])}
    additions = [feature for feature in candidates
                 if (text(feature["Station"]) and text(feature["Station"]) not in existing_names)
                 or (not text(feature["Station"]) and bytes(feature.geometry().asWkb()) not in existing_shapes)]
    if not additions and stations.featureCount() == 0:
        return unavailable("Bestaande Scope-stations konden niet worden hersteld: de oorspronkelijke bron bevat geen bruikbare bestaande stations voor deze Scope.")
    if additions:
        if not stations.dataProvider().addFeatures(additions)[0]:
            return unavailable("Bestaande Scope-stations konden niet aan de opgeslagen momentopname worden toegevoegd; controleer de schrijfrechten van het Scope-bestand.")
        stations.updateExtents()
        stations.triggerRepaint()
        layout.setCustomProperty("LSNetontwerp/scope_station_extent_pending", True)
    layout.removeCustomProperty("LSNetontwerp/scope_station_warning")
    # Repair an old snapshot once. Future source edits must not silently change
    # the existing-situation map when the project is opened again.
    stations.setCustomProperty("LSNetontwerp/scope_station_snapshot_version", "2")
    return True



SCOPE_COLOR_VERSION = "LSNetontwerp/scope_contrast_colors"


def _scope_marker_colors(points):
    renderer = points.renderer()
    if not isinstance(renderer, QgsCategorizedSymbolRenderer):
        return {}
    return {text(category.value()): category.symbol().color().name()
            for category in renderer.categories()
            if text(category.value()) and category.symbol() is not None}


def _point_coords(layer, geometry, project, target_crs):
    if geometry is None or geometry.isEmpty():
        return None
    try:
        shape = QgsGeometry(geometry)
        if layer.crs() != target_crs:
            shape.transform(QgsCoordinateTransform(layer.crs(), target_crs, project))
        point = shape.asMultiPoint()[0] if shape.isMultipart() else shape.asPoint()
        return float(point.x()), float(point.y())
    except (AttributeError, IndexError, TypeError, ValueError):
        return None


def _pastel(color):
    """Use the same 30% color / 70% white blend as Clustering overzicht."""
    rgb = QColor(color)
    if not rgb.isValid():
        rgb = QColor("#94a3b8")
    return "#" + "".join(f"{round(component * .3 + 255 * .7):02x}"
                         for component in (rgb.red(), rgb.green(), rgb.blue()))


SCOPE_TABLE_HEADER = (
    '<tr style="background-color:#eeeeee"><th>Nr</th><th>Station</th><th>kVA</th>'
    '<th>Aantal</th><th>Belast A</th><th>Max A</th><th>Benut %</th></tr>'
)
LEGACY_SCOPE_HEADERS = (
    '<th>Station</th><th>Aantal</th><th>Ontwerp A</th>',
    '<th>Station</th><th>kVA</th><th>Aantal</th><th>Ontwerp A</th>',
)


def _recolor_scope_table(table, colors):
    """Recolor generated rows (or older swatches), preserving their data."""
    if not isinstance(table, QgsLayoutItemLabel):
        return False
    original = table.text()
    if SCOPE_TABLE_HEADER in original:
        pattern = re.compile(r'(<tr style="background-color:)[^"]+("><td>[^<]*</td><td>)([^<]*)(</td>)')
        def substitute(match):
            station = html.unescape(match.group(3))
            value = "#94a3b8" if station == "Geen station gekoppeld" else colors.get(station)
            if value is None:
                return match.group(0)
            return match.group(1) + _pastel(value) + match.group(2) + match.group(3) + match.group(4)
    elif any(header in original for header in LEGACY_SCOPE_HEADERS):
        pattern = re.compile(r'(<td bgcolor=")[^"]+(">&nbsp;</td><td>)([^<]*)(</td>)')
        def substitute(match):
            station = html.unescape(match.group(3))
            value = "#94a3b8" if station == "Geen station gekoppeld" else colors.get(station)
            if value is None:
                return match.group(0)
            return match.group(1) + value + match.group(2) + match.group(3) + match.group(4)
    else:
        return False
    changed = pattern.sub(substitute, original)
    if changed != original:
        table.setText(changed)
        return True
    return False


def _scope_table_colors(points, stations):
    """Use the actual map colors, including stations with zero connections."""
    colors = _scope_marker_colors(points)
    renderer = stations.renderer()
    symbol = renderer.symbol() if hasattr(renderer, "symbol") else None
    if symbol is None or not symbol.symbolLayerCount():
        return colors
    prop = symbol.symbolLayer(0).dataDefinedProperties().property(QgsSymbolLayer.Property.FillColor)
    expression = QgsExpression(prop.expressionString()) if prop.isActive() and prop.expressionString() else None
    context = stations.createExpressionContext()
    for feature in stations.getFeatures():
        name = text(feature["Station"])
        if not name or name in colors:
            continue
        context.setFeature(feature)
        color = QColor(str(expression.evaluate(context))) if expression is not None else symbol.color()
        if not color.isValid():
            color = symbol.color()
        colors[name] = color.name()
    return colors


def ensure_scope_station_table(layout, points, stations, *, force=False):
    """Upgrade the generated Scope table without altering frozen source data.

    Counts and loads are aggregated from the original Scope connections, not
    the optimized Cluster assignments. The nominal maximum is kVA / .69,
    matching the clustering engine. Unknown currents/capacity stay unknown.
    """
    table = layout.itemById("scope_stationsoverzicht")
    if not isinstance(table, QgsLayoutItemLabel):
        return False
    if not force and (layout.customProperty("LSNetontwerp/scope_table_version", "") == "1"
                      or not any(header in table.text() for header in LEGACY_SCOPE_HEADERS)):
        return False
    colors = _scope_table_colors(points, stations)
    capacities = {}
    names = set()
    kva_index = field(stations, "KVA")
    for feature in stations.getFeatures():
        name = text(feature["Station"])
        if not name:
            continue
        names.add(name)
        value = feature[kva_index] if kva_index >= 0 else None
        try:
            kva = float(value) if not QgsVariantUtils.isNull(value) else None
            if kva is not None and (not math.isfinite(kva) or kva <= 0):
                kva = None
        except (TypeError, ValueError):
            kva = None
        capacities.setdefault(name, set()).add(kva)
    unlinked = False
    for feature in points.getFeatures():
        name = text(feature["Station"])
        if name:
            if not layout.customProperty("LSNetontwerp/scope_inside_only", False) or name in capacities:
                names.add(name)
        else:
            unlinked = True
    lines = []
    # Keep the visual order stable; unlinked connections are not a station.
    for index, station in enumerate(sorted(names) + ([""] if unlinked else []), 1):
        escaped = station.replace("'", "''")
        condition = f'coalesce("Station", \'\') = \'{escaped}\''
        count = f"aggregate('{points.id()}', 'count', $id, {condition})"
        load = f"coalesce(aggregate('{points.id()}', 'sum', \"Ontwerp_A\", {condition}), 0)"
        missing = f"aggregate('{points.id()}', 'count', $id, ({condition}) AND \"Ontwerp_A\" IS NULL)"
        load_text = f"[% CASE WHEN {missing} > 0 THEN '—' ELSE format_number({load}, 1) END %]"
        known = capacities.get(station, set())
        kva = next(iter(known)) if len(known) == 1 else None
        capacity = _format_scope_kva(kva) if station else "—"
        if kva is not None:
            maximum = kva / 0.23 / 3.0
            max_text = f"[% format_number({maximum!r}, 1) %]"
            utilization = (f"[% CASE WHEN {missing} > 0 THEN '—' "
                           f"ELSE format_number(({load}) / {maximum!r} * 100, 1) END %]")
        else:
            max_text = utilization = "—"
        number = str(index) if station else "—"
        fill = _pastel(colors.get(station, "#94a3b8"))
        lines.append(f'<tr style="background-color:{fill}"><td>{number}</td>'
                     f'<td>{html.escape(station or "Geen station gekoppeld")}</td>'
                     f'<td>{html.escape(capacity)}</td><td>[% {count} %]</td>'
                     f'<td>{load_text}</td><td>{max_text}</td><td>{utilization}</td></tr>')
    table.setText('<table width="100%" border="1" cellspacing="0" cellpadding="0" '
                  'style="font-family:Arial; font-size:6pt; border-color:#7d7d7d;">'
                  + SCOPE_TABLE_HEADER + ''.join(lines) + '</table>')
    layout.setCustomProperty("LSNetontwerp/scope_table_version", "1")
    return True


def ensure_scope_color_contrast(project, points, stations, table=None):
    """Color frozen Scope groups by proximity, once per generated snapshot.

    Existing 1.33.4 snapshots are migrated without touching geometries, actual
    station assignments or the layout extent. Later user recoloring is retained.
    """
    current = _scope_marker_colors(points)
    if not current:
        return False, {}
    if points.customProperty(SCOPE_COLOR_VERSION, "") == "1":
        return False, current
    locations = {station: [] for station in current}
    for layer in (points, stations):
        for feature in layer.getFeatures():
            station = text(feature["Station"])
            if not station:
                continue
            coordinate = _point_coords(layer, feature.geometry(), project, points.crs())
            if coordinate is not None:
                locations.setdefault(station, []).append(coordinate)
    colors = choose_scope_colors(locations, current)
    renderer = points.renderer().clone()
    for index, category in enumerate(renderer.categories()):
        station = text(category.value())
        if station in colors:
            symbol = category.symbol().clone()
            symbol.setColor(QColor(colors[station]))
            renderer.updateCategorySymbol(index, symbol)
    points.setRenderer(renderer)
    station_renderer = stations.renderer().clone()
    station_symbol = station_renderer.symbol().clone() if hasattr(station_renderer, "symbol") and station_renderer.symbol() else None
    if station_symbol is not None and station_symbol.symbolLayerCount():
        cases = ["WHEN \"Station\" = '" + station.replace("'", "''") +
                 "' THEN '" + colors[station] + "'" for station in sorted(colors)]
        station_symbol.symbolLayer(0).setDataDefinedProperty(
            QgsSymbolLayer.Property.FillColor,
            QgsProperty.fromExpression("CASE " + " ".join(cases) + " ELSE '#94a3b8' END"))
        station_renderer.setSymbol(station_symbol)
        stations.setRenderer(station_renderer)
    _recolor_scope_table(table, colors)
    points.setCustomProperty(SCOPE_COLOR_VERSION, "1")
    stations.setCustomProperty(SCOPE_COLOR_VERSION, "1")
    points.triggerRepaint()
    stations.triggerRepaint()
    return True, colors


def snapshot(project, memory, path, name, first):
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName, options.layerName = "GPKG", name
    if not first:
        options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    error, message, *_ = QgsVectorFileWriter.writeAsVectorFormatV3(
        memory, str(path), project.transformContext(), options)
    if error != QgsVectorFileWriter.NoError:
        raise RuntimeError(f"Scope-laag kon niet worden opgeslagen: {message}")
    layer = QgsVectorLayer(f"{path}|layername={name}", memory.name(), "ogr")
    if not layer.isValid():
        raise RuntimeError("De opgeslagen Scope-laag is ongeldig.")
    layer.setReadOnly(True)
    layer.setCustomProperty("LSNetontwerp/scope_snapshot", True)
    project.addMapLayer(layer, False)
    return layer


def _new_scope_layout(project, map_extent, map_crs):
    """Build the same A3 map furniture without cloning a native HTML frame."""
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName("Scope")
    layout.renderContext().setDpi(float(600))
    layout.setCustomProperty(
        "LSNetontwerp/export_dpi", int(600)
    )
    page = layout.pageCollection().page(0)
    if not page.setPageSize("A3", QgsLayoutItemPage.Landscape):
        page.setPageSize(
            QgsLayoutSize(420.0, 297.0, Qgis.LayoutUnit.Millimeters)
        )

    map_item = QgsLayoutItemMap(layout)
    map_item.setId("scopekaart")
    map_item.setBackgroundColor(QColor(255, 255, 255))
    map_item.setFrameEnabled(True)
    map_item.attemptMove(
        QgsLayoutPoint(15.0, 15.0, Qgis.LayoutUnit.Millimeters)
    )
    map_item.attemptResize(
        QgsLayoutSize(300.0, 267.0, Qgis.LayoutUnit.Millimeters)
    )
    map_item.setCrs(map_crs)
    map_item.setKeepLayerSet(True)
    map_item.zoomToExtent(map_extent)
    layout.addLayoutItem(map_item)
    layout.setReferenceMap(map_item)

    width = max(map_extent.width(), 1.0)
    height = max(map_extent.height(), 1.0)
    target_interval = max(width / 5.0, height / 5.0)
    magnitude = 10.0 ** math.floor(math.log10(max(target_interval, 1.0)))
    interval = min(
        (1.0, 2.0, 5.0, 10.0),
        key=lambda factor: abs(factor * magnitude - target_interval),
    ) * magnitude
    coordinate_grid = QgsLayoutItemMapGrid("RD New", map_item)
    coordinate_grid.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
    coordinate_grid.setEnabled(True)
    coordinate_grid.setIntervalX(interval)
    coordinate_grid.setIntervalY(interval)
    coordinate_grid.setStyle(map_grid_enum("MapGridStyle", "LineCrosses", "Cross"))
    coordinate_grid.setCrossLength(1.4)
    coordinate_grid.setLineSymbol(
        QgsLineSymbol.createSimple(
            {"color": "75,75,75,255", "width": "0.28"}
        )
    )
    coordinate_grid.setFrameStyle(map_grid_enum("MapGridFrameStyle", "Zebra"))
    coordinate_grid.setFrameWidth(4.0)
    coordinate_grid.setFramePenSize(0.25)
    coordinate_grid.setFramePenColor(QColor(75, 75, 75))
    coordinate_grid.setFrameFillColor1(QColor(255, 255, 255))
    coordinate_grid.setFrameFillColor2(QColor(25, 25, 25))
    coordinate_grid.setAnnotationEnabled(True)
    coordinate_grid.setAnnotationPrecision(0)
    coordinate_grid.setAnnotationFrameDistance(1.3)
    coordinate_font = QFont("Arial", 7)
    coordinate_font.setBold(True)
    coordinate_grid.setAnnotationFont(coordinate_font)
    coordinate_grid.setAnnotationFontColor(QColor(75, 75, 75))
    for side in (
        map_grid_enum("MapGridBorderSide", "Left"),
        map_grid_enum("MapGridBorderSide", "Right"),
        map_grid_enum("MapGridBorderSide", "Bottom"),
        map_grid_enum("MapGridBorderSide", "Top"),
    ):
        coordinate_grid.setAnnotationPosition(
            map_grid_enum("MapGridAnnotationPosition", "OutsideMapFrame"), side
        )
    coordinate_grid.setAnnotationDirection(
        map_grid_enum("MapGridAnnotationDirection", "Vertical"),
        map_grid_enum("MapGridBorderSide", "Left"),
    )
    coordinate_grid.setAnnotationDirection(
        map_grid_enum("MapGridAnnotationDirection", "VerticalDescending"),
        map_grid_enum("MapGridBorderSide", "Right"),
    )
    coordinate_grid.setAnnotationDirection(
        map_grid_enum("MapGridAnnotationDirection", "Horizontal"),
        map_grid_enum("MapGridBorderSide", "Bottom"),
    )
    coordinate_grid.setAnnotationDirection(
        map_grid_enum("MapGridAnnotationDirection", "Horizontal"),
        map_grid_enum("MapGridBorderSide", "Top"),
    )
    map_item.grids().addGrid(coordinate_grid)

    # The white side panel spans x=315..420 mm. These positions centre the
    # 86 mm table and the combined north-arrow/legend group on x=367.5 mm.
    side_panel_content_x = 324.5
    side_panel_legend_x = 343.5

    table_title = QgsLayoutItemLabel(layout)
    table_title.setId("stationsoverzicht_titel")
    table_title.setText("Scope - bestaande stations")
    table_font = QFont("Arial", 9)
    table_font.setBold(True)
    table_title.setFont(table_font)
    table_title.attemptMove(
        QgsLayoutPoint(side_panel_content_x, 18.0, Qgis.LayoutUnit.Millimeters)
    )
    table_title.attemptResize(
        QgsLayoutSize(86.0, 7.0, Qgis.LayoutUnit.Millimeters)
    )
    layout.addLayoutItem(table_title)

    north_arrow = QgsLayoutItemLabel(layout)
    north_arrow.setId("noordpijl")
    north_arrow.setText("N\n↑")
    north_font = QFont("Arial", 16)
    north_font.setBold(True)
    north_arrow.setFont(north_font)
    north_arrow.setHAlign(Qt.AlignmentFlag.AlignHCenter)
    north_arrow.setVAlign(Qt.AlignmentFlag.AlignVCenter)
    north_arrow.attemptMove(
        QgsLayoutPoint(side_panel_content_x, 206.0, Qgis.LayoutUnit.Millimeters)
    )
    north_arrow.attemptResize(
        QgsLayoutSize(16.0, 30.0, Qgis.LayoutUnit.Millimeters)
    )
    layout.addLayoutItem(north_arrow)

    legend = QgsLayoutItemLegend(layout)
    legend.setId("legenda")
    legend.setTitle("Legenda")
    legend.setLinkedMap(map_item)
    legend.setAutoUpdateModel(False)
    legend.setResizeToContents(False)
    legend.setColumnCount(2)
    legend.setEqualColumnWidth(True)
    legend.setColumnSpace(2.0)
    legend.setBoxSpace(1.5)
    legend.setSymbolWidth(4.0)
    legend.setSymbolHeight(3.0)
    legend_title_font = QFont("Arial", 9)
    legend_title_font.setBold(True)
    legend_group_font = QFont("Arial", 7)
    legend_group_font.setPointSizeF(6.5)
    legend_group_font.setBold(True)
    legend_item_font = QFont("Arial", 7)
    legend_item_font.setPointSizeF(6.2)
    legend.setStyleFont(QgsLegendStyle.Title, legend_title_font)
    legend.setStyleFont(QgsLegendStyle.Subgroup, legend_group_font)
    legend.setStyleFont(QgsLegendStyle.SymbolLabel, legend_item_font)
    legend.setBackgroundEnabled(True)
    legend.setBackgroundColor(QColor(255, 255, 255, 245))
    legend.setFrameEnabled(True)
    legend.attemptMove(
        QgsLayoutPoint(side_panel_legend_x, 170.0, Qgis.LayoutUnit.Millimeters)
    )
    legend.attemptResize(
        QgsLayoutSize(67.0, 102.0, Qgis.LayoutUnit.Millimeters)
    )
    layout.addLayoutItem(legend)

    source_label = QgsLayoutItemLabel(layout)
    source_label.setText(
        "Achtergrond: © OpenStreetMap-bijdragers\n"
        "Coördinaten: RD New (EPSG:28992)"
    )
    source_font = QFont("Arial", 6)
    source_label.setFont(source_font)
    source_label.attemptMove(
        QgsLayoutPoint(side_panel_content_x, 277.0, Qgis.LayoutUnit.Millimeters)
    )
    source_label.attemptResize(
        QgsLayoutSize(86.0, 9.0, Qgis.LayoutUnit.Millimeters)
    )
    layout.addLayoutItem(source_label)
    return layout


def _scope_geometry(project, layer, target_crs):
    if layer is None:
        return None
    transform = (QgsCoordinateTransform(layer.crs(), target_crs, project)
                 if layer.crs() != target_crs else None)
    shapes = []
    for feature in layer.getFeatures():
        shape = QgsGeometry(feature.geometry())
        if not shape.isEmpty():
            if transform is not None:
                shape.transform(transform)
            shapes.append(shape.makeValid())
    return QgsGeometry.unaryUnion(shapes) if shapes else None


def _load_scope_template(project, path):
    doc = QDomDocument()
    parsed = doc.setContent(Path(path).read_text(encoding="utf-8"))
    ok = parsed[0] if isinstance(parsed, tuple) else bool(parsed)
    if not ok:
        raise RuntimeError("De voorbereide Scope-layout is geen geldige QGIS-template.")
    scope = QgsPrintLayout(project)
    _, ok = scope.loadFromTemplate(doc, QgsReadWriteContext(), True)
    if not ok or not isinstance(scope.itemById("scopekaart"), QgsLayoutItemMap):
        raise RuntimeError("De voorbereide Scope-layout mist de Scope-kaart.")
    scope.setName("Scope")
    return scope


def _extent_key(map_item):
    extent = map_item.extent()
    return ",".join(f"{n:.6f}" for n in
                    (extent.xMinimum(), extent.yMinimum(), extent.xMaximum(), extent.yMaximum()))


def add_scope_layout(project, layout, loaded, output_dir, cluster_rgb, *, context=None, work_scope=False, update_existing=False):
    """Create or update Scope; the final design keeps an independent snapshot."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = output_dir / "scope_invoer.json"
    if context is None:
        context = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    previous = project.layoutManager().layoutByName("Scope")
    if previous is not None and not (work_scope or update_existing):
        raise RuntimeError("Er bestaat al een Scope-layout in het resultaatproject.")
    boundary_layer = loaded.get("plangebied")
    custom_boundary = bool(context.get("scope_polygon_uri"))
    if custom_boundary:
        boundary_layer = _context_layer(context["scope_polygon_uri"], "Scopepolygoon", manifest)
        if (not boundary_layer.isValid() or not boundary_layer.crs().isValid()
                or boundary_layer.geometryType() != QgsWkbTypes.PolygonGeometry):
            raise RuntimeError("De opgeslagen scopepolygoon kan niet worden geopend.")
    old_layers = [layer.id() for layer in project.mapLayers().values()
                  if layer.customProperty("LSNetontwerp/scope_snapshot", False)] if previous is not None else []
    template = context.get("scope_template")
    if previous is not None:
        scope = previous
    elif template:
        scope = _load_scope_template(project, output_dir / template)
    elif layout is not None:
        base_map = layout.itemById("clusterkaart")
        scope = _new_scope_layout(project, QgsRectangle(base_map.extent()), base_map.crs())
    else:
        extent_layer = boundary_layer or loaded["aansluitingen_geclusterd"]
        extent = QgsRectangle(extent_layer.extent())
        if extent_layer.crs() != project.crs():
            extent = QgsCoordinateTransform(extent_layer.crs(), project.crs(), project).transformBoundingBox(extent)
        extent.grow(100.0)
        scope = _new_scope_layout(project, extent, project.crs())
    map_item = scope.itemById("scopekaart")
    prior_auto_extent = scope.customProperty("LSNetontwerp/scope_auto_extent", "")
    extent_was_edited = bool(prior_auto_extent and prior_auto_extent != _extent_key(map_item))
    scope.setCustomProperty("LSNetontwerp/scope_inside_only", bool(context.get("hide_outside_stations")))
    def geometry(layer, feature, target_crs):
        result = QgsGeometry(feature.geometry())
        if layer.crs() != target_crs:
            result.transform(QgsCoordinateTransform(layer.crs(), target_crs, project))
        return result
    source = loaded["aansluitingen_geclusterd"]
    from_original = False
    same_work_points = bool(context.get("use_original_points"))
    if (same_work_points or field(source, "Station") < 0) and context.get("points_uri"):
        original = _context_layer(context["points_uri"], "Scope bron", manifest)
        if original.isValid():
            source, from_original = original, True
    source_station = field(source, "Station")
    asset = field(source, "master_asset_id", "Master Asset ID")
    # Final clustered features already contain the selected calculation in
    # Ontwerp_A. Other original current columns may still be present and must
    # not replace it. The editable/source view uses its explicit input field.
    current_names = (context.get("current_field", "Hoogste Trafo"), "Ontwerp_A", "Hoogste Trafo")
    if not work_scope and not from_original:
        current_names = ("Ontwerp_A", *current_names)
    current = field(source, *current_names)
    lookup = {}
    if source_station < 0 and context.get("station_csv"):
        # Explicit workflow context only; never guess an unrelated CSV.
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
        from ls_netontwerp_wizard.station_name_csv import load_station_name_lookup, normalize_asset_id
        lookup, _ = load_station_name_lookup(context["station_csv"], context.get("station_csv_field", "SourceFile"))
    else:
        normalize_asset_id = lambda value: text(value).casefold()
    points = QgsVectorLayer("Point", "Aansluitingen bestaande stations (Scope)", "memory")
    points.setCrs(loaded["aansluitingen_geclusterd"].crs())
    points.dataProvider().addAttributes([QgsField("Station", QVariant.String),
        QgsField("Master_asset_id", QVariant.String), QgsField("Ontwerp_A", QVariant.Double)])
    points.updateFields()
    # Older results lost IDs. Select original features by their exact geometry,
    # without assigning one apartment's identity to another coincident point.
    result_geometries = ({bytes(geometry(loaded["aansluitingen_geclusterd"], feature, points.crs()).asWkb())
                          for feature in loaded["aansluitingen_geclusterd"].getFeatures()} if from_original and not same_work_points else set())
    scope_boundary = (_scope_geometry(project, boundary_layer, points.crs())
                      if context.get("hide_outside_stations") else None)
    if context.get("hide_outside_stations") and (scope_boundary is None or scope_boundary.isEmpty()):
        raise RuntimeError("Een geldige scopepolygoon is nodig om buitenliggende stations te verbergen.")
    plan_geometry = (_scope_geometry(project, loaded.get("plangebied"), points.crs())
                     if context.get("only_plan") else None)
    plan_filter = plan_geometry.buffer(0.05, 8) if plan_geometry is not None and not plan_geometry.isEmpty() else None
    rows = []
    stations_seen = set()
    from ls_netontwerp_wizard.algorithms.laagspanning_clustering_tool import _parse_localized_number
    for feature in source.getFeatures():
        shape = geometry(source, feature, points.crs())
        if shape.isEmpty() or (from_original and not same_work_points and bytes(shape.asWkb()) not in result_geometries):
            continue
        if plan_filter is not None and not plan_filter.intersects(shape):
            continue
        identity = text(feature[asset]) if asset >= 0 else ""
        station = text(feature[source_station]) if source_station >= 0 else lookup.get(normalize_asset_id(identity), "")
        if station:
            stations_seen.add(station)
        row = QgsFeature(points.fields())
        row.setGeometry(shape)
        try:
            amps = _parse_localized_number(feature[current]) if current >= 0 else None
            if amps is not None and not math.isfinite(amps):
                amps = None
        except (TypeError, ValueError):
            amps = None
        row.setAttributes([station, identity, amps])
        rows.append(row)
    if rows and not points.dataProvider().addFeatures(rows)[0]:
        raise RuntimeError("De Scope-aansluitingen konden niet worden voorbereid.")
    points.updateExtents()
    path = output_dir / f"scope_bestaande_stations_{uuid4().hex[:8]}.gpkg"
    points = snapshot(project, points, path, "aansluitingen_scope", True)
    points.setCustomProperty("LSNetontwerp/scope_role", "connections")

    def color(station):
        saved = context.get("station_colors", {}).get(station)
        if saved and QColor(saved).isValid():
            return QColor(saved)
        rgb = cluster_rgb.get(station)
        if rgb:
            return QColor(*rgb)
        hue = int(hashlib.sha256(station.encode()).hexdigest()[:8], 16) % 360
        return QColor.fromHsv(hue, 190, 220)

    categories = [QgsRendererCategory(station, QgsMarkerSymbol.createSimple({
        "name": "circle", "size": "4.7", "color": color(station).name(),
        "outline_color": "34,34,34", "outline_width": "0.22"}), station)
        for station in sorted(stations_seen)]
    categories.append(QgsRendererCategory("", QgsMarkerSymbol.createSimple({
        "name": "circle", "size": "4.7", "color": "#94a3b8"}), "Geen station gekoppeld"))
    points.setRenderer(QgsCategorizedSymbolRenderer("Station", categories))
    ensure_scope_connection_labels(points)
    station_source = loaded["stations_ontwerp"]
    original_stations = work_scope
    if context.get("stations_uri"):
        candidate = _context_layer(context["stations_uri"], "Scope stations bron", manifest)
        if candidate.isValid():
            station_source = candidate
            original_stations = True
    stations = QgsVectorLayer("Point", "Bestaande stations (Scope)", "memory")
    stations.setCrs(points.crs())
    stations.dataProvider().addAttributes([QgsField("Station", QVariant.String), QgsField("KVA", QVariant.Double)])
    stations.updateFields()
    rows = _station_rows(project, station_source, stations, context, stations_seen,
                         map_item.extent(), original=original_stations,
                         extent_crs=map_item.crs(),
                         boundary=scope_boundary if context.get("hide_outside_stations") else None)
    if rows and not stations.dataProvider().addFeatures(rows)[0]:
        raise RuntimeError("De bestaande Scope-stations konden niet worden voorbereid.")
    stations.updateExtents()
    displayed_stations = {text(feature["Station"]) for feature in rows if text(feature["Station"])}
    stations = snapshot(project, stations, path, "stations_scope", False)
    stations.setCustomProperty("LSNetontwerp/scope_role", "stations")
    stations.setCustomProperty("LSNetontwerp/scope_station_snapshot_version", "2")
    symbol = QgsMarkerSymbol.createSimple({"name": "square", "size": "3.2", "color": "227,26,28", "outline_color": "0,0,0"})
    color_cases = ["WHEN \"Station\" = '" + station.replace("'", "''") + "' THEN '" + color(station).name() + "'" for station in sorted(stations_seen | displayed_stations)]
    if color_cases:
        symbol.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.Property.FillColor,
            QgsProperty.fromExpression("CASE " + " ".join(color_cases) + " ELSE '#94a3b8' END"))
    stations.renderer().setSymbol(symbol)
    ensure_scope_station_labels(stations)
    configure_layout_style(stations, symbol_scale=.7)
    ensure_scope_color_contrast(project, points, stations)
    root = project.layerTreeRoot()
    group = root.findGroup("Scope - bestaande situatie")
    if group is None:
        group = root.addGroup("Scope - bestaande situatie")
    if boundary_layer is not None:
        # Use the result layout's original frame style in both projects.
        # The main work map keeps its existing red plangebied style.
        boundary_layer = snapshot(project, boundary_layer, path, "scopepolygoon", False)
        boundary_layer.setCustomProperty("LSNetontwerp/scope_role", "boundary")
        boundary_layer.renderer().setSymbol(QgsFillSymbol.createSimple({
            "color": "255,255,255,0", "outline_style": "solid",
            "outline_color": "48,48,48,255", "outline_width": "0.65",
        }))
        group.addLayer(boundary_layer)
    neighborhood = None
    if context.get("neighborhood_uri"):
        source_neighborhood = _context_layer(context["neighborhood_uri"], "Buurtgebied", manifest)
        if (not source_neighborhood.isValid() or not source_neighborhood.crs().isValid()
                or source_neighborhood.geometryType() != QgsWkbTypes.PolygonGeometry):
            raise RuntimeError("De buurtgebiedlaag voor Scope is geen geldige polygonenlaag met CRS.")
        neighborhood = snapshot(project, source_neighborhood, path, "buurtgebied_scope", False)
        neighborhood.setCustomProperty("LSNetontwerp/scope_role", "neighborhood")
        neighborhood.renderer().setSymbol(QgsFillSymbol.createSimple({
            "style": "no", "outline_style": "dash", "outline_color": "#7c3aed", "outline_width": "0.65",
        }))
        group.addLayer(neighborhood)
    group.addLayer(stations)
    group.addLayer(points)
    group.setItemVisibilityChecked(False)
    group.setExpanded(False)
    map_layers = [stations, points]
    if boundary_layer is not None:
        map_layers.append(boundary_layer)
    if neighborhood is not None:
        # Keep the outline above the plan fill, but below stations and connections.
        map_layers.insert(2, neighborhood)
    previous_boundary_id = scope.customProperty("LSNetontwerp/scope_boundary_layer_id", "")
    scope.setCustomProperty("LSNetontwerp/scope_boundary_layer_id",
                            boundary_layer.id() if boundary_layer is not None else "")
    managed = {layer.id() for layer in map_layers} | set(old_layers) | {previous_boundary_id}
    retained = [layer for layer in map_item.layers() if layer.id() not in managed
                and layer.providerType() != "wms"
                and layer != loaded.get("plangebied")
                and not layer.customProperty("LSNetontwerp/plan_layer", False)]
    map_layers.extend(retained)
    background_layers = (layout.itemById("clusterkaart").layers() if layout is not None
                         else project.mapLayers().values())
    map_layers.extend(layer for layer in background_layers if layer.providerType() == "wms")
    map_item.setLayers(map_layers)
    map_item.setKeepLayerSet(True)
    polygon_options = "|".join((context.get("scope_polygon_uri") or "",
                               context.get("neighborhood_uri") or "",
                               str(bool(context.get("hide_outside_stations")))))
    options_changed = scope.customProperty("LSNetontwerp/scope_polygon_options", "") != polygon_options
    scope.setCustomProperty("LSNetontwerp/scope_polygon_options", polygon_options)
    if not template and not extent_was_edited:
        if options_changed and (custom_boundary or neighborhood is not None
                                or context.get("hide_outside_stations") or previous is not None):
            combined = QgsRectangle()
            combined.setNull()
            for area_layer in (boundary_layer or source, neighborhood):
                if area_layer is None or area_layer.extent().isEmpty():
                    continue
                ext = QgsRectangle(area_layer.extent())
                if area_layer.crs() != map_item.crs():
                    ext = QgsCoordinateTransform(area_layer.crs(), map_item.crs(), project).transformBoundingBox(ext)
                combined.combineExtentWith(ext)
            if not combined.isEmpty():
                combined.grow(100)
                map_item.zoomToExtent(combined)
        if not context.get("hide_outside_stations"):
            _include_station_extent(map_item, stations)
    if not extent_was_edited:
        scope.setCustomProperty("LSNetontwerp/scope_auto_extent", _extent_key(map_item))
    scope.setCustomProperty("LSNetontwerp/scope_station_extent_repaired", "1")
    table = scope.itemById("scope_stationsoverzicht")
    if table is None:
        table = QgsLayoutItemLabel(scope)
        table.setMode(QgsLayoutItemLabel.Mode.ModeHtml)
        table.setMargin(0)
        table.setFont(QFont("Arial", 6))
        table.attemptMove(QgsLayoutPoint(324.5, 26.0))
        table.attemptResize(QgsLayoutSize(86.0, 137.0))
        scope.addLayoutItem(table)
    table.setId("scope_stationsoverzicht")
    ensure_scope_station_table(scope, points, stations, force=True)
    legend = scope.itemById("legenda")
    if legend is not None:
        legend.setLinkedMap(map_item)
        legend.model().rootGroup().removeAllChildren()
        legend.model().rootGroup().addLayer(stations)
        if boundary_layer is not None:
            legend.model().rootGroup().addLayer(boundary_layer)
        if neighborhood is not None:
            legend.model().rootGroup().addLayer(neighborhood)
        ensure_connections_legend(legend, points)
        legend.updateLegend()
    if previous is None and not project.layoutManager().addLayout(scope):
        raise RuntimeError("De Scope-layout kon niet worden toegevoegd.")
    scope.setCustomProperty("LSNetontwerp/scope_capacity_version", "1")
    scope.refresh()
    if not scope.saveAsTemplate(str(output_dir / "scope.qpt"), QgsReadWriteContext()):
        raise RuntimeError("De Scope-layouttemplate kon niet worden opgeslagen.")
    for layer_id in old_layers:
        project.removeMapLayer(layer_id)
    return scope
