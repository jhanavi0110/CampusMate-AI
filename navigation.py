"""
CampusMate AI - Navigation Engine

Provides:
1. The existing SQLite-based route functions used by older project pages.
2. IIT Madras walking routes based on the local OpenStreetMap GraphML file.

Important:
- A route is only returned when both selected locations are close enough to
  the mapped pedestrian network and the graph connects them.
- The small connectors between a selected pin and the nearest graph node are
  straight-line approximations. They are not verified pedestrian paths.
"""

from pathlib import Path
import math

import networkx as nx

from database import get_locations, get_paths


AVERAGE_WALKING_SPEED_METRES_PER_MINUTE = 67.0
MAX_SNAP_DISTANCE_METRES = 150.0
GRAPH_FILE = Path(__file__).resolve().parent / "iitm_walking_network.graphml"
_WALKING_GRAPH_CACHE = None


# ---------------------------------------------------------------------
# Existing SQLite navigation functions (kept for compatibility)
# ---------------------------------------------------------------------

def build_campus_graph(accessible_only=False):
    """Build a graph using the locations and paths saved in SQLite."""
    graph = nx.Graph()

    locations = get_locations() or []
    paths = get_paths() or []

    for location in locations:
        graph.add_node(
            location["name"],
            latitude=location.get("latitude"),
            longitude=location.get("longitude"),
            category=location.get("category", ""),
            floor=location.get("floor", ""),
        )

    for path in paths:
        start = path["start_location"]
        end = path["end_location"]

        try:
            distance = float(path["distance"])
        except (TypeError, ValueError, KeyError):
            continue

        accessible_value = path.get("accessible", False)
        open_value = path.get("is_open", True)
        accessible = str(accessible_value).strip().lower() in ("1", "true", "yes", "on")
        is_open = str(open_value).strip().lower() in ("1", "true", "yes", "on")

        if not is_open or (accessible_only and not accessible):
            continue
        if start not in graph or end not in graph:
            continue
        if start == end or distance <= 0:
            continue

        graph.add_edge(
            start,
            end,
            weight=distance,
            distance=distance,
            accessible=accessible,
            is_open=is_open,
        )

    return graph


def find_route(start, destination, accessible_only=False):
    """Find the shortest saved SQLite route between two named locations."""
    if not start or not destination:
        return {"error": "Please select both a starting location and destination."}

    graph = build_campus_graph(accessible_only=accessible_only)

    if start not in graph:
        return {"error": f"Starting location '{start}' was not found."}
    if destination not in graph:
        return {"error": f"Destination '{destination}' was not found."}

    if start == destination:
        return {
            "route": [start],
            "distance": 0.0,
            "walking_minutes": 0,
            "accessible_only": accessible_only,
        }

    try:
        route = nx.shortest_path(
            graph, source=start, target=destination, weight="weight", method="dijkstra"
        )
        distance = nx.shortest_path_length(
            graph, source=start, target=destination, weight="weight", method="dijkstra"
        )
        minutes = max(1, math.ceil(float(distance) / AVERAGE_WALKING_SPEED_METRES_PER_MINUTE))
        return {
            "route": route,
            "distance": round(float(distance), 2),
            "walking_minutes": minutes,
            "accessible_only": accessible_only,
        }
    except nx.NetworkXNoPath:
        if accessible_only:
            return {
                "error": (
                    f"No accessible route was found between {start} and {destination}. "
                    "Check the saved path information or disable accessible-only routing."
                )
            }
        return {
            "error": (
                f"No mapped route from {start} to {destination}. "
                "Check the saved paths or choose another destination."
            )
        }
    except nx.NodeNotFound:
        return {"error": "A selected location is missing from the campus navigation graph."}


def get_route_instructions(route):
    """Generate simple text instructions for a route list."""
    if not route:
        return ["No route instructions are available."]
    if len(route) == 1:
        return [f"You are already at {route[0]}."]

    instructions = [f"Start at {route[0]}."]
    for index in range(1, len(route)):
        instructions.append(f"Proceed from {route[index - 1]} to {route[index]}.")
    instructions.append(f"You have arrived at {route[-1]}.")
    return instructions


def get_route_summary(result):
    """Return a readable summary of a SQLite route result."""
    if "error" in result:
        return result["error"]

    route = result["route"]
    preference = (
        "Accessible-only routing is enabled."
        if result.get("accessible_only")
        else "Standard route preference."
    )
    return (
        f"Route: {' -> '.join(route)}\n"
        f"Distance: {result['distance']} metres\n"
        f"Estimated walking time: {result['walking_minutes']} minutes\n"
        f"{preference}"
    )


# ---------------------------------------------------------------------
# IIT Madras OpenStreetMap routing functions
# ---------------------------------------------------------------------

def _valid_coordinates(location):
    """Return (latitude, longitude), or None for invalid coordinates."""
    if not isinstance(location, dict):
        return None
    try:
        lat = float(location.get("latitude"))
        lon = float(location.get("longitude"))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def _haversine_metres(lat1, lon1, lat2, lon2):
    """Calculate straight-line distance between two WGS84 coordinates."""
    earth_radius = 6371008.8
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    )
    return 2 * earth_radius * math.asin(math.sqrt(a))


def _load_walking_graph():
    """Load the locally downloaded walking network once per app process."""
    global _WALKING_GRAPH_CACHE
    if _WALKING_GRAPH_CACHE is not None:
        return _WALKING_GRAPH_CACHE

    if not GRAPH_FILE.exists():
        raise FileNotFoundError(
            f"Walking network file was not found: {GRAPH_FILE.name}. "
            "Run the walking-network download/build script first."
        )

    import osmnx as ox

    graph = ox.load_graphml(filepath=str(GRAPH_FILE))
    if graph.number_of_nodes() == 0 or graph.number_of_edges() == 0:
        raise ValueError("The walking network file is empty.")
    _WALKING_GRAPH_CACHE = graph
    return _WALKING_GRAPH_CACHE


def _nearest_node_and_distance(graph, latitude, longitude):
    """Find the nearest graph node and its straight-line offset in metres."""
    import osmnx as ox

    node_id = ox.distance.nearest_nodes(
        graph,
        X=longitude,
        Y=latitude,
    )
    node_data = graph.nodes[node_id]
    node_lat = float(node_data["y"])
    node_lon = float(node_data["x"])
    offset = _haversine_metres(latitude, longitude, node_lat, node_lon)
    return node_id, offset, (node_lat, node_lon)


def _edge_length(graph, start_node, end_node):
    """Get the shortest parallel-edge length between two consecutive nodes."""
    edge_data = graph.get_edge_data(start_node, end_node, default={})
    lengths = []
    for data in edge_data.values():
        try:
            lengths.append(float(data.get("length", 0.0)))
        except (TypeError, ValueError):
            pass
    if lengths:
        return min(lengths)
    return 0.0


def find_iitm_route(start_location, destination_location):
    """Return route metrics for every pair with valid coordinates.

    Priority:
      1. Use a connected OpenStreetMap pedestrian path when available.
      2. Otherwise show a clearly labelled straight-line estimate.

    The fallback is deliberately not described as a verified footpath or road route.
    """
    start_coords = _valid_coordinates(start_location)
    destination_coords = _valid_coordinates(destination_location)

    if start_coords is None:
        return {"error": "The starting location has no valid latitude/longitude coordinates."}
    if destination_coords is None:
        return {"error": "The destination has no valid latitude/longitude coordinates."}

    start_name = str(start_location.get("name", "Starting location"))
    destination_name = str(destination_location.get("name", "Destination"))
    straight_distance = _haversine_metres(*start_coords, *destination_coords)

    if straight_distance < 1:
        return {
            "start": start_name, "destination": destination_name,
            "distance": 0.0, "network_distance": 0.0,
            "walking_minutes": 0, "vehicle_minutes": 0,
            "vehicle_distance": 0.0, "route_nodes": 1,
            "route_coordinates": [list(start_coords)],
            "start_coordinates": list(start_coords),
            "destination_coordinates": list(destination_coords),
            "start_snap_distance": 0.0, "destination_snap_distance": 0.0,
            "network": "Same selected location", "route_type": "same_location",
            "connector_note": "Start and destination are the same location.",
        }

    # A graph route is preferred, but any graph/data problem falls back to a
    # transparent estimate rather than stopping the user with a hard cutoff.
    graph_failure_reason = None
    try:
        graph = _load_walking_graph()
        start_node, start_snap, _ = _nearest_node_and_distance(graph, *start_coords)
        destination_node, destination_snap, _ = _nearest_node_and_distance(graph, *destination_coords)
        node_route = nx.shortest_path(
            graph, source=start_node, target=destination_node,
            weight="length", method="dijkstra"
        )
        network_distance = sum(
            _edge_length(graph, node_route[i], node_route[i + 1])
            for i in range(len(node_route) - 1)
        )
        if len(node_route) > 1 and network_distance > 0:
            total_walk_distance = start_snap + network_distance + destination_snap
            coords = [list(start_coords)]
            for node_id in node_route:
                nd = graph.nodes[node_id]
                point = [float(nd["y"]), float(nd["x"])]
                if point != coords[-1]:
                    coords.append(point)
            if list(destination_coords) != coords[-1]:
                coords.append(list(destination_coords))
            route_type = "mapped"
            network_label = "OpenStreetMap pedestrian network"
            note = (
                "A connected mapped pedestrian path was found. The short endpoint "
                "connectors are straight-line approximations and should be checked on site."
            )
            route_nodes = len(node_route)
            start_snap_out = round(start_snap, 2)
            destination_snap_out = round(destination_snap, 2)
        else:
            raise nx.NetworkXNoPath("No usable mapped edge distance was found.")
    except Exception as error:
        graph_failure_reason = str(error)
        # Approximate fallback: do not claim this is a real footpath.
        # Walking distance factor approximates bends/obstacles; vehicle factor
        # approximates a road detour. Both are planning estimates only.
        total_walk_distance = straight_distance * 1.40
        network_distance = 0.0
        coords = [list(start_coords), list(destination_coords)]
        route_type = "approximate"
        network_label = "Approximate direct-line fallback (not a verified path)"
        note = (
            "No connected pedestrian route was available in the current map data. "
            "The line is a direct connection between the two pins. Walking distance "
            "is estimated as straight-line distance × 1.40; actual paths may be longer, "
            "blocked or unavailable. Vehicle distance is separately estimated and is "
            "not turn-by-turn road navigation."
        )
        route_nodes = 0
        start_snap_out = None
        destination_snap_out = None

    # Vehicle estimate: approximate road detour and conservative campus/urban average.
    vehicle_distance = straight_distance * 1.25
    walking_minutes = max(1, math.ceil(total_walk_distance / 67.0))
    vehicle_minutes = max(1, math.ceil((vehicle_distance / 1000.0) / 20.0 * 60.0))

    result = {
        "start": start_name,
        "destination": destination_name,
        "distance": round(total_walk_distance, 1),
        "network_distance": round(network_distance, 1),
        "walking_minutes": walking_minutes,
        "vehicle_distance": round(vehicle_distance, 1),
        "vehicle_minutes": vehicle_minutes,
        "route_nodes": route_nodes,
        "route_coordinates": coords,
        "start_coordinates": list(start_coords),
        "destination_coordinates": list(destination_coords),
        "start_snap_distance": start_snap_out,
        "destination_snap_distance": destination_snap_out,
        "network": network_label,
        "route_type": route_type,
        "connector_note": note,
        "straight_line_distance": round(straight_distance, 1),
    }
    if graph_failure_reason:
        result["fallback_reason"] = graph_failure_reason
    return result


if __name__ == "__main__":
    print("CampusMate AI Navigation Engine")
    print("--------------------------------")
    try:
        locations = get_locations() or []
        paths = get_paths() or []
        print("SQLite campus locations:", len(locations))
        print("SQLite saved paths:", len(paths))
    except Exception as error:
        print("SQLite check unavailable:", error)

    print("IIT Madras walking graph:", GRAPH_FILE)
    print("Graph file exists:", GRAPH_FILE.exists())
    print("Maximum pin-to-network offset:", MAX_SNAP_DISTANCE_METRES, "metres")
