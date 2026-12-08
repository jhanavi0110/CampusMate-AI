"""
CampusMate AI - Walking Network Rebuilder

Downloads an updated OpenStreetMap walking network
around all locations in iitm_locations.json.

Creates a backup before replacing the old graph.
"""

import json
import shutil
import sys
from pathlib import Path

import osmnx as ox
from shapely.geometry import Point
from shapely.ops import unary_union


# --------------------------------------------------
# PROJECT FILES
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

LOCATIONS_FILE = BASE_DIR / "iitm_locations.json"

OUTPUT_FILE = BASE_DIR / "iitm_walking_network.graphml"

BACKUP_FILE = BASE_DIR / "iitm_walking_network_backup.graphml"

BUFFER_METERS = 700


# --------------------------------------------------
# LOAD CAMPUS LOCATIONS
# --------------------------------------------------

def load_locations():

    print("\n[1/5] Loading campus locations...")

    if not LOCATIONS_FILE.exists():
        raise FileNotFoundError(
            f"Location file not found: {LOCATIONS_FILE}"
        )

    with open(LOCATIONS_FILE, "r", encoding="utf-8") as file:
        locations = json.load(file)

    valid_locations = []

    for item in locations:

        try:
            latitude = float(item["latitude"])
            longitude = float(item["longitude"])

            if not (-90 <= latitude <= 90):
                continue

            if not (-180 <= longitude <= 180):
                continue

            valid_locations.append({
                "name": item.get("name", "Unknown"),
                "latitude": latitude,
                "longitude": longitude
            })

        except (KeyError, TypeError, ValueError):
            continue

    if not valid_locations:
        raise ValueError("No valid campus locations found.")

    print(f"Successfully loaded {len(valid_locations)} locations.")

    return valid_locations


# --------------------------------------------------
# CREATE DOWNLOAD AREA
# --------------------------------------------------

def create_download_area(locations):

    print("\n[2/5] Preparing walking-network coverage...")

    points = [
        Point(item["longitude"], item["latitude"])
        for item in locations
    ]

    # Project coordinates into metres.
    projected_points, projection = ox.projection.project_geometry(
        unary_union(points),
        crs="EPSG:4326"
    )

    # Create a buffer around every campus location.
    buffered_area = projected_points.buffer(BUFFER_METERS)

    # Merge overlapping areas.
    merged_area = unary_union(buffered_area)

    # Convert the download area back to latitude/longitude.
    download_polygon, _ = ox.projection.project_geometry(
        merged_area,
        crs=projection,
        to_crs="EPSG:4326"
    )

    print(f"Coverage buffer: {BUFFER_METERS} metres.")

    return download_polygon


# --------------------------------------------------
# DOWNLOAD WALKING NETWORK
# --------------------------------------------------

def download_network(polygon):

    print("\n[3/5] Downloading walking network from OpenStreetMap...")
    print("This may take several minutes. Please wait.")

    graph = ox.graph_from_polygon(
        polygon,
        network_type="walk",
        simplify=True,
        retain_all=True,
        truncate_by_edge=True
    )

    if graph.number_of_nodes() == 0:
        raise RuntimeError("No walking-network nodes were downloaded.")

    graph = ox.add_edge_lengths(graph)

    print("\nWalking network downloaded successfully!")

    print("Nodes:", graph.number_of_nodes())
    print("Edges:", graph.number_of_edges())

    return graph


# --------------------------------------------------
# CHECK LOCATION COVERAGE
# --------------------------------------------------

def check_coverage(graph, locations):

    print("\n[4/5] Checking location coverage...")

    nearest_distances = []

    for location in locations:

        node = ox.distance.nearest_nodes(
            graph,
            X=location["longitude"],
            Y=location["latitude"]
        )

        node_data = graph.nodes[node]

        distance = ox.distance.euclidean(
            location["latitude"],
            location["longitude"],
            node_data["y"],
            node_data["x"]
        )

        nearest_distances.append(
            (location["name"], distance)
        )

    connected = sum(
        1 for _, distance in nearest_distances
        if distance <= 150
    )

    print(f"\nTotal locations: {len(locations)}")
    print(f"Within 150 metres of a walking path: {connected}")
    print(f"Further than 150 metres: {len(locations) - connected}")

    print("\nLocations needing attention:")

    for name, distance in sorted(
        nearest_distances,
        key=lambda item: item[1],
        reverse=True
    )[:15]:

        print(f"{name}: {distance:.1f} metres")

    return nearest_distances


# --------------------------------------------------
# SAVE NETWORK
# --------------------------------------------------

def save_network(graph):

    print("\n[5/5] Saving the new walking network...")

    if OUTPUT_FILE.exists():

        print("Creating backup of existing walking network...")

        shutil.copy2(OUTPUT_FILE, BACKUP_FILE)

        print(f"Backup saved: {BACKUP_FILE.name}")

    ox.save_graphml(
        graph,
        filepath=OUTPUT_FILE
    )

    print("\n====================================")
    print("WALKING NETWORK REBUILD COMPLETED")
    print("====================================")

    print(f"New network: {OUTPUT_FILE}")
    print(f"Nodes: {graph.number_of_nodes()}")
    print(f"Edges: {graph.number_of_edges()}")


# --------------------------------------------------
# MAIN PROGRAM
# --------------------------------------------------

def main():

    print("\n====================================")
    print(" CAMPUSMATE AI WALKING NETWORK")
    print("====================================")

    try:

        ox.settings.use_cache = True
        ox.settings.log_console = True
        ox.settings.timeout = 180

        locations = load_locations()

        polygon = create_download_area(locations)

        graph = download_network(polygon)

        check_coverage(graph, locations)

        save_network(graph)

    except Exception as error:

        print("\nERROR OCCURRED:")
        print(str(error))

        print("\nThe existing walking network has not been")
        print("intentionally deleted by this script.")

        sys.exit(1)


if __name__ == "__main__":
    main()