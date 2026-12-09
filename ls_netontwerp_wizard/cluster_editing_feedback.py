"""Readable, map-linked feedback for manual cluster edits and explicit exceptions."""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape
import json

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QTimer, pyqtSignal
from qgis.PyQt.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QVBoxLayout,
)
from qgis.core import (
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry, QgsProject,
    QgsRectangle,
)

from .ui_theme import role


DIAGNOSTICS_MARKER = "[CLUSTER_EDIT_DIAGNOSTICS]"
OVERRIDE_CHECKS = frozenset(("station_capacity", "max_route", "shared_routes", "cluster_exclaves"))
PROJECT_GROUP = "LSNetontwerp"
PROJECT_KEY = "cluster_edit_diagnostics"


def parse_diagnostics(value):
    """Accept a worker exception, Processing result, summary or diagnostic dict.

    Processing crosses a process boundary, so exception attributes alone are
    insufficient. Only the explicit JSON envelope is decoded; ordinary error
    text never grants permission to bypass a rule.
    """
    if hasattr(value, "diagnostics"):
        value = value.diagnostics
    if isinstance(value, dict):
        if "DIAGNOSTIEK_JSON" in value:
            return parse_diagnostics(value["DIAGNOSTIEK_JSON"])
        if isinstance(value.get("diagnostics"), dict):
            result = dict(value["diagnostics"])
            for name in ("applied_overrides", "rerouted_clusters", "history", "historical", "post_commit_warnings"):
                if name in value:
                    result[name] = value[name]
            value = result
    else:
        text = str(value or "")
        position = text.rfind(DIAGNOSTICS_MARKER)
        if position >= 0:
            text = text[position + len(DIAGNOSTICS_MARKER):].lstrip()
        elif not text.lstrip().startswith("{"):
            return {}
        try:
            value, _ = json.JSONDecoder().raw_decode(text.lstrip())
        except (ValueError, TypeError):
            return {}
        return parse_diagnostics(value)
    if not isinstance(value, dict):
        return {}
    result = dict(value)
    issues = []
    raw_issues = value.get("issues", ()) or ()
    if not isinstance(raw_issues, (list, tuple)):
        raw_issues = ()
    for issue in raw_issues:
        if not isinstance(issue, dict):
            continue
        item = dict(issue)
        check = item.get("override_check")
        item["can_override"] = item.get("can_override") is True and check in OVERRIDE_CHECKS
        issues.append(item)
    result["issues"] = issues
    return result


def allowed_overrides(diagnostics):
    issues = parse_diagnostics(diagnostics).get("issues", [])
    if not issues or any(not item.get("can_override") for item in issues):
        return []
    return sorted({item["override_check"] for item in issues})


def confirm_overrides(parent, diagnostics):
    """Review exactly the exceptions on screen, never a global allow-all flag."""
    diagnostics = parse_diagnostics(diagnostics)
    checks = allowed_overrides(diagnostics)
    if not checks:
        return None
    rules = list(dict.fromkeys(str(item.get("rule") or item["override_check"])
                               for item in diagnostics["issues"]))
    text = ("Deze wijziging toepassen met de volgende bewuste afwijkingen?\n\n"
            + "\n".join("• " + rule for rule in rules)
            + "\n\nDe afwijkingen blijven zichtbaar in het project. Andere regels worden "
              "opnieuw gecontroleerd. Een ontbrekende netwerkverbinding blijft een blokkade.")
    buttons = getattr(QMessageBox, "StandardButton", QMessageBox)
    answer = QMessageBox.question(parent, "Toepassen met bewuste afwijkingen", text,
                                  buttons.Yes | buttons.No, buttons.No)
    return checks if answer == buttons.Yes else None


class ClusterEditingFeedback(QFrame):
    """A compact issue card shared by the visual and queued editors."""
    showIssueRequested = pyqtSignal(dict)
    overrideRequested = pyqtSignal(list)
    retryRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.diagnostics = {}
        self.applied = False
        self.setProperty("uiContentMinimum", True)
        layout = QVBoxLayout(self)
        self.heading = QLabel()
        self.heading.setWordWrap(True)
        layout.addWidget(self.heading)
        self.issue_combo = QComboBox()
        self.issue_combo.currentIndexChanged.connect(self._show_current)
        layout.addWidget(self.issue_combo)
        self.details = QLabel()
        self.details.setWordWrap(True)
        role(self.details, "hint")
        layout.addWidget(self.details)
        row = QHBoxLayout()
        self.map_button = QPushButton("Toon probleem op kaart")
        self.map_button.setToolTip("Zoom en markeer de plek; je selectie voor de verplaatsing blijft behouden.")
        self.map_button.clicked.connect(self._show_map)
        self.retry_button = QPushButton("Automatisch opnieuw proberen")
        self.retry_button.setToolTip("Zet automatisch sleuven aanpassen aan en controleer dezelfde wijziging opnieuw.")
        self.retry_button.clicked.connect(self.retryRequested)
        self.override_button = QPushButton("Toch toepassen…")
        self.override_button.clicked.connect(lambda: self.overrideRequested.emit(self.override_checks()))
        row.addWidget(self.map_button)
        row.addWidget(self.retry_button)
        row.addWidget(self.override_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.clear()

    def clear(self):
        self.diagnostics = {}
        self.applied = False
        self.issue_combo.clear()
        self.details.clear()
        self.hide()

    def set_diagnostics(self, diagnostics, applied=False, can_retry=False, preview=False):
        value = parse_diagnostics(diagnostics)
        if not value.get("issues") and value.get("history"):
            previous = next((item for item in reversed(value["history"])
                             if parse_diagnostics(item).get("issues")), None)
            if previous:
                value = parse_diagnostics(previous)
                value["historical"] = True
                applied = True
        self.diagnostics, self.applied = value, bool(applied)
        issues = value.get("issues", [])
        if not issues:
            self.clear()
            return
        count = len(issues)
        historical = bool(value.get("historical"))
        title = (f"Voorstel met {count} bewuste afwijking(en) — nog niet toegepast" if preview else
                 "Eerder met bewuste afwijkingen toegepast" if historical else
                 f"Toegepast met {count} bewuste afwijking(en)" if applied else
                 f"Wijziging geblokkeerd: {count} aandachtspunt(en)")
        self.heading.setText("<b>" + escape(title) + "</b>")
        self.heading.setStyleSheet("color:#8a5200;" if applied or preview else "color:#b00020;")
        self.issue_combo.blockSignals(True)
        self.issue_combo.clear()
        for item in issues:
            label = str(item.get("rule") or item.get("code") or "Regel")
            if item.get("clusters"):
                label += " — " + ", ".join(map(str, item["clusters"]))
            self.issue_combo.addItem(label)
        self.issue_combo.blockSignals(False)
        self.issue_combo.setVisible(count > 1)
        self.override_button.setVisible(not applied and not preview and bool(self.override_checks()))
        self.retry_button.setVisible(not applied and not preview and bool(can_retry))
        self._show_current()
        self.show()
        QTimer.singleShot(0, self._reveal)

    def _reveal(self):
        if sip.isdeleted(self) or not self.isVisible():
            return
        parent = self.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(self, 12, 12)
                return
            parent = parent.parentWidget()

    def override_checks(self):
        return allowed_overrides(self.diagnostics) if not self.applied else []

    def current_issue(self):
        issues = self.diagnostics.get("issues", [])
        index = max(0, self.issue_combo.currentIndex())
        return issues[index] if index < len(issues) else {}

    def _show_current(self, *_):
        item = self.current_issue()
        if not item:
            self.details.clear()
            return
        location = item.get("location") or ("Cluster " + ", ".join(map(str, item.get("clusters", []))))
        rows = (("Regel", item.get("rule") or item.get("code")),
                ("Waarom", item.get("message")), ("Waar", location),
                ("Oplossen", item.get("remedy")))
        text = "<br>".join("<b>" + key + ":</b> " + escape(str(value))
                           for key, value in rows if value)
        if self.diagnostics.get("historical"):
            text += "<br>Dit is een eerdere bewuste afwijking. Controleer bij vervolgwijzigingen of deze nog speelt."
        self.details.setText(text)
        self.map_button.setEnabled(bool(item.get("geometry_wkt") or item.get("connection_ids") or item.get("clusters")))

    def _show_map(self):
        issue = self.current_issue()
        if issue:
            self.showIssueRequested.emit(issue)


def _named_layer(layers, *names):
    return next((layers[name] for name in names if layers.get(name) is not None), None)


def show_issue_on_map(iface, layers, issue):
    """Locate a rule failure without changing the connection/target selection."""
    if iface is None or not hasattr(iface, "mapCanvas"):
        return False
    canvas = iface.mapCanvas()
    destination = canvas.mapSettings().destinationCrs()
    project = QgsProject.instance()
    shapes = []

    def add(geometry, crs):
        if geometry.isEmpty() or geometry.isNull():
            return
        shape = QgsGeometry(geometry)
        if crs != destination:
            shape.transform(QgsCoordinateTransform(crs, destination, project))
        shapes.append(shape)

    wkt = issue.get("geometry_wkt")
    if wkt:
        crs = QgsCoordinateReferenceSystem(str(issue.get("crs") or "EPSG:28992"))
        if crs.isValid():
            add(QgsGeometry.fromWkt(str(wkt)), crs)
    if not shapes:
        points = _named_layer(layers, "AANSLUITINGEN", "connections")
        ids = {int(fid) for fid in issue.get("connection_ids", [])}
        if points is not None:
            for fid in ids:
                feature = points.getFeature(fid)
                if feature.isValid():
                    add(feature.geometry(), points.crs())
    if not shapes:
        clusters = set(map(str, issue.get("clusters", [])))
        stations = _named_layer(layers, "STATIONS", "stations")
        if stations is not None and stations.fields().lookupField("Cluster") >= 0:
            for feature in stations.getFeatures():
                if str(feature["Cluster"]).strip() in clusters:
                    add(feature.geometry(), stations.crs())
    if not shapes:
        return False
    bounds = QgsRectangle(shapes[0].boundingBox())
    for shape in shapes[1:]:
        bounds.combineExtentWith(shape.boundingBox())
    bounds.grow(max(bounds.width(), bounds.height()) * .15 + (.00015 if destination.isGeographic() else 15))
    canvas.setExtent(bounds)
    canvas.refresh()
    canvas.flashGeometries(shapes, destination)
    return True


def _sources(layers):
    return sorted(layer.source().split("|subset=", 1)[0] for layer in (
        _named_layer(layers, "AANSLUITINGEN", "connections"),
        _named_layer(layers, "STATIONS", "stations"),
        _named_layer(layers, "GEBIEDEN", "areas"),
        _named_layer(layers, "KABELROUTES", "routes"),
    ) if layer is not None)


def read_project_diagnostics_state():
    return QgsProject.instance().readEntry(PROJECT_GROUP, PROJECT_KEY, "")[0]


def restore_project_diagnostics(state):
    project = QgsProject.instance()
    if state:
        project.writeEntry(PROJECT_GROUP, PROJECT_KEY, str(state))
    else:
        project.removeEntry(PROJECT_GROUP, PROJECT_KEY)


def load_project_diagnostics(layers):
    try:
        state = json.loads(read_project_diagnostics_state() or "{}")
    except (ValueError, TypeError):
        return {}
    if not isinstance(state, dict):
        return {}
    if state.get("sources") != _sources(layers):
        return {}
    result = parse_diagnostics(state.get("latest", {}))
    result["history"] = state.get("history", []) if isinstance(state.get("history", []), list) else []
    return result


def save_project_diagnostics(layers, summary):
    """Keep the latest result and an audit of intentional exceptions in QGZ."""
    previous = load_project_diagnostics(layers)
    value = parse_diagnostics(summary)
    history = list(previous.get("history", []))
    entry = dict(value)
    entry.pop("history", None)
    entry["recorded_at"] = datetime.now(timezone.utc).isoformat()
    if entry.get("issues") and entry.get("applied_overrides"):
        history.append(entry)
    state = {"version": 1, "sources": _sources(layers), "latest": entry, "history": history[-50:]}
    restore_project_diagnostics(json.dumps(state, ensure_ascii=False))
    return load_project_diagnostics(layers)
