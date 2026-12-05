"""Create a realistic sample week of Coimbatore petitions (fictional people, fictional numbers)."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(49)
OUT = Path(__file__).resolve().parent.parent / "data" / "sample_petitions_week49.csv"

WEST = [16, 17, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 71, 72, 73, 74, 75]
STYLES = ["Ward {n}", "Ward {n}", "Ward-{n}", "W{n}", "வார்டு {n}", "{n}"]


def ward_text():
    n = random.choice(WEST) if random.random() < 0.45 else random.randint(1, 100)
    return random.choice(STYLES).format(n=n)


WARDS = [ward_text() for _ in range(400)]
NAMES = ["Priya R", "Arun K", "Karthik S", "Meena V", "Senthil M", "Lakshmi P", "Rafiq A", "Divya N",
         "Murugan T", "Anitha G", "Joseph D", "Kavitha B", "Saravanan L", "Fathima S", "Gopal R", "Revathi K"]
PLACES = ["Sathy Road", "Mettupalayam Road", "Avinashi Road", "Kamarajar Street", "Bharathi Nagar",
          "Nehru Street", "Thiruvalluvar Nagar", "Raja Street", "Gandhi Nagar", "Anna Nagar"]

T = {
 "water_supply": [
  ("en", "No drinking water supply in {p} for {d} days. Please send a tanker, elderly people are suffering."),
  ("en", "Corporation water is coming with bad smell in water near {p}. Kids fell sick, please check contaminated pipe."),
  ("ta", "{p} பகுதியில் {d} நாட்களாக குடிநீர் வரவில்லை. உடனடியாக நடவடிக்கை எடுக்கவும்."),
  ("tg", "Sir {p} la {d} naal aagudhu thanni varala. Lorry kooda vara matengudhu, romba kashtam pls help."),
  ("tg", "Kudineer pipe udanjirukku near {p}, thanni ellam road la poguthu. Seekiram fix pannunga."),
 ],
 "sewage_drainage": [
  ("en", "Sewage overflow from the manhole near {p}. Dirty water is entering into houses. Very urgent!!!"),
  ("en", "Drainage blocked near {p} for {d} days. Mosquitoes everywhere, still no response from anyone."),
  ("ta", "{p} அருகில் சாக்கடை நிரம்பி வீட்டுக்குள் கழிவுநீர் வருகிறது. இன்னும் யாரும் வரவில்லை."),
  ("tg", "Saakadai overflow aagi road full ah naaram near {p}. Innum yaarum vandhu paakala, already complained 3 times."),
 ],
 "roads": [
  ("en", "Big pothole near {p}. Two-wheeler accident happened yesterday, a man fell and was injured."),
  ("en", "Road near {p} was dug for UGD work and not closed for {d} days. Please patch it."),
  ("ta", "{p} சாலையில் பெரிய பள்ளம் உள்ளது. இரவில் விபத்து ஏற்படும் அபாயம்."),
  ("tg", "{p} road la periya pallam irukku, school bus pogumbodhu romba risk. Konjam seekiram tar podunga."),
 ],
 "streetlights": [
  ("en", "Streetlights not working near {p} for {d} days. Road is completely dark, ladies afraid to walk at night."),
  ("en", "Live wire hanging from the streetlight pole near {p}. Electric shock risk to children. Please come now."),
  ("ta", "{p} தெருவில் தெருவிளக்கு எரியவில்லை. இரவு முழுவதும் இருட்டாக உள்ளது."),
  ("tg", "Street light vilakku eriyala near {p}, full iruttu. Innum fix pannala, worst service."),
 ],
 "solid_waste": [
  ("en", "Garbage not collected near {p} for {d} days. Bin is overflowing and dogs are spreading it."),
  ("en", "People are burning garbage behind {p} every evening. Smoke is entering our homes."),
  ("ta", "{p} அருகில் குப்பை {d} நாட்களாக அள்ளப்படவில்லை. நாற்றம் தாங்க முடியவில்லை."),
  ("tg", "Kuppai vandi {d} naala varala {p} la. Romba naaram, pls send vandi."),
 ],
 "public_health": [
  ("en", "Many dengue fever cases in our street near {p}. Please do fogging immediately, a child is in hospital."),
  ("en", "Stray dog menace near {p}. A dog bite happened to a school boy this week."),
  ("ta", "{p} பகுதியில் கொசு தொல்லை அதிகம். கொசு மருந்து அடிக்கவும்."),
  ("tg", "Kosu romba jaasthi {p} la, fogging pannunga sir. Kids ku fever varuthu."),
 ],
 "encroachment": [
  ("en", "Shops have encroached the footpath near {p}. Pedestrians are forced to walk on the road."),
  ("en", "Illegal parking blocking the road near {p} every day. Ambulance could not enter yesterday."),
  ("ta", "{p} நடைபாதையில் கடைகள் ஆக்கிரமிப்பு செய்துள்ளன."),
 ],
 "property_tax": [
  ("en", "I paid property tax online but did not get the receipt. Please send the receipt. Assessment no attached."),
  ("en", "Request for name transfer in property tax assessment for my house at {p}. Please tell the process."),
  ("ta", "சொத்து வரி செலுத்தியும் ரசீது வரவில்லை. ரசீது அனுப்பவும்."),
  ("tg", "Property vari kattanum, online la payment fail aagudhu. Eppadi kattanum nu sollunga."),
 ],
}
WEIGHTS = {"water_supply": 44, "sewage_drainage": 40, "roads": 38, "streetlights": 40, "solid_waste": 42,
           "public_health": 30, "encroachment": 18, "property_tax": 24}
CHANNELS = ["whatsapp"] * 5 + ["counter"] * 2 + ["email"] * 2 + ["phone", "twitter"]


def phone():
    return f"9{random.randint(100000000, 999999999)}"


rows = []
start = date(2026, 11, 27)
pid = 1
# planted hotspots so the ward map has a story
plan = [("Ward 45", "sewage_drainage", 9), ("Ward 37", "streetlights", 8), ("Ward 73", "water_supply", 7),
        ("Ward 12", "solid_waste", 6), ("Ward 90", "roads", 6)]
for ward, dept, n in plan:
    for _ in range(n):
        rows.append((ward, dept))
for dept, w in WEIGHTS.items():
    for _ in range(w - sum(n for _, d, n in plan if d == dept)):
        rows.append((random.choice(WARDS), dept))
random.shuffle(rows)

out = []
for ward, dept in rows:
    lang, tpl = random.choice(T[dept])
    text = tpl.format(p=random.choice(PLACES), d=random.choice([2, 3, 4, 5, 6]))
    if random.random() < 0.12:
        text += f" My number is {phone()[:5]} {phone()[5:]}."
    if random.random() < 0.05:
        text += f" Aadhaar {random.randint(2000,9999)} {random.randint(1000,9999)} {random.randint(1000,9999)}."
    out.append({"petition_id": f"CBE-49-{pid:04d}",
                "date": (start + timedelta(days=random.randint(0, 6))).isoformat(),
                "channel": random.choice(CHANNELS), "ward": ward, "petitioner": random.choice(NAMES),
                "contact": phone(), "petition_text": text, "_dept": dept, "_lang": lang})
    pid += 1
# messy rows the validator must drop
truth = [{"petition_id": r["petition_id"], "department": r.pop("_dept"),
          "language": {"en": "English", "ta": "Tamil", "tg": "Tanglish"}[r.pop("_lang")]} for r in out]
with (OUT.parent / "sample_truth.csv").open("w", newline="", encoding="utf-8") as f:
    tw = csv.DictWriter(f, fieldnames=["petition_id", "department", "language"])
    tw.writeheader()
    tw.writerows(truth)
out.append({"petition_id": "CBE-49-BAD1", "date": "not a date", "channel": "whatsapp", "ward": WARDS[0],
            "petitioner": "", "contact": "", "petition_text": "Water problem"})
out.append({"petition_id": "CBE-49-BAD2", "date": "2026-12-01", "channel": "counter", "ward": WARDS[1],
            "petitioner": "", "contact": "", "petition_text": ""})
out.append(dict(out[0]))  # duplicate id

with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["petition_id", "date", "channel", "ward", "petitioner", "contact",
                                      "petition_text"])
    w.writeheader()
    w.writerows(out)
print(f"wrote {len(out)} rows -> {OUT}")
