"""Choices used by the website forms and checked again by the server (one source, two users).
Countries, states and Indian districts come from api/places.json (rebuild it with tools/make_places.py)."""
import json
from pathlib import Path

SERVICES = ["AI chatbots", "AI voice agents", "Workflow automation", "Custom CRM & ERP", "Marketing automation",
            "SEO, ads & AI search", "Dashboards & reports", "Websites & business apps", "Custom AI solutions", "Not sure yet"]

PLACES = json.loads((Path(__file__).resolve().parent / "places.json").read_text(encoding="utf-8"))
COUNTRIES = {c["c"]: c for c in PLACES["countries"]}              # "IN" -> {"c": "IN", "n": "India", "d": "91", "f": "🇮🇳"}
STATES = PLACES["states"]                                           # "IN" -> ["Andaman and Nicobar Islands", ...]
IN_DISTRICTS = PLACES["districts_IN"]                               # "Tamil Nadu" -> ["Ariyalur", ...]
OTHER = "Other / not listed"


def country_name(code: str) -> str:
    return COUNTRIES.get(code, {}).get("n", code or "")
