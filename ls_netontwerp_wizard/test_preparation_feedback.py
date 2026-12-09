"""Native preparation: responsive progress and no successful incomplete BAG output."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from qgis.core import (
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField,
    QgsGeometry, QgsProcessingContext, QgsProcessingException,
    QgsProcessingFeedback, QgsRectangle, QgsReferencedRectangle, QgsVectorLayer,
)
from qgis.PyQt.QtCore import QVariant

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from ls_netontwerp_wizard.workflow import StageFeedback

spec = importlib.util.spec_from_file_location(
    "housing_preparation_test", ROOT / "algorithms/TypeWoning classificatie met overige panden 6.py"
)
housing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(housing)


class ProgressTests(unittest.TestCase):
    def test_feature_loop_limits_gui_work_but_keeps_native_progress(self):
        updates = []
        feedback = StageFeedback(lambda value, text: updates.append((value, text)), 42, 55, "Ontwerpstroom")
        clock = [0.0]
        with patch("ls_netontwerp_wizard.workflow.time.monotonic", side_effect=lambda: clock[0]):
            for index in range(2001):
                clock[0] = index / 2000
                feedback.setProgress(index / 20)
                self.assertAlmostEqual(feedback.progress(), index / 20)
        self.assertLessEqual(len(updates), 25)
        self.assertGreaterEqual(len(updates), 15)
        self.assertEqual(updates[0], (42.0, "Ontwerpstroom"))
        self.assertEqual(updates[-1], (55.0, "Ontwerpstroom"))

    def test_messages_are_immediate_and_keep_current_percentage(self):
        updates = []
        feedback = StageFeedback(lambda value, text: updates.append((value, text)), 55, 95, "Clustering")
        with patch("ls_netontwerp_wizard.workflow.time.monotonic", return_value=1.0):
            feedback.setProgress(70)
            feedback.setProgress(80)  # GUI update can wait; messages must use 80%.
            feedback.pushInfo("Routes berekend")
            feedback.pushWarning("Controleer capaciteit")
            feedback.reportError("Berekening afgebroken", True)
        self.assertEqual([item[0] for item in updates], [83.0, 87.0, 87.0, 87.0])
        self.assertIn("Routes berekend", updates[1][1])
        self.assertIn("waarschuwing", updates[2][1])
        self.assertIn("afgebroken", updates[3][1])

    def test_cancel_from_next_gui_refresh_propagates(self):
        cancelled = [False]
        clock = [0.0]
        def callback(_percent, _text):
            if cancelled[0]:
                raise RuntimeError("Geannuleerd door gebruiker")
        feedback = StageFeedback(callback, 0, 100, "Voorbereiden")
        with patch("ls_netontwerp_wizard.workflow.time.monotonic", side_effect=lambda: clock[0]):
            feedback.setProgress(1)
            cancelled[0] = True
            clock[0] = 0.06
            with self.assertRaisesRegex(RuntimeError, "Geannuleerd"):
                feedback.setProgress(2)


class HousingTests(unittest.TestCase):
    def setUp(self):
        self.layer = QgsVectorLayer("Polygon?crs=EPSG:28992", "BAG", "memory")
        self.layer.dataProvider().addAttributes([
            QgsField("identificatie", QVariant.String),
            QgsField("aantal_verblijfsobjecten", QVariant.Int),
            QgsField("gebruiksdoel", QVariant.String),
            QgsField("status", QVariant.String),
        ])
        self.layer.updateFields()
        for index, (left, usage) in enumerate(((0, "woonfunctie"), (10, "woonfunctie"), (30, "winkelfunctie"))):
            feature = QgsFeature(self.layer.fields())
            feature.setAttributes([str(index + 1), 1, usage, "Pand in gebruik"])
            feature.setGeometry(QgsGeometry.fromWkt(
                f"POLYGON(({left} 0,{left + 10} 0,{left + 10} 10,{left} 10,{left} 0))"
            ))
            self.assertTrue(self.layer.dataProvider().addFeatures([feature])[0])
        self.layer.updateExtents()
        self.algorithm = housing.WoningTyperingSortedAlgorithm()
        self.algorithm.initAlgorithm()
        self.context = QgsProcessingContext()
        self.feedback = QgsProcessingFeedback()
        self.parameters = {
            "FETCH_MODE": 0,
            "PROCESSING_EXTENT": QgsReferencedRectangle(
                QgsRectangle(-10, -10, 60, 30), QgsCoordinateReferenceSystem("EPSG:28992")
            ),
            "TILE_SIZE": 100, "BUFFER": 0.2, "USE_3DBAG_LOD22": False,
            "USE_MT": True, "CORES": 2, "OUTPUT": "memory:",
        }
        self.source = patch.object(self.algorithm, "create_pdok_panden_layer", return_value=self.layer)
        self.source.start()
        self.addCleanup(self.source.stop)

    def run_algorithm(self):
        return self.algorithm.processAlgorithm(self.parameters, self.context, self.feedback)

    def test_real_native_worker_preserves_complete_classification(self):
        result = self.run_algorithm()
        output = self.context.getMapLayer(result["OUTPUT"])
        self.assertTrue(output.isValid())
        self.assertEqual(output.featureCount(), 3)
        values = {feature["identificatie"]: feature["Woningtype"] for feature in output.getFeatures()}
        self.assertEqual(values, {"1": "twee-onder-een-kap", "2": "twee-onder-een-kap", "3": ""})

    def test_failed_worker_refuses_partial_success(self):
        with patch.object(housing, "calculate_tile_worker", side_effect=RuntimeError("tegel niet berekend")):
            with self.assertRaisesRegex(QgsProcessingException, "niet afgerond.*tegel niet berekend"):
                self.run_algorithm()

    def test_rejected_feature_write_refuses_success(self):
        sink = SimpleNamespace(addFeatures=lambda *_args: False, flushBuffer=lambda: True)
        with patch.object(self.algorithm, "parameterAsSink", return_value=(sink, "rejected-output")):
            with self.assertRaisesRegex(QgsProcessingException, "niet volledig.*opgeslagen"):
                self.run_algorithm()

    def test_failed_final_flush_refuses_success(self):
        sink = SimpleNamespace(addFeatures=lambda *_args: True, flushBuffer=lambda: False)
        with patch.object(self.algorithm, "parameterAsSink", return_value=(sink, "unflushed-output")):
            with self.assertRaisesRegex(QgsProcessingException, "niet volledig.*opgeslagen"):
                self.run_algorithm()

    def test_cancel_before_start_avoids_fetch(self):
        self.feedback.cancel()
        with patch.object(self.algorithm, "create_pdok_panden_layer") as fetch:
            with self.assertRaisesRegex(QgsProcessingException, "geannuleerd"):
                self.run_algorithm()
            fetch.assert_not_called()

    def test_cancel_after_worker_refuses_success(self):
        actual = housing.calculate_tile_worker
        def worker(*args):
            result = actual(*args)
            self.feedback.cancel()
            return result
        with patch.object(housing, "calculate_tile_worker", side_effect=worker):
            with self.assertRaisesRegex(QgsProcessingException, "geannuleerd"):
                self.run_algorithm()

    def test_cancel_during_source_fetch_cannot_return_empty_success(self):
        def cancelled_fetch():
            self.feedback.cancel()
            return self.layer
        with patch.object(self.algorithm, "create_pdok_panden_layer", side_effect=cancelled_fetch), \
                patch.object(self.algorithm, "selected_processing_extent", return_value=QgsRectangle()):
            self.parameters["PROCESSING_EXTENT"] = None
            with self.assertRaisesRegex(QgsProcessingException, "geannuleerd"):
                self.run_algorithm()


if __name__ == "__main__":
    app = QgsApplication([], False)
    app.initQgis()
    result = unittest.main(exit=False)
    app.exitQgis()
    raise SystemExit(0 if result.result.wasSuccessful() else 1)
