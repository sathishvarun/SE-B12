"""Builds api/places.json: every country (name, flag, dialling code), its states/provinces, and all Indian districts.
Run once when the lists need refreshing (needs: pip install pycountry phonenumbers, and the npm package india-state-district):
    python3 tools/make_places.py /path/to/node_modules/india-state-district
Sources: ISO 3166 (pycountry), Google libphonenumber (phonenumbers), india-state-district (MIT) for districts.
"""
import json
import subprocess
import sys
from pathlib import Path

import phonenumbers
import pycountry

NAMES = {"TW": "Taiwan", "KR": "South Korea", "KP": "North Korea", "RU": "Russia", "IR": "Iran", "VN": "Vietnam", "SY": "Syria",
         "LA": "Laos", "MD": "Moldova", "TZ": "Tanzania", "BO": "Bolivia", "VE": "Venezuela", "BN": "Brunei", "CZ": "Czechia",
         "TR": "Türkiye", "PS": "Palestine", "VA": "Vatican City", "FM": "Micronesia", "MK": "North Macedonia", "CD": "DR Congo",
         "CG": "Congo", "CI": "Côte d'Ivoire", "GB": "United Kingdom", "US": "United States", "AE": "United Arab Emirates",
         "SX": "Sint Maarten", "MF": "Saint Martin", "BQ": "Caribbean Netherlands", "KN": "Saint Kitts and Nevis"}
# English names people actually use (ISO lists some regions in local transliteration)
STATE_NAMES = {
    "AE": ["Abu Dhabi", "Ajman", "Dubai", "Fujairah", "Ras Al Khaimah", "Sharjah", "Umm Al Quwain"],
    "SA": ["Al Bahah", "Al Jawf", "Asir", "Eastern Province", "Hail", "Jazan", "Madinah", "Makkah", "Najran", "Northern Borders",
           "Qassim", "Riyadh", "Tabuk"],
    "QA": ["Al Daayen", "Al Khor", "Al Rayyan", "Al Shahaniya", "Al Shamal", "Al Wakrah", "Doha", "Umm Salal"],
    "KW": ["Ahmadi", "Al Asimah (Kuwait City)", "Farwaniya", "Hawalli", "Jahra", "Mubarak Al-Kabeer"],
    "BH": ["Capital", "Muharraq", "Northern", "Southern"],
    "OM": ["Ad Dakhiliyah", "Ad Dhahirah", "Al Buraimi", "Al Wusta", "Dhofar", "Musandam", "Muscat", "North Al Batinah",
           "North Ash Sharqiyah", "South Al Batinah", "South Ash Sharqiyah"],
}
CITY_STATES = {"SG", "HK", "MO", "MC", "VA", "SM", "LI", "GI", "BM", "MT", "AD"}   # no state question for these
flag = lambda c: "".join(chr(0x1F1E6 + ord(ch) - 65) for ch in c)

countries, states = [], {}
for c in pycountry.countries:
    code = phonenumbers.country_code_for_region(c.alpha_2)
    if not code:
        continue
    name = NAMES.get(c.alpha_2) or getattr(c, "common_name", None) or c.name
    countries.append({"c": c.alpha_2, "n": name, "d": str(code), "f": flag(c.alpha_2)})
    if c.alpha_2 in CITY_STATES:
        continue
    if c.alpha_2 in STATE_NAMES:
        states[c.alpha_2] = STATE_NAMES[c.alpha_2]
        continue
    subs = [s for s in pycountry.subdivisions.get(country_code=c.alpha_2) or [] if s.parent_code is None]
    if subs:
        import re
        states[c.alpha_2] = sorted({re.sub(r"\s*\[.*?\]", "", s.name).strip() for s in subs})
countries.sort(key=lambda x: x["n"])

pkg = Path(sys.argv[1])
india = json.loads(subprocess.check_output(["node", "-e", "console.log(JSON.stringify(require(process.argv[1]).getAllStatesWithDistricts()))", str(pkg)]))
states["IN"] = sorted(s["name"] for s in india)
districts = {s["name"]: sorted(s["districts"]) for s in india}

out = Path(__file__).resolve().parent.parent / "api" / "places.json"
out.write_text(json.dumps({"countries": countries, "states": states, "districts_IN": districts}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(f"{len(countries)} countries, {len(states)} with states, {sum(len(v) for v in districts.values())} Indian districts -> {out} ({out.stat().st_size // 1024} KB)")
