"""One read of building geometry per current calculation, with metric matching."""
from __future__ import annotations

from qgis.core import (
    Qgis, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeature,
    QgsFeatureRequest, QgsGeometry, QgsProcessingException, QgsRectangle,
    QgsSpatialIndex,
)


class CurrentBuildingLookup:
    """Keep the old exact-intersection, then one-metre-buffer match priority.

    The cache belongs to one processing run. Feature-source order breaks ties,
    instead of the spatial index's implementation-dependent candidate order.
    Only the requested housing attributes and local building geometries are kept.
    """

    def __init__(self, buildings, points, housing_field, year_field, context, feedback):
        point_crs, building_crs = points.sourceCrs(), buildings.sourceCrs()
        if not point_crs.isValid() or not building_crs.isValid():
            raise QgsProcessingException(
                "Aansluitingen en woningtypen moeten een geldig coördinatenstelsel "
                "hebben voordat de ontwerpstroom wordt berekend."
            )
        # RD is the local metre-based fallback for this Dutch network plugin.
        # Keep existing metre-based input coordinates unchanged where possible.
        metric_crs = (point_crs if point_crs.mapUnits() == Qgis.DistanceUnit.Meters
                      else QgsCoordinateReferenceSystem("EPSG:28992"))
        self._point_transform = (None if point_crs == metric_crs else
            QgsCoordinateTransform(point_crs, metric_crs, context.transformContext()))
        building_transform = (None if building_crs == metric_crs else
            QgsCoordinateTransform(building_crs, metric_crs, context.transformContext()))
        request = QgsFeatureRequest().setSubsetOfAttributes(
            [housing_field, year_field], buildings.fields()
        )
        request.setRequestMayBeNested(True)
        # A layer/provider's advertised extent can stay stale after geometry
        # edits. Read only current point geometry once, so moved connections
        # cannot silently lose their housing match through an undersized cache.
        point_request = QgsFeatureRequest().setNoAttributes()
        point_request.setRequestMayBeNested(True)
        bounds = None
        try:
            for point in points.getFeatures(point_request):
                if feedback.isCanceled():
                    raise QgsProcessingException("Ontwerpstroomberekening geannuleerd.")
                geometry = QgsGeometry(point.geometry())
                if geometry.isEmpty():
                    continue
                if self._point_transform is not None:
                    geometry.transform(self._point_transform)
                if bounds is None:
                    bounds = QgsRectangle(geometry.boundingBox())
                else:
                    bounds.combineExtentWith(geometry.boundingBox())
            if bounds is not None:
                bounds.grow(1.0)
                if building_crs != metric_crs:
                    to_buildings = QgsCoordinateTransform(
                        metric_crs, building_crs, context.transformContext()
                    )
                    bounds = to_buildings.transformBoundingBox(bounds)
                request.setFilterRect(bounds)
        except QgsProcessingException:
            raise
        except Exception as exc:
            raise QgsProcessingException(
                f"Het zoekgebied voor woningtypen kan niet worden omgerekend: {exc}"
            ) from exc

        self._index = QgsSpatialIndex()
        self._rows = {}
        fields = buildings.fields()
        housing_index, year_index = fields.lookupField(housing_field), fields.lookupField(year_field)
        for order, building in enumerate(buildings.getFeatures(request)):
            if feedback.isCanceled():
                raise QgsProcessingException("Ontwerpstroomberekening geannuleerd.")
            geometry = QgsGeometry(building.geometry())
            if geometry.isEmpty():
                continue
            if building_transform is not None:
                try:
                    geometry.transform(building_transform)
                except Exception as exc:
                    raise QgsProcessingException(
                        f"Woningtype-object {building.id()} kan niet worden omgerekend: {exc}"
                    ) from exc
            housing = str(building[housing_index]) if housing_index >= 0 else ""
            year = 0
            if year_index >= 0:
                try:
                    raw = building[year_index]
                    if raw:
                        year = int(float(raw))
                except (TypeError, ValueError, OverflowError):
                    pass
            indexed = QgsFeature()
            indexed.setId(building.id())
            indexed.setGeometry(geometry)
            if not self._index.addFeature(indexed):
                raise QgsProcessingException(
                    f"Woningtype-object {building.id()} kan niet ruimtelijk worden geïndexeerd."
                )
            self._rows[int(building.id())] = (order, geometry, housing, year)

    def match(self, source_geometry):
        geometry = QgsGeometry(source_geometry)
        if geometry.isEmpty():
            return "", 0
        if self._point_transform is not None:
            try:
                geometry.transform(self._point_transform)
            except Exception as exc:
                raise QgsProcessingException(
                    f"De aansluitlocatie kan niet naar de woningtypen worden omgerekend: {exc}"
                ) from exc
        bounds = QgsRectangle(geometry.boundingBox())
        bounds.grow(1.0)
        candidates = sorted(
            (self._rows[int(fid)] for fid in self._index.intersects(bounds)),
            key=lambda row: row[0],
        )
        for _order, candidate, housing, year in candidates:
            if candidate.intersects(geometry):
                return housing, year
        if candidates:
            # Keep the original five-segment buffer rather than broadening the
            # accepted connection-to-building distance while optimizing queries.
            buffered = geometry.buffer(1.0, 5)
            for _order, candidate, housing, year in candidates:
                if candidate.intersects(buffered):
                    return housing, year
        return "", 0
