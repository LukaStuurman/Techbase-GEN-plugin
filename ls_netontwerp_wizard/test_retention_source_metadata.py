"""Unrelated source records must not break a proven original feeder."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import geopandas as gpd
from shapely.geometry import LineString, Point

from ls_netontwerp_wizard.existing_locked_clustering import prepare_retention


def test():
    points = gpd.GeoDataFrame({
        "Station": ["S"], "Kabel Subgroep": ["K01-00"],
        "Master Asset ID": ["consumer"],
        "Ontwerpstroom": [10.], "Opwek ontwerpstroom": [0.],
        "Ontwerpstroom kabel": [10.], "Kabel opwek ontwerpstroom": [0.],
    }, geometry=[Point(80, 0)], crs=28992)
    stations = gpd.GeoDataFrame({
        "Stationsnaa": ["S"], "Max_A": [200.],
    }, geometry=[Point(0, 0)], crs=28992)
    cables = gpd.GeoDataFrame({
        "Kabel Subgroep": ["K01-00", "X|Y", "K01-00;OTHER", ""],
        "Type": ["150AL"] * 4,
        "master_asset_id": ["proven-main", "unrelated", "ambiguous", "uncoded"],
    }, geometry=[
        LineString([(0, 0), (100, 0)]),
        LineString([(50, -10), (50, 10)]),
        LineString([(0, 0), (100, 0)]),
        LineString([(20, -10), (20, 10)]),
    ], crs=28992)
    result = prepare_retention(points, stations, cables, 850.)
    assert result["retained_by_index"] == {0: "S"}, result
    assert result["edge_source_assets"]
    assert all(ids == ("proven-main",) for ids in result["edge_source_assets"].values()), result
    assert result["retention"]["stations"]["S"]["belasting_a"] == 10.

    # Discarding unrelated records must not guess the missing required
    # conductor or accept an ambiguous source as proof of the old route.
    try:
        prepare_retention(points, stations, cables.iloc[1:].copy(), 850.)
    except ValueError:
        pass
    else:
        raise AssertionError("Unproven original feeder accepted")
    print("RETENTION_SOURCE_METADATA_OK (unrelated records skipped, exact asset retained, missing route rejected)")


if __name__ == "__main__":
    test()
