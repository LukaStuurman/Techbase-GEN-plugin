"""Regressions for ambiguous CSV headings, station identities and BAG CRS.

Run without arguments for CSV tests; --native also exercises real QGIS layers
and the existing household page. No remote services or calculation runs.
"""
import codecs
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ls_netontwerp_wizard.station_name_csv import (
    find_master_asset_id_column, load_station_name_lookup, read_station_csv,
)


class StationCsvInputTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "stations.csv"

    def lookup(self, content, encoding="utf-8-sig"):
        self.path.write_bytes(content if isinstance(content, bytes) else content.encode(encoding))
        return load_station_name_lookup(self.path, "SourceFile")

    def test_utf16_excel_exports_keep_exact_ids_and_station_names(self):
        content = "Master Asset ID\tSourceFile\r\n9000000000000000001\t001.020\r\n"
        for bom, encoding in ((codecs.BOM_UTF16_LE, "utf-16-le"),
                              (codecs.BOM_UTF16_BE, "utf-16-be")):
            with self.subTest(encoding=encoding):
                lookup, info = self.lookup(bom + content.encode(encoding))
                self.assertEqual(lookup, {"9000000000000000001": "001.020"})
                self.assertEqual(info["lookup_rows"], 1)

    def test_duplicate_headings_are_rejected_before_selecting_a_name(self):
        for header in ("SourceFile", " sourcefile "):
            with self.subTest(header=header):
                with self.assertRaisesRegex(ValueError, "Dubbele kolomkop"):
                    self.lookup(f"Master Asset ID;SourceFile;{header}\n123;001.020;999.999\n")

    def test_competing_asset_id_aliases_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "meerdere Master Asset ID"):
            find_master_asset_id_column(["Master Asset ID", "master_asset_identifier", "SourceFile"])
        self.assertEqual(find_master_asset_id_column(["Master Asset ID", "SourceFile"]),
                         "Master Asset ID")

    def test_nul_characters_are_not_silently_kept_in_names(self):
        with self.assertRaisesRegex(ValueError, "NUL"):
            self.lookup("Master Asset ID;SourceFile\n123;001.\x00020\n")

    def test_truncated_utf16_gives_a_readable_error(self):
        with self.assertRaisesRegex(ValueError, "UTF-16"):
            self.lookup(codecs.BOM_UTF16_LE + b"M")

    def test_existing_utf8_wrapped_and_windows_encodings_still_work(self):
        cases = [
            ('Master Asset ID;SourceFile\n9000000000000000001;"001.020, oost"\n', "utf-8-sig", "001.020, oost"),
            ('"Master Asset ID;SourceFile"\n"9000000000000000001;001.020"\n', "utf-8", "001.020"),
            ('Master Asset ID,SourceFile\n9000000000000000001,Státion\n', "cp1252", "Státion"),
        ]
        for content, encoding, name in cases:
            with self.subTest(encoding=encoding, name=name):
                lookup, _ = self.lookup(content, encoding)
                self.assertEqual(lookup, {"9000000000000000001": name})

    def test_repeated_ids_require_the_same_station(self):
        lookup, info = self.lookup("Master Asset ID;SourceFile\n123;001.020\n123;001.020\n")
        self.assertEqual(lookup, {"123": "001.020"})
        self.assertEqual(info["duplicate_rows"], 1)
        with self.assertRaisesRegex(ValueError, "meerdere stationsnamen"):
            self.lookup("Master Asset ID;SourceFile\n123;001.020\n123;999.999\n")

    def test_incomplete_rows_are_rejected(self):
        self.path.write_text("Master Asset ID;SourceFile\n123\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            read_station_csv(self.path)


class NativeInputIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from qgis.core import QgsApplication
        cls.app = QgsApplication.instance() or QgsApplication([], False)
        cls.app.initQgis()
        from ls_netontwerp_wizard.dashboard_warning_dialog import LSNetontwerpDashboardDialog
        cls.dialog = LSNetontwerpDashboardDialog(None)
        cls.household_page = cls.dialog.zero_current_page

    def setUp(self):
        from qgis.core import QgsProject
        QgsProject.instance().clear()
        QgsProject.instance().setFileName("")

    @staticmethod
    def layer(fields=(), crs="EPSG:28992", kind="Point"):
        from qgis.core import QgsField, QgsVectorLayer
        result = QgsVectorLayer(f"{kind}?crs={crs}", "test", "memory")
        result.dataProvider().addAttributes([QgsField(name, field_type) for name, field_type in fields])
        result.updateFields()
        return result

    @staticmethod
    def add(layer, attributes, wkt="POINT(154000 408000)"):
        from qgis.core import QgsFeature, QgsGeometry
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        for name, value in attributes.items():
            feature[name] = value
        success, added = layer.dataProvider().addFeatures([feature])
        assert success
        layer.selectByIds([added[0].id()])
        return added[0].id()

    def bag_source(self):
        from qgis.PyQt.QtCore import QVariant
        source = self.layer([("identificatie", QVariant.String), ("gebruiksdoel", QVariant.String)],
                            crs="EPSG:4326")
        self.add(source, {"identificatie": "0000010000000001", "gebruiksdoel": "woonfunctie"},
                 "POINT(5.3 51.6)")
        return source

    def test_manual_assignment_preserves_numeric_station_columns_by_refusing(self):
        from qgis.PyQt.QtCore import QVariant
        from ls_netontwerp_wizard.connection_sources import assign_station
        for field_type in (QVariant.Double, QVariant.Int):
            with self.subTest(field_type=field_type):
                target = self.layer([("Station", field_type)])
                fid = self.add(target, {"Station": 5})
                original = bytes(target.getFeature(fid).geometry().asWkb())
                with self.assertRaisesRegex(ValueError, "Station moet tekst"):
                    assign_station(target, "001.020")
                self.assertEqual(target.getFeature(fid)["Station"], 5)
                self.assertEqual(bytes(target.getFeature(fid).geometry().asWkb()), original)
                self.assertFalse(target.isEditable())

    def test_bag_addition_refuses_numeric_station_before_editing(self):
        from qgis.PyQt.QtCore import QVariant
        from ls_netontwerp_wizard.connection_sources import add_selected_objects
        target = self.layer([("Station", QVariant.Double)])
        fid = self.add(target, {"Station": 5})
        with self.assertRaisesRegex(ValueError, "Station moet tekst"):
            add_selected_objects(self.bag_source(), target, None, self.household_page,
                                 station="001.020", manual_currents=[10, 11, 12, 13])
        self.assertEqual(target.featureCount(), 1)
        self.assertEqual(target.getFeature(fid)["Station"], 5)
        self.assertEqual(target.fields().names(), ["Station"])
        self.assertFalse(target.isEditable())

    def test_missing_source_target_or_housing_crs_never_adds_untransformed_points(self):
        from qgis.core import QgsCoordinateReferenceSystem
        from ls_netontwerp_wizard.connection_sources import add_selected_objects
        for invalid in ("source", "target", "housing"):
            with self.subTest(invalid=invalid):
                source, target = self.bag_source(), self.layer()
                housing = self.layer(kind="Polygon") if invalid == "housing" else None
                {"source": source, "target": target, "housing": housing}[invalid].setCrs(
                    QgsCoordinateReferenceSystem())
                with self.assertRaisesRegex(ValueError, "coördinatenstelsel"):
                    add_selected_objects(source, target, housing, self.household_page,
                                         manual_currents=[10, 11, 12, 13])
                self.assertEqual(target.featureCount(), 0)
                self.assertEqual(target.fields().count(), 0)
                self.assertFalse(target.isEditable())

    def test_valid_crs_and_string_station_keep_exact_values(self):
        from qgis.PyQt.QtCore import QVariant
        from ls_netontwerp_wizard.connection_sources import CURRENT_FIELDS, add_selected_objects, assign_station
        target = self.layer([("Station", QVariant.String)])
        result = add_selected_objects(self.bag_source(), target, None, self.household_page,
                                      station="001.020", manual_currents=[10, 11, 12, 13])
        self.assertEqual(result, {"added": 1, "skipped": 0, "missing": 0})
        feature = next(target.getFeatures())
        self.assertEqual(feature["Station"], "001.020")
        self.assertEqual([feature[name] for name in CURRENT_FIELDS], [10, 11, 12, 13, 12, 13])
        point = feature.geometry().asPoint()
        self.assertGreater(point.x(), 100000)
        self.assertGreater(point.y(), 300000)
        self.assertEqual(assign_station(target, "000.007"), 1)
        self.assertEqual(target.getFeature(feature.id())["Station"], "000.007")


    def test_bag_duplicate_check_cannot_ignore_hidden_target_objects(self):
        from qgis.PyQt.QtCore import QVariant
        from ls_netontwerp_wizard.connection_sources import add_selected_objects
        target = self.layer([("BAG_VBO_ID", QVariant.String)])
        self.add(target, {"BAG_VBO_ID": "0000010000000001"})
        subset = '"BAG_VBO_ID" != \'0000010000000001\''
        self.assertTrue(target.setSubsetString(subset))
        source = self.bag_source()
        with self.assertRaisesRegex(ValueError, "Verwijder het filter"):
            add_selected_objects(source, target, None, self.household_page,
                                 manual_currents=[10, 11, 12, 13], skip_existing=True)
        self.assertEqual(target.subsetString(), subset)
        self.assertFalse(target.isEditable())
        self.assertEqual(target.fields().names(), ["BAG_VBO_ID"])
        target.setSubsetString("")
        self.assertEqual(target.featureCount(), 1)
        self.assertEqual(add_selected_objects(source, target, None, self.household_page,
                         manual_currents=[10, 11, 12, 13], skip_existing=True),
                         {"added": 0, "skipped": 1, "missing": 0})


if __name__ == "__main__":
    native = "--native" in sys.argv
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(StationCsvInputTests)
    if native:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(NativeInputIntegrityTests))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    code = 0 if result.wasSuccessful() else 1
    if native:
        # QGIS owns C++ objects until process exit, as in the other native tests.
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
    sys.exit(code)
