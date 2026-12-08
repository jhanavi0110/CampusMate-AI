import streamlit as st
import streamlit.components.v1 as components
import folium

st.set_page_config(
    page_title="CampusMate AI - Real Campus Map",
    page_icon="🗺️",
    layout="wide"
)

st.title("🗺️ CampusMate AI")
st.subheader("IIT Madras - Real Campus Map")

latitude = 12.9916
longitude = 80.2337

campus_map = folium.Map(
    location=[latitude, longitude],
    zoom_start=16,
    tiles="OpenStreetMap"
)

folium.Marker(
    [latitude, longitude],
    popup="IIT Madras",
    tooltip="IIT Madras",
    icon=folium.Icon(
        color="blue",
        icon="university",
        prefix="fa"
    )
).add_to(campus_map)

map_html = campus_map.get_root().render()

components.html(
    map_html,
    height=650,
    scrolling=False
)

st.caption(
    "Map data © OpenStreetMap contributors. "
    "This is a geographical demonstration map."
)