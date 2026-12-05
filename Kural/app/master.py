"""Zone and ward master data. Default: 5 zones x 100 wards (Coimbatore-style structure).
The West zone list follows the published CCMC grouping; the other zones are a SAMPLE split the admin can edit."""
from . import db

ZONES = [("North", "வடக்கு"), ("South", "தெற்கு"), ("East", "கிழக்கு"), ("West", "மேற்கு"), ("Central", "மத்திய")]
WEST = [16, 17, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 71, 72, 73, 74, 75]
SAMPLE_AREAS = {12: "Ganapathy", 19: "Saravanampatti", 24: "Saibaba Colony", 33: "RS Puram", 37: "Vadavalli",
                45: "Gandhipuram", 58: "Peelamedu", 61: "Singanallur", 70: "Ukkadam", 73: "Selvapuram",
                81: "Podanur", 8: "Thudiyalur", 40: "Kuniyamuthur", 90: "Town Hall"}


def zone_of(n: int) -> str:
    if n in WEST:
        return "West"
    rest = [w for w in range(1, 101) if w not in WEST]
    i = rest.index(n)
    return ["North", "East", "South", "Central"][i // 20]


def seed(con) -> None:
    if con.execute("SELECT COUNT(*) FROM zones").fetchone()[0]:
        return
    ids = {}
    for name, ta in ZONES:
        ids[name] = con.execute("INSERT INTO zones(name,name_ta,office) VALUES(?,?,?)",
                                (name, ta, f"{name} Zone Office")).lastrowid
    for n in range(1, 101):
        con.execute("INSERT INTO wards(number,zone_id,area) VALUES(?,?,?)",
                    (n, ids[zone_of(n)], SAMPLE_AREAS.get(n, "")))


def ward_label(number: int, area: str) -> str:
    return f"Ward {number}" + (f" · {area}" if area else "")
