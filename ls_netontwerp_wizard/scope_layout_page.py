"""Scope presentation controls shared by work and clustering-result projects."""

from pathlib import Path
from uuid import uuid4

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QTimer
from qgis.PyQt.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QPushButton, QVBoxLayout, QWidget,
)
from qgis.core import (
    QgsCoordinateTransform, QgsProject, QgsProviderRegistry, QgsReadWriteContext,
    QgsRectangle, QgsVectorLayer, QgsWkbTypes,
)


def choose_polygon_source(parent, filename):
    """Let multi-layer GeoPackages select the intended polygon, never the first layer."""
    details = QgsProviderRegistry.instance().querySublayers(str(filename))
    polygons = [item for item in details
                if QgsWkbTypes.geometryType(item.wkbType()) == QgsWkbTypes.PolygonGeometry]
    if not polygons:
        raise ValueError("Kies een vectorbestand met een geldige vlaklaag voor het buurtgebied.")
    if len(polygons) == 1:
        return polygons[0].uri()
    labels = [f"{index + 1}. {item.name()}" for index, item in enumerate(polygons)]
    selected, accepted = QInputDialog.getItem(
        parent, "Buurtgebiedlaag kiezen", "Welke vlaklaag wil je tonen?", labels, 0, False
    )
    return polygons[labels.index(selected)].uri() if accepted else ""


class ScopeLayoutPage(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self._sources = {}
        self._designer_window = None
        self._designer_layout = None
        root = QVBoxLayout(self)
        host._add_subpage_header(root, "Scope-layout", "TechBase • opmaak, stations en gebiedsgrenzen")
        explanation = QLabel(
            "Bewerk de Scope-layout zodra de ontwerpstroom gereed is. Dezelfde opmaak "
            "gaat mee naar het clusteringresultaat. In de layouteditor kun je de kaart, "
            "schaal, teksten, legenda en het stationsoverzicht verplaatsen en aanpassen."
        )
        explanation.setWordWrap(True)
        root.addWidget(explanation)

        group = QGroupBox("Gebieden en stations op de layout")
        form = QFormLayout(group)
        self.scope_label = QLabel()
        self.scope_label.setWordWrap(True)
        form.addRow("Scopepolygoon", self.scope_label)
        self.neighborhood = QComboBox()
        self.neighborhood.setMinimumContentsLength(25)
        adjust = getattr(QComboBox, "SizeAdjustPolicy", QComboBox)
        self.neighborhood.setSizeAdjustPolicy(adjust.AdjustToMinimumContentsLengthWithIcon)
        neighborhood_row = QHBoxLayout()
        neighborhood_row.addWidget(self.neighborhood, 1)
        self.browse_button = QPushButton("Laag inladen…")
        self.browse_button.clicked.connect(self.browse_neighborhood)
        neighborhood_row.addWidget(self.browse_button)
        form.addRow("Buurtgebied", neighborhood_row)
        note = QLabel(
            "Het buurtgebied is een aparte grens op de kaart. Het verandert niet welke "
            "aansluitingen worden berekend. Kies 'Geen buurtgebied' om deze grens weer te verbergen."
        )
        note.setWordWrap(True)
        form.addRow(note)
        self.hide_outside = QCheckBox("Alle stations buiten de scope verbergen")
        self.hide_outside.setToolTip(
            "Verberg stations buiten de scopepolygoon op de kaart en in het stationsoverzicht. "
            "Stations op de grens blijven zichtbaar. De brongegevens en berekening blijven behouden."
        )
        form.addRow(self.hide_outside)
        root.addWidget(group)
        self.status = QLabel()
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        root.addStretch(1)
        actions = QHBoxLayout()
        self.fit_button = QPushButton("Kaart passend maken")
        self.fit_button.clicked.connect(lambda: self.apply(fit=True))
        self.apply_button = QPushButton("Scope-layout bijwerken")
        self.apply_button.clicked.connect(self.apply)
        self.open_button = QPushButton("Layout bewerken…")
        self.open_button.clicked.connect(self.open_editor)
        actions.addWidget(self.fit_button)
        actions.addWidget(self.apply_button)
        actions.addWidget(self.open_button)
        root.addLayout(actions)

    @staticmethod
    def _layout():
        return QgsProject.instance().layoutManager().layoutByName("Scope")

    @staticmethod
    def _scope_layer(layout):
        map_item = layout.itemById("scopekaart") if layout else None
        layers = map_item.layers() if map_item else []
        boundary = next((layer for layer in layers
                         if layer.customProperty("LSNetontwerp/scope_role", "") == "boundary"), None)
        if boundary is not None:
            return boundary
        return next((layer for layer in layers
                     if isinstance(layer, QgsVectorLayer)
                     and layer.geometryType() == QgsWkbTypes.PolygonGeometry
                     and (layer.customProperty("LSNetontwerp/plan_layer", False)
                          or layer.name().lower() in ("plangebied", "scopepolygoon", "scopegrens"))), None)

    def _message(self, text, error=False):
        self.host._set_page_status(self.status, text, error)

    def refresh(self):
        layout = self._layout()
        if layout is None and self.host._is_precluster_work_project():
            self.host.refresh_work_scope()
            layout = self._layout()
        self._sources = {}
        self.neighborhood.clear()
        self.neighborhood.addItem("Geen buurtgebied", "")
        current = str(layout.customProperty("LSNetontwerp/neighborhood_uri", "") or "") if layout else ""
        for layer in QgsProject.instance().mapLayers().values():
            if (not isinstance(layer, QgsVectorLayer) or not layer.isValid()
                    or layer.geometryType() != QgsWkbTypes.PolygonGeometry
                    or layer.customProperty("LSNetontwerp/scope_snapshot", False)):
                continue
            key = "layer:" + layer.id()
            self._sources[key] = layer
            self.neighborhood.addItem(layer.name(), key)
            if current and layer.source() == current:
                self.neighborhood.setCurrentIndex(self.neighborhood.count() - 1)
        if current and not self.neighborhood.currentData():
            key = "source:" + current
            self._sources[key] = current
            self.neighborhood.addItem("Opgeslagen buurtgebied", key)
            self.neighborhood.setCurrentIndex(self.neighborhood.count() - 1)
        scope_layer = self._scope_layer(layout)
        self.scope_label.setText(scope_layer.name() if scope_layer else "Geen scopepolygoon ingesteld")
        self.hide_outside.setEnabled(scope_layer is not None)
        if layout:
            value = layout.customProperty("LSNetontwerp/hide_stations_outside_scope", False)
            self.hide_outside.setChecked(str(value).lower() in ("true", "1"))
        for button in (self.apply_button, self.fit_button, self.open_button):
            button.setEnabled(layout is not None)
        self.open_button.setEnabled(layout is not None and self.host.iface is not None)
        self._message(
            "Pas de weergave aan en klik op Scope-layout bijwerken of Layout bewerken."
            if layout else "Maak eerst de ontwerpstroom met stap 1 of open een bestaand werk- of resultaatproject."
        )

    def browse_neighborhood(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Kies buurtgebied", self.host.neighborhood_edit.text().split("|")[0],
            "Vectorlaag (*.gpkg *.shp *.geojson *.json)",
        )
        if not filename:
            return
        try:
            source = choose_polygon_source(self, filename)
            if not source:
                return
            key = "source:" + source
            self._sources[key] = source
            index = self.neighborhood.findData(key)
            if index < 0:
                self.neighborhood.addItem(Path(filename).name, key)
                index = self.neighborhood.count() - 1
            self.neighborhood.setCurrentIndex(index)
        except ValueError as exc:
            self._message(str(exc), True)

    def _selected_neighborhood(self):
        key = self.neighborhood.currentData()
        source = self._sources.get(key)
        if isinstance(source, QgsVectorLayer):
            source = QgsProject.instance().mapLayer(source.id())
            if source is None:
                raise ValueError("De gekozen buurtgebiedlaag is verwijderd. Kies opnieuw een laag.")
        return source

    def _save_layout(self, layout):
        project = QgsProject.instance()
        if not project.fileName():
            raise ValueError("Sla het QGIS-project eerst op voordat je de scope-opmaak bewaart.")
        if self.host._is_precluster_work_project():
            state = self.host.prepared_state
            path = Path(state.get("scope_template") or Path(state["result_dir"]) / "04_scope" / "scope.qpt")
            state["scope_template"] = str(path)
        else:
            path = Path(project.fileName()).parent / "scope.qpt"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not layout.saveAsTemplate(str(path), QgsReadWriteContext()):
            raise ValueError("De scope-opmaak kon niet worden opgeslagen.")
        if self.host._is_precluster_work_project():
            from .workflow import WorkflowRunner
            WorkflowRunner._write_state(self.host.prepared_state)
        else:
            project.setDirty(True)
            if not project.write():
                raise ValueError("Het QGIS-project kon niet worden opgeslagen.")

    def apply(self, _checked=False, *, fit=False):
        from .workflow import WorkflowRunner
        from .algorithms.laagspanning_clustering_lib.scope_layout import update_scope_presentation
        project = QgsProject.instance()
        layout = self._layout()
        if layout is None:
            self._message("Er is nog geen Scope-layout. Maak eerst de ontwerpstroom.", True)
            return False
        try:
            source = self._selected_neighborhood()
            source_uri = source.source() if isinstance(source, QgsVectorLayer) else (source or "")
            old_uri = str(layout.customProperty("LSNetontwerp/neighborhood_uri", "") or "")
            old_hidden = str(layout.customProperty("LSNetontwerp/hide_stations_outside_scope", False)).lower() in ("true", "1")
            hidden = self.hide_outside.isChecked() and self.hide_outside.isEnabled()
            changed = source_uri != old_uri
            layer = (source if isinstance(source, QgsVectorLayer)
                     else QgsVectorLayer(source_uri, "Buurtgebied", "ogr") if source_uri else None)
            if self.host._is_precluster_work_project():
                state = self.host.prepared_state
                if changed:
                    layer = WorkflowRunner.set_scope_neighborhood(state, source or "", save=False)
                state["values"]["hide_stations_outside_scope"] = hidden
                self.host.neighborhood_edit.setText(str(state["values"].get("neighborhood", "")))
                if not WorkflowRunner.refresh_work_scope(state, save=False):
                    raise ValueError("De Scope-layout van het werkproject kon niet worden bijgewerkt.")
                layout = self._layout()
            elif changed and layer is not None:
                if not project.fileName():
                    raise ValueError("Sla het QGIS-project eerst op om het buurtgebied blijvend toe te voegen.")
                path = Path(project.fileName()).parent / f"scope_buurtgebied_{uuid4().hex[:8]}.gpkg"
                layer, _ = WorkflowRunner({}, lambda *_: None)._write_neighborhood(layer, path)
            counts = update_scope_presentation(
                project, layout, hide_stations_outside_scope=hidden, neighborhood=layer,
                scope_layer=self._scope_layer(layout), adjust_extent=fit or changed or hidden != old_hidden,
            )
            if fit:
                self._fit_map(layout)
            self._save_layout(layout)
            self.refresh()
            self._message(
                f"Scope-layout opgeslagen: {counts['visible_stations']} stations zichtbaar, "
                f"{counts['hidden_stations']} stations buiten de scope verborgen."
            )
            return True
        except Exception as exc:
            self._message(f"Scope-layout niet bijgewerkt: {exc}", True)
            return False

    def _fit_map(self, layout):
        project = QgsProject.instance()
        map_item = layout.itemById("scopekaart")
        scope = self._scope_layer(layout)
        extent = QgsRectangle()
        for layer in map_item.layers():
            if not isinstance(layer, QgsVectorLayer) or not layer.isValid():
                continue
            role = str(layer.customProperty("LSNetontwerp/scope_role", ""))
            if (layer is not scope and layer.source() != str(layout.customProperty("LSNetontwerp/neighborhood_uri", ""))
                    and role not in ("stations", "neighborhood") and not (scope is None and role == "connections")):
                continue
            if not layer.featureCount():
                continue
            if role == "stations":
                # OGR may cache an extent for the complete table even when
                # the presentation subset hides outside stations.
                bounds = QgsRectangle()
                for feature in layer.getFeatures():
                    if feature.hasGeometry():
                        bounds.combineExtentWith(feature.geometry().boundingBox())
            else:
                bounds = layer.extent()
            if layer.crs() != map_item.crs():
                bounds = QgsCoordinateTransform(layer.crs(), map_item.crs(), project).transformBoundingBox(bounds)
            extent.combineExtentWith(bounds)
        if not extent.isNull():
            extent.grow(max(extent.width(), extent.height(), 10.) * .05)
            map_item.zoomToExtent(extent)
            layout.refresh()

    def open_editor(self):
        if self.host.iface is None or not self.apply():
            return
        try:
            layout = self._layout()
            designer = self.host.iface.openLayoutDesigner(layout)
            if self._designer_window is not None:
                try:
                    self._designer_window.removeEventFilter(self)
                except RuntimeError:
                    # The native designer may already have been deleted.
                    pass
            self._designer_window = designer.window()
            self._designer_layout = layout
            self._designer_window.installEventFilter(self)
            self._designer_window.raise_()
            self._designer_window.activateWindow()
            self._message("De QGIS-layouteditor is geopend. Je opmaak wordt bij sluiten opgeslagen en gaat mee naar clustering.")
        except Exception as exc:
            self._message(f"Layouteditor openen mislukt: {exc}", True)

    def eventFilter(self, watched, event):
        close_event = QEvent.Type.Close if hasattr(QEvent, "Type") else QEvent.Close
        if watched is self._designer_window and event.type() == close_event:
            layout = self._designer_layout
            QTimer.singleShot(0, lambda: self._save_designer_changes(layout))
        return super().eventFilter(watched, event)

    def _save_designer_changes(self, layout=None):
        if sip.isdeleted(self):
            return
        layout = self._designer_layout if layout is None else layout
        # Closing is queued by Qt. The project may have been cleared/reopened
        # or a different designer opened before this callback runs. Identity
        # also permits Save As of the same live layout without losing edits.
        if layout is not None and layout is self._layout():
            try:
                self._save_layout(layout)
                self._message("De aangepaste scope-opmaak is opgeslagen.")
            except Exception as exc:
                self._message(f"Opmaak opslaan mislukt: {exc}", True)
