"""
Dublin area recommender - importable version of "Recommendation system.py" for the web API.

Same data, factors, scoring and explanations as the notebook/terminal script, but:
  * data is read from the repo's Data/ folder (no hardcoded local path),
  * there are no input() prompts - the student's answers are passed to recommend(),
  * results are returned as JSON-friendly dicts instead of printed.
"""
import os

import numpy as np
import pandas as pd

import district_rent
import datastore  # PostgreSQL when DATABASE_URL is set, otherwise the data files

DATA_FOLDER = os.environ.get(
    "DATA_FOLDER",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Data"),
)

# Relative crime score per district (0-100, recorded crime against the Irish town and city rate; 50 = that rate;
# four bands; an estimate from the Garda station areas its residents live in), written by safety_pipeline.py (refreshed weekly by .github/workflows/refresh-safety-data.yml). Shown on each result; not
# used for ranking.
SAFETY_CSV = os.environ.get(
    "SAFETY_CSV",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "safety", "safety_indicators.csv"),
)
# Other safety factors (street lighting, night public transport), from build_safety_context.py.
# Shown with the safety score as context; they are not part of it.
SAFETY_CONTEXT_CSV = os.path.join(os.path.dirname(SAFETY_CSV), "safety_context.csv")
# Area safety score per named neighbourhood (safety_pipeline.py), on the same scale.
SAFETY_NEIGHBOURHOODS_CSV = os.path.join(os.path.dirname(SAFETY_CSV), "safety_neighbourhoods.csv")
# Safety heat map: ED shapes per district (build_safety_map.py), ED scores (safety_pipeline.py) and where each
# named neighbourhood is (build_neighbourhoods.py).
SAFETY_MAP_GEOJSON = os.path.join(os.path.dirname(SAFETY_CSV), "safety_map_areas.geojson")
SAFETY_MAP_DISTRICTS_GEOJSON = os.path.join(os.path.dirname(SAFETY_CSV), "safety_map_districts.geojson")
SAFETY_EDS_CSV = os.path.join(os.path.dirname(SAFETY_CSV), "safety_eds.csv")
# The Garda station areas that make up each district's score, with their share of the district's residents.
DISTRICT_STATIONS_CSV = os.path.join(os.path.dirname(SAFETY_CSV), "district_station_shares.csv")
NEIGHBOURHOOD_PLACES_CSV = os.path.join(os.path.dirname(SAFETY_CSV), "neighbourhoods.csv")

# Student residences per district, from OpenStreetMap plus a hand-checked list (build_accommodation.py). Rent listings aren't stored:
# each result links to Daft.ie / Rent.ie searches for its district instead.
RESIDENCES_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "accommodation",
                              "student_residences.csv")
# Published prices for the residences (operators' and universities' own pages, checked by hand; see the Source and
# Checked columns). Weekly prices are turned into monthly ones (x 52 / 12). Residences without published prices
# (Trinity's own halls, some DCU blocks, operators that only quote on request) are listed without one.
RESIDENCE_PRICES_CSV = os.path.join(os.path.dirname(RESIDENCES_CSV), "student_residence_prices.csv")
# The same prices split by room type (shared/twin room, private room, studio), where the residence shows them separately.
RESIDENCE_ROOMS_CSV = os.path.join(os.path.dirname(RESIDENCES_CSV), "student_residence_rooms.csv")
# Student room type -> (accommodation key, label, how to say it in a sentence)
STUDENT_ROOM_TYPES = {
    "shared": ("student_shared", "Student Accommodation · Shared Room", "a shared room in student accommodation"),
    "private": ("student_private", "Student Accommodation · Private Room", "a private room in student accommodation"),
    "studio": ("student_studio", "Student Accommodation · Studio", "a studio in student accommodation"),
}
WEEKS_PER_MONTH = 52 / 12

# Same commute file as "Recommendation system.py" (all universities). Until it's
# uploaded to Data/, fall back to the TU Dublin Grangegorman-only file.
COMMUTE_FILES = ["Dublin_D1_D24_All_University_Commutes_clean_updated.csv", "Commute_TUD_Grangegorman.csv"]
# Commute times calculated with OpenTripPlanner by Backend/tools/build_commute_matrix.py. When the
# file exists it replaces the Journey Planner export and the cycling estimate below.
OTP_COMMUTE_FILE = "commute_otp.csv"
# Universities added after the original landmark file (their journeys are only in the OTP files, added with
# tools/build_commute_matrix.py --university ...): campus location for the map and the results page.
# Keep in step with NEW_UNIVERSITIES in tools/build_commute_matrix.py.
NEW_UNIVERSITY_LOCATIONS = {
    "Maynooth University": (53.3842, -6.6010),  # North Campus, Maynooth, Co. Kildare
}
# The same for the safety data's neighbourhoods (build_commute_matrix.py --neighbourhoods). Until it
# exists, a neighbourhood uses the times of the nearest commute point in its district.
NEIGHBOURHOOD_COMMUTE_FILE = "commute_otp_neighbourhoods.csv"
# County Dublin areas (A and K Eircodes): OTP times from each of their places (build_commute_matrix.py --county)
# and their census, rent and safety figures (build_county_areas.py). An area is recommended once it has both.
COUNTY_COMMUTE_FILE = "commute_otp_county.csv"
COUNTY_AREAS_FILE = "county_dublin_areas.csv"
COUNTY_CENSUS = ["LEA", "Population", "Age_20_29", "Students", "Non_Irish_%", "Apartments_%", "Internet_Access_%"]
# Daft.ie / Rent.ie place names used in their search addresses, for the County Dublin areas
COUNTY_SEARCH_PLACES = {
    "A41": "ballyboughal", "A42": "garristown", "A45": "oldtown", "A94": "blackrock", "A96": "dun-laoghaire",
    "K32": "balbriggan", "K34": "skerries", "K36": "malahide", "K45": "lusk", "K56": "rush", "K67": "swords",
    "K78": "lucan",
}

AREA_CODES_ROOMS = ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11", "D12", "D13", "D14",
                    "D15", "D16", "D17", "D18", "D20", "D22", "D24"]
AREA_CODES_AMENITIES = AREA_CODES_ROOMS
AREAS = AREA_CODES_AMENITIES

# Rent (rooms and apartments) is the district profile's figure for each area, from district_rent.py, so the
# results page, the district profile and the AI assistant always show the same rent. Every part of a
# district uses its district's figure.

# "group" factors are scored as one category by default (the average of their
# amenities' 0-1 sub-scores). A student can instead rate a category's "items"
# separately; those items then replace the category in the scoring as individual
# factors - same as "Recommendation system.py".
FACTORS = [
    {"name": "Rent",                   "column": "Rent",               "kind": "rent"},
    {"name": "Commute",                "column": "Commute Minutes",    "kind": "commute"},
    {"name": "Shopping & Groceries",   "column": "Shopping & Groceries",
     "kind": "group", "noun": "shopping and grocery options",
     "items": [{"name": "Supermarkets",   "column": "Supermarkets",   "noun": "supermarkets"},
               {"name": "Grocery Shops",  "column": "Groceries",      "noun": "convenience and grocery shops"},
               {"name": "Shopping Malls", "column": "Shopping_Malls", "noun": "shopping centres"}]},
    {"name": "Restaurants",            "column": "Restaurants",        "kind": "count", "noun": "restaurants"},
    {"name": "Healthcare",             "column": "Healthcare",
     "kind": "group", "noun": "healthcare amenities",
     "items": [{"name": "Hospitals",  "column": "Hospitals",  "noun": "hospitals"},
               {"name": "Pharmacies", "column": "Pharmacies", "noun": "pharmacies"}]},
    {"name": "Recreation & Wellness",  "column": "Recreation & Wellness",
     "kind": "group", "noun": "recreation and wellness amenities",
     "items": [{"name": "Gyms",  "column": "Gyms",  "noun": "gyms"},
               {"name": "Parks", "column": "Parks", "noun": "parks"}]},
    # Each place's relative crime score from safety_pipeline.py (0-100, 50 = the Irish towns and cities rate)
    {"name": "Safety",                 "column": "Safety Score",       "kind": "safety"},
]
# Factors a search may leave out (older searches were made before they existed); left out = not important
OPTIONAL_FACTORS = {"Safety"}
for _factor in FACTORS:
    if _factor["kind"] == "group":
        _factor["columns"] = [item["column"] for item in _factor["items"]]
ITEM_FACTORS = [dict(item, kind="count") for f in FACTORS if f["kind"] == "group" for item in f["items"]]
FACTOR_LOOKUP = {f["name"]: f for f in FACTORS + ITEM_FACTORS}
AMENITY_COLUMNS = [item["column"] for item in ITEM_FACTORS] + [f["column"] for f in FACTORS if f["kind"] == "count"]

# How a student can travel. Each key is a minutes column in data["commute_points"].
TRAVEL_MODES = {"public_transport": "by public transport", "walk": "on foot", "cycle": "by bike"}
CYCLING_KMH = 15  # typical city cycling speed, applied to the walking route distance
# Route distance column in data["commute_points"] for each travel mode
MODE_DISTANCE = {"public_transport": "Distance_km", "walk": "Walking km", "cycle": "Cycle km"}

# Scoring scales. Every score is 0-1 and comes from the area's own value, not from its rank among the
# areas being compared, so a score means the same in every search.
AMENITY_RADIUS_KM = 1.0       # everyday amenities counted within ~12 minutes' walk of a place
# ... but hospitals and shopping centres are trips, not walks, so they count from further away
AMENITY_RADIUS_OVERRIDES_KM = {"Hospitals": 3.0, "Shopping_Malls": 2.0}
# How many of each amenity within reach is "enough for daily life" and scores 1. More than that doesn't help:
# a student needs a couple of supermarkets nearby, not twenty, so quieter suburbs aren't marked down for it.
AMENITY_ENOUGH = {"Supermarkets": 2, "Groceries": 3, "Shopping_Malls": 1, "Restaurants": 5,
                  "Hospitals": 1, "Pharmacies": 2, "Gyms": 1, "Parks": 2}
COMMUTE_BEST_MIN = 10         # 10 minutes or less scores 1 ...
COMMUTE_WORST_MIN = 60        # ... falling to 0 at an hour (or at the student's own limit, if lower)
# Safety is scored against the benchmark the safety score itself uses (50 = the recorded-crime rate of Ireland's
# towns and cities), the same distance either side: 20 (four times that rate) scores 0, 80 (a quarter of it)
# scores 1. The old 30-60 scale was fitted to Dublin's own lowest and highest districts, so the areas around the
# city-centre campuses scored close to 0 and safety outweighed a 20-minute difference in commute.
SAFETY_WORST = 20
SAFETY_BEST = 80
RENT_COMFORT = 0.75           # rent at 75% of the budget or less scores 1 ...
RENT_LIMIT = 1.5              # ... falling to 0 at 150% of the budget
# A commute point this close to a named neighbourhood is the same place, so only the neighbourhood is kept
SAME_PLACE_KM = 0.5
# A long commute is close to a dealbreaker, so the whole match score shrinks from 30 minutes, down to half at
# 90 minutes - many amenities can't make up for it. How strongly depends on how much commute matters to the
# student: fully for "Very important", 2/3 for "Important", 1/3 for "Slightly important".
LONG_COMMUTE_FROM_MIN = 30
LONG_COMMUTE_TO_MIN = 90
LONG_COMMUTE_KEEP = 0.5
# Walking or cycling: when even the best results are longer than this, the results say public transport may suit better
LONG_TRIP_WARNING_MIN = 60
# Rent above the budget is the same: the student said that's what they can spend, so the whole match score
# shrinks from the budget down to 40% at 50% over it (fully for "Very important" rent, 2/3 "Important",
# 1/3 otherwise - the budget is still a limit even when cheap rent isn't a priority).
OVER_BUDGET_LIMIT = 1.5
OVER_BUDGET_KEEP = 0.4


# How the importance sliders become weights: the slider value to this power, as a share of the total. With 2,
# a factor rated 10 counts four times one rated 5 (not twice), so the student's top priorities decide the
# ranking. Slider ratings on their own are too even: moving one from 5 to 10 barely changed the top 3
# (Docs/RECOMMENDATION_LOGIC.md has the measurements and the references).
IMPORTANCE_POWER = 2
# Straight-line km a neighbourhood is further from (or nearer to) the university than the commute point whose
# time it borrows, turned into minutes at these speeds. Each is the speed that best predicts the 4,765
# neighbourhood journeys that do have their own OpenTripPlanner time from their nearest commute point's time.
ESTIMATE_KMH = {"walk": 3.7, "cycle": 12.0, "public_transport": 20.0}
ESTIMATE_DETOUR = 1.3  # route km per straight-line km


RATING_LABELS = {1: "Very important", 2: "Important", 3: "Slightly important", 4: "Not important"}
RATING_TO_WEIGHT = {1: 3, 2: 2, 3: 1, 4: 0}
# The website asks for importance on a 0-10 slider (0 = not important, 10 = very important); the older
# 4-step ratings map onto the same scale (Very important = 10, Important = 6.7, Slightly = 3.3, Not = 0)
MAX_IMPORTANCE = 10
RATING_TO_IMPORTANCE = {rating: weight * MAX_IMPORTANCE / max(RATING_TO_WEIGHT.values())
                        for rating, weight in RATING_TO_WEIGHT.items()}
IMPORTANT_FROM = 4  # 4 and up counts as something the student said matters to them


def importance_label(value):
    """The words for a 0-10 importance (shown next to each factor on the results page)."""
    if value <= 0:
        return "Not important"
    if value < IMPORTANT_FROM:
        return "Slightly important"
    if value < 8:
        return "Important"
    return "Very important"


class RecommendationError(Exception):
    """Raised when the student's input can't produce a recommendation."""


def _clean_columns(df):
    df.columns = df.columns.str.strip()
    return df


def _path(name):
    return os.path.join(DATA_FOLDER, name)


def _none_if_nan(value):
    if value is None:
        return None
    if isinstance(value, (float, np.floating)) and np.isnan(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value


# 1. LOAD DATA (once, at server start)

def _round_or_none(value, digits=0):
    value = _none_if_nan(value)
    return None if value is None else round(float(value), digits) if digits else round(float(value))


def _percent(value):
    value = _none_if_nan(value)
    return None if value is None else round(float(value) * 100)


CRIME_GROUPS = ("violent", "robbery", "burglary_theft", "public_order", "damage")


def _crime(row, prefix=""):
    """{group: incidents per 1,000 people a year} from a pipeline row (prefix 'ireland_' for the Irish reference)."""
    return {g: _round_or_none(row.get(f"{prefix}{g}_per_1k"), 1) for g in CRIME_GROUPS}


def load_neighbourhoods(path=SAFETY_NEIGHBOURHOODS_CSV):
    """{area: [neighbourhood safety figures, safest first]}; {} if the file isn't there."""
    if not datastore.exists(path):
        return {}
    nb = datastore.read_csv(path).sort_values(["safety_index_0_100", "Neighbourhood"], ascending=[False, True])
    return {
        area: [{"name": row.get("Label", row["Neighbourhood"]),
                "score": _round_or_none(row["safety_index_0_100"], 1),
                "station": str(row["Station"]).title(),
                "check_street": bool(row.get("check_street", False)),
                "tier": _none_if_nan(row.get("tier")),
                "crime_per_1k": _crime(row),
                "garda_nearest_km": _round_or_none(row.get("garda_nearest_km"), 1)}
               for _, row in group.iterrows()]
        for area, group in nb.groupby("District", sort=False)
    }


def load_safety(path=SAFETY_CSV, context_path=SAFETY_CONTEXT_CSV, neighbourhoods_path=SAFETY_NEIGHBOURHOODS_CSV):
    """{area: safety figures} from safety_indicators.csv (+ context and neighbourhoods if present); {} without the first."""
    if not datastore.exists(path):
        return {}
    neighbourhoods = load_neighbourhoods(neighbourhoods_path)
    parts = {}
    if datastore.exists(DISTRICT_STATIONS_CSV):
        for area, group in datastore.read_csv(DISTRICT_STATIONS_CSV).groupby("District"):
            parts[area] = [{"station": r["Station"].title(), "share_pct": _percent(r["share"]),
                            "score": _round_or_none(r["station_score"], 1)} for _, r in group.iterrows()]
    safety = datastore.read_csv(path)
    if datastore.exists(context_path):
        context = datastore.read_csv(context_path)[["District", "lit_share_tagged", "night_transit_coverage"]]
        safety = safety.merge(context, on="District", how="left")
    out = {}
    for _, row in safety.iterrows():
        out[row["District"]] = {
            "index": _round_or_none(row.get("safety_index_0_100"), 1),
            "tier": _none_if_nan(row.get("tier")),
            "main_station": _none_if_nan(row.get("main_station")),
            "main_station_pct": _percent(row.get("main_station_share")),
            "station_areas": parts.get(row["District"], []),
            "check_street_pct": _percent(row.get("check_street_share")),
            "areas_to_check": [n["name"] for n in neighbourhoods.get(row["District"], []) if n.get("check_street")],
            "crime_per_1k": _crime(row),
            "ireland_crime_per_1k": _crime(row, "ireland_"),
            "crime_period": _none_if_nan(row.get("crime_reference_period")),
            "garda_nearest_km": _round_or_none(row.get("garda_nearest_km"), 1),
            "lit_streets_pct": _percent(row.get("lit_share_tagged")),
            "night_transit_pct": _percent(row.get("night_transit_coverage")),
            "neighbourhoods": neighbourhoods.get(row["District"], []),
        }
    return out


def _bounds(features):
    xs, ys = [], []

    def walk(coords):
        if isinstance(coords[0], (int, float)):
            xs.append(coords[0])
            ys.append(coords[1])
        else:
            for c in coords:
                walk(c)
    for f in features:
        walk(f["geometry"]["coordinates"])
    return [min(xs), min(ys), max(xs), max(ys)]


def load_safety_maps(shapes_path=SAFETY_MAP_GEOJSON, eds_path=SAFETY_EDS_CSV,
                     places_path=NEIGHBOURHOOD_PLACES_CSV, neighbourhoods_path=SAFETY_NEIGHBOURHOODS_CSV,
                     outlines_path=SAFETY_MAP_DISTRICTS_GEOJSON):
    """{area: heat map} - the district's ED areas with their safety scores, its outline (or None), and its named
    neighbourhoods (name, score, lon/lat) for labels. {} if the shapes or ED scores aren't there."""
    if not (datastore.exists(shapes_path) and datastore.exists(eds_path)):
        return {}
    shapes = datastore.read_geojson(shapes_path)["features"]
    eds = datastore.read_csv(eds_path).set_index("ED_GUID")
    places = {}
    if datastore.exists(places_path) and datastore.exists(neighbourhoods_path):
        nb = datastore.read_csv(neighbourhoods_path).merge(
            datastore.read_csv(places_path)[["District", "Neighbourhood", "lon", "lat"]], on=["District", "Neighbourhood"])
        for area, group in nb.groupby("District"):
            places[area] = [{"name": r.get("Label", r["Neighbourhood"]), "score": _round_or_none(r["safety_index_0_100"], 1),
                             "tier": _none_if_nan(r.get("tier")),
                             "check_street": bool(r.get("check_street", False)),
                             "lon": r["lon"], "lat": r["lat"]} for _, r in group.iterrows()]
    outlines = {}
    if datastore.exists(outlines_path):
        outlines = {o["properties"]["District"]: o["geometry"]
                    for o in datastore.read_geojson(outlines_path)["features"]}
    maps = {}
    for f in shapes:
        guid = f["properties"]["ED_GUID"]
        if guid not in eds.index:
            continue
        ed = eds.loc[guid]
        feature = {"type": "Feature", "geometry": f["geometry"], "properties": {
            "ed": f["properties"]["ED"].title(),
            "score": _round_or_none(ed["safety_index_0_100"], 1),
            "tier": _none_if_nan(ed.get("tier")),
            "check_street": bool(ed.get("check_street", False)),
            **{f"{g}_per_1k": _round_or_none(ed.get(f"{g}_per_1k"), 1) for g in CRIME_GROUPS},
            "garda_nearest_km": _round_or_none(ed.get("garda_nearest_km"), 1)}}
        maps.setdefault(f["properties"]["District"], []).append(feature)
    return {area: {"areas": {"type": "FeatureCollection", "features": features},
                   "bounds": _bounds(features),
                   "outline": outlines.get(area),
                   "places": places.get(area, [])}
            for area, features in maps.items()}


def load_residence_prices(path=RESIDENCE_PRICES_CSV):
    """{residence name: price info}: monthly from/to (euro), weekly from/to when quoted weekly, room types, notes,
    source page and date checked. {} if the file isn't there."""
    if not datastore.exists(path):
        return {}
    prices = {}
    for _, r in datastore.read_csv(path).iterrows():
        wf, wt = _none_if_nan(r["Weekly_From"]), _none_if_nan(r["Weekly_To"])
        mf, mt = _none_if_nan(r["Monthly_From"]), _none_if_nan(r["Monthly_To"])
        if mf is None and wf is not None:
            mf = float(wf) * WEEKS_PER_MONTH
        if mt is None and wt is not None:
            mt = float(wt) * WEEKS_PER_MONTH
        if mf is None:
            continue
        prices[r["Name"]] = {
            "monthly_from": round(float(mf)), "monthly_to": round(float(mt)) if mt is not None else None,
            "weekly_from": float(wf) if wf is not None else None, "weekly_to": float(wt) if wt is not None else None,
            "room_types": _none_if_nan(r["Room_Types"]), "notes": _none_if_nan(r["Notes"]),
            "source": _none_if_nan(r["Source"]), "checked": _none_if_nan(r["Checked"]),
            # "operator": the operator's or university's own site; "listing": student-housing listing sites
            "source_type": _none_if_nan(r.get("Source_Type")) or "operator",
        }
    return prices


def load_residence_rooms(path=RESIDENCE_ROOMS_CSV):
    """{residence name: {"shared"|"private"|"studio": price}}, monthly from/to (euro) and weekly when quoted weekly."""
    if not datastore.exists(path):
        return {}
    rooms = {}
    for _, r in datastore.read_csv(path).iterrows():
        wf, wt = _none_if_nan(r["Weekly_From"]), _none_if_nan(r["Weekly_To"])
        mf, mt = _none_if_nan(r["Monthly_From"]), _none_if_nan(r["Monthly_To"])
        mf = float(mf) if mf is not None else (float(wf) * WEEKS_PER_MONTH if wf is not None else None)
        mt = float(mt) if mt is not None else (float(wt) * WEEKS_PER_MONTH if wt is not None else None)
        if mf is None:
            continue
        rooms.setdefault(r["Name"], {})[r["Category"]] = {
            "monthly_from": round(mf), "monthly_to": round(mt) if mt is not None else None,
            "weekly_from": float(wf) if wf is not None else None, "weekly_to": float(wt) if wt is not None else None,
            "note": _none_if_nan(r["Note"]),
        }
    return rooms


def load_residences(path=RESIDENCES_CSV, prices=None):
    """{area: [student residences]} (name, operator, website, address, lon/lat, price); {} if the file isn't there.
    Residences with a published price come first, cheapest first."""
    if not datastore.exists(path):
        return {}
    prices = load_residence_prices() if prices is None else prices
    rooms = load_residence_rooms()
    res = datastore.read_csv(path)
    out = {}
    for area, group in res.groupby("District"):
        items = [{"name": r["Name"], "operator": _none_if_nan(r["Operator"]), "website": _none_if_nan(r["Website"]),
                  "address": _none_if_nan(r.get("Address")), "lon": _none_if_nan(r["lon"]), "lat": _none_if_nan(r["lat"]),
                  "approximate_position": str(r.get("Position", "")).startswith("street"),
                  "price": prices.get(r["Name"]), "rooms": rooms.get(r["Name"], {})}
                 for _, r in group.iterrows()]
        items.sort(key=lambda x: (x["price"] is None, x["price"]["monthly_from"] if x["price"] else 0))
        out[area] = items
    return out


def _assign_residence_parts(residences, parts):
    """Give each residence the neighbourhood (part) of its district nearest to it, so student accommodation can be
    scored where the residences actually are rather than across the whole district."""
    for area, items in residences.items():
        own = parts[(parts["Area"] == area) & parts["Origin_Latitude"].notna()]
        for x in items:
            x["part"] = None
            if own.empty or x.get("lat") is None or x.get("lon") is None:
                continue
            dist = _km(float(x["lat"]), float(x["lon"]), own["Origin_Latitude"], own["Origin_Longitude"])
            x["part"] = own["Part"].iloc[int(np.argmin(dist))]


def student_room_kind(accommodation):
    """'shared' | 'private' | 'studio' for a student room type, None for any student room (or not student)."""
    return next((kind for kind, (key, _, _) in STUDENT_ROOM_TYPES.items() if key == accommodation), None)


# A university's own residences are for its own students (Trinity Hall isn't offered to UCD students):
# operator -> the universities (as named in the questionnaire) whose students can live there
UNIVERSITY_RESIDENCES = {
    "Trinity College Dublin": ("Trinity College Dublin",),
    "University College Dublin": ("University College Dublin - Belfield",),
    "Dublin City University": ("Dublin City University - Glasnevin", "DCU - St Patrick's Campus"),
    "Royal College of Surgeons in Ireland": ("Royal College of Surgeons Ireland",),
    "Griffith College": ("Griffith College Dublin",),
}


def open_to(residence, university):
    """False for a residence that only takes another university's students."""
    only = UNIVERSITY_RESIDENCES.get(residence.get("operator"))
    return not only or not university or university in only


def student_part_prices(residences, kind=None, university=None):
    """{(area, part): (cheapest starting monthly price, number of residences)} for the residences in each
    neighbourhood that publish a price for this room type (any room when kind is None) and that take students
    of this university."""
    found = {}
    for area, items in residences.items():
        for x in items:
            price = x.get("rooms", {}).get(kind) if kind else x.get("price")
            if not price or not x.get("part") or not open_to(x, university):
                continue
            key = (area, x["part"])
            low, n = found.get(key, (np.inf, 0))
            found[key] = (min(low, price["monthly_from"]), n + 1)
    return found


def student_accommodation_rent(residences, room_type=None):
    """Typical student-residence rent per district: the median starting monthly price of its residences that
    publish one (for one room type when given), and how many residences that is based on."""
    rent, count = {}, {}
    for area, items in residences.items():
        if room_type:
            starts = [x["rooms"][room_type]["monthly_from"] for x in items if room_type in x.get("rooms", {})]
        else:
            starts = [x["price"]["monthly_from"] for x in items if x.get("price")]
        if starts:
            rent[area] = float(np.median(starts))
            count[area] = len(starts)
    return pd.Series(rent, dtype=float), pd.Series(count, dtype=int)


def load_county(university_points):
    """County Dublin areas that have commute times: (commute points in the same columns as the districts',
    area figures). Both are empty when the files aren't there, so the recommender still works without them."""
    commute_path, areas_path = _path(COUNTY_COMMUTE_FILE), _path(COUNTY_AREAS_FILE)
    if not (datastore.exists(commute_path) and datastore.exists(areas_path)):
        return pd.DataFrame(), pd.DataFrame()
    areas = datastore.read_csv(areas_path)
    otp = datastore.read_csv(commute_path)
    otp = otp[otp["Area"].isin(areas["Area"])]
    keys = ["Area", "Direction", "Landmark", "University"]
    coords = otp.groupby(keys)[["Origin_Latitude", "Origin_Longitude"]].first()
    minutes = otp.pivot_table(index=keys, columns="Mode", values="Minutes")
    km = otp.pivot_table(index=keys, columns="Mode", values="Distance_km")
    points = coords.join(minutes)
    for mode, km_column in MODE_DISTANCE.items():
        if mode not in points:
            points[mode] = np.nan
        points[km_column] = km[mode] if mode in km else np.nan
    points = points.reset_index().merge(university_points, on="University", how="left")
    points["Travel_Time_Min"] = points["public_transport"]
    points["Walking Minutes"] = points["walk"]
    # only places with a public transport or walking time count (some rural places have no route in OTP's map)
    points = points[points["public_transport"].notna() | points["walk"].notna()]
    return points, areas[areas["Area"].isin(points["Area"])].reset_index(drop=True)


def county_safety(county):
    """{area: safety figures} for the County Dublin areas, shaped like load_safety()'s."""
    out = {}
    for _, row in county.iterrows():
        out[row["Area"]] = {
            "index": _round_or_none(row.get("Safety_Score"), 1), "tier": None,
            "main_station": _none_if_nan(row.get("Main_Station")),
            "main_station_pct": _percent(row.get("Main_Station_Share")),
            "station_areas": [], "check_street_pct": None, "areas_to_check": [],
            "crime_per_1k": _crime(row), "ireland_crime_per_1k": _crime(row, "ireland_"),
            "crime_period": None, "garda_nearest_km": _round_or_none(row.get("Garda_Nearest_km"), 1),
            "lit_streets_pct": None, "night_transit_pct": None, "neighbourhoods": [],
        }
    return out


def search_links(area, accommodation, budget):
    """Rental searches for the district on Daft.ie and Rent.ie, both filtered to the budget and room type."""
    n = area[1:].lower()  # "D6W" -> "6w"
    budget = int(budget)
    town = COUNTY_SEARCH_PLACES.get(area)
    if town:  # County Dublin areas are searched by their main town
        if accommodation in ("shared_room", "private_room") or accommodation.startswith("student"):
            daft = f"https://www.daft.ie/sharing/{town}-dublin?rentalPrice_to={budget}"
            rent_ie = f"https://www.rent.ie/rooms-to-rent/renting_dublin/{town}/rent_0-{budget}/"
            what = "Rooms"
        else:
            beds = 1 if accommodation == "one_bed" else 2
            daft = (f"https://www.daft.ie/property-for-rent/{town}-dublin?rentalPrice_to={budget}"
                    f"&numBeds_from={beds}&numBeds_to={beds}")
            rent_ie = f"https://www.rent.ie/houses-to-let/renting_dublin/{town}/{beds}_beds/rent_0-{budget}/"
            what = f"{beds}-bed homes"
        label = f"{what} in {town.replace('-', ' ').title()} up to €{budget:,}"
        return [{"site": "Daft.ie", "label": label, "url": daft}, {"site": "Rent.ie", "label": label, "url": rent_ie}]
    if accommodation in ("shared_room", "private_room") or accommodation.startswith("student"):
        daft = f"https://www.daft.ie/sharing/dublin-{n}-dublin?rentalPrice_to={budget}"
        rent_ie = f"https://www.rent.ie/rooms-to-rent/renting_dublin/dublin-{n}/rent_0-{budget}/"
        what = "Rooms"
    else:
        beds = 1 if accommodation == "one_bed" else 2
        daft = (f"https://www.daft.ie/property-for-rent/dublin-{n}-dublin?rentalPrice_to={budget}"
                f"&numBeds_from={beds}&numBeds_to={beds}")
        rent_ie = f"https://www.rent.ie/houses-to-let/renting_dublin/dublin-{n}/{beds}_beds/rent_0-{budget}/"
        what = f"{beds}-bed homes"
    label = f"{what} in {area} up to €{budget:,}"
    return [{"site": "Daft.ie", "label": label, "url": daft}, {"site": "Rent.ie", "label": label, "url": rent_ie}]


def load_data():
    # Refreshed weekly from OpenStreetMap by refresh_amenities.py
    places = _clean_columns(datastore.read_csv(_path("amenities_osm.csv")))
    census = _clean_columns(datastore.read_excel(_path("Dublin_Census_Filled.xlsx")))
    ethnicity = _clean_columns(datastore.read_excel(_path("Dublin_Ethnicity_D1_D24.xlsx")))

    commute_file = next(f for f in COMMUTE_FILES if datastore.exists(_path(f)))
    commutes = _clean_columns(datastore.read_csv(_path(commute_file))).rename(columns={"District": "Area"})
    # Several landmark rows per area/university pair - average them into one typical commute.
    commute_by_university = (
        commutes.groupby(["Area", "University"], as_index=False)
        .agg(**{"Commute Minutes": ("Travel_Time_Min", "mean"), "Distance_km": ("Distance_km", "mean")})
    )
    commute_by_university["Distance"] = commute_by_university["Distance_km"].round(1).astype(str) + " km"

    walking = _clean_columns(datastore.read_excel(_path("Dublin_D1_D24_Walking_Distance_and_Time_to_University.xlsx")))
    walking = walking.rename(columns={
        "District": "Area",
        "Walking_Distance_to_University_km": "Walking km",
        "Walking_Time_to_University_Min": "Walking Minutes",
    })

    # One row per landmark (5 per area) and university, with minutes for every travel mode,
    # so each search can work out the commute for the mode and time limit the student picks.
    commute_points = commutes.merge(walking, on=["Area", "Direction", "Landmark", "University"], how="left")
    commute_points["public_transport"] = commute_points["Travel_Time_Min"]
    commute_points["walk"] = commute_points["Walking Minutes"]
    commute_points["cycle"] = commute_points["Walking km"] / CYCLING_KMH * 60
    commute_points["Cycle km"] = commute_points["Walking km"]
    commute_source = "TFI Journey Planner export (public transport) and walking routes; cycling estimated"

    if datastore.exists(_path(OTP_COMMUTE_FILE)):
        otp = _clean_columns(datastore.read_csv(_path(OTP_COMMUTE_FILE)))
        keys = ["Area", "Direction", "Landmark", "University"]
        minutes = otp.pivot_table(index=keys, columns="Mode", values="Minutes")
        km = otp.pivot_table(index=keys, columns="Mode", values="Distance_km")
        commute_points = commute_points.set_index(keys)
        for mode, km_column in MODE_DISTANCE.items():
            if mode in minutes:
                # Where OTP found no route, keep the older figure
                commute_points[mode] = minutes[mode].reindex(commute_points.index).fillna(commute_points[mode])
                commute_points[km_column] = km[mode].reindex(commute_points.index).fillna(commute_points[km_column])
        commute_points = commute_points.reset_index()
        # universities that are only in the OTP file: their own rows, from the same landmarks
        new_keys = minutes.index.difference(commute_points.set_index(keys).index)
        new_keys = new_keys[new_keys.get_level_values("University").isin(NEW_UNIVERSITY_LOCATIONS)]
        if len(new_keys):
            starts = (commute_points.drop_duplicates(["Area", "Direction", "Landmark"])
                      .set_index(["Area", "Direction", "Landmark"])[["Origin_Latitude", "Origin_Longitude"]])
            extra = pd.DataFrame(index=new_keys).reset_index().join(starts, on=["Area", "Direction", "Landmark"])
            extra["Destination_Latitude"] = extra["University"].map(lambda u: NEW_UNIVERSITY_LOCATIONS[u][0])
            extra["Destination_Longitude"] = extra["University"].map(lambda u: NEW_UNIVERSITY_LOCATIONS[u][1])
            for mode, km_column in MODE_DISTANCE.items():
                if mode in minutes:
                    extra[mode] = minutes[mode].reindex(new_keys).to_numpy()
                    extra[km_column] = km[mode].reindex(new_keys).to_numpy()
            extra["Travel_Time_Min"] = extra.get("public_transport")
            commute_points = pd.concat([commute_points, extra], ignore_index=True)
        commute_source = (f"OpenTripPlanner (TFI timetables), public transport arriving by "
                          f"{otp['Arrive_By'].iloc[0][-5:]} on a weekday; calculated {otp['Calculated_At'].iloc[0][:10]}")

    # County Dublin areas with commute times are compared alongside the districts
    university_points = commute_points.drop_duplicates("University")[
        ["University", "Destination_Latitude", "Destination_Longitude"]]
    county_points, county = load_county(university_points)
    if not county_points.empty:
        commute_points = pd.concat([commute_points, county_points], ignore_index=True)
        census = pd.concat([census, county[["Area"] + COUNTY_CENSUS]], ignore_index=True)

    # Amenities near where students would live: the average number within AMENITY_RADIUS_KM of each
    # district's 5 points (the same points the commute is measured from)
    landmarks = commute_points.drop_duplicates(["Area", "Landmark"])[["Area", "Origin_Latitude", "Origin_Longitude"]]
    amenities = (_amenity_counts(landmarks, places).assign(Area=landmarks["Area"].to_numpy())
                 .groupby("Area").mean().reset_index())

    neighbourhood_commute = _load_neighbourhood_commute()
    parts = _district_parts(commute_points, places, prefer_neighbourhoods=not neighbourhood_commute.empty)

    # Rent tables: the district profile's figure for every area (district_rent.py), and where it comes from
    profile_data = district_rent.load_profile_data()
    room_rent, rent_listings, rent_sources = {}, {}, {}
    for search in district_rent.SEARCH_KIND:
        table = district_rent.rent_table(profile_data, search)
        room_rent[search] = pd.Series({area: x["value"] for area, x in table.items()}, dtype=float)
        rent_listings[search] = pd.Series({area: x["listings"] for area, x in table.items() if x["listings"]},
                                          dtype=int)
        for area, x in table.items():
            rent_sources.setdefault(area, {})[search] = x["note"]

    area_data = (
        census
        .merge(amenities, on="Area", how="left")
        .merge(ethnicity, on="Area", how="left")
    )
    for factor in FACTORS:
        if factor["kind"] == "group":
            area_data[factor["column"]] = area_data[factor["columns"]].sum(axis=1, skipna=False)

    agencies_file = _path("letting_agencies.csv")
    if datastore.exists(agencies_file):
        agencies = _clean_columns(datastore.read_csv(agencies_file)).fillna("")
        agencies = agencies.apply(lambda col: col.str.strip())
        agencies["PSRA_Licence"] = agencies["PSRA_Licence"].apply(lambda x: x.zfill(6) if x else "")
    else:
        agencies = pd.DataFrame(columns=["Name", "Areas", "Address", "Website", "PSRA_Licence"])
    safety = load_safety()
    if not county.empty:
        scores = county.set_index("Area")["Safety_Score"]
        is_county = parts["Area"].isin(scores.index)
        parts.loc[is_county, "Safety Score"] = parts.loc[is_county, "Area"].map(scores)
        safety.update(county_safety(county))
    residences = load_residences()
    _assign_residence_parts(residences, parts)
    student_rent, student_counts = student_accommodation_rent(residences)
    student_by_type = {key: (label, *student_accommodation_rent(residences, kind))
                       for kind, (key, label, _) in STUDENT_ROOM_TYPES.items()}
    return {
        "area_data": area_data,
        "agencies": agencies,
        "census": census,
        "ethnicity": ethnicity,
        "walking": walking,
        "commute_by_university": commute_by_university,
        "commute_points": commute_points,
        "commute_source": commute_source,
        # Dublin-wide "enough" level for each amenity, so amenity scores don't depend on the search
        "amenity_targets": {col: float(AMENITY_ENOUGH[col]) for col in AMENITY_COLUMNS},
        # Parts of each district (neighbourhoods and commute points) that are scored individually
        "parts": parts,
        "neighbourhood_commute": neighbourhood_commute,
        # how many listings (rooms, homes) or residences (student accommodation) are behind each area's figure
        "rent_listings": {**rent_listings, "student_accommodation": student_counts,
                          **{key: counts for key, (_, _, counts) in student_by_type.items()}},
        "universities": sorted(set(commute_by_university["University"]) | set(commute_points["University"])),
        "safety": safety,
        "rent_sources": rent_sources,
        "safety_maps": load_safety_maps(),
        "residences": residences,
        "rent_tables": {
            "shared_room": ("Shared Room", room_rent["shared_room"]),
            "private_room": ("Private Room", room_rent["private_room"]),
            "one_bed": ("One Bedroom Apartment", room_rent["one_bed"]),
            "two_bed": ("Two Bedroom Apartment", room_rent["two_bed"]),
            # purpose-built student residences: typical starting price in each district that has them
            "student_accommodation": ("Student Accommodation", student_rent),
            **{key: (label, rent) for key, (label, rent, _) in student_by_type.items()},
        },
    }


def _km(lat, lon, lats, lons):
    """Straight-line km from one point to each of several."""
    lat, lon = np.radians(lat), np.radians(lon)
    lats, lons = np.radians(np.asarray(lats, dtype=float)), np.radians(np.asarray(lons, dtype=float))
    a = np.sin((lats - lat) / 2) ** 2 + np.cos(lat) * np.cos(lats) * np.sin((lons - lon) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def _amenity_counts(points, places, radius_km=AMENITY_RADIUS_KM):
    """Count of each amenity category within radius_km of each point (same index as `points`)."""
    lat1 = np.radians(points["Origin_Latitude"].to_numpy())[:, None]
    lon1 = np.radians(points["Origin_Longitude"].to_numpy())[:, None]
    lat2 = np.radians(places["latitude"].to_numpy())[None, :]
    lon2 = np.radians(places["longitude"].to_numpy())[None, :]
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    km = 6371 * 2 * np.arcsin(np.sqrt(a))  # point x place
    return pd.DataFrame({col: (km[:, (places["category"] == col).to_numpy()] <= _radius(col, radius_km)).sum(axis=1)
                         for col in AMENITY_COLUMNS}, index=points.index)


def _radius(column, default=AMENITY_RADIUS_KM):
    return AMENITY_RADIUS_OVERRIDES_KM.get(column, default)


def _nearby(column, value):
    """'12 within 1 km' for one amenity type; just '12 nearby' for a category that mixes distances."""
    if column in AMENITY_COLUMNS:
        return f"{value:.0f} within {_radius(column):g} km"
    return f"{value:.0f} nearby"


def _singular(noun):
    """'pharmacies' -> 'pharmacy', 'shopping centres' -> 'shopping centre', 'gyms' -> 'gym'."""
    return noun[:-3] + "y" if noun.endswith("ies") else noun[:-1] if noun.endswith("s") else noun


def _group_detail(factor, row):
    """What a group's count is made of, by distance: '5 supermarkets and 20 convenience and grocery shops within
    1 km, 1 shopping centre within 2 km' (the same names as the district profile's Amenities tab)."""
    by_radius = {}
    for item in factor["items"]:
        n = row.get(item["column"])
        if n is None or pd.isna(n):
            continue
        n = round(float(n))
        noun = item["noun"] if n != 1 else _singular(item["noun"])
        by_radius.setdefault(_radius(item["column"]), []).append(f"{n} {noun}")
    parts = [f"{_join_words(things)} within {radius:g} km" for radius, things in sorted(by_radius.items())]
    return ", ".join(parts)


def _same_name(neighbourhood, point):
    """'Phibsborough' is the commute point 'Phibsborough Village', but 'Cabra West' is not the point 'Cabra'."""
    neighbourhood, point = neighbourhood.lower().strip(), point.lower().strip()
    return point == neighbourhood or point.startswith(neighbourhood + " ")


def _district_parts(commute_points, places, prefer_neighbourhoods=False):
    """Named parts of each district a student could live in: the safety data's neighbourhoods plus the commute
    points not within SAME_PLACE_KM of one. Each has the amenities around it, the commute point whose times it
    uses (itself, or a neighbourhood's nearest) and its neighbourhood safety score (display only)."""
    landmarks = (commute_points.drop_duplicates(["Area", "Landmark"])
                 [["Area", "Landmark", "Origin_Latitude", "Origin_Longitude"]]
                 .rename(columns={"Landmark": "Part"}).assign(Kind="landmark").reset_index(drop=True))
    # Two commute points of a district that are one place ('Blanchardstown' and 'Blanchardstown Village', 1 km
    # apart at most) count once
    repeat = [any(_same_name(other["Part"], point["Part"]) and other["Part"] != point["Part"]
                  and _km(point["Origin_Latitude"], point["Origin_Longitude"],
                          [other["Origin_Latitude"]], [other["Origin_Longitude"]])[0] <= 1.0
                  for _, other in landmarks[landmarks["Area"] == point["Area"]].iterrows())
              for _, point in landmarks.iterrows()]
    landmarks = landmarks[~np.array(repeat, dtype=bool)].reset_index(drop=True)
    landmarks["Commute Point"] = landmarks["Part"]
    landmarks["Safety Score"] = np.nan
    columns = ["Area", "Part", "Origin_Latitude", "Origin_Longitude"]
    if datastore.exists(NEIGHBOURHOOD_PLACES_CSV):
        hoods = (datastore.read_csv(NEIGHBOURHOOD_PLACES_CSV)
                 .rename(columns={"District": "Area", "Neighbourhood": "Part",
                                  "lat": "Origin_Latitude", "lon": "Origin_Longitude"})[columns]
                 .drop_duplicates(["Area", "Part"]).assign(Kind="neighbourhood").reset_index(drop=True))
    else:
        hoods = pd.DataFrame(columns=columns + ["Kind"])
    safety = datastore.read_csv(SAFETY_NEIGHBOURHOODS_CSV) if datastore.exists(SAFETY_NEIGHBOURHOODS_CSV) else None
    scores = {} if safety is None else dict(zip(zip(safety["District"], safety["Neighbourhood"]),
                                                safety["safety_index_0_100"]))
    hoods["Safety Score"] = [scores.get(key, np.nan) for key in zip(hoods["Area"], hoods["Part"])]
    hoods["Commute Point"] = None

    # A neighbourhood and a commute point with the same name are one place. Keep the neighbourhood when it has
    # its own OTP times (prefer_neighbourhoods); otherwise keep the point, whose times are exact.
    duplicate = [any(_same_name(hood["Part"], name) for name in landmarks.loc[landmarks["Area"] == hood["Area"], "Part"])
                 for _, hood in hoods.iterrows()]
    same_as_hood = pd.Series(False, index=landmarks.index)
    for (_, hood), dup in zip(hoods.iterrows(), duplicate):
        if dup:
            same = (landmarks["Area"] == hood["Area"]) & landmarks["Part"].map(lambda name: _same_name(hood["Part"], name))
            landmarks.loc[same, "Safety Score"] = hood["Safety Score"]
            same_as_hood |= same
    if not prefer_neighbourhoods:
        hoods = hoods[~np.array(duplicate, dtype=bool)].reset_index(drop=True)

    keep = []
    for area, points in landmarks.groupby("Area"):
        in_area = hoods[hoods["Area"] == area]
        for i, point in points.iterrows():
            if in_area.empty:
                keep.append(i)
                continue
            km = _km(point["Origin_Latitude"], point["Origin_Longitude"],
                     in_area["Origin_Latitude"], in_area["Origin_Longitude"])
            if pd.isna(point["Safety Score"]):
                landmarks.at[i, "Safety Score"] = in_area["Safety Score"].iloc[km.argmin()]
            if km.min() >= SAME_PLACE_KM:
                keep.append(i)
        for j, hood in in_area.iterrows():
            km = _km(hood["Origin_Latitude"], hood["Origin_Longitude"],
                     points["Origin_Latitude"], points["Origin_Longitude"])
            hoods.at[j, "Commute Point"] = points["Part"].iloc[km.argmin()]

    if prefer_neighbourhoods:
        # dropped only now, so neighbourhoods could still use these points as their nearest commute point
        keep = [i for i in keep if not same_as_hood[i]]
    parts = pd.concat([hoods.dropna(subset=["Commute Point"]), landmarks.loc[keep]], ignore_index=True)
    parts = pd.concat([parts, _amenity_counts(parts, places)], axis=1)
    for factor in FACTORS:
        if factor["kind"] == "group":
            parts[factor["column"]] = parts[factor["columns"]].sum(axis=1)
    return parts


def _load_neighbourhood_commute():
    """OTP times for neighbourhoods, if build_commute_matrix.py --neighbourhoods has been run."""
    columns = ["Area", "Part", "University", "Mode", "Minutes", "Distance_km"]
    if not datastore.exists(_path(NEIGHBOURHOOD_COMMUTE_FILE)):
        return pd.DataFrame(columns=columns)
    return _clean_columns(datastore.read_csv(_path(NEIGHBOURHOOD_COMMUTE_FILE))).rename(
        columns={"Neighbourhood": "Part"})[columns]


# 2. SCORING HELPERS

def _scale(series, worst, best):
    """0 at `worst`, 1 at `best`, straight line in between (either direction)."""
    return ((series - worst) / (best - worst)).clip(lower=0, upper=1)


def _euros(amount):
    """Whole euros, rounding halves up like the website does."""
    return f"€{int(abs(amount) + 0.5):,}"


def _factor_columns(factor):
    return factor.get("columns", [factor["column"]])


def _score_column(name):
    factor = FACTOR_LOOKUP[name]
    if factor["kind"] == "rent":
        return "Rent Score"
    if factor["kind"] == "commute":
        return "Commute Score"
    if factor["kind"] == "safety":
        return "Safety Fit"
    if factor["kind"] == "group":
        return f"{factor['name']} Score"
    return f"{factor['column']} Score"


def _join_words(items):
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _compare_word(value, average):
    if abs(value - average) < 1:
        return "about the same as"
    return "more than" if value > average else "less than"


# 3. MAIN ENTRY POINT

def _university_location(data, university):
    points = data["commute_points"]
    row = points[points["University"] == university].iloc[0]
    return {"lat": float(row["Destination_Latitude"]), "lon": float(row["Destination_Longitude"])}


def _part_commutes(data, university, mode):
    """Minutes and km from every part of every district to the university by one travel mode.
    Commute points use their own times; neighbourhoods use their own OTP times when they've been
    calculated, otherwise their nearest commute point's (Commute Estimated)."""
    points = data["commute_points"]
    points = points[(points["University"] == university) & points[mode].notna()].copy()
    points["Minutes"] = points[mode]
    distance_column = MODE_DISTANCE[mode]
    parts = data["parts"].merge(
        points[["Area", "Landmark", "Minutes", distance_column]].rename(
            columns={"Landmark": "Commute Point", distance_column: "Distance_km"}),
        on=["Area", "Commute Point"], how="left")
    parts["Commute Estimated"] = parts["Kind"] == "neighbourhood"
    # A neighbourhood that borrows its nearest commute point's time is rarely the same distance from the
    # university as that point (it can be 2 km nearer or further), so the borrowed time is adjusted for the
    # difference (ESTIMATE_KMH). Neighbourhoods with their own OpenTripPlanner time (below) replace it.
    where = points.drop_duplicates(["Area", "Landmark"]).set_index(["Area", "Landmark"])
    if len(where):
        place = where.iloc[0]
        key = pd.MultiIndex.from_frame(parts[["Area", "Commute Point"]])
        point_km = _km(place["Destination_Latitude"], place["Destination_Longitude"],
                       where["Origin_Latitude"].reindex(key), where["Origin_Longitude"].reindex(key))
        part_km = _km(place["Destination_Latitude"], place["Destination_Longitude"],
                      parts["Origin_Latitude"], parts["Origin_Longitude"])
        further = np.where(parts["Commute Estimated"] & ~np.isnan(point_km), part_km - point_km, 0.0)
        parts["Minutes"] = (parts["Minutes"] + further / ESTIMATE_KMH[mode] * 60).clip(lower=1)
        parts["Distance_km"] = np.maximum(parts["Distance_km"] + further * ESTIMATE_DETOUR, part_km)
    own = data["neighbourhood_commute"]
    own = own[(own["University"] == university) & (own["Mode"] == mode)].set_index(["Area", "Part"])
    if not own.empty:
        key = pd.MultiIndex.from_frame(parts[["Area", "Part"]])
        minutes = own["Minutes"].reindex(key).to_numpy(dtype=float)
        found = ~np.isnan(minutes) & (parts["Kind"] == "neighbourhood").to_numpy()
        parts.loc[found, "Minutes"] = minutes[found]
        parts.loc[found, "Distance_km"] = own["Distance_km"].reindex(key).to_numpy(dtype=float)[found]
        parts.loc[found, "Commute Estimated"] = False
    return parts


def recommend(data, university, budget, accommodation, ratings=None, top_n=3,
              travel_mode="public_transport", max_commute=None, importance=None):
    """
    university:    one of data["universities"], e.g. "TU Dublin - Grangegorman"
    budget:        max monthly budget in euro
    accommodation: shared_room | private_room | one_bed | two_bed | student_accommodation (any room) |
                   student_shared | student_private | student_studio
    importance:    {factor name: 0-10} for every factor (the website's sliders), or instead
    ratings:       {factor name: 1-4} for every factor, as in "Recommendation system.py"
    travel_mode:   public_transport | walk | cycle
    max_commute:   longest commute in minutes the student accepts (None = no limit)
    """
    if university not in data["universities"]:
        raise RecommendationError(
            f"No commute data for '{university}'. Available: {', '.join(data['universities'])}")
    if accommodation not in data["rent_tables"]:
        raise RecommendationError(
            f"Unknown accommodation '{accommodation}'. Use one of: {', '.join(data['rent_tables'])}")
    if travel_mode not in TRAVEL_MODES:
        raise RecommendationError(
            f"Unknown travel mode '{travel_mode}'. Use one of: {', '.join(TRAVEL_MODES)}")
    if importance is None:
        if ratings is None:
            raise RecommendationError("Please say how important each factor is.")
        importance = {name: RATING_TO_IMPORTANCE[int(rating)] for name, rating in ratings.items()}
    importance = {name: float(value) for name, value in importance.items()}
    importance = {**{name: 0.0 for name in OPTIONAL_FACTORS}, **importance}
    unknown = [name for name in importance if name not in FACTOR_LOOKUP]
    if unknown:
        raise RecommendationError(
            f"Unknown factor(s): {', '.join(unknown)}. Use: {', '.join(FACTOR_LOOKUP)}")
    # Every factor needs a rating; a group is rated either as a whole or by all of
    # its items (which then replace it), never both.
    missing = []
    for factor in FACTORS:
        if factor["kind"] != "group":
            if factor["name"] not in importance and factor["name"] not in OPTIONAL_FACTORS:
                missing.append(factor["name"])
            continue
        item_names = [item["name"] for item in factor["items"]]
        rated_items = [name for name in item_names if name in importance]
        if factor["name"] in importance and rated_items:
            raise RecommendationError(
                f"Rate {factor['name']} either as a whole or by {', '.join(item_names)} - not both.")
        if factor["name"] in importance:
            continue
        if rated_items:
            missing.extend(name for name in item_names if name not in importance)
        else:
            missing.append(factor["name"])
    if missing:
        raise RecommendationError(f"Please rate every factor. Missing: {', '.join(missing)}")

    accommodation_name, selected_rent = data["rent_tables"][accommodation]
    # how to say it in a sentence ("a private room", "a room in student accommodation")
    student_phrases = {key: phrase for key, _, phrase in STUDENT_ROOM_TYPES.values()}
    accommodation_phrase = ("a room in student accommodation" if accommodation == "student_accommodation"
                            else student_phrases.get(accommodation, f"a {accommodation_name.lower()}"))
    active_factors = [name for name, value in importance.items() if value > 0]
    # Weights: each slider value to the power IMPORTANCE_POWER (their shares of the total are what count)
    weights = {name: (importance[name] / MAX_IMPORTANCE) ** IMPORTANCE_POWER for name in active_factors}
    if not active_factors:
        raise RecommendationError("You rated every factor as 'Not important', so there is nothing to rank on.")

    census, ethnicity, walking = data["census"], data["ethnicity"], data["walking"]
    mode_words = TRAVEL_MODES[travel_mode]

    # Commute for this search: the chosen travel mode, from every part of every area
    parts = _part_commutes(data, university, travel_mode)
    parts["Walk Faster"] = False
    if travel_mode == "public_transport":
        # Nobody waits for a bus to go somewhere they could walk to sooner, so when walking is quicker
        # (often for places near a city-centre campus) the walk is the public transport answer
        walk = _part_commutes(data, university, "walk").set_index(["Area", "Part"])
        key = pd.MultiIndex.from_frame(parts[["Area", "Part"]])
        walk_minutes = walk["Minutes"].reindex(key).to_numpy(dtype=float)
        transit_minutes = parts["Minutes"].to_numpy(dtype=float)
        # also where there's no public transport time (OTP finds no bus or train for very short trips)
        faster = (walk_minutes <= transit_minutes) | (np.isnan(transit_minutes) & ~np.isnan(walk_minutes))
        parts.loc[faster, "Minutes"] = walk_minutes[faster]
        parts.loc[faster, "Distance_km"] = walk["Distance_km"].reindex(key).to_numpy(dtype=float)[faster]
        parts.loc[faster, "Commute Estimated"] = walk["Commute Estimated"].reindex(key).to_numpy(dtype=bool)[faster]
        parts.loc[faster, "Walk Faster"] = True
    parts = parts.dropna(subset=["Minutes"]).rename(columns={"Minutes": "Commute Minutes"})
    # Every place's commute by each way of travelling, so the results page can show them without a new search
    by_mode = {mode: _part_commutes(data, university, mode).set_index(["Area", "Part"]) for mode in TRAVEL_MODES}

    def commute_by_mode(area, part):
        found = {}
        for mode, table in by_mode.items():
            minutes = table["Minutes"].get((area, part), np.nan)
            km = table["Distance_km"].get((area, part), np.nan)
            walk = by_mode["walk"]["Minutes"].get((area, part), np.nan)
            walk_faster = mode == "public_transport" and pd.notna(walk) and (pd.isna(minutes) or walk <= minutes)
            if walk_faster:  # same rule as above: nobody takes a bus that is slower than walking
                minutes, km = walk, by_mode["walk"]["Distance_km"].get((area, part), np.nan)
            found[mode] = None if pd.isna(minutes) else {
                "minutes": round(float(minutes)), "km": _round_or_none(km, 1), "walk_faster": bool(walk_faster)}
        return found
    parts["Distance"] = parts["Distance_km"].map(lambda km: f"{km:.1f} km" if pd.notna(km) else None)
    parts["Within Limit"] = parts["Commute Minutes"] <= max_commute if max_commute else True
    # District figures (rent, census); amenities and commute come from the parts
    area_data = data["area_data"].drop(columns=[c for c in data["parts"].columns
                                                if c in data["area_data"] and c != "Area"])
    walking = walking[walking["University"] == university]

    # Rent + budget
    area_data["Rent"] = area_data["Area"].map(selected_rent)
    area_data["Rent Listings"] = area_data["Area"].map(data["rent_listings"].get(accommodation, pd.Series(dtype=int)))

    # Keep only areas with data for every factor the student cares about
    needed_columns = []
    for name in active_factors:
        needed_columns.extend(_factor_columns(FACTOR_LOOKUP[name]))
    needed_columns = list(dict.fromkeys(needed_columns + ["Rent"]))
    candidates = parts.merge(area_data, on="Area")  # one row per part, with its district's figures
    candidates = candidates[candidates[needed_columns].notna().all(axis=1)].copy()
    # Rooms and apartments: every part uses its district's figure, the one on the district profile
    candidates["Rent Is For"] = "district"
    if accommodation.startswith("student"):
        # Student residences are scored where they are: each neighbourhood gets the cheapest starting price of
        # its own residences (for the chosen room type), and neighbourhoods without one are left out. So
        # residences right next to a campus are matched with that neighbourhood's short commute.
        prices = student_part_prices(data.get("residences", {}), student_room_kind(accommodation), university)
        keys = list(zip(candidates["Area"], candidates["Part"]))
        candidates["Rent"] = [prices.get(k, (np.nan, 0))[0] for k in keys]
        candidates["Rent Listings"] = [prices.get(k, (np.nan, np.nan))[1] for k in keys]
        candidates["Rent Is For"] = "neighbourhood"
        candidates = candidates[candidates["Rent"].notna()].copy()
        if candidates.empty:
            if prices and travel_mode != "public_transport":
                # residences do publish prices, but none of them has a walking/cycling route to this campus
                # (e.g. Maynooth: every residence is in the city, far too far to walk)
                room = " with this room type" if accommodation != "student_accommodation" else ""
                raise RecommendationError(
                    f"No student residence{room} is close enough to {university} to travel {mode_words}. "
                    "Try public transport, or a shared or private room instead.")
            raise RecommendationError("No student residences publish prices for this room type yet.")
    candidates["Budget Difference"] = candidates["Rent"] - budget
    candidates["Budget Status"] = np.where(candidates["Rent"] <= budget, "Within budget", "Above budget")
    if candidates.empty:
        raise RecommendationError("No area has complete data for your accommodation type and chosen factors.")
    if max_commute:
        # Keep only the parts of each district within the student's limit
        candidates = candidates[candidates["Within Limit"]]
        if candidates.empty:
            if accommodation.startswith("student"):
                # areas are close enough, but none of their student residences (of this room type) is
                raise RecommendationError(
                    f"No student residence{' with this room type' if accommodation != 'student_accommodation' else ''} "
                    f"is within {max_commute} minutes of {university} {mode_words}. "
                    "Try a longer commute, another room type, or a shared or private room instead.")
            raise RecommendationError(
                f"No area is within {max_commute} minutes of {university} {mode_words}. "
                "Try a longer commute or another way to travel.")

    # Scores
    # Scores (0-1, from each area's own values - see the scales at the top of this file)
    candidates["Rent Score"] = _scale(candidates["Rent"], worst=RENT_LIMIT * budget, best=RENT_COMFORT * budget)
    if "Commute" in active_factors:
        worst = min(COMMUTE_WORST_MIN, max_commute) if max_commute else COMMUTE_WORST_MIN
        worst = max(worst, COMMUTE_BEST_MIN + 5)
        candidates["Commute Score"] = _scale(candidates["Commute Minutes"], worst=worst, best=COMMUTE_BEST_MIN)
    candidates["Safety Fit"] = _scale(candidates["Safety Score"], worst=SAFETY_WORST, best=SAFETY_BEST)
    targets = data["amenity_targets"]
    for factor in FACTORS:
        if factor["kind"] == "count":
            col = factor["column"]
            candidates[f"{col} Score"] = _scale(candidates[col], worst=0, best=targets[col])
        elif factor["kind"] == "group":
            sub_cols = []
            for col in factor["columns"]:
                candidates[f"{col} Score"] = _scale(candidates[col], worst=0, best=targets[col])
                sub_cols.append(f"{col} Score")
            candidates[f"{factor['name']} Score"] = candidates[sub_cols].mean(axis=1)

    total_weight = sum(weights.values())
    for name in active_factors:
        candidates[f"{name} Contribution"] = candidates[_score_column(name)] * weights[name] / total_weight * 100
    candidates["Match Score"] = candidates[[f"{n} Contribution" for n in active_factors]].sum(axis=1)
    if "Commute" in active_factors:
        long_commute = 1 - _scale(candidates["Commute Minutes"], worst=LONG_COMMUTE_TO_MIN, best=LONG_COMMUTE_FROM_MIN)
        strength = importance["Commute"] / MAX_IMPORTANCE
        candidates["Commute Penalty"] = 1 - (1 - LONG_COMMUTE_KEEP) * long_commute * strength
        candidates["Match Score"] *= candidates["Commute Penalty"]
    over_budget = 1 - _scale(candidates["Rent"], worst=OVER_BUDGET_LIMIT * budget, best=budget)
    strength = max(importance.get("Rent", 0), MAX_IMPORTANCE / 3) / MAX_IMPORTANCE
    candidates["Budget Penalty"] = 1 - (1 - OVER_BUDGET_KEEP) * over_budget * strength
    candidates["Match Score"] *= candidates["Budget Penalty"]
    # One result per district, shown as its best place for this search: changing the commute limit or the
    # travel mode moves the pick within the district (Blanchardstown -> Clonsilla in D15) rather than
    # filling the top 3 with parts of one district
    candidates = candidates.sort_values("Match Score", ascending=False)
    ranked = candidates.drop_duplicates("Area").reset_index(drop=True)
    ranked["Label"] = ranked["Part"] + " (" + ranked["Area"] + ")"

    averages = ranked[[f["column"] for f in FACTOR_LOOKUP.values() if f["column"] in ranked]].mean()

    # Explanation helpers (closures over this request's state)
    def better_or_worse(name, row):
        factor = FACTOR_LOOKUP[name]
        value, avg = row[factor["column"]], averages[factor["column"]]
        if pd.isna(value) or avg == 0 or abs(value - avg) / abs(avg) < 0.10:
            return 0
        lower_is_better = factor["kind"] in ("rent", "commute")
        better = value < avg if lower_is_better else value > avg
        return 1 if better else -1

    def good_phrase(name, row):
        factor = FACTOR_LOOKUP[name]
        col = factor["column"]
        value = row[col]
        if factor["kind"] == "commute":
            if value == ranked[col].min():
                return f"is the closest to {university} (only {value:.0f} minutes {mode_words})"
            if value <= LONG_COMMUTE_FROM_MIN:
                return f"has a short commute to {university} (about {value:.0f} minutes {mode_words})"
            return f"has a shorter commute to {university} than most areas (about {value:.0f} minutes {mode_words})"
        if factor["kind"] == "rent":
            if value == ranked[col].min():
                return f"is the cheapest area for {accommodation_phrase} (€{value:,.0f} a month)"
            return f"has lower rent than most areas (€{value:,.0f} a month)"
        if factor["kind"] == "safety":
            if value == ranked[col].max():
                return f"is the safest of the areas (safety score {value:.0f}/100)"
            return f"is safer than most areas (safety score {value:.0f}/100)"
        if value == ranked[col].max():
            return f"has the most {factor['noun']} nearby ({_nearby(col, value)})"
        return f"has more {factor['noun']} nearby than most areas ({_nearby(col, value)})"

    def bad_sentence(name, row):
        factor = FACTOR_LOOKUP[name]
        col = factor["column"]
        value = row[col]
        if factor["kind"] == "commute":
            return f"The commute is longer – about {value:.0f} minutes to {university} {mode_words}."
        if factor["kind"] == "rent":
            return f"The rent is higher than in most areas (€{value:,.0f} a month)."
        if factor["kind"] == "safety":
            return f"It has more recorded crime than most areas (safety score {value:.0f}/100)."
        if value == ranked[col].min():
            return f"It has the fewest {factor['noun']} nearby of all the areas ({_nearby(col, value)})."
        return f"It has fewer {factor['noun']} nearby than most areas ({_nearby(col, value)})."

    def short_name(name):
        factor = FACTOR_LOOKUP[name]
        if factor["kind"] == "commute":
            return "a shorter commute"
        if factor["kind"] == "rent":
            return "cheaper rent"
        if factor["kind"] == "safety":
            return "better safety"
        return f"more {factor['noun']}"

    def why_ahead(row_a, row_b, top=2):
        gaps = []
        for name in active_factors:
            gap = row_a[f"{name} Contribution"] - row_b[f"{name} Contribution"]
            if gap > 0.05:
                gaps.append((name, gap))
        gaps.sort(key=lambda x: x[1], reverse=True)
        return [short_name(name) for name, _ in gaps[:top]]

    def explain(position, row):
        lines = []
        n = len(ranked)
        good = [name for name in active_factors if better_or_worse(name, row) == 1]
        good.sort(key=lambda name: importance[name], reverse=True)
        good = good[:3]
        if good:
            sentence = f"{row['Label']} " + _join_words([good_phrase(name, row) for name in good])
            important = [name for name in good if importance[name] >= IMPORTANT_FROM]
            if len(important) == len(good):
                sentence += (", which are all things you said matter to you" if len(good) > 1
                             else ", which you said matters to you")
            lines.append(sentence + ".")

        diff = row["Budget Difference"]
        rent = f"The typical rent is {_euros(row['Rent'])} a month"
        if abs(diff) < 5:
            lines.append(f"{rent}, about the same as your budget.")
        elif diff < 0:
            lines.append(f"{rent}, which is {_euros(diff)} less than your budget.")
        else:
            lines.append(f"{rent}, which is {_euros(diff)} more than your budget.")

        if n > 1:
            if position < n:
                below = ranked.iloc[position]
                reasons = why_ahead(row, below)
                if reasons:
                    lines.append(f"It ranked higher than {below['Label']} because it has {_join_words(reasons)}.")
            if position > 1:
                above = ranked.iloc[position - 2]
                reasons = why_ahead(above, row)
                if reasons:
                    lines.append(f"It ranked lower than {above['Label']} because {above['Part']} has {_join_words(reasons)}.")

        bad = [name for name in active_factors
               if importance[name] >= IMPORTANT_FROM and better_or_worse(name, row) == -1]
        bad.sort(key=lambda name: importance[name], reverse=True)
        for i, name in enumerate(bad[:2]):
            sentence = bad_sentence(name, row)
            opener = "One downside is that " if i == 0 else "Another downside is that "
            lines.append(opener + sentence[0].lower() + sentence[1:])

        if row.get("Commute Penalty", 1) < 0.95:
            lines.append(f"Its long commute (about {row['Commute Minutes']:.0f} minutes {mode_words}) "
                         f"lowers its match score by {(1 - row['Commute Penalty']) * 100:.0f}%.")

        if row["Budget Penalty"] < 0.95:
            lines.append(f"Being over your budget lowers its match score by {(1 - row['Budget Penalty']) * 100:.0f}%.")

        if not good and n > 1:
            lines.insert(0, "This area is about average on the things you care about.")
        return lines

    def profile_stats(row):
        """Census figures for the area (for the result page's charts); None where the data is missing."""
        stats = {"lea": _none_if_nan(row.get("LEA"))}
        if pd.notna(row.get("Population")) and row["Population"] > 0:
            # Census figures are for the wider local electoral area (LEA), not just this district
            stats.update({
                "population": int(row["Population"]),
                "students_pct": round(float(row["Students"] / row["Population"] * 100), 1),
                "dublin_students_pct": round(float(census["Students"].sum() / census["Population"].sum() * 100), 1),
                "young_pct": round(float(row["Age_20_29"] / row["Population"] * 100), 1),
                "dublin_young_pct": round(float(census["Age_20_29"].sum() / census["Population"].sum() * 100), 1),
            })
        if pd.notna(row.get("Non_Irish_%")):
            groups = [c for c in ethnicity.columns if c != "Area" and pd.notna(row.get(c))]
            largest = sorted(groups, key=lambda c: row[c], reverse=True)[:2]
            stats["non_irish_pct"] = round(float(row["Non_Irish_%"]), 1)
            stats["largest_groups"] = [{"name": c.replace(" (%)", ""), "pct": round(float(row[c]), 1)}
                                       for c in largest]  # empty for County Dublin areas (no breakdown)
        if pd.notna(row.get("Apartments_%")):
            stats["apartments_pct"] = round(float(row["Apartments_%"]), 1)
        return stats

    def area_profile(row):
        stats = profile_stats(row)
        lines = []
        if "population" in stats:
            lines.append(f"About {stats['population']:,.0f} people live in the wider {stats['lea']} area.")
            lines.append(f"{stats['students_pct']:.0f}% of people are students – "
                         f"{_compare_word(stats['students_pct'], stats['dublin_students_pct'])} "
                         f"the Dublin average ({stats['dublin_students_pct']:.0f}%).")
            lines.append(f"{stats['young_pct']:.0f}% of people are aged 20–29 – "
                         f"{_compare_word(stats['young_pct'], stats['dublin_young_pct'])} "
                         f"the Dublin average ({stats['dublin_young_pct']:.0f}%).")
        if "non_irish_pct" in stats:
            group_text = " and ".join(f"{g['name']} ({g['pct']:.1f}%)" for g in stats["largest_groups"])
            lines.append(f"{stats['non_irish_pct']:.0f}% of people are not Irish."
                         + (f" The biggest groups are {group_text}." if group_text else ""))
        if "apartments_pct" in stats:
            lines.append(f"{stats['apartments_pct']:.0f}% of homes are apartments.")
        return lines

    def breakdown(row):
        """How the place does on each factor the student rated, most important first (for the result page)."""
        items = []
        for name in sorted(active_factors, key=lambda name: (-importance[name], -row[f"{name} Contribution"])):
            factor = FACTOR_LOOKUP[name]
            value = row[factor["column"]]
            if factor["kind"] == "commute":
                shown = f"{value:.0f} min {TRAVEL_MODES['walk'] if row['Walk Faster'] else mode_words}"
            elif factor["kind"] == "rent":
                shown = f"{_euros(value)}/month"
            elif factor["kind"] == "safety":
                shown = f"Safety score {value:.0f}/100"
            else:
                shown = _nearby(factor["column"], value)
            # what a group's count is made of, e.g. "11 supermarkets and 10 convenience and grocery shops within 1 km"
            detail = _group_detail(factor, row) if factor["kind"] == "group" else None
            items.append({
                "factor": name,
                "importance": importance[name],
                "importance_label": importance_label(importance[name]),
                "score": round(float(row[_score_column(name)]) * 100),  # 0-100: how well it meets the need
                "compared": better_or_worse(name, row),  # 1 better than most areas, 0 about average, -1 worse
                "value": shown,
                "detail": detail or None,
            })
        return items

    def neighbours(position, row):
        """The places ranked just above and below, and what separates them (for the result page)."""
        result = {}
        if position < len(ranked):
            below = ranked.iloc[position]
            result["ahead_of"] = {"name": below["Part"], "area": below["Area"], "rank": position + 1,
                                  "reasons": why_ahead(row, below)}
        if position > 1:
            above = ranked.iloc[position - 2]
            result["behind"] = {"name": above["Part"], "area": above["Area"], "rank": position - 1,
                                "reasons": why_ahead(above, row)}
        return result

    def walking_info(area):
        area_walks = walking[walking["Area"] == area]
        known = area_walks.dropna(subset=["Walking km"])
        if known.empty:
            return None
        places = []
        for _, walk in area_walks.iterrows():
            places.append({
                "landmark": walk["Landmark"],
                "direction": walk["Direction"],
                "km": _none_if_nan(round(walk["Walking km"], 2)) if pd.notna(walk["Walking km"]) else None,
                "minutes": _none_if_nan(round(walk["Walking Minutes"])) if pd.notna(walk["Walking Minutes"]) else None,
            })
        return {
            "average_km": round(float(known["Walking km"].mean()), 2),
            "average_minutes": round(float(known["Walking Minutes"].mean())),
            "places": places,
        }

    # Budget warning (top picks all above budget)
    warning = None
    top = ranked.head(top_n)
    if (top["Budget Status"] == "Above budget").all():
        affordable = ranked[ranked["Budget Status"] == "Within budget"]
        warning = f"None of the top {len(top)} areas fit your €{budget:,.0f} budget for {accommodation_phrase}."
        if not affordable.empty:
            best = affordable.loc[affordable["Match Score"].idxmax()]
            warning += (f" {best['Label']} does fit your budget (€{best['Rent']:,.0f}/month), but ranked lower "
                        f"overall (match score {best['Match Score']:.1f}%) because of your other preferences.")
        else:
            cheapest = ranked.loc[ranked["Rent"].idxmin()]
            warning += (f" The cheapest compared area is {cheapest['Label']} at €{cheapest['Rent']:,.0f}/month "
                        f"(€{cheapest['Rent'] - budget:,.0f} over budget).")
    # Walking or cycling to a far campus (IADT or Maynooth from student residences in the city): even the best
    # matches can be hours away, so say so plainly rather than show a 3-hour walk without comment
    if travel_mode != "public_transport" and not top.empty:
        quickest_top = round(float(top["Commute Minutes"].min()))
        if quickest_top > LONG_TRIP_WARNING_MIN:
            far = (f"Even the closest of these is about {quickest_top} minutes {mode_words} from {university}. "
                   "Public transport may suit you better.")
            warning = f"{warning} {far}" if warning else far

    def commute_info(area):
        """Quickest part of the district (a pin for the map) and how many of its parts are within the limit."""
        in_area = parts[parts["Area"] == area]
        quickest = in_area.loc[in_area["Commute Minutes"].idxmin()]
        return {
            "fastest_from": quickest["Part"],
            "fastest_minutes": round(float(quickest["Commute Minutes"])),
            "lat": float(quickest["Origin_Latitude"]),
            "lon": float(quickest["Origin_Longitude"]),
            "parts": len(in_area),
            "parts_within_limit": int(in_area["Within Limit"].sum()) if max_commute else None,
        }

    uni = _university_location(data, university)

    def residences_for(row):
        """The district's residences with their straight-line distance to the campus, a rough walking time, and
        whether they're in the matched neighbourhood (those first, then nearest to campus)."""
        items = []
        for x in data.get("residences", {}).get(row["Area"], []):
            if not open_to(x, university):
                continue  # another university's own residence
            item = {k: v for k, v in x.items()}
            if x.get("lat") is not None and x.get("lon") is not None:
                km = float(_km(uni["lat"], uni["lon"], [x["lat"]], [x["lon"]])[0])
                item["km_to_university"] = round(km, 2)
                item["walk_minutes"] = int(round(km * 1.3 / 4.8 * 60))  # roads are ~1.3x the straight line, 4.8 km/h
            item["in_matched_part"] = bool(x.get("part")) and x.get("part") == row["Part"]
            items.append(item)
        items.sort(key=lambda i: (not i["in_matched_part"], i.get("km_to_university", 99)))
        return items

    def neighbourhood_info(row):
        """The recommended part of the district, and the district's other good parts."""
        shown = set(zip(top["Area"], top["Part"]))
        others = candidates[(candidates["Area"] == row["Area"])
                            & ~candidates["Part"].map(lambda part: (row["Area"], part) in shown)].head(4)
        return {
            "name": row["Part"],
            "kind": row["Kind"],
            "lat": float(row["Origin_Latitude"]),
            "lon": float(row["Origin_Longitude"]),
            "commute_minutes": round(float(row["Commute Minutes"])),
            # until neighbourhood OTP times exist, a neighbourhood uses its nearest commute point's
            "commute_estimated_from": row["Commute Point"] if row["Commute Estimated"] else None,
            "safety_score": _round_or_none(row["Safety Score"], 1),
            "others": [{"name": other["Part"], "commute_minutes": round(float(other["Commute Minutes"])),
                        "match_score": round(float(other["Match Score"]), 1)} for _, other in others.iterrows()],
        }

    results = []
    for idx, row in top.iterrows():
        position = idx + 1
        results.append({
            "rank": position,
            "area": row["Area"],
            "lea": _none_if_nan(row.get("LEA")),
            "rent": round(float(row["Rent"]), 2),
            # number of listings (or student residences) behind the rent; None for RTB / Daft report averages
            "rent_listings": None if pd.isna(row["Rent Listings"]) else int(row["Rent Listings"]),
            # "district": the district profile's figure; "neighbourhood": student residences in that neighbourhood
            "rent_is_for": row["Rent Is For"],
            # where the district profile's figure comes from, e.g. "median of 13 Daft listings", "RTB 2025 average"
            "rent_source": data.get("rent_sources", {}).get(row["Area"], {}).get(accommodation),
            "budget_status": row["Budget Status"],
            "budget_difference": round(float(row["Budget Difference"]), 2),
            "commute_minutes": None if pd.isna(row["Commute Minutes"]) else round(float(row["Commute Minutes"])),
            # public transport search, but walking is quicker from here (the time and distance are the walk's)
            "walk_faster": bool(row["Walk Faster"]),
            "commute_by_mode": commute_by_mode(row["Area"], row["Part"]),
            "distance": _none_if_nan(row.get("Distance")),
            "neighbourhood": neighbourhood_info(row),
            "commute": commute_info(row["Area"]),
            "match_score": round(float(row["Match Score"]), 1),
            "walking": walking_info(row["Area"]),
            "safety": data.get("safety", {}).get(row["Area"]),
            "places_to_live": {"residences": residences_for(row),
                               "search_links": search_links(row["Area"], accommodation, budget)},
            "why": " ".join(explain(position, row)),
            "profile": " ".join(area_profile(row)),
            # the same explanation as numbers, for charts
            "breakdown": breakdown(row),
            "compared_with": neighbours(position, row),
            "commute_penalty_pct": (round((1 - float(row["Commute Penalty"])) * 100)
                                    if row.get("Commute Penalty", 1) < 0.95 else None),
            "budget_penalty_pct": (round((1 - float(row["Budget Penalty"])) * 100)
                                   if row["Budget Penalty"] < 0.95 else None),
            "profile_stats": profile_stats(row),
        })

    return {
        "university": university,
        "university_location": _university_location(data, university),
        "accommodation": accommodation_name,
        "budget": budget,
        "travel_mode": travel_mode,
        "max_commute": max_commute,
        "commute_source": data["commute_source"],
        "areas_compared": int(ranked["Area"].nunique()),
        "parts_compared": len(candidates),
        "warning": warning,
        "recommendations": results,
    }
