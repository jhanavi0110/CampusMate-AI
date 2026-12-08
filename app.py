import io
import html
import zipfile
import json
import os

import folium
import pandas as pd
import qrcode
import streamlit as st

from streamlit_folium import st_folium

from iitm_map import show_iitm_map, load_iitm_locations

from database import (
    get_locations,
    get_events,
    initialize_app_database,
    add_event,
    delete_event,
    list_admins,
)

from campus_assistant import generate_campus_response

from navigation import (
    find_route,
    get_route_instructions,
    find_iitm_route,
)

from auth import (
    is_admin_logged_in,
    show_admin_login,
    logout_admin,
    show_admin_approvals,
    current_admin_email,
)


def format_distance(distance_metres):
    """Format distances below 1 km in metres and distances >= 1 km in km."""
    try:
        value = float(distance_metres)
    except (TypeError, ValueError):
        return "—"

    if value >= 1000:
        return f"{value / 1000:.2f} km"
    return f"{value:.0f} m"


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="CampusMate AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# SESSION STATE INITIALIZATION
# ============================================================

if "iitm_route_result" not in st.session_state:
    st.session_state.iitm_route_result = None

if "iitm_route_error" not in st.session_state:
    st.session_state.iitm_route_error = None

if "iitm_route_selection" not in st.session_state:
    st.session_state.iitm_route_selection = None


# ============================================================
# CUSTOM CSS
# ============================================================

st.markdown(
    """
    <style>
    .stApp {
        background-color: #f5f7fb;
    }

    [data-testid="stSidebar"] {
        background-color: #172554;
    }

    [data-testid="stSidebar"] * {
        color: white;
    }

    h1, h2, h3 {
        color: #172554;
    }

    .hero {
        padding: 35px;
        border-radius: 20px;
        background: linear-gradient(120deg, #581c36, #7c2d50, #312e81);
        color: white;
        margin-bottom: 30px;
    }

    .hero h1 {
        color: white !important;
        font-size: 36px;
        margin-bottom: 12px;
    }

    .hero p {
        color: white !important;
        font-size: 18px;
    }

    .hero-line {
        width: 100px;
        height: 5px;
        background: #facc15;
        border-radius: 10px;
        margin-top: 20px;
    }

    .quick-card {
        padding: 22px;
        border-radius: 18px;
        min-height: 205px;
        margin-bottom: 12px;
        border: 1px solid #e5e7eb;
    }

    .quick-card h2 {
        font-size: 30px;
        margin-bottom: 12px;
    }

    .quick-card h3 {
        color: #172554 !important;
        font-size: 19px;
    }

    .quick-card p {
        color: #334155 !important;
        font-size: 14px;
    }

    .map-card {
        background: linear-gradient(135deg, #dbeafe, #bfdbfe);
    }

    .route-card {
        background: linear-gradient(135deg, #ede9fe, #ddd6fe);
    }

    .qr-card {
        background: linear-gradient(135deg, #dcfce7, #bbf7d0);
    }

    .directory-card {
        background: linear-gradient(135deg, #fef3c7, #fde68a);
    }

    .info-card {
        background: white;
        padding: 22px;
        border-radius: 18px;
        border: 1px solid #e5e7eb;
        margin-bottom: 15px;
        min-height: 240px;
    }

    .assistant-card {
        background: linear-gradient(135deg, #4c1d95, #7c3aed);
        color: white;
        padding: 24px;
        border-radius: 18px;
        min-height: 240px;
    }

    .assistant-card h3,
    .assistant-card p {
        color: white !important;
    }

    .event-card {
        background: white;
        border-radius: 13px;
        padding: 15px;
        border: 1px solid #e5e7eb;
        margin-bottom: 12px;
    }

    .event-card h4 {
        color: #172554;
        font-size: 16px;
    }

    .event-card p {
        color: #475569;
        font-size: 13px;
        margin-bottom: 4px;
    }

    .stButton > button {
        border-radius: 10px;
        font-weight: 600;
        min-height: 42px;
    }

    [data-testid="stMetric"] {
        background: white;
        padding: 16px;
        border-radius: 14px;
        border: 1px solid #e5e7eb;
    }

    footer {
        visibility: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# HTML HELPER
# ============================================================

def render_html(content):

    clean_content = "\n".join(
        line.lstrip()
        for line in content.splitlines()
    ).strip()

    st.markdown(
        clean_content,
        unsafe_allow_html=True,
    )


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

initialize_app_database()


# ============================================================
# PAGE NAMES
# ============================================================

DASHBOARD = "🏠 Dashboard"
MAP_PAGE = "🌏 IIT Madras Real Map"
QR_PAGE = "📱 QR Navigation"
EVENTS_PAGE = "📅 Campus Events"
DIRECTORY_PAGE = "🏢 Campus Directory"
ASSISTANT_PAGE = "🤖 Campus Assistant"
ADMIN_PAGE = "⚙️ Admin Dashboard"
LOGIN_PAGE = "🔐 Admin Login"


# ============================================================
# NAVIGATION CALLBACK
# ============================================================

def go_to_page(page_name):
    st.session_state["main_navigation"] = page_name


def navigate_to_directory_route(destination_index):
    """Select a directory destination and show route planning in the directory."""
    st.session_state["directory_route_destination"] = destination_index
    st.session_state.iitm_route_result = None
    st.session_state.iitm_route_error = None
    st.session_state.iitm_route_selection = None


# ============================================================
# LOAD SQLITE LOCATIONS
# ============================================================

def load_locations():

    try:
        result = get_locations()

        if result is None:
            return []

        if isinstance(result, pd.DataFrame):
            return result.to_dict("records")

        return list(result)

    except Exception as error:
        st.error(f"Could not load locations: {error}")
        return []


# ============================================================
# LOAD IIT MADRAS LOCATIONS
# ============================================================

def load_campus_locations():

    try:
        result = load_iitm_locations()

        if result is None:
            return []

        return list(result)

    except Exception as error:
        st.error(f"Could not load IIT Madras locations: {error}")
        return []


# ============================================================
# LOAD EVENTS
# ============================================================

def load_events():

    try:
        result = get_events()

        if result is None:
            return []

        if isinstance(result, pd.DataFrame):
            return result.to_dict("records")

        return list(result)

    except Exception:
        return []


# ============================================================
# LOAD APPLICATION DATA
# ============================================================

locations = load_locations()
iitm_locations = load_campus_locations()
events = load_events()


# ============================================================
# LOCATION DICTIONARY
# ============================================================

def location_dictionary(location_items):

    return {
        item["name"]: item
        for item in location_items
    }


# ============================================================
# EXISTING SQLITE ROUTE MAP
# ============================================================

def make_route_map(route, location_items):

    lookup = location_dictionary(location_items)
    coordinates = []

    for name in route:

        item = lookup.get(name)

        if not item:
            continue

        latitude = item.get("latitude")
        longitude = item.get("longitude")

        if latitude is None or longitude is None:
            continue

        coordinates.append([
            float(latitude),
            float(longitude),
        ])

    if not coordinates:
        return None

    route_map = folium.Map(
        location=coordinates[0],
        zoom_start=17,
        control_scale=True,
    )

    if len(coordinates) > 1:

        folium.PolyLine(
            coordinates,
            color="#2563eb",
            weight=6,
            opacity=0.85,
            tooltip="Demonstration route",
        ).add_to(route_map)

    for index, coordinate in enumerate(coordinates):

        if index == 0:
            marker_color = "green"
        elif index == len(coordinates) - 1:
            marker_color = "red"
        else:
            marker_color = "blue"

        folium.Marker(
            coordinate,
            tooltip=str(route[index]),
            popup=html.escape(str(route[index])),
            icon=folium.Icon(
                color=marker_color,
                icon="map-marker",
            ),
        ).add_to(route_map)

    return route_map


# ============================================================
# IIT MADRAS REAL WALKING ROUTE MAP
# ============================================================

def make_iitm_route_map(result):

    route_coordinates = result.get(
        "route_coordinates",
        [],
    )

    start_coordinates = result.get("start_coordinates")
    destination_coordinates = result.get("destination_coordinates")

    if not route_coordinates:
        return None

    if not start_coordinates or not destination_coordinates:
        return None

    route_map = folium.Map(
        location=start_coordinates,
        zoom_start=16,
        control_scale=True,
    )

    is_mapped_route = result.get("route_type") == "mapped"
    folium.PolyLine(
        route_coordinates,
        color="#2563eb" if is_mapped_route else "#d97706",
        weight=7,
        opacity=0.9,
        dash_array=None if is_mapped_route else "10, 8",
        tooltip=("Mapped pedestrian route" if is_mapped_route else "Approximate direct-line connection — not a verified path"),
    ).add_to(route_map)

    folium.Marker(
        start_coordinates,
        tooltip="Starting Location",
        popup=html.escape(str(result.get("start", "Start"))),
        icon=folium.Icon(
            color="green",
            icon="play",
        ),
    ).add_to(route_map)

    folium.Marker(
        destination_coordinates,
        tooltip="Destination",
        popup=html.escape(str(result.get("destination", "Destination"))),
        icon=folium.Icon(
            color="red",
            icon="flag",
        ),
    ).add_to(route_map)

    folium_map_bounds = [
        start_coordinates,
        destination_coordinates,
    ]

    folium_map_bounds.extend(route_coordinates)

    route_map.fit_bounds(
        folium_map_bounds,
        padding=(35, 35),
    )

    return route_map


# ============================================================
# IIT MADRAS LOCATION LABEL
# ============================================================

def iitm_location_label(index):

    item = iitm_locations[index]

    name = item.get("name", "Unnamed location")

    latitude = float(item["latitude"])
    longitude = float(item["longitude"])

    return (
        f"{name} "
        f"({latitude:.5f}, {longitude:.5f})"
    )


# ============================================================
# SMART QR DIRECTORY HELPERS
# ============================================================

QR_LOCATION_GROUPS = [
    "🎓 Academic & Departments",
    "🔬 Research & Laboratories",
    "🏠 Hostels & Accommodation",
    "🚪 Gates & Entrances",
    "🍔 Food & Cafes",
    "🏥 Healthcare",
    "🏦 Banks & ATMs",
    "🏟️ Sports & Recreation",
    "🛍️ Shops & Services",
    "📍 Other Places",
]


def classify_iitm_location(location):
    """Place a dataset record into a user-friendly QR directory group."""
    name = str(location.get("name", "")).lower()
    category = str(location.get("category", "")).lower()
    text = f"{name} {category}"

    rules = [
        ("🚪 Gates & Entrances", [
            "gate", "entrance", "entry", "exit",
        ]),
        ("🏠 Hostels & Accommodation", [
            "hostel", "ganga", "jamuna", "mandakini", "alakananda",
            "saraswathi", "krishna", "cauvery", "godavari", "tungabhadra",
            "accommodation", "residence", "quarters",
        ]),
        ("🏥 Healthcare", [
            "hospital", "health", "medical", "clinic", "pharmacy",
            "dispensary", "doctor",
        ]),
        ("🏦 Banks & ATMs", [
            "bank", "atm", "cash machine",
        ]),
        ("🏟️ Sports & Recreation", [
            "stadium", "sports", "sport", "ground", "gym", "gymnasium",
            "swimming", "pool", "tennis", "football", "cricket",
            "basketball", "badminton", "playground", "recreation",
            "open air theatre", "oat",
        ]),
        ("🍔 Food & Cafes", [
            "restaurant", "food", "canteen", "cafe", "cafeteria",
            "mess", "dining", "coffee", "bakery", "eatery",
        ]),
        ("🔬 Research & Laboratories", [
            "research", "laboratory", "laboratories", " lab", "lab ",
            "centre for", "center for", "incubation",
        ]),
        ("🛍️ Shops & Services", [
            "shop", "store", "market", "shopping", "salon",
            "laundry", "post office", "printing", "service",
            "bookstore", "book shop",
        ]),
        ("🎓 Academic & Departments", [
            "department", "school of", "faculty", "academic",
            "classroom", "lecture", "computer science", "engineering",
            "library", "auditorium", "institute", "university",
            "administration", "office", "academic block",
        ]),
    ]

    for group, keywords in rules:
        if any(keyword in text for keyword in keywords):
            return group

    # Use meaningful source categories only when they clearly identify a group.
    if any(word in category for word in ["academic", "university", "education", "school"]):
        return "🎓 Academic & Departments"
    if any(word in category for word in ["hostel", "dormitory", "residential"]):
        return "🏠 Hostels & Accommodation"
    if any(word in category for word in ["restaurant", "cafe", "food"]):
        return "🍔 Food & Cafes"
    if any(word in category for word in ["hospital", "clinic", "health"]):
        return "🏥 Healthcare"
    if any(word in category for word in ["bank", "atm"]):
        return "🏦 Banks & ATMs"
    if any(word in category for word in ["sport", "recreation"]):
        return "🏟️ Sports & Recreation"

    return "📍 Other Places"


def get_google_maps_url(location):
    """Return a direct Google Maps URL using this record's coordinates."""
    latitude = location.get("latitude")
    longitude = location.get("longitude")

    if latitude is None or longitude is None:
        return None

    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        return None

    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None

    return (
        "https://www.google.com/maps/search/?api=1"
        f"&query={latitude:.7f}%2C{longitude:.7f}"
    )


def _qr_compact_text(value, limit):
    """Normalize a field and keep QR payload text short enough to scan."""
    value = " ".join(str(value or "").replace("\n", " ").split())
    if len(value) > limit:
        value = value[: limit - 3].rsplit(" ", 1)[0] + "..."
    return value


def build_qr_information_text(location, index, all_locations):
    """Build a compact, plain-text payload stored directly in the QR code.

    Keep this deliberately short: very large QR payloads become dense and are
    difficult for ordinary phone cameras to focus on and decode.
    """
    name = _qr_compact_text(location.get("name", "Campus location"), 42)
    saved = read_json_file(SMART_QR_DETAILS_FILE, {}).get(
        smart_qr_location_key(index, location), {}
    )
    defaults = build_default_place_information(location)
    details = {
        field: _qr_compact_text(saved.get(field) or defaults.get(field, ""), 58)
        for field in ("about", "facilities", "hours", "rules", "facts", "emergency")
    }

    category = _qr_compact_text(classify_iitm_location(location), 35)
    dataset_category = _qr_compact_text(location.get("category", "Not specified"), 25)
    lines = [
        "CAMPUSMATE AI - IIT MADRAS",
        f"PLACE: {name}",
        f"CATEGORY: {category}",
        f"DATASET: {dataset_category}",
    ]
    if valid_coordinates(location):
        lines.append(
            f"COORDINATES: {float(location['latitude']):.5f}, {float(location['longitude']):.5f}"
        )

    labels = [
        ("ABOUT", "about"),
        ("FACILITIES", "facilities"),
        ("HOURS", "hours"),
        ("RULES", "rules"),
        ("DID YOU KNOW", "facts"),
        ("EMERGENCY", "emergency"),
    ]
    for label, field in labels:
        lines.append(f"{label}: {details[field]}")

    # Include only the two nearest records to keep the QR reasonably small.
    nearby = []
    if valid_coordinates(location):
        from math import radians, sin, cos, asin, sqrt
        lat1, lon1 = map(radians, (float(location["latitude"]), float(location["longitude"])))
        for other_index, other in enumerate(all_locations or []):
            if other_index == index or not valid_coordinates(other):
                continue
            lat2, lon2 = map(radians, (float(other["latitude"]), float(other["longitude"])))
            dlat, dlon = lat2 - lat1, lon2 - lon1
            a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
            distance = 6371000 * 2 * asin(sqrt(a))
            nearby.append((distance, _qr_compact_text(other.get("name", "Place"), 28)))

    lines.append("NEARBY (approx. straight-line):")
    for distance, nearby_name in sorted(nearby)[:2]:
        lines.append(f"- {nearby_name} ({format_distance(distance)})")
    if not nearby:
        lines.append("- No nearby mapped records")

    lines.append("Note: Check campus notices for confirmed facilities and timings. Emergency in India: 112.")
    return "\n".join(lines)


def get_campusmate_base_url():
    """Public deployed Streamlit URL; deliberately never falls back to localhost."""
    try:
        value = st.secrets.get("CAMPUSMATE_BASE_URL", "")
    except Exception:
        value = ""
    return str(value or os.getenv("CAMPUSMATE_BASE_URL", "")).strip().rstrip("/")


def create_qr_code(location, all_locations=None, base_url=None):
    """Create a QR that opens the matching CampusMate location webpage."""
    index = int(location.get("_campusmate_index", 0))
    base_url = (base_url or get_campusmate_base_url()).rstrip("/")
    if not base_url.startswith(("https://", "http://")):
        raise ValueError("Set CAMPUSMATE_BASE_URL to your deployed public app URL before creating QR codes.")
    payload = f"{base_url}/?place={index}"
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
                       box_size=12, border=5)
    qr.add_data(payload)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue(), payload


def safe_qr_filename(location, index):
    """Make a safe, unique filename even when location names repeat."""
    name = str(location.get("name", "location")).strip().lower()
    safe_name = "".join(
        character if character.isalnum() else "_"
        for character in name
    ).strip("_")
    safe_name = safe_name[:65] or "location"
    return f"{index + 1:03d}_{safe_name}_qr.png"


def create_all_qr_zip(location_items):
    output = io.BytesIO()
    created_count = skipped_count = 0
    with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for index, item in enumerate(location_items):
            try:
                record = dict(item)
                record["_campusmate_index"] = index
                qr_bytes, _ = create_qr_code(record, location_items)
                archive.writestr(safe_qr_filename(record, index), qr_bytes)
                created_count += 1
            except Exception as error:
                skipped_count += 1
                archive.writestr(f"errors/location_{index + 1:03d}.txt", str(error))
        archive.writestr("README.txt", "CampusMate AI — IIT Madras\nEach QR opens the matching location information page in your deployed CampusMate app.\n")
    output.seek(0)
    return output.getvalue(), created_count, skipped_count


SMART_QR_DETAILS_FILE = "smart_qr_details.json"
SMART_QR_FEEDBACK_FILE = "smart_qr_feedback.json"


def read_json_file(path, default):
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, type(default)) else default
    except (OSError, json.JSONDecodeError):
        return default


def write_json_file(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def smart_qr_location_key(index, location):
    return f"{index}|{location.get('name', 'Unknown')}|{location.get('latitude', '')}|{location.get('longitude', '')}"


def valid_coordinates(location):
    try:
        lat, lon = float(location.get("latitude")), float(location.get("longitude"))
        return -90 <= lat <= 90 and -180 <= lon <= 180
    except (TypeError, ValueError):
        return False


def build_default_place_information(location):
    """Create useful, category-aware guidance for every dataset location.

    These are practical general descriptions, not claims that unverified
    facilities or opening hours exist at a particular building.
    """
    name = str(location.get("name", "Campus location")).strip()
    group = classify_iitm_location(location)
    dataset_category = str(location.get("category", "campus place")).replace("_", " ").strip()
    description = location.get("description") or location.get("details") or location.get("operator")

    profiles = {
        "🎓 Academic & Departments": {
            "about": f"{name} is listed in the IIT Madras campus location dataset under {dataset_category}. It is grouped as an academic or departmental place in CampusMate. Students and visitors can use this page to identify the place and plan their visit.",
            "facilities": "This type of place is generally used for academic, teaching, administrative or student-support activities. Depending on the specific building, it may contain classrooms, offices, meeting areas or learning facilities. The exact facilities available inside this building have not been independently verified.",
            "hours": "Access is generally linked to the department or office schedule. Classrooms and academic spaces may have different access times from administrative offices. Check the department notice board or ask the reception/security desk before visiting; hours may change during holidays and examinations.",
            "rules": "Maintain silence in teaching and study areas. Do not enter laboratories, staff rooms or restricted sections without permission. Carry your institute ID when required, follow posted instructions, keep the premises clean and respect ongoing classes and meetings.",
            "facts": f"CampusMate identifies {name} from the IIT Madras location dataset. Its coordinates and dataset classification are shown above, helping distinguish it from similarly named places.",
        },
        "🔬 Research & Laboratories": {
            "about": f"{name} is listed as a research or laboratory-related location in the IIT Madras dataset. Such spaces support research, experiments, project work or specialist academic activities. Entry may be restricted to authorised users.",
            "facilities": "Depending on the laboratory or centre, facilities may include research equipment, workstations, experiment areas and technical support. Equipment and services differ by facility; do not assume a particular instrument or service is available without checking with the centre.",
            "hours": "Access is usually controlled by the department, laboratory supervisor or authorised project schedule. There may be separate working hours for staff, students and visitors. Contact the concerned centre before visiting.",
            "rules": "Enter only with permission. Follow laboratory safety instructions, wear required protective equipment, do not touch or operate equipment without authorisation, and report spills, damage or unsafe conditions immediately. Food and drinks may be prohibited.",
            "facts": f"Research spaces such as {name} are part of the institute's academic and research environment. The exact research activities and facilities should be confirmed with the centre.",
        },
        "🏠 Hostels & Accommodation": {
            "about": f"{name} is listed as a hostel or residential location in the IIT Madras campus dataset. It is primarily a residential place; access to residential blocks and services may be limited to residents and authorised visitors.",
            "facilities": "Residential facilities may include rooms, common areas, washrooms and student support or recreation spaces. Dining, laundry, study rooms and other services depend on the specific hostel and its current arrangements. Confirm availability with the hostel office.",
            "hours": "Hostel entry timings and visitor rules are governed by current institute and hostel regulations. These can differ by hostel and may change during vacations or special periods. Residents should follow the latest hostel notices and warden instructions.",
            "rules": "Respect residents' privacy. Visitors should follow registration and permission procedures. Avoid disturbing others, keep common areas clean, follow quiet hours and comply with hostel security and entry regulations. Do not enter resident-only areas without permission.",
            "facts": f"{name} is classified by CampusMate as a residential location. Hostel-specific facilities, visitor permissions and timings should be confirmed with its hostel office.",
        },
        "🚪 Gates & Entrances": {
            "about": f"{name} is identified as a campus gate or entrance in the IIT Madras location dataset. It can help visitors identify an access point to or from the campus.",
            "facilities": "Gate facilities can include security personnel, access checking and visitor guidance. Available services vary by gate and operating conditions; not every gate provides visitor parking or public entry.",
            "hours": "Gate access may be controlled and can vary according to institute security arrangements. Visitors should use the gate directed by their host and check current entry requirements before travelling.",
            "rules": "Cooperate with security staff, carry valid identification, follow vehicle and pedestrian lanes, register as instructed and do not attempt to bypass access controls. Follow all signs and temporary security directions.",
            "facts": f"CampusMate lists {name} as an access point. Always verify that this is the correct gate for your destination before entering the campus.",
        },
        "🍔 Food & Cafes": {
            "about": f"{name} is listed in the campus dataset as a food or dining-related place. It may serve students, staff or visitors according to its access policy and current operating arrangements.",
            "facilities": "Food outlets may provide meals, snacks, beverages, seating or takeaway service. Menu, payment methods, dietary options and seating capacity depend on the outlet and may change.",
            "hours": "Food outlet timings vary by vendor, day, semester schedule and holidays. Check the display at the outlet or ask the staff for today's service hours; CampusMate does not have verified live opening hours for this location.",
            "rules": "Keep the dining area clean, dispose of waste in bins, respect queues, follow posted payment and seating instructions, and inform staff about food allergies before ordering.",
            "facts": f"{name} is grouped as a food or cafe location using its name and dataset category. The current menu and services should be confirmed directly at the outlet.",
        },
        "🏥 Healthcare": {
            "about": f"{name} is listed as a healthcare-related location in the IIT Madras campus dataset. It may be relevant for medical assistance or health services; confirm the exact service available before relying on it.",
            "facilities": "Healthcare locations may provide consultation, first aid, medical support or pharmacy-related services depending on the facility. The specific services, staff availability and medicine stock are not verified by this dataset.",
            "hours": "Medical service hours and emergency availability can differ. Contact the campus medical service or security desk to confirm availability. In a life-threatening emergency in India, call 112.",
            "rules": "Follow medical staff instructions, share accurate information, respect patient privacy and do not use medicines or medical equipment without professional guidance. For urgent emergencies, seek immediate qualified help.",
            "facts": f"CampusMate classifies {name} as healthcare-related based on the location record. This page is a location guide and does not replace professional medical advice.",
        },
        "🏦 Banks & ATMs": {
            "about": f"{name} is listed as a bank or ATM-related location in the IIT Madras dataset. Available banking services depend on the provider and whether the facility is currently operational.",
            "facilities": "Possible services include cash withdrawal, balance enquiry or banking assistance. The exact services, cash availability, transaction limits and supported cards are not verified here.",
            "hours": "ATM access and bank counter hours differ. Bank branches generally follow the bank's published working hours; ATM availability may depend on maintenance and access restrictions. Check notices at the facility.",
            "rules": "Never share your PIN, OTP or password. Shield the keypad, take your card and cash, avoid accepting help from strangers and report suspicious activity to your bank.",
            "facts": f"{name} is classified as a banking-related place in CampusMate. Check the provider's signage for current services and operating status.",
        },
        "🏟️ Sports & Recreation": {
            "about": f"{name} is listed as a sports or recreation-related location in the IIT Madras dataset. It may be used for physical activity, sports practice or recreation, subject to campus access and booking rules.",
            "facilities": "Sports venues may include a playing surface or activity area and, depending on the venue, equipment or spectator space. The exact sport, equipment, changing rooms and booking arrangements should be confirmed with the campus sports office.",
            "hours": "Access may depend on daylight, coaching schedules, bookings, maintenance and institute rules. Check the latest sports facility notice or contact the sports office before planning a session.",
            "rules": "Use suitable sportswear and footwear, warm up before activity, follow venue-specific instructions, share facilities fairly and do not use damaged equipment. Stop activity if conditions are unsafe and report injuries to the appropriate campus service.",
            "facts": f"{name} is grouped as a sports or recreation place based on the location record. Confirm the sport supported and whether advance booking is required before visiting.",
        },
        "🛍️ Shops & Services": {
            "about": f"{name} is listed as a shop or service-related location in the IIT Madras dataset. The services offered and eligibility to use them depend on the operator and current arrangements.",
            "facilities": "Service locations may offer retail goods or practical services. Product range, pricing, payment methods and service availability are subject to the operator; check the displayed information at the location.",
            "hours": "Opening hours vary by service provider, weekday, holidays and campus schedule. Confirm today's hours directly with the shop or service counter.",
            "rules": "Follow queue and payment instructions, check prices before purchase, keep receipts where applicable and dispose of packaging responsibly. Respect any access restrictions for visitors.",
            "facts": f"{name} is classified as a shop or service location in CampusMate. Check with the operator for the exact services currently offered.",
        },
        "📍 Other Places": {
            "about": f"{name} is a place recorded in the IIT Madras campus location dataset. CampusMate displays its name, source category and mapped coordinates to help users identify it on campus.",
            "facilities": "The exact facilities at this place are not specified in the available location record. Check on-site signs or ask the nearest campus information or security desk for details.",
            "hours": "Verified opening hours are not included in the location dataset. Access may depend on the place's purpose, institute schedule and security rules. Check on-site notices before visiting.",
            "rules": "Follow campus signs and instructions, respect restricted areas, keep the place clean and avoid disturbing people or activities taking place there. Ask campus staff if access is unclear.",
            "facts": f"This entry comes from the IIT Madras location dataset. Its source category is '{dataset_category or 'not specified'}'. CampusMate uses the record to help users find and identify the place.",
        },
    }
    result = profiles.get(group, profiles["📍 Other Places"]).copy()
    if description:
        result["about"] = str(description)
    result["emergency"] = (
        "For an immediate threat to life or safety in India, call 112. For campus-specific help, contact the IIT Madras security desk, campus medical service or the nearest authorised staff member. This dataset does not contain verified direct phone numbers for this individual location. Do not delay emergency care while searching this page."
    )
    return result





# ============================================================
# CAMPUS ASSISTANT
# ============================================================

# ============================================================
# QR SCAN DESTINATION — OPENED BY THE PHONE CAMERA
# ============================================================

def render_scanned_place_page(place_index):
    if place_index < 0 or place_index >= len(iitm_locations):
        st.error("This CampusMate location QR is invalid or outdated.")
        st.stop()
    place = iitm_locations[place_index]
    saved_all = read_json_file(SMART_QR_DETAILS_FILE, {})
    saved = saved_all.get(smart_qr_location_key(place_index, place), {})
    defaults = build_default_place_information(place)
    info = {field: saved.get(field) or defaults.get(field, "Not specified.")
            for field in ("about", "facilities", "hours", "rules", "facts", "emergency")}
    st.title("🎓 CampusMate AI — IIT Madras")
    st.header(f"📍 {place.get('name', 'Campus location')}")
    st.caption(f"{classify_iitm_location(place)} · {place.get('category', 'Category not specified')}")
    if valid_coordinates(place):
        st.write(f"**Coordinates:** {place.get('latitude')}, {place.get('longitude')}")
    sections = [("About", "about"), ("Opening / working hours", "hours"),
                ("Facilities", "facilities"), ("Rules and regulations", "rules"),
                ("Did you know?", "facts"), ("Emergency information", "emergency")]
    for heading, key in sections:
        st.subheader(heading)
        st.write(info[key])
    if valid_coordinates(place):
        st.link_button("🌍 Navigate with Google Maps", get_google_maps_url(place), use_container_width=True)
    st.subheader("📍 Nearby locations")
    nearby = []
    if valid_coordinates(place):
        from math import radians, sin, cos, asin, sqrt
        lat1, lon1 = map(radians, (float(place['latitude']), float(place['longitude'])))
        for other_index, other in enumerate(iitm_locations):
            if other_index == place_index or not valid_coordinates(other):
                continue
            lat2, lon2 = map(radians, (float(other['latitude']), float(other['longitude'])))
            a = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
            distance = 6371000 * 2 * asin(sqrt(a))
            nearby.append((distance, other.get('name', 'Unnamed place')))
    if nearby:
        for distance, nearby_name in sorted(nearby)[:5]:
            st.write(f"• {nearby_name} — {format_distance(distance)}")
    else:
        st.write("Nearby mapped locations are not available for this record.")
    st.divider()
    st.subheader("⭐ Student ratings and reviews")
    feedback = read_json_file(SMART_QR_FEEDBACK_FILE, [])
    place_reviews = [item for item in feedback if item.get("place_index") == place_index]
    if place_reviews:
        average = sum(int(item.get("rating", 0)) for item in place_reviews) / len(place_reviews)
        st.write(f"**Average rating:** {average:.1f}/5 · {len(place_reviews)} review(s)")
        for review in reversed(place_reviews):
            st.markdown(f"**{'⭐' * int(review.get('rating', 0))}**  ")
            st.write(review.get("review", ""))
            st.caption(review.get("date", ""))
    else:
        st.info("No student reviews yet. Be the first to share your experience.")
    with st.form(f"place_review_form_{place_index}"):
        rating = st.select_slider("Your rating", options=[1, 2, 3, 4, 5], value=5)
        review_text = st.text_area("Write a review", max_chars=1000)
        submitted = st.form_submit_button("Submit review")
    if submitted:
        if not review_text.strip():
            st.warning("Please write a short review before submitting.")
        else:
            feedback.append({"place_index": place_index, "place_name": place.get("name", ""),
                             "rating": int(rating), "review": review_text.strip(),
                             "date": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")})
            write_json_file(SMART_QR_FEEDBACK_FILE, feedback)
            st.success("Thank you! Your review has been submitted.")
            st.rerun()
    st.caption("Please verify changing timings and services with the location or campus authorities. Emergency number in India: 112.")
    st.stop()


_place_param = st.query_params.get("place")
if _place_param is not None:
    try:
        render_scanned_place_page(int(_place_param))
    except (TypeError, ValueError):
        st.error("The QR link does not contain a valid CampusMate location ID.")
        st.stop()


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

with st.sidebar:

    render_html(
        """
        <div style="text-align:center;padding:15px 5px;">
            <div style="font-size:45px;">🎓</div>
            <h2 style="color:white;">CampusMate AI</h2>
            <p style="color:#dbeafe;font-size:14px;">
                Your Campus. Your Path.<br>
                Your Companion.
            </p>
        </div>
        """
    )

    st.divider()

    public_pages = [
        DASHBOARD,
        MAP_PAGE,
        QR_PAGE,
        EVENTS_PAGE,
        DIRECTORY_PAGE,
        ASSISTANT_PAGE,
    ]

    if is_admin_logged_in():
        navigation_pages = public_pages + [ADMIN_PAGE]
    else:
        navigation_pages = public_pages + [LOGIN_PAGE]

    if st.session_state.get("main_navigation") not in navigation_pages:
        st.session_state["main_navigation"] = DASHBOARD

    page = st.radio(
        "Navigation",
        navigation_pages,
        key="main_navigation",
    )

    if is_admin_logged_in():

        st.success("🔓 Administrator logged in")

        if st.button("🚪 Admin Logout", use_container_width=True):
            logout_admin()
            st.rerun()

    st.divider()

    render_html(
        """
        <div style="text-align:center;padding:10px;">
            <h3 style="color:white;">🏛️ IIT Madras</h3>
            <p style="color:#cbd5e1;font-size:12px;">
                CampusMate AI<br>
                Student Project Demonstration
            </p>
        </div>
        """
    )


# ============================================================
# ADMIN LOGIN
# ============================================================

if page == LOGIN_PAGE:

    show_admin_login()


# ============================================================
# DASHBOARD
# ============================================================

elif page == DASHBOARD:

    render_html(
        """
        <div class="hero">
            <h1>Welcome to CampusMate AI! 👋</h1>
            <p>Your smart guide to exploring IIT Madras.</p>
            <div class="hero-line"></div>
        </div>
        """
    )

    st.markdown("## ⚡ Quick Access")

    col1, col2, col3 = st.columns(3)

    with col1:

        render_html(
            """
            <div class="quick-card map-card">
                <h2>🌏</h2>
                <h3>Explore IIT Madras</h3>
                <p>View the real IIT Madras map and explore mapped places.</p>
            </div>
            """
        )

        st.button(
            "Go to Map →",
            key="dashboard_map",
            use_container_width=True,
            on_click=go_to_page,
            args=(MAP_PAGE,),
        )

    with col2:

        render_html(
            """
            <div class="quick-card qr-card">
                <h2>📱</h2>
                <h3>QR Navigation</h3>
                <p>Generate QR codes containing location information.</p>
            </div>
            """
        )

        st.button(
            "Generate QR →",
            key="dashboard_qr",
            use_container_width=True,
            on_click=go_to_page,
            args=(QR_PAGE,),
        )

    with col3:

        render_html(
            """
            <div class="quick-card directory-card">
                <h2>🏛️</h2>
                <h3>Campus Directory</h3>
                <p>Search locations available in the campus directory.</p>
            </div>
            """
        )

        st.button(
            "Browse Directory →",
            key="dashboard_directory",
            use_container_width=True,
            on_click=go_to_page,
            args=(DIRECTORY_PAGE,),
        )

    st.write("")

    info_col, event_col, assistant_col = st.columns([1.1, 1.1, 0.9])

    with info_col:

        st.markdown("## ℹ️ Campus Information")

        render_html(
            """
            <div class="info-card">
                <h3>🏛️ IIT Madras</h3>
                <p><b>Location:</b><br>Chennai, Tamil Nadu</p>
                <hr>
                <p><b>Explore:</b><br>
                Academic buildings, laboratories, libraries,
                hostels and other mapped places.</p>
                <hr>
                <p><b>CampusMate Features:</b><br>
                Interactive map, route planning, QR navigation
                and campus directory.</p>
            </div>
            """
        )

    with event_col:

        st.markdown("## 📅 Upcoming Events")

        if not events:
            st.info("No events are currently listed.")

        else:

            for event in events[:3]:

                title = html.escape(str(event.get("title", "Campus Event")))
                date = html.escape(str(event.get("date", "Date not specified")))
                venue = html.escape(str(event.get("location", "Venue not specified")))

                render_html(
                    f"""
                    <div class="event-card">
                        <h4>📅 {title}</h4>
                        <p><b>Date:</b> {date}</p>
                        <p><b>Venue:</b> {venue}</p>
                    </div>
                    """
                )

        st.button(
            "View All Events →",
            key="dashboard_events",
            use_container_width=True,
            on_click=go_to_page,
            args=(EVENTS_PAGE,),
        )

    with assistant_col:

        render_html(
            """
            <div class="assistant-card">
                <h3>🤖 CampusMate AI Assistant</h3>
                <p>Have a question about IIT Madras?</p>
                <p>Get help with campus locations, navigation and events.</p>
            </div>
            """
        )

        st.button(
            "💬 Ask CampusMate →",
            key="dashboard_assistant",
            use_container_width=True,
            on_click=go_to_page,
            args=(ASSISTANT_PAGE,),
        )


# ============================================================
# IIT MADRAS REAL MAP
# ============================================================

elif page == MAP_PAGE:

    st.title("🌏 IIT Madras — Real Campus Map")

    st.write(
        "Explore IIT Madras and nearby mapped locations "
        "using the available OpenStreetMap dataset."
    )

    show_iitm_map()

    st.caption(
        "Map data is based on the available IIT Madras OpenStreetMap "
        "dataset. Some nearby mapped places may not be official "
        "campus facilities. Verify locations before using them "
        "for real-world navigation."
    )


# ============================================================
# SMART QR DIRECTORY — ALL IIT MADRAS LOCATION RECORDS
# ============================================================

elif page == QR_PAGE:
    st.title("📱 CampusMate Smart QR")
    if not iitm_locations:
        st.error("IIT Madras location dataset could not be loaded. Check iitm_locations.json.")
    else:
        groups = ["All Categories"] + sorted({classify_iitm_location(item) for item in iitm_locations})
        selected_group = st.selectbox("Choose category", groups, key="smartqr_category_filter_v3")
        filtered_locations = [(idx, item) for idx, item in enumerate(iitm_locations)
                              if selected_group == "All Categories" or classify_iitm_location(item) == selected_group]
        if filtered_locations:
            selected_position = st.selectbox("Choose location", range(len(filtered_locations)),
                format_func=lambda pos: str(filtered_locations[pos][1].get("name", "Unnamed location")),
                key="smartqr_selected_location_v3")
            index, location = filtered_locations[selected_position]
            name = str(location.get("name", "Unnamed location"))
            st.markdown(f"### 📍 {name}")
            # Keep a direct map option available on the QR Navigation screen too.
            if valid_coordinates(location):
                st.link_button(
                    "🌍 Open this location in Google Maps",
                    get_google_maps_url(location),
                    use_container_width=True,
                )
            base_url = get_campusmate_base_url()
            if base_url.startswith(("https://", "http://")):
                qr_record = dict(location)
                qr_record["_campusmate_index"] = index
                qr_bytes, _ = create_qr_code(qr_record, iitm_locations, base_url)
                st.image(qr_bytes, width=360)
                st.download_button("⬇️ Download QR code", qr_bytes,
                    file_name=safe_qr_filename(location, index), mime="image/png",
                    key=f"smartqr_download_v4_{index}", use_container_width=True)
            else:
                st.warning("Add your deployed app URL as CAMPUSMATE_BASE_URL in Streamlit secrets to enable working scan-to-webpage QR codes.")
        else:
            st.info("No places are available in this category.")
        st.divider()
        st.markdown("### 📦 Download QR codes for all 414 locations")
        base_url = get_campusmate_base_url()
        if base_url.startswith(("https://", "http://")):
            if st.button("Prepare QR codes for all locations", type="primary", key="smartqr_zip_btn_v4", use_container_width=True):
                zip_bytes, created, skipped = create_all_qr_zip(iitm_locations)
                st.session_state["smart_qr_zip_bytes_v4"] = zip_bytes
                st.session_state["smart_qr_zip_created_v4"] = created
                st.session_state["smart_qr_zip_skipped_v4"] = skipped
            if st.session_state.get("smart_qr_zip_bytes_v4"):
                st.success(f"{st.session_state['smart_qr_zip_created_v4']} QR codes created; {st.session_state['smart_qr_zip_skipped_v4']} skipped.")
                st.download_button("⬇️ Download all CampusMate QR codes (ZIP)",
                    st.session_state["smart_qr_zip_bytes_v4"], file_name="CampusMate_All_IIT_Madras_QR_Codes.zip",
                    mime="application/zip", key="smartqr_zip_download_v4", use_container_width=True)
        else:
            st.info("The all-location QR pack will be enabled after the app is deployed and its public URL is configured.")

# ============================================================
# CAMPUS EVENTS
# ============================================================

elif page == EVENTS_PAGE:

    st.title("📅 Campus Events")

    if not events:

        st.info("No events are currently available in the database.")

    else:

        event_df = pd.DataFrame(events)

        st.dataframe(
            event_df,
            use_container_width=True,
            hide_index=True,
        )

    st.divider()

    st.write(
        "Events displayed here come from the application database. "
        "They are not automatically synchronized with an official "
        "college calendar."
    )


# ============================================================
# CAMPUS DIRECTORY
# ============================================================

elif page == DIRECTORY_PAGE:

    st.title("🏢 Campus Directory")

    st.write(
        "Explore the IIT Madras campus directory. Search and filter "
        "the available locations, open their map pins, or plan a walking route "
        "without leaving this page."
    )

    directory_locations = iitm_locations

    if not directory_locations:

        st.error(
            "The campus directory could not load its location data. "
            "Please check iitm_locations.json."
        )

    else:

        st.success(
            f"📍 {len(directory_locations)} campus locations available."
        )

        # ----------------------------------------------------
        # ROUTE PLANNER EMBEDDED IN CAMPUS DIRECTORY
        # ----------------------------------------------------
        selected_destination = st.session_state.get("directory_route_destination")

        if selected_destination is not None and 0 <= selected_destination < len(directory_locations):
            destination_item = directory_locations[selected_destination]
            destination_name = str(destination_item.get("name", "Selected location"))

            st.markdown("### 🧭 Plan a Walking Route")
            st.info(f"Destination selected: **{destination_name}**. Choose your starting location below.")

            route_start_options = list(range(len(directory_locations)))
            route_start_index = st.selectbox(
                "📍 Starting Location",
                route_start_options,
                format_func=iitm_location_label,
                key="directory_route_start",
            )

            st.caption("The destination is taken from the directory card you selected.")

            route_button_col, clear_button_col = st.columns([3, 1])
            with route_button_col:
                calculate_directory_route = st.button(
                    "🧭 Find Walking Route",
                    type="primary",
                    use_container_width=True,
                    key="calculate_directory_route_button",
                )
            with clear_button_col:
                clear_directory_route = st.button(
                    "✖ Clear",
                    use_container_width=True,
                    key="clear_directory_route_button",
                )

            if clear_directory_route:
                st.session_state["directory_route_destination"] = None
                st.session_state.iitm_route_result = None
                st.session_state.iitm_route_error = None
                st.session_state.iitm_route_selection = None
                st.rerun()

            route_selection = (route_start_index, selected_destination)

            if calculate_directory_route:
                st.session_state.iitm_route_result = None
                st.session_state.iitm_route_error = None
                st.session_state.iitm_route_selection = route_selection

                if route_start_index == selected_destination:
                    st.session_state.iitm_route_error = "Please select two different locations."
                else:
                    try:
                        with st.spinner("Calculating the shortest mapped walking route..."):
                            route_result = find_iitm_route(
                                directory_locations[route_start_index],
                                destination_item,
                            )
                        if route_result.get("error"):
                            st.session_state.iitm_route_error = route_result["error"]
                        else:
                            st.session_state.iitm_route_result = route_result
                    except Exception as route_exception:
                        st.session_state.iitm_route_error = f"Unable to calculate the walking route: {route_exception}"

            if st.session_state.iitm_route_selection == route_selection:
                if st.session_state.iitm_route_error:
                    st.error(st.session_state.iitm_route_error)
                elif st.session_state.iitm_route_result:
                    route_result = st.session_state.iitm_route_result
                    if route_result.get("route_type") == "mapped":
                        st.success("A mapped pedestrian route was found.")
                    elif route_result.get("route_type") == "same_location":
                        st.info("Start and destination are the same location.")
                    else:
                        st.warning(
                            "A complete mapped walking path was not available. "
                            "Showing an approximate distance and direct-line map instead. "
                            "This is an estimate, not a verified walking or driving route."
                        )

                    walk_col, walk_time_col, vehicle_col, vehicle_time_col = st.columns(4)
                    walk_col.metric("Estimated Walking Distance", format_distance(route_result["distance"]))
                    walk_time_col.metric("Walking Time", f"{route_result['walking_minutes']} min")
                    vehicle_col.metric("Estimated Vehicle Distance", format_distance(route_result["vehicle_distance"]))
                    vehicle_time_col.metric("Vehicle Time", f"{route_result['vehicle_minutes']} min")

                    st.markdown("#### 🗺️ Route Map")
                    route_map = make_iitm_route_map(route_result)
                    if route_map is not None:
                        st_folium(route_map, width=None, height=500, key="directory_iitm_route_map")
                    else:
                        st.warning("The route estimate is available, but the map could not be displayed.")

                    st.markdown("#### 🛣️ Route Details")
                    st.write(f"**Starting point:** {route_result['start']}")
                    st.write(f"**Destination:** {route_result['destination']}")
                    st.write(f"**Walking distance estimate:** {format_distance(route_result['distance'])}")
                    st.write(f"**Estimated walking time:** {route_result['walking_minutes']} minutes")
                    st.write(f"**Vehicle distance estimate:** {format_distance(route_result['vehicle_distance'])}")
                    st.write(f"**Estimated vehicle time:** {route_result['vehicle_minutes']} minutes")
                    st.write(f"**Route data:** {route_result['network']}")
                    if route_result.get("fallback_reason"):
                        st.caption(f"Why an approximate fallback was used: {route_result['fallback_reason']}")
                    st.info(route_result["connector_note"])
                    st.caption(
                        "Estimate assumptions: walking speed 4 km/h; vehicle speed 20 km/h; "
                        "walking fallback distance = straight-line distance × 1.40; "
                        "vehicle fallback distance = straight-line distance × 1.25. "
                        "Actual time depends on entrances, traffic, signals, access restrictions and route availability."
                    )

            st.divider()

        search_col, category_col = st.columns([2, 1])

        with search_col:
            search_query = st.text_input(
                "🔍 Search by location name or category",
                placeholder="Example: library, department, hostel...",
                key="directory_search",
            )

        available_categories = sorted({
            str(item.get("category", "Uncategorized")).strip()
            or "Uncategorized"
            for item in directory_locations
        })

        with category_col:
            selected_category = st.selectbox(
                "Filter by category",
                ["All categories"] + available_categories,
                key="directory_category_filter",
            )

        filtered_locations = []

        for original_index, item in enumerate(directory_locations):

            name = str(item.get("name", ""))
            category = str(item.get("category", "Uncategorized")).strip()
            query_match = (
                search_query.strip().lower() in name.lower()
                or search_query.strip().lower() in category.lower()
            )
            category_match = (
                selected_category == "All categories"
                or category == selected_category
            )

            if query_match and category_match:
                filtered_locations.append((original_index, item))

        st.caption(
            f"Showing {len(filtered_locations)} of "
            f"{len(directory_locations)} locations."
        )

        if not filtered_locations:

            st.info("No matching campus locations found. Try another search or category.")

        else:

            for original_index, item in filtered_locations:

                name = str(item.get("name", "Unnamed location"))
                category = item.get("category", "Not specified")
                latitude = item.get("latitude")
                longitude = item.get("longitude")

                with st.container(border=True):

                    st.subheader(f"📍 {name}")

                    detail_col, action_col = st.columns([2, 1])

                    with detail_col:

                        st.write(f"**Category:** {category}")

                        if latitude is not None and longitude is not None:
                            st.write(
                                f"**Coordinates:** {latitude}, {longitude}"
                            )
                        else:
                            st.caption("Coordinates are not available for this record.")

                        location_id = item.get("id")
                        if location_id is not None:
                            st.caption(f"Location ID: {location_id}")

                    with action_col:

                        map_url = get_google_maps_url(item)

                        if map_url:
                            st.link_button(
                                "🌐 Open in Google Maps",
                                map_url,
                                use_container_width=True,
                            )

                        st.button(
                            "🧭 Find Route to Here",
                            key=f"directory_route_{original_index}",
                            use_container_width=True,
                            disabled=(latitude is None or longitude is None),
                            on_click=navigate_to_directory_route,
                            args=(original_index,),
                        )


# ============================================================
# CAMPUS ASSISTANT
# ============================================================

elif page == ASSISTANT_PAGE:

    st.title("🤖 CampusMate Assistant")

    st.write(
        "Ask a question about campus locations, "
        "events, accessibility, or navigation."
    )

    if "assistant_messages" not in st.session_state:

        st.session_state.assistant_messages = [
            {
                "role": "assistant",
                "content": (
                    "Hello! 👋 I'm your CampusMate assistant. "
                    "How can I help you explore the campus?"
                ),
            }
        ]

    for message in st.session_state.assistant_messages:

        with st.chat_message(message["role"]):
            st.write(message["content"])

    user_question = st.chat_input(
        "Ask me about your campus..."
    )

    if user_question:

        st.session_state.assistant_messages.append(
            {
                "role": "user",
                "content": user_question,
            }
        )

        prior_history = st.session_state.assistant_messages[:-1]
        with st.spinner("CampusMate AI is thinking..."):
            response = generate_campus_response(
                user_question,
                iitm_locations or locations,
                events,
                prior_history,
            )

        st.session_state.assistant_messages.append(
            {
                "role": "assistant",
                "content": response,
            }
        )

        st.rerun()

    if st.button("Clear conversation"):

        st.session_state.assistant_messages = []

        st.rerun()

    st.caption("Powered by Gemini generative AI. Answers use the campus locations and events currently available in the app.")


# ============================================================
# ADMIN DASHBOARD
# ============================================================

elif page == ADMIN_PAGE:

    if not is_admin_logged_in():

        st.error(
            "Access denied. Please log in as an administrator."
        )

        st.stop()

    st.title("⚙️ Campus Administration Dashboard")
    st.caption(f"Signed in as {current_admin_email()}")

    show_admin_approvals()
    st.divider()

    st.markdown("## ⭐ Smart QR Feedback")
    smart_feedback = read_json_file(SMART_QR_FEEDBACK_FILE, [])
    if smart_feedback:
        st.dataframe(pd.DataFrame(smart_feedback), use_container_width=True, hide_index=True)
    else:
        st.info("No Smart QR feedback has been submitted yet.")

    # Keep the event summary; campus locations are not displayed on this page.
    st.metric("Listed Events", len(events))

    st.markdown("## 📅 Add a Campus Event")

    # Event venues are selected from the same IIT Madras JSON dataset.
    event_location_names = [
        str(item.get("name", "")).strip()
        for item in iitm_locations
        if str(item.get("name", "")).strip()
    ]
    event_location_names = list(dict.fromkeys(event_location_names))

    with st.form("add_campus_event_form"):
        event_title = st.text_input("Event title")

        if event_location_names:
            event_location = st.selectbox(
                "Event location",
                event_location_names,
            )
        else:
            event_location = st.text_input(
                "Event location",
                placeholder="Enter the event venue",
            )

        event_date = st.date_input("Event date")
        event_time = st.time_input("Event time")
        event_description = st.text_area("Event description")

        submitted = st.form_submit_button("Save Event")

        if submitted:
            if not event_title.strip():
                st.error("Please enter an event title.")
            elif not event_location.strip():
                st.error("Please enter or select an event location.")
            else:
                try:
                    add_event(
                        event_title.strip(),
                        event_location.strip(),
                        str(event_date),
                        event_time.strftime("%H:%M"),
                        event_description.strip(),
                    )
                    st.success("Event saved successfully!")
                    st.rerun()
                except Exception as error:
                    st.error(
                        f"Could not save the event. "
                        f"Database error: {error}"
                    )

    st.markdown("## 📅 Current Events")

    if events:

        st.dataframe(
            pd.DataFrame(events),
            use_container_width=True,
            hide_index=True,
        )

    else:

        st.info("No events are currently listed.")

    if events:
        st.markdown("### 🗑️ Remove an Event")
        event_options = {
            f"{item.get('title', 'Event')} — {item.get('event_date', item.get('date', ''))} (ID: {item.get('id')})": item.get("id")
            for item in events if item.get("id") is not None
        }
        if event_options:
            selected_event_label = st.selectbox("Select event to remove", list(event_options))
            if st.button("Delete Selected Event", type="secondary"):
                try:
                    delete_event(event_options[selected_event_label])
                    st.success("Event deleted.")
                    st.rerun()
                except Exception as error:
                    st.error(f"Could not delete event: {error}")


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "CampusMate AI | IIT Madras Focused Demonstration | "
    "Verify campus data before real-world deployment."
)