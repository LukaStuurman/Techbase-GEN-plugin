"""Chosen station capacity must survive source copying and actual clustering."""

import os
from pathlib import Path
import sys
import tempfile


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from qgis.core import QgsApplication, QgsProcessingContext, QgsProcessingFeedback, QgsProject

    app = QgsApplication([], False)
    app.initQgis()
    import geopandas as gpd
    from shapely.geometry import LineString, Point
    from ls_netontwerp_wizard.algorithms.laagspanning_clustering_tool import (
        LaagspanningClusteringAlgorithm,
    )

    project = QgsProject.instance()
    project.clear()
    engine = LaagspanningClusteringAlgorithm._load_engine()
    # Existing designs still resolve descriptive Status from explicit KVA/Max_A
    # when no source capacity column has been selected by the caller.
    row = {"KVA": 100., "Max_A": 100. / .69, "Status": "100KVA (630KVA)"}
    assert engine.station_capacity_kva(row) == 100.
    engine.STATION_CAPACITY_FIELD = "Status"
    assert engine.station_capacity_kva(row) == 630.
    assert engine.station_capacity_kva({"KVA": 630., "Max_A": 913., "Status": "150KVA"}) == 150.
    assert engine.station_capacity_kva(row, 250.) == 250.
    for invalid in (None, "", "Bestaand", "0", "-150"):
        try:
            engine.station_capacity_kva({**row, "Status": invalid})
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid chosen capacity silently fell back to stale metadata")
    pinned = engine.include_pinned_stations(
        gpd.GeoDataFrame({"Stationsnaa": ["S1"], "KVA": [100.], "Status": ["100KVA"]},
                         geometry=[Point(0., 0.)], crs="EPSG:28992"),
        [{"name": "N-01", "kva": 400., "x": 10., "y": 0.}],
    )
    assert engine.station_capacity_kva(pinned.iloc[1]) == 400.
    engine.STATION_CAPACITY_FIELD = None
    assert abs(engine.station_capacity_kva({"Max_A": 217., "Status": "Bestaand"}) - 217. * .69) < 1e-9

    # Use a workspace directory: Processing deliberately redirects OS-temp
    # output locations, so /tmp would not exercise the requested result path.
    parent = Path(__file__).resolve().parent.parent.parent
    with tempfile.TemporaryDirectory(prefix="ls_capacity_", dir=parent) as directory:
        root = Path(directory)
        crs = "EPSG:28992"
        points = root / "points.gpkg"
        cables = root / "cables.gpkg"
        stations = root / "stations.gpkg"
        gpd.GeoDataFrame(
            {"Ontwerpstroom": [100., 100.], "GebiedLabel": ["", ""]},
            geometry=[Point(10., 0.), Point(20., 0.)], crs=crs,
        ).to_file(points, driver="GPKG")
        gpd.GeoDataFrame(
            {"Function": ["LS"]},
            geometry=[LineString([(0., 0.), (10., 0.), (20., 0.)])], crs=crs,
        ).to_file(cables, driver="GPKG")
        gpd.GeoDataFrame(
            {"Station": ["S1"], "KVA": [100.], "Max_A": [100. / .69],
             "trafo_power": [630.], "Status": ["100KVA (630KVA)"]},
            geometry=[Point(0., 0.)], crs=crs,
        ).to_file(stations, driver="GPKG")
        algorithm = LaagspanningClusteringAlgorithm()
        algorithm.initAlgorithm()
        parameters = {
            "AANSLUITINGEN": str(points), "KABELS": str(cables),
            "STATIONS": str(stations), "ONTWERPSTROOM_VELD": "Ontwerpstroom",
            "STATION_NAAM_VELD": "Station", "STATION_CAPACITEIT_VELD": "trafo_power",
            "AUTOMATISCH_AANTAL": False, "AANTAL_NIEUWE": 0,
            "NIEUW_KVA": 630., "VOORKEUR_BENUTTING": 80., "MAX_ROUTE_M": 850.,
            "REKEN_THREADS": 1, "SLEUVEN_NODEN": True, "UITVOERMAP": str(root / "result"),
        }
        # Exercise real source canonicalization and the real solver; rendering
        # is unrelated to this capacity regression and has separate native tests.
        engine = algorithm._load_engine()
        engine.make_map = lambda *_args: None
        algorithm._load_engine = lambda: engine
        def skip_presentation(*_args):
            raise RuntimeError("Presentation excluded from capacity regression")
        algorithm._create_qgis_project_with_retries = skip_presentation
        result = algorithm.processAlgorithm(parameters, QgsProcessingContext(), QgsProcessingFeedback())
        calculated = gpd.read_file(result["GEOPACKAGE"], layer="stations_ontwerp")
        connections = gpd.read_file(result["GEOPACKAGE"], layer="aansluitingen_geclusterd")
        assert engine.STATION_CAPACITY_FIELD == "Status"
        assert len(calculated) == 1 and calculated.KVA.tolist() == [630.]
        assert abs(float(calculated.Belast_A.iloc[0]) - 200.) < 1e-6
        assert len(connections) == 2 and set(connections.Cluster) == {"S1"}
        assert float(calculated.Max_route.iloc[0]) <= 850.
        assert not result["PRESENTATION_COMPLETE"]
    project.clear()
    print("STATION_CAPACITY_SELECTION_OK (chosen column, override, invalid values, existing-design fallback, native clustering)", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
