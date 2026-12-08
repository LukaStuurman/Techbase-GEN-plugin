"""Generate and reopen the pre-clustering trench layer in native QGIS."""

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qgis.PyQt.QtCore import QVariant
from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField,
    QgsGeometry, QgsProcessingException, QgsProject, QgsVectorFileWriter, QgsVectorLayer,
)

from ls_netontwerp_wizard.prepared_trenches import open_or_create_prepared_trenches


def source(project, path, table, kind, wkts, values=None):
    memory = QgsVectorLayer(f"{kind}?crs=EPSG:28992", table, "memory")
    if values:
        memory.dataProvider().addAttributes([QgsField("Functie", QVariant.String)])
        memory.updateFields()
    features = []
    for index, wkt in enumerate(wkts):
        feature = QgsFeature(memory.fields())
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        if values:
            feature.setAttributes([values[index]])
        features.append(feature)
    assert memory.dataProvider().addFeatures(features)[0]
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = table
    if path.exists():
        options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    result = QgsVectorFileWriter.writeAsVectorFormatV3(memory, str(path), project.transformContext(), options)
    assert result[0] == QgsVectorFileWriter.NoError, result


class PreparedTrenchesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.temp.name)
        self.project = QgsProject.instance()
        self.project.clear()
        self.project.setCrs(QgsCoordinateReferenceSystem("EPSG:28992"))
        self.work = self.root / "work.qgz"
        self.project.setFileName(str(self.work))
        imports = self.root / "import.gpkg"
        source(self.project, imports, "main", "LineString", [
            "LINESTRING (155000 463000, 155010 463000)",
            "LINESTRING (155002 463000, 155002 463004)",
        ], ["LS", "OV"])
        source(self.project, imports, "connections", "LineString", [
            "LINESTRING (155006 462995, 155006 463005)",
        ], ["LS"])
        source(self.project, imports, "stations", "Point", ["POINT (155000 463000)"])
        points = self.root / "points.gpkg"
        source(self.project, points, "points", "Point", ["POINT (155009 463000)"])
        plan = self.root / "plan.gpkg"
        source(self.project, plan, "plangebied", "Polygon", [
            "POLYGON ((154999 462996, 155020 462996, 155020 463003, "
            "154999 463003, 154999 462996))",
        ])
        self.state = {
            "work_project": str(self.work), "result_dir": str(self.root),
            "import_gpkg": str(imports), "points_gpkg": str(points), "points_layer": "points",
            "plan_gpkg": str(plan),
            "values": {
                "layer_main_cables": "main", "layer_connection_cables": "connections",
                "layer_stations": "stations", "main_function_words": "LS",
                "connection_function_words": "LS", "node_tolerance": 0.0, "only_plan": True,
            },
        }

    def tearDown(self):
        self.project.clear()
        self.temp.cleanup()

    def test_nodes_crossing_and_terminal_persists_without_touching_inputs(self):
        imports = Path(self.state["import_gpkg"])
        before = imports.read_bytes()
        layer = open_or_create_prepared_trenches(self.state)
        self.assertEqual(imports.read_bytes(), before)
        self.assertEqual(layer.featureCount(), 5)
        rows = list(layer.getFeatures())
        self.assertEqual(sum(f["Rekenfactor"] == 0 for f in rows), 2)
        ends = {(pt.x(), pt.y()) for f in rows for pt in f.geometry().asPolyline()}
        self.assertIn((155009, 463000), ends)  # Existing connection split
        self.assertIn((155006, 462996), ends)  # Plan boundary clip
        self.assertNotIn((155002, 463000), ends)  # Function-filtered OV
        self.assertTrue(layer.customProperty("LSNetontwerp/prepared_trenches"))

        self.assertTrue(layer.startEditing())
        self.assertTrue(layer.deleteFeature(rows[0].id()))
        self.assertTrue(layer.commitChanges())
        self.assertIs(open_or_create_prepared_trenches(self.state), layer)
        self.assertEqual(layer.featureCount(), 4)
        self.assertTrue(self.project.read(str(self.work)))
        restored = open_or_create_prepared_trenches(self.state)
        self.assertEqual(restored.featureCount(), 4)
        self.assertEqual(len(self.project.mapLayers()), 1)

    def test_does_not_create_layer_in_another_project(self):
        self.project.setFileName(str(self.root / "other.qgz"))
        with self.assertRaisesRegex(QgsProcessingException, "werkproject"):
            open_or_create_prepared_trenches(self.state)
        self.assertEqual(len(self.project.mapLayers()), 0)
        self.assertFalse((self.root / "sleuven_voor_clustering.gpkg").exists())


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    unittest.main()
