"""Actual solver regressions for distinct candidate sites and station keys."""

from pathlib import Path
import sys
import tempfile


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import geopandas as gpd
    from shapely.geometry import LineString, Point
    from ls_netontwerp_wizard.algorithms.laagspanning_clustering_lib import maak_clustering_engine as engine

    with tempfile.TemporaryDirectory(prefix="cluster_candidates_") as directory:
        root = Path(directory)
        points_path = root / "points.gpkg"
        cables_path = root / "cables.gpkg"
        stations_path = root / "stations.gpkg"
        gpd.GeoDataFrame({"Function": ["LS"]}, geometry=[
            LineString([(0., 0.), (10., 0.), (20., 0.)])], crs=engine.CRS_RD,
        ).to_file(cables_path, driver="GPKG")
        engine.POINTS_PATH = points_path
        engine.CABLES_PATH = cables_path
        engine.STATIONS_PATH = stations_path
        engine.CONNECTION_CABLES_PATH = engine.FLAT_CABINETS_PATH = None
        engine.STATION_ENCLOSURES_PATH = engine.DISTRIBUTION_CABINETS_PATH = None
        engine.PLANGEBIED_PATH = None
        engine.AUTO_NEW_STATIONS = True
        engine.AUTO_NODE_CABLES = True
        engine.CREATE_QGIS_PROJECT = False
        engine.CPU_THREADS = 1
        engine.make_map = lambda *_args: None
        engine.log = lambda *_args: None

        def run(name, load, label, kva, station_names=("S1",)):
            gpd.GeoDataFrame({"Ontwerpstroom": [load], "GebiedLabel": [label]},
                             geometry=[Point(10., 0.)], crs=engine.CRS_RD,
            ).to_file(points_path, driver="GPKG")
            gpd.GeoDataFrame({"Stationsnaa": list(station_names), "Status": [f"{kva}KVA"] * len(station_names)},
                             geometry=[Point(20. * index, 0.) for index in range(len(station_names))],
                             crs=engine.CRS_RD,
            ).to_file(stations_path, driver="GPKG")
            engine.OUT = root / name
            engine.main()
            return (
                gpd.read_file(engine.OUT / "clustering_ontwerp.gpkg", layer="aansluitingen_geclusterd"),
                gpd.read_file(engine.OUT / "clustering_ontwerp.gpkg", layer="stations_ontwerp"),
            )

        # v1.32.1 successfully ignored this redundant Trafo candidate. Direct
        # Voronoi subsequently tried to open it on the existing source node,
        # rejected the duplicate roots and failed during an unnecessary retry.
        connections, stations = run("legacy_candidate", 10., "Trafo 1", 630.)
        assert list(connections.Cluster) == ["S1"]
        assert list(stations.Cluster) == ["S1"]

        # There is exactly one unused safe site (20, 0). A pool of N_NEW + 4
        # alternatives is optional; both old label hints and an unlabeled input
        # must be allowed to solve with that one real site.
        for label, target in (("Trafo 1", .9), ("", .9), ("", .1)):
            engine.TARGET_UTILIZATION = target
            connections, stations = run("one_site_" + str(bool(label)) + str(target), 200., label, 100.)
            new = stations.loc[stations.Type == "Nieuw"]
            assert len(new) == 1 and new.geometry.iloc[0].equals(Point(20., 0.))
            assert list(connections.Cluster) == list(new.Cluster)
            assert stations.Cluster.is_unique
            assert (stations.Belast_A <= stations.Max_A + .1).all()
            assert float(stations.Max_route.max()) <= engine.MAX_ROUTE_M
        engine.TARGET_UTILIZATION = .9
        engine.AUTO_NEW_STATIONS = False
        engine.N_NEW = 2
        try:
            run("manual_count", 200., "", 100.)
        except RuntimeError as error:
            assert "vrije kabelknopen" in str(error), str(error)
        else:
            raise AssertionError("A manually fixed count was silently reduced")
        engine.AUTO_NEW_STATIONS = True

        # Duplicate/empty output keys otherwise create an apparently successful
        # design that the cluster editor cannot safely identify or recalculate.
        for names in (("S1", "S1"), ("S1", " S1 "), ("",), (None,)):
            try:
                run("invalid_names", 10., "", 630., names)
            except ValueError as error:
                assert "stationsnaam" in str(error).casefold() or "stationsnamen" in str(error).casefold(), str(error)
                assert not (engine.OUT / "clustering_ontwerp.gpkg").exists()
            else:
                raise AssertionError(f"Ambiguous station names accepted: {names}")
    print("CLUSTER_STATION_CANDIDATES_OK (legacy collision, one available site, capacity and routes, unique active names)", flush=True)


if __name__ == "__main__":
    main()
