

"""
CampusMate AI
Campus Database Management System

Stores campus locations, walking paths, and campus events
using SQLite.
"""

import sqlite3
from pathlib import Path


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

DB_PATH = Path(__file__).parent / "campus.db"


def get_connection():
    """Create and return a database connection."""

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    # Enforce foreign-key rules if foreign keys are added later.
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

def initialize_database():
    """Create the required database tables."""

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                category TEXT NOT NULL,
                floor TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                accessible INTEGER NOT NULL DEFAULT 1
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                location TEXT NOT NULL,
                event_date TEXT NOT NULL,
                event_time TEXT NOT NULL,
                description TEXT DEFAULT ''
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                approved_at TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS paths (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_location TEXT NOT NULL,
                end_location TEXT NOT NULL,
                distance REAL NOT NULL,
                accessible INTEGER NOT NULL DEFAULT 1,
                is_open INTEGER NOT NULL DEFAULT 1,
                UNIQUE(start_location, end_location)
            )
        """)


# --------------------------------------------------
# SAMPLE CAMPUS LOCATIONS
# --------------------------------------------------

def seed_locations():
    """
    Insert demonstration locations if they do not exist.

    The coordinates are sample data and must be verified
    before using this application for real campus navigation.
    """

    demo_locations = [
        (
            "Main Gate", "Entrance", "Ground Floor",
            12.3050, 76.6550, 1
        ),
        (
            "Main Building", "Academic", "Ground Floor",
            12.3058, 76.6555, 1
        ),
        (
            "Computer Science Lab", "Laboratory", "First Floor",
            12.3063, 76.6560, 1
        ),
        (
            "Library", "Study", "Ground Floor",
            12.3060, 76.6545, 1
        ),
        (
            "Cafeteria", "Food", "Ground Floor",
            12.3047, 76.6562, 1
        ),
        (
            "Administrative Office", "Administration",
            "Ground Floor", 12.3055, 76.6542, 1
        ),
        (
            "Auditorium", "Events", "Ground Floor",
            12.3067, 76.6550, 1
        ),
        (
            "Parking Area", "Parking", "Ground Floor",
            12.3045, 76.6548, 1
        ),
    ]

    with get_connection() as connection:
        connection.executemany("""
            INSERT OR IGNORE INTO locations
            (name, category, floor, latitude, longitude, accessible)
            VALUES (?, ?, ?, ?, ?, ?)
        """, demo_locations)


def initialize_app_database():
    """Initialize tables and load sample locations."""

    initialize_database()
    seed_locations()


# --------------------------------------------------
# LOCATION MANAGEMENT
# --------------------------------------------------

def get_locations():
    """Return all campus locations."""

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM locations
            ORDER BY name
        """).fetchall()

    return [dict(row) for row in rows]


def get_location_by_id(location_id):
    """Return one location using its database ID."""

    with get_connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM locations
            WHERE id = ?
        """, (location_id,)).fetchone()

    return dict(row) if row else None


def search_locations(search_text):
    """Search location names, categories, and floors."""

    search_text = (search_text or "").strip()

    if not search_text:
        return get_locations()

    pattern = f"%{search_text}%"

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM locations
            WHERE name LIKE ?
               OR category LIKE ?
               OR floor LIKE ?
            ORDER BY name
        """, (pattern, pattern, pattern)).fetchall()

    return [dict(row) for row in rows]


def add_location(
    name,
    category,
    floor,
    latitude,
    longitude,
    accessible=True
):
    """Add a new campus location."""

    name = (name or "").strip()
    category = (category or "").strip()
    floor = (floor or "").strip()

    if not name:
        raise ValueError("Location name cannot be empty.")

    if not category:
        raise ValueError("Location category cannot be empty.")

    if not floor:
        raise ValueError("Floor cannot be empty.")

    latitude = float(latitude)
    longitude = float(longitude)

    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")

    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO locations
            (name, category, floor, latitude, longitude, accessible)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            name,
            category,
            floor,
            latitude,
            longitude,
            int(bool(accessible))
        ))


def update_location(
    location_id,
    name,
    category,
    floor,
    latitude,
    longitude,
    accessible=True
):
    """Update the details of an existing campus location."""

    name = (name or "").strip()
    category = (category or "").strip()
    floor = (floor or "").strip()

    if not name or not category or not floor:
        raise ValueError(
            "Location name, category, and floor are required."
        )

    latitude = float(latitude)
    longitude = float(longitude)

    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90.")

    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180.")

    with get_connection() as connection:
        cursor = connection.execute("""
            UPDATE locations
            SET name = ?,
                category = ?,
                floor = ?,
                latitude = ?,
                longitude = ?,
                accessible = ?
            WHERE id = ?
        """, (
            name,
            category,
            floor,
            latitude,
            longitude,
            int(bool(accessible)),
            location_id
        ))

        if cursor.rowcount == 0:
            raise ValueError(
                f"No location exists with ID {location_id}."
            )


def delete_location(location_id):
    """
    Delete a location and its connected paths.

    Events referring to the location are retained because they
    may contain historical information.
    """

    with get_connection() as connection:
        location = connection.execute("""
            SELECT name
            FROM locations
            WHERE id = ?
        """, (location_id,)).fetchone()

        if location is None:
            raise ValueError(
                f"No location exists with ID {location_id}."
            )

        name = location["name"]

        connection.execute("""
            DELETE FROM paths
            WHERE start_location = ?
               OR end_location = ?
        """, (name, name))

        connection.execute("""
            DELETE FROM locations
            WHERE id = ?
        """, (location_id,))


# --------------------------------------------------
# PATH MANAGEMENT
# --------------------------------------------------

def get_paths():
    """Return open paths for the navigation engine."""

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM paths
            WHERE is_open = 1
            ORDER BY id
        """).fetchall()

    return [dict(row) for row in rows]


def get_all_paths():
    """Return every saved path, including closed paths."""

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM paths
            ORDER BY id
        """).fetchall()

    return [dict(row) for row in rows]


def add_path(start, end, distance, accessible=True):
    """Add a path or update an existing connection."""

    start = (start or "").strip()
    end = (end or "").strip()
    distance = float(distance)

    if not start or not end:
        raise ValueError(
            "Both starting and ending locations are required."
        )

    if start == end:
        raise ValueError(
            "Starting and ending locations must be different."
        )

    if distance <= 0:
        raise ValueError(
            "Distance must be greater than zero."
        )

    with get_connection() as connection:

        location_names = {
            row["name"]
            for row in connection.execute("""
                SELECT name FROM locations
            """).fetchall()
        }

        if start not in location_names:
            raise ValueError(
                f"Starting location '{start}' does not exist."
            )

        if end not in location_names:
            raise ValueError(
                f"Destination '{end}' does not exist."
            )

        connection.execute("""
            INSERT INTO paths
            (start_location, end_location, distance, accessible)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(start_location, end_location)
            DO UPDATE SET
                distance = excluded.distance,
                accessible = excluded.accessible,
                is_open = 1
        """, (
            start,
            end,
            distance,
            int(bool(accessible))
        ))


def set_path_status(path_id, is_open):
    """Open or close a saved campus path."""

    with get_connection() as connection:
        cursor = connection.execute("""
            UPDATE paths
            SET is_open = ?
            WHERE id = ?
        """, (int(bool(is_open)), path_id))

        if cursor.rowcount == 0:
            raise ValueError(
                f"No path exists with ID {path_id}."
            )


def delete_path(path_id):
    """Delete a saved campus path."""

    with get_connection() as connection:
        cursor = connection.execute("""
            DELETE FROM paths
            WHERE id = ?
        """, (path_id,))

        if cursor.rowcount == 0:
            raise ValueError(
                f"No path exists with ID {path_id}."
            )


# --------------------------------------------------
# CAMPUS EVENT MANAGEMENT
# --------------------------------------------------

def get_events():
    """Return all saved campus events."""

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM events
            ORDER BY event_date, event_time
        """).fetchall()

    return [dict(row) for row in rows]


def add_event(
    title,
    location,
    event_date,
    event_time,
    description=""
):
    """Add a campus event."""

    title = (title or "").strip()
    location = (location or "").strip()
    event_date = (event_date or "").strip()
    event_time = (event_time or "").strip()
    description = (description or "").strip()

    if not title:
        raise ValueError("Event title cannot be empty.")

    if not location:
        raise ValueError("Event location cannot be empty.")

    if not event_date or not event_time:
        raise ValueError(
            "Event date and time are required."
        )

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO events
            (title, location, event_date, event_time, description)
            VALUES (?, ?, ?, ?, ?)
        """, (
            title,
            location,
            event_date,
            event_time,
            description
        ))


def delete_event(event_id):
    """Delete a campus event using its ID."""

    with get_connection() as connection:
        cursor = connection.execute("""
            DELETE FROM events
            WHERE id = ?
        """, (event_id,))

        if cursor.rowcount == 0:
            raise ValueError(
                f"No event exists with ID {event_id}."
            )


# --------------------------------------------------
# DATABASE STATISTICS
# --------------------------------------------------

def get_database_statistics():
    """Return summary counts for the campus dashboard."""

    with get_connection() as connection:
        location_count = connection.execute("""
            SELECT COUNT(*) FROM locations
        """).fetchone()[0]

        total_paths = connection.execute("""
            SELECT COUNT(*) FROM paths
        """).fetchone()[0]

        open_paths = connection.execute("""
            SELECT COUNT(*) FROM paths
            WHERE is_open = 1
        """).fetchone()[0]

        accessible_paths = connection.execute("""
            SELECT COUNT(*) FROM paths
            WHERE is_open = 1 AND accessible = 1
        """).fetchone()[0]

        event_count = connection.execute("""
            SELECT COUNT(*) FROM events
        """).fetchone()[0]

    return {
        "locations": location_count,
        "total_paths": total_paths,
        "open_paths": open_paths,
        "accessible_paths": accessible_paths,
        "events": event_count
    }


# --------------------------------------------------
# DIRECT EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    initialize_app_database()

    print("CampusMate AI Database")
    print("----------------------")
    print(f"Database file: {DB_PATH}")

    statistics = get_database_statistics()

    print("Locations loaded:", statistics["locations"])
    print("Total saved paths:", statistics["total_paths"])
    print("Open paths:", statistics["open_paths"])
    print("Accessible open paths:", statistics["accessible_paths"])
    print("Campus events:", statistics["events"])

    print("\nDatabase initialization completed successfully.")



# --------------------------------------------------
# ADMIN ACCOUNT MANAGEMENT
# --------------------------------------------------

def get_admin_by_email(email):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM admins WHERE email = ? COLLATE NOCASE",
            ((email or "").strip(),)
        ).fetchone()
    return dict(row) if row else None


def register_admin(name, email, password_hash):
    name = (name or "").strip()
    email = (email or "").strip().lower()
    if not name or not email or not password_hash:
        raise ValueError("Name, email and password are required.")
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise ValueError("Enter a valid email address.")
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO admins
               (name, email, password_hash, status, approved_at)
               VALUES (?, ?, ?, 'approved', CURRENT_TIMESTAMP)""",
            (name, email, password_hash)
        )


def list_admins(status=None):
    with get_connection() as connection:
        if status:
            rows = connection.execute(
                "SELECT id, name, email, status, created_at FROM admins WHERE status=? ORDER BY created_at",
                (status,)
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT id, name, email, status, created_at FROM admins ORDER BY created_at"
            ).fetchall()
    return [dict(row) for row in rows]


def approve_admin(admin_id):
    with get_connection() as connection:
        cursor = connection.execute(
            """UPDATE admins SET status='approved', approved_at=CURRENT_TIMESTAMP
               WHERE id=? AND status='pending'""",
            (int(admin_id),)
        )
        if cursor.rowcount == 0:
            raise ValueError("Pending admin account was not found.")


def reject_admin(admin_id):
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM admins WHERE id=? AND status='pending'",
            (int(admin_id),)
        )


def delete_admin(admin_id, current_email):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT email FROM admins WHERE id=?", (int(admin_id),)
        ).fetchone()
        if row is None:
            raise ValueError("Admin account was not found.")
        if row["email"].lower() == (current_email or "").lower():
            raise ValueError("You cannot delete your own logged-in account.")
        connection.execute("DELETE FROM admins WHERE id=?", (int(admin_id),))
