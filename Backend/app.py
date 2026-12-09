import logging
from pathlib import Path
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import datastore

# PostgreSQL if DATABASE_URL is set (copies changed data files first), else the files. Done before the other modules
# are imported, because the assistant (chat.py) reads its data when it is imported.
datastore.connect()

import accounts
import recommender
import routing
import chat
import eircode
import placeinfo
import translator

app = FastAPI(title="Crib Crew – Dublin Area Recommender API", version="1.0")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(routing.router)  # GET /route - journey planner (OpenTripPlanner)
app.include_router(chat.router)  # POST /chat - the site's AI assistant (Claude)
app.include_router(eircode.router)  # GET /eircode/{code} - where any Eircode is (Google Geocoding)
app.include_router(placeinfo.router)  # GET /place-info - opening hours, phone, website of a clicked place (OpenStreetMap)
app.include_router(accounts.router)  # /account - logged-in students' saved searches

DATA = recommender.load_data()
chat.use_recommender_data(DATA)  # the assistant's commute times = the results page's


class RecommendRequest(BaseModel):
    university: str = Field(..., examples=["TU Dublin - Grangegorman"])
    language: str = Field("en", examples=["es"], description="Language code, e.g. en, es, hi, zh-Hans, pt")
    budget: float = Field(..., gt=0, examples=[900])
    accommodation: str = Field(..., examples=["private_room"],
                               description="shared_room | private_room | one_bed | two_bed")
    importance: Optional[Dict[str, float]] = Field(
        None, description="0 = Not important ... 10 = Very important (the website's sliders). "
                          "A category (e.g. Healthcare) can instead be rated by its items "
                          "(e.g. Hospitals, Pharmacies) - see factor_items in /options.",
        examples=[{"Rent": 10, "Commute": 7, "Shopping & Groceries": 7, "Restaurants": 3,
                   "Healthcare": 0, "Recreation & Wellness": 3}])
    ratings: Optional[Dict[str, int]] = Field(
        None, description="Older alternative to importance: 1 = Very important, 2 = Important, "
                          "3 = Slightly important, 4 = Not important.",
        examples=[{"Rent": 1, "Commute": 2, "Shopping & Groceries": 2, "Restaurants": 3,
                   "Healthcare": 4, "Recreation & Wellness": 3}])
    travel_mode: str = Field("public_transport", examples=["public_transport"],
                             description="public_transport | walk | cycle")
    max_commute: Optional[int] = Field(None, gt=0, le=180, examples=[30],
                                       description="Longest commute in minutes the student accepts")


@app.get("/health")
def health():
    county = sorted(set(DATA["commute_points"]["Area"]) - set(recommender.AREAS))
    return {"status": "ok", **datastore.status(), "areas": recommender.AREAS + county}


@app.get("/options")
def options():
    """Everything the frontend needs to build the form."""
    return {
        "universities": DATA["universities"],
        "accommodation": {k: v[0] for k, v in DATA["rent_tables"].items()},
        "factors": [f["name"] for f in recommender.FACTORS],
        "factor_items": {f["name"]: [i["name"] for i in f["items"]]
                         for f in recommender.FACTORS if f["kind"] == "group"},
        "ratings": recommender.RATING_LABELS,
        "travel_modes": list(recommender.TRAVEL_MODES),
    }


@app.get("/universities")
def universities():
    """University locations (the commute destinations), for the journey planner map."""
    points = DATA["commute_points"].groupby("University")[["Destination_Latitude", "Destination_Longitude"]].first()
    return [{"name": name, "lat": float(row.Destination_Latitude), "lon": float(row.Destination_Longitude)}
            for name, row in points.iterrows()]


@app.post("/recommend")
def recommend(req: RecommendRequest):
    if req.importance is None and req.ratings is None:
        raise HTTPException(422, "Send importance (0-10) or ratings (1-4) for every factor")
    if req.importance is not None and any(not 0 <= v <= 10 for v in req.importance.values()):
        raise HTTPException(422, "Each importance must be between 0 and 10")
    if req.importance is None and any(r not in (1, 2, 3, 4) for r in req.ratings.values()):
        raise HTTPException(422, "Each rating must be 1, 2, 3 or 4")
    try:
        result = recommender.recommend(DATA, req.university, req.budget, req.accommodation, req.ratings,
                                       travel_mode=req.travel_mode, max_commute=req.max_commute,
                                       importance=req.importance)
    except recommender.RecommendationError as e:
        raise HTTPException(422, str(e))

    if req.language != "en":
        recs = result["recommendations"]
        texts = [r["why"] for r in recs] + [r["profile"] for r in recs]
        if result.get("warning"):
            texts.append(result["warning"])
        try:
            done = translator.translate(texts, req.language)
        except Exception:
            return result
        for i, r in enumerate(recs):
            r["why"] = done[i]
            r["profile"] = done[len(recs) + i]
        if result.get("warning"):
            result["warning"] = done[-1]
    return result


@app.get("/safety-map/{area}")
def safety_map(area: str):
    """Safety heat map for one district: its Census ED areas with their street safety scores (GeoJSON) and its
    named neighbourhoods. Same scale as the district score: 0-100, 50 = a typical Irish town or city, higher is safer."""
    found = DATA.get("safety_maps", {}).get(area.upper())
    if not found:
        raise HTTPException(404, f"No safety map for {area}")
    return found


class TranslateRequest(BaseModel):
    texts: List[str] = Field(..., max_length=100)
    language: str


@app.post("/translate")
def translate_texts(req: TranslateRequest):
    try:
        return {"translations": translator.translate(req.texts, req.language)}
    except Exception:
        # the details (e.g. a missing TRANSLATOR_KEY setting) go to the server log, not to the browser
        logging.getLogger(__name__).exception("Translation failed")
        raise HTTPException(502, "Translation isn't available right now. Please try again later.")
        

@app.get("/agencies")
def agencies():
    """All letting agencies in our list."""
    return DATA["agencies"].to_dict(orient="records")
FRONTEND_DIR = (Path(__file__).resolve().parent.parent / "Frontend" / "dist")

if FRONTEND_DIR.is_dir():
    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str):
        file = (FRONTEND_DIR / path).resolve()
        if path and file.is_file() and file.is_relative_to(FRONTEND_DIR):
            if file.parent.name == "assets":
                return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, immutable"})
            return FileResponse(file, headers={"Cache-Control": "no-cache"})
        # A file that isn't there (a script, style or image an old page still asks for after a deploy) is a 404,
        # not the home page: the browser would otherwise get HTML where it expects JavaScript.
        if path.startswith("assets/") or "." in Path(path).name:
            raise HTTPException(404, "Not found")
        # An API address asked for with the wrong method (GET /recommend) is a 405, not the website
        if any(getattr(r, "path", None) == "/" + path for r in app.routes if getattr(r, "endpoint", None) is not website):
            raise HTTPException(405, "Method Not Allowed")
        # App routes like /results or /districts are handled by React. no-cache makes
        # browsers re-check index.html, so a new deploy shows up on the next visit.
        return FileResponse(FRONTEND_DIR / "index.html", headers={"Cache-Control": "no-cache"})
else:
    app.get("/")(health)
