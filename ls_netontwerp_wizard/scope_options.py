"""Presentation-only polygon and station settings for the Scope layout."""
import json
from pathlib import Path
import shutil
from uuid import uuid4

from qgis.PyQt.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout)
from qgis.core import QgsProject, QgsProviderRegistry, QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes


def _polygon(layer):
    return (isinstance(layer, QgsVectorLayer) and layer.isValid() and layer.crs().isValid()
            and layer.geometryType() == QgsWkbTypes.PolygonGeometry)


def _copy_polygon(state, layer, kind):
    if not _polygon(layer) or layer.isEditable():
        raise ValueError("Kies een polygonenlaag met geldig CRS en sla open bewerkingen eerst op.")
    if not any(f.hasGeometry() and not f.geometry().isEmpty() for f in layer.getFeatures()):
        raise ValueError("De gekozen polygonenlaag is leeg.")
    root = Path(state["result_dir"]) / "04_scope"
    root.mkdir(exist_ok=True, parents=True)
    target = root / f"{kind}_{uuid4().hex[:8]}.gpkg"
    project = QgsProject.instance()
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName, options.layerName = "GPKG", kind
    result = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(target), project.transformContext(), options)
    if result[0] != QgsVectorFileWriter.NoError:
        raise ValueError(f"{kind.capitalize()} opslaan mislukt: {result[1]}")
    return f"{target}|layername={kind}"


def _result_inputs(state):
    output = Path(state["clustering_dir"])
    manifest = output / "scope_invoer.json"
    context = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else {}
    return output, manifest, context


def _result_plan(state):
    project = QgsProject.instance()
    gpkg = Path(state["clustering_dir"]) / "clustering_ontwerp.gpkg"
    uri = f"{gpkg}|layername=plangebied"
    return next((layer for layer in project.mapLayers().values()
                 if layer.source() == uri and _polygon(layer)), None)


def update_result_scope(state):
    """Restyle a frozen result using its current Scope data, not live work points."""
    from .algorithms.laagspanning_clustering_lib.scope_layout import add_scope_layout
    project = QgsProject.instance()
    output, manifest, context = _result_inputs(state)
    scope = project.layoutManager().layoutByName("Scope")
    if scope is None or scope.itemById("scopekaart") is None:
        raise ValueError("Het geopende resultaat heeft geen bruikbare Scope-layout.")
    map_item = scope.itemById("scopekaart")
    roles = {layer.customProperty("LSNetontwerp/scope_role", ""): layer
             for layer in map_item.layers()}
    if not all(key in roles for key in ("connections", "stations")):
        raise ValueError("De Scope-aansluitingen of stations ontbreken in dit resultaat.")
    loaded = {"aansluitingen_geclusterd": roles["connections"], "stations_ontwerp": roles["stations"]}
    plan = _result_plan(state)
    if plan is not None:
        loaded["plangebied"] = plan
    context.update(scope_polygon_uri=state.get("scope_polygon_uri", ""),
                   neighborhood_uri=state.get("scope_neighborhood_uri", ""),
                   hide_outside_stations=bool(state.get("scope_hide_outside_stations")))
    options = dict(context)
    for key in ("scope_template", "points_uri", "use_original_points", "only_plan"):
        options.pop(key, None)
    if not options.get("stations_uri"):
        gpkg = output / "clustering_ontwerp.gpkg"
        source = QgsVectorLayer(f"{gpkg}|layername=stations_ontwerp", "Stations ontwerp", "ogr")
        if source.isValid():
            loaded["stations_ontwerp"] = source
    # Keep the actual map/background and user furniture in the existing layout.
    add_scope_layout(project, None, loaded, output, {}, context=options, update_existing=True)
    # The updated design (not the older work template) is the recovery donor.
    context["scope_template"] = "scope_voorbereiding.qpt"
    shutil.copy2(output / "scope.qpt", output / context["scope_template"])
    manifest.write_text(json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8")
    if not project.write():
        raise ValueError("Het aangepaste QGIS-resultaatproject kon niet worden opgeslagen.")


class ScopeOptionsDialog(QDialog):
    def __init__(self, host, *, result=False):
        super().__init__(host)
        self.host = host
        self.result_mode = result
        self.state = dict(host.prepared_state)
        if result:
            _, _, context = _result_inputs(self.state)
            self.state.update(scope_polygon_uri=context.get("scope_polygon_uri", ""),
                              scope_neighborhood_uri=context.get("neighborhood_uri", ""),
                              scope_hide_outside_stations=context.get("hide_outside_stations", False))
        self.setWindowTitle("Scope-layout instellen")
        self.setMinimumWidth(475)
        self.sources = []
        body = QVBoxLayout(self)
        hint = QLabel("Deze instellingen gelden alleen voor de Scope-layout, niet voor de berekening of de bronlagen.")
        hint.setWordWrap(True)
        body.addWidget(hint)
        form = QFormLayout()
        body.addLayout(form)
        self.plan = self._picker(form, "Scopepolygoon", "Gebruik het plangebied")
        self.neighborhood = self._picker(form, "Buurtgebied", "Geen buurtgebied")
        self.hide = QCheckBox("Verberg stations buiten de scopepolygoon op de kaart en in het overzicht")
        self.hide.setChecked(bool(self.state.get("scope_hide_outside_stations", False)))
        body.addWidget(self.hide)
        self.status = QLabel()
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        standard = getattr(QDialogButtonBox, "StandardButton", QDialogButtonBox)
        actions = QDialogButtonBox(standard.Save | standard.Cancel)
        actions.accepted.connect(self.save)
        actions.rejected.connect(self.reject)
        body.addWidget(actions)

    def _picker(self, form, title, default):
        combo = QComboBox()
        combo.addItem(default, None)
        current_uri = self.state.get(
            "scope_polygon_uri" if title == "Scopepolygoon" else "scope_neighborhood_uri")
        if current_uri:
            combo.addItem("Huidige opgeslagen laag behouden", "keep")
            combo.setCurrentIndex(1)
        for layer in QgsProject.instance().mapLayers().values():
            if _polygon(layer) and not layer.customProperty("LSNetontwerp/scope_snapshot", False):
                combo.addItem(layer.name(), layer)
        browse = QPushButton("Bestand…")
        browse.clicked.connect(lambda: self._browse(combo, title))
        row = QHBoxLayout()
        row.addWidget(combo, 1)
        row.addWidget(browse)
        form.addRow(title, row)
        return combo

    def _browse(self, combo, title):
        path, _ = QFileDialog.getOpenFileName(self, title, "", "Vectorlagen (*.gpkg *.shp *.geojson *.json);;Alle bestanden (*)")
        if not path:
            return
        metadata = QgsProviderRegistry.instance().providerMetadata("ogr")
        details = metadata.querySublayers(path)
        options = [(detail.name(), detail.uri()) for detail in details
                   if QgsWkbTypes.geometryType(detail.wkbType()) == QgsWkbTypes.PolygonGeometry]
        if not options:
            options = [(Path(path).stem, path)]
        before = combo.count()
        for name, uri in options:
            layer = QgsVectorLayer(uri, name, "ogr")
            if _polygon(layer):
                self.sources.append(layer)
                combo.addItem(name, layer)
        if combo.count() == before:
            self.status.setText("Dit bestand bevat geen leesbare polygonenlaag met een geldig CRS.")
            return
        combo.setCurrentIndex(before)
        self.status.setText("Kies de gewenste laag." if combo.count() - before > 1 else "")

    def save(self):
        from .workflow import WorkflowRunner
        state = dict(self.state)
        choices = [(self.plan, "scope_polygon_uri", "scopepolygoon"),
                   (self.neighborhood, "scope_neighborhood_uri", "buurtgebied")]
        try:
            has_plan = _result_plan(state) is not None if self.result_mode else bool(state.get("plan_gpkg"))
            if self.hide.isChecked() and self.plan.currentData() is None and not has_plan:
                raise ValueError("Kies een scopepolygoon of stel eerst het plangebied in.")
            for combo, key, kind in choices:
                selection = combo.currentData()
                if selection != "keep":
                    state[key] = _copy_polygon(state, selection, kind) if selection is not None else ""
            state["scope_hide_outside_stations"] = self.hide.isChecked()
            if self.result_mode:
                update_result_scope(state)
            elif not WorkflowRunner.refresh_work_scope(state):
                raise ValueError("Open eerst het QGIS-werkproject van stap 1 om deze instellingen te wijzigen.")
        except Exception as exc:
            self.status.setText(str(exc))
            return
        if not self.result_mode:
            self.host.prepared_state = state
        self.accept()
