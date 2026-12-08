import json
from pathlib import Path

import folium
import streamlit as st
from streamlit_folium import st_folium


CAMPUS_LAT = 12.9916
CAMPUS_LON = 80.2337

DATA_FILE = Path(__file__).parent / "iitm_locations.json"


def load_iitm_locations():
    """Load saved OpenStreetMap locations."""

    if not DATA_FILE.exists():
        return []

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        return [
            item for item in data
            if item.get("name")
            and item.get("latitude") is not None
            and item.get("longitude") is not None
        ]

    except (json.JSONDecodeError, OSError):
        return []


def show_iitm_map():

    st.title("🌏 IIT Madras Interactive Map")

    st.write(
        "Explore mapped places around IIT Madras "
        "using OpenStreetMap data."
    )

    locations = load_iitm_locations()

    if not locations:
        st.error(
            "Location data not found. "
            "Check whether iitm_locations.json is in your project folder."
        )
        return

    # Search
    search = st.text_input(
        "🔍 Search for a building or place",
        placeholder="Example: Library, Computer Sciences..."
    )

    # Category filter
    categories = sorted({
        str(item.get("category", "Other"))
        for item in locations
    })

    selected_category = st.selectbox(
        "Filter by category",
        ["All Categories"] + categories
    )

    filtered = locations

    if search.strip():
        filtered = [
            item for item in filtered
            if search.lower() in item["name"].lower()
        ]

    if selected_category != "All Categories":
        filtered = [
            item for item in filtered
            if str(item.get("category", "Other"))
            == selected_category
        ]

    st.metric("Mapped places displayed", len(filtered))

    # Create map
    campus_map = folium.Map(
        location=[CAMPUS_LAT, CAMPUS_LON],
        zoom_start=16,
        tiles="OpenStreetMap",
        control_scale=True
    )

    # Add markers
    for item in filtered:

        name = str(item["name"])
        category = str(item.get("category", "Other"))

        latitude = float(item["latitude"])
        longitude = float(item["longitude"])

        popup_text = (
            f"<b>{name}</b><br>"
            f"Category: {category}<br>"
            f"Latitude: {latitude}<br>"
            f"Longitude: {longitude}"
        )

        folium.Marker(
            location=[latitude, longitude],
            tooltip=name,
            popup=folium.Popup(
                popup_text,
                max_width=300
            ),
            icon=folium.Icon(
                color="blue",
                icon="info-sign"
            )
        ).add_to(campus_map)

    # Display map
    st_folium(
        campus_map,
        width=None,
        height=600,
        key="iitm_interactive_map"
    )

    # Location list
    st.subheader("📍 Mapped Places")

    if filtered:

        for item in filtered[:50]:

            with st.expander(item["name"]):

                st.write(
                    "**Category:**",
                    item.get("category", "Other")
                )

                st.write(
                    "**Latitude:**",
                    item["latitude"]
                )

                st.write(
                    "**Longitude:**",
                    item["longitude"]
                )

    else:
        st.info("No matching places found.")

    st.caption(
        "Map data © OpenStreetMap contributors. "
        "Mapped places may include nearby neighbourhood locations. "
        "Building positions and walking routes have not been independently verified."
    )