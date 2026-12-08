
import requests
import time

OVERPASS_SERVERS = [
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

CAMPUS_LAT = 12.9916
CAMPUS_LON = 80.2337


def get_iitm_locations():

    query = f"""
    [out:json][timeout:60];
    (
      node["name"](around:1000,{CAMPUS_LAT},{CAMPUS_LON});
      way["name"](around:1000,{CAMPUS_LAT},{CAMPUS_LON});
    );
    out center tags;
    """

    for server in OVERPASS_SERVERS:

        try:
            print(f"\nTrying server: {server}")

            response = requests.post(
                server,
                data={"data": query},
                headers={"User-Agent": "CampusMateAI/1.0"},
                timeout=90
            )

            response.raise_for_status()
            data = response.json()

            locations = []

            for element in data.get("elements", []):

                tags = element.get("tags", {})
                name = tags.get("name")

                if not name:
                    continue

                latitude = element.get("lat")
                longitude = element.get("lon")

                if latitude is None or longitude is None:
                    center = element.get("center", {})
                    latitude = center.get("lat")
                    longitude = center.get("lon")

                if latitude is None or longitude is None:
                    continue

                locations.append({
                    "name": name,
                    "category": (
                        tags.get("amenity")
                        or tags.get("building")
                        or tags.get("office")
                        or "campus_place"
                    ),
                    "latitude": latitude,
                    "longitude": longitude
                })

            unique_locations = {
                (p["name"], p["latitude"], p["longitude"]): p
                for p in locations
            }

            return list(unique_locations.values())

        except (requests.RequestException, ValueError) as error:
            print(f"Server unavailable: {error}")
            time.sleep(2)

    return []


if __name__ == "__main__":

    places = get_iitm_locations()

    print("\n========== IIT MADRAS LOCATIONS ==========")

    for index, place in enumerate(places, start=1):
        print(
            f"{index}. {place['name']} | "
            f"{place['category']} | "
            f"{place['latitude']}, {place['longitude']}"
        )

    print("\nTotal locations retrieved:", len(places))