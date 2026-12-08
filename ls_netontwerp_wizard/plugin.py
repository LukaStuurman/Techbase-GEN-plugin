from pathlib import Path

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction
from qgis.core import QgsApplication, QgsProject

from .dashboard_warning_dialog import LSNetontwerpDashboardDialog as LSNetontwerpDialog
from .provider import LSNetontwerpProvider
from .workflow import WorkflowRunner
from .automatic_clustering_optimization import install_workflow_optimizations
from .project_presentation import repair_generated_project


ICON_PATH = Path(__file__).resolve().parent / "assets" / "techbase-logo.png"

# Installeer de automatische-clusteringoptimalisaties één keer bij het laden van
# de plugin. De patch raakt alleen de pure NumPy/SciPy-rekenkern van stap 3a en
# respecteert het QGIS Processing-threadbudget.
install_workflow_optimizations(WorkflowRunner)


class LSNetontwerpPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.value_action = None
        self.housing_action = None
        self.station_action = None
        self.manual_action = None
        self.cluster_editor_action = None
        self.provider = None
        self.dialog = None
        self.cluster_editor_dialog = None

    def initProcessing(self):
        if self.provider is None:
            self.provider = LSNetontwerpProvider()
            QgsApplication.processingRegistry().addProvider(self.provider)

    def initGui(self):
        self.initProcessing()
        QgsProject.instance().readProject.connect(self._repair_project_presentation)
        self._repair_project_presentation()
        icon = QIcon(str(ICON_PATH))
        self.action = QAction(icon, "LS-netontwerp wizard", self.iface.mainWindow())
        self.action.setObjectName("lsNetontwerpWizardAction")
        self.action.setToolTip(
            "Open het centrale TechBase-dashboard met alle ontwerp-, controle- en clusterstappen"
        )
        self.action.triggered.connect(self.open_dialog)
        self.iface.addPluginToVectorMenu("LS Netontwerp", self.action)
        self.iface.addToolBarIcon(self.action)

        # The retirement workflow was previously reachable only from a
        # secondary wizard page, making it appear missing from the QGIS menu.
        # Put a direct shortcut in both places where users look for tools.
        self.manual_action = QAction(
            icon, "4a. Station laten vervallen (na clustering)", self.iface.mainWindow()
        )
        self.manual_action.setObjectName("lsNetontwerpRetireStationAction")
        self.manual_action.setToolTip(
            "Open stationsbeheer: kies een bestaand station, controleer de "
            "overname en geef het de status Te verwijderen."
        )
        self.manual_action.triggered.connect(self.open_manual_tool)
        self.iface.addPluginToVectorMenu("LS Netontwerp", self.manual_action)
        self.iface.addPluginToMenu("LS Netontwerp", self.manual_action)

    def unload(self):
        from .lovion_panel import stop_active_workers
        stop_active_workers()
        if self.dialog is not None:
            self.dialog.cancel_plan_drawing()
            self.dialog.cancel_repair_drawing()
            self.dialog._clear_area_draw_layer()
            self.dialog._clear_network_draw_layer()
            self.dialog.cluster_management_page.stop()
            self.dialog.connection_sources_page.cancel_bag_download()
            self.dialog.station_link_page.cancel_bag_download()
        try:
            QgsProject.instance().readProject.disconnect(self._repair_project_presentation)
        except (TypeError, RuntimeError):
            pass
        if self.action is not None:
            self.iface.removePluginVectorMenu("LS Netontwerp", self.action)
            self.iface.removeToolBarIcon(self.action)
            self.action.deleteLater()
        for action in (
            self.value_action,
            self.housing_action,
            self.station_action,
            self.manual_action,
            self.cluster_editor_action,
        ):
            if action is not None:
                self.iface.removePluginVectorMenu("LS Netontwerp", action)
                if action is self.manual_action:
                    self.iface.removePluginMenu("LS Netontwerp", action)
                self.iface.removeToolBarIcon(action)
                action.deleteLater()
        if self.provider is not None:
            QgsApplication.processingRegistry().removeProvider(self.provider)
        self.action = None
        self.value_action = None
        self.housing_action = None
        self.station_action = None
        self.manual_action = None
        self.cluster_editor_action = None
        self.provider = None
        self.dialog = None
        self.cluster_editor_dialog = None

    def _repair_project_presentation(self, *_args):
        repair_generated_project()

        from .layout_repairs import repair_scope_layouts
        project = QgsProject.instance()
        if repair_scope_layouts(project) and project.fileName():
            project.write()

    def open_dialog(self):
        self._repair_project_presentation()
        if self.dialog is None:
            self.dialog = LSNetontwerpDialog(self.iface, self.iface.mainWindow())
        self.dialog.show_home_page()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def open_value_tool(self):
        if self.dialog is None:
            self.dialog = LSNetontwerpDialog(self.iface, self.iface.mainWindow())
        self.dialog.show_value_page()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def open_housing_tool(self):
        if self.dialog is None:
            self.dialog = LSNetontwerpDialog(self.iface, self.iface.mainWindow())
        self.dialog.show_housing_page()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def open_station_tool(self):
        if self.dialog is None:
            self.dialog = LSNetontwerpDialog(self.iface, self.iface.mainWindow())
        self.dialog.show_station_page()
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def open_manual_tool(self):
        if self.dialog is None:
            self.dialog = LSNetontwerpDialog(self.iface, self.iface.mainWindow())
        self.dialog.show_manual_page(False)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()

    def open_cluster_editor(self):
        from .cluster_paint_dialog import VisueleClusterEditorDialog

        if self.cluster_editor_dialog is None:
            self.cluster_editor_dialog = VisueleClusterEditorDialog(
                self.iface, self.iface.mainWindow()
            )
        self.cluster_editor_dialog.refresh_layers()
        self.cluster_editor_dialog.show()
        self.cluster_editor_dialog.raise_()
        self.cluster_editor_dialog.activateWindow()
