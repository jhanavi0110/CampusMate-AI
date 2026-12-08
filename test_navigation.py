from database import add_path, get_paths
from navigation import find_route

# DEMONSTRATION PATHS ONLY.
# Replace these distances and connections with verified
# campus paths before using the app in real life.

demo_paths = [
    ("Main Gate", "Main Building", 80),
    ("Main Building", "Computer Science Lab", 50),
    ("Main Building", "Library", 70),
    ("Library", "Administrative Office", 60),
    ("Main Gate", "Cafeteria", 100),
    ("Cafeteria", "Main Building", 90),
    ("Main Building", "Auditorium", 110),
    ("Main Gate", "Parking Area", 40),
]

for start, end, distance in demo_paths:
    add_path(start, end, distance, accessible=True)

print("Demo paths saved:", len(get_paths()))

result = find_route("Main Gate", "Computer Science Lab")

if "error" in result:
    print(result["error"])
else:
    print("\nShortest route:")
    print(" -> ".join(result["route"]))
    print("Distance:", result["distance"], "metres")
    print("Walking time:", result["walking_minutes"], "minutes")