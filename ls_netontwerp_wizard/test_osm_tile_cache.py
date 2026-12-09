"""Offline regressions for damaged tiles, exact reuse and failed cache writes."""
import importlib.util
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("MPLBACKEND", "Agg")
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "tile_cache_test_engine", ROOT / "algorithms/laagspanning_clustering_lib/maak_clustering_engine.py")
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


def png(size=(256, 256), color=(12, 34, 56)):
    stream = io.BytesIO()
    with Image.new("RGB", size, color) as tile:
        tile.save(stream, format="PNG")
    return stream.getvalue()


class TileCacheTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(patch.stopall)
        patch.object(engine.tempfile, "gettempdir", return_value=self.folder.name).start()
        patch.object(engine, "OSM_MAX_ZOOM", 8).start()
        patch.object(engine, "CPU_THREADS", 2).start()
        patch.object(engine, "log", lambda *_: None).start()
        self.path = Path(self.folder.name) / "laagspanning_clustering_osm_tiles/8/128/127.png"
        self.path.parent.mkdir(parents=True)
        self.bounds = (1, 1, 2, 2)

    def assert_pixels(self, result, color=(12, 34, 56)):
        self.assertIsNotNone(result)
        self.assertEqual(result[0].shape, (256, 256, 3))
        np.testing.assert_array_equal(result[0], np.broadcast_to(np.array(color, dtype=np.uint8), (256, 256, 3)))
        self.assertEqual(result[2], 8)

    def test_valid_cached_tile_is_unchanged_and_needs_no_network(self):
        data = png()
        self.path.write_bytes(data)
        before = self.path.stat().st_mtime_ns
        with patch.object(engine, "urlopen", side_effect=AssertionError("Unexpected download")) as network:
            for _ in range(3):
                self.assert_pixels(engine.osm_tile_background(self.bounds))
        network.assert_not_called()
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(self.path.stat().st_mtime_ns, before)

    def test_damaged_cached_tile_recovers_once_then_reuses_exact_pixels(self):
        self.path.write_bytes(b"<html>temporary upstream error</html>")
        data = png()
        with patch.object(engine, "urlopen", return_value=io.BytesIO(data)) as network:
            self.assert_pixels(engine.osm_tile_background(self.bounds))
            self.assert_pixels(engine.osm_tile_background(self.bounds))
        network.assert_called_once()
        self.assertEqual(self.path.read_bytes(), data)
        self.assertFalse(list(self.path.parent.glob(".tile_*.tmp")))

    def test_invalid_or_truncated_downloads_are_not_saved_and_can_be_retried(self):
        for invalid in (b"upstream error", png()[:80], png((128, 128))):
            with self.subTest(payload=len(invalid)), patch.object(engine, "urlopen", return_value=io.BytesIO(invalid)):
                self.assertIsNone(engine.osm_tile_background(self.bounds))
                self.assertFalse(self.path.exists())
        with patch.object(engine, "urlopen", return_value=io.BytesIO(png())):
            self.assert_pixels(engine.osm_tile_background(self.bounds))
        self.assertTrue(self.path.exists())

    def test_failed_atomic_replace_keeps_old_cache_but_uses_new_valid_pixels(self):
        old = b"damaged old tile"
        self.path.write_bytes(old)
        with patch.object(engine, "urlopen", return_value=io.BytesIO(png())), \
                patch.object(engine.os, "replace", side_effect=OSError("disk full")):
            self.assert_pixels(engine.osm_tile_background(self.bounds))
        self.assertEqual(self.path.read_bytes(), old)
        self.assertFalse(list(self.path.parent.glob(".tile_*.tmp")))

    def test_failed_network_keeps_valid_neighbor_and_marks_missing_tile(self):
        self.path.write_bytes(png())
        # A tiny box across the equator covers this tile and the tile below it.
        with patch.object(engine, "urlopen", side_effect=OSError("offline")) as network:
            result = engine.osm_tile_background((1, -2, 2, 2))
        self.assertEqual(result[0].shape, (512, 256, 3))
        np.testing.assert_array_equal(result[0][:256], np.broadcast_to([12, 34, 56], (256, 256, 3)))
        np.testing.assert_array_equal(result[0][256:], np.full((256, 256, 3), 238))
        network.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
