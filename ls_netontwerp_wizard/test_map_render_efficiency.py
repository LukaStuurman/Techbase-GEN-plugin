"""The faster map builder preserves pixels and restores its private canvas."""
from __future__ import annotations

from contextlib import nullcontext
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("MPLBACKEND", "Agg")
import geopandas as gpd
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from PIL import Image
from shapely.geometry import LineString, Point, box

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "map_render_test_engine", ROOT / "algorithms/laagspanning_clustering_lib/maak_clustering_engine.py"
)
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


class MapRenderTests(unittest.TestCase):
    def test_deferred_requests_leave_other_figures_and_explicit_draws_working(self):
        canvas = FigureCanvasAgg(Figure())
        other = FigureCanvasAgg(Figure())
        callback, other_callback, draw = Mock(), Mock(), Mock()
        canvas.draw_idle, other.draw_idle, canvas.draw = callback, other_callback, draw
        with engine._defer_map_redraws(canvas):
            canvas.draw_idle()
            other.draw_idle()
            canvas.draw()
        callback.assert_not_called()
        other_callback.assert_called_once()
        draw.assert_called_once()
        self.assertIs(canvas.draw_idle, callback)
        canvas.draw_idle()
        callback.assert_called_once()

    def test_failed_layer_restores_the_original_canvas_method(self):
        canvas = FigureCanvasAgg(Figure())
        original = canvas.draw_idle
        with self.assertRaisesRegex(RuntimeError, "bad layer"):
            with engine._defer_map_redraws(canvas):
                raise RuntimeError("bad layer")
        self.assertEqual(canvas.draw_idle, original)
        self.assertNotIn("draw_idle", vars(canvas))

    def test_complete_native_map_pixels_equal_eager_drawing(self):
        crs = "EPSG:28992"
        route_lines = [LineString([(155000, 407000), (155030, 407010)]),
                       LineString([(155080, 407000), (155110, 407020)])]
        cables = gpd.GeoDataFrame(geometry=route_lines, crs=crs)
        connections = gpd.GeoDataFrame(
            {"Cluster": ["044.1", "044.1", "N-1"], "Ontwerp_A": [7.6, 9.5, 65.0]},
            geometry=[Point(155015, 407005), Point(155030, 407010), Point(155110, 407020)], crs=crs,
        )
        stations = gpd.GeoDataFrame(
            {"Cluster": ["044.1", "N-1"], "Type": ["Bestaand", "Nieuw"],
             "Max_A": [579.71, 913.04], "Belast_A": [17.1, 65.0],
             "Aantal": [2, 1], "KVA": [400.0, 630.0], "Benut_pct": [2.95, 7.12]},
            geometry=[Point(155000, 407000), Point(155080, 407000)], crs=crs,
        )
        areas = gpd.GeoDataFrame({"Cluster": ["044.1", "N-1"]},
            geometry=[box(154995, 406995, 155040, 407025), box(155070, 406995, 155120, 407025)], crs=crs)
        routes = gpd.GeoDataFrame({"Cluster": ["044.1", "N-1"]}, geometry=route_lines, crs=crs)
        plan = gpd.GeoDataFrame(geometry=[box(154980, 406980, 155130, 407040)], crs=crs)
        def background(bounds):
            return (np.asarray([[[220, 230, 240], [240, 230, 220]],
                                [[230, 240, 220], [220, 240, 230]]], dtype=np.uint8),
                    (bounds[0], bounds[2], bounds[1], bounds[3]), 17)
        outputs, draw_counts = [], []
        original_draw = FigureCanvasAgg.draw
        with tempfile.TemporaryDirectory() as directory:
            for name, deferred in (("eager", False), ("deferred", True)):
                target = Path(directory) / name
                target.mkdir()
                calls = []
                def counted_draw(canvas, *args, **kwargs):
                    calls.append(1)
                    return original_draw(canvas, *args, **kwargs)
                # The reference restores GeoPandas' actual eager drawing; all
                # plotting, measurements and file exports execute normally.
                context = nullcontext() if deferred else patch.object(engine, "_defer_map_redraws", lambda _canvas: nullcontext())
                with context, patch.object(engine, "OUT", target), \
                        patch.object(engine, "MAP_OUTPUT_DPI", 90), \
                        patch.object(engine, "osm_tile_background", background), \
                        patch.object(engine, "log", lambda *_args: None), \
                        patch.object(FigureCanvasAgg, "draw", counted_draw):
                    engine.make_map(cables, connections, stations, areas, routes, plan)
                with Image.open(target / "clustering_overzicht.png") as image:
                    outputs.append(np.asarray(image).copy())
                self.assertGreater((target / "clustering_overzicht.pdf").stat().st_size, 512)
                draw_counts.append(len(calls))
        np.testing.assert_array_equal(outputs[0], outputs[1])
        self.assertGreaterEqual(draw_counts[0] - draw_counts[1], 6)
        print(f"MAP_PIXELS_IDENTICAL: eager_draws={draw_counts[0]}, deferred_draws={draw_counts[1]}", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
