"""API tests: every endpoint the website calls, with valid and invalid requests.

Valid requests must get the right answer in the right shape (e.g. a student at TU Dublin with a EUR 1,000 budget
gets three areas, each with a match score from 0 to 100, a rent and a commute time). Invalid requests (a missing
university, a negative budget, a slider above 10, no login...) must get a clear 4xx error with a message, and
never a 500 server error.

No internet, database or API keys are needed: the journey planner, the assistant, translation and logins are
answered with their "not set up" or validation errors, or stubbed where noted. Run: cd Backend && python -m pytest tests/test_api.py
"""
import json
import time

import pytest
from fastapi.testclient import TestClient

import accounts
import chat
import recommender
from app import app

client = TestClient(app)

UNIVERSITY = "TU Dublin - Grangegorman"
SLIDERS = {"Rent": 7, "Safety": 5, "Commute": 10, "Shopping & Groceries": 5, "Restaurants": 3, "Healthcare": 3,
           "Recreation & Wellness": 3}
DUBLIN = {"lat": (53.0, 53.8), "lon": (-6.8, -5.8)}


def search(**changes):
    """A valid /recommend request, as the website sends it, with some fields changed."""
    body = {"university": UNIVERSITY, "budget": 1000, "accommodation": "private_room", "importance": SLIDERS,
            "travel_mode": "public_transport", **changes}
    return {k: v for k, v in body.items() if v is not None}


def check_error(response, status):
    """A clear error: the expected status, JSON with a 'detail' the website can show, and never a crash."""
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/json")
    detail = response.json().get("detail")
    assert detail, "the error should say what was wrong"
    return detail


# ---------------------------------------------------------------- the website's data: /health, /options, /universities

def test_health_says_the_api_is_up_and_where_its_data_comes_from():
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["data_source"] in ("files", "postgresql")
    assert "D7" in body["areas"] and len(body["areas"]) >= 22


def test_options_has_everything_the_questionnaire_needs():
    r = client.get("/options")
    assert r.status_code == 200
    body = r.json()
    assert UNIVERSITY in body["universities"]
    assert {"shared_room", "private_room", "one_bed", "two_bed"} <= set(body["accommodation"])
    assert {"Rent", "Commute", "Safety"} <= set(body["factors"])
    assert set(body["travel_modes"]) == {"public_transport", "walk", "cycle"}


def test_every_university_has_a_location_in_dublin():
    r = client.get("/universities")
    assert r.status_code == 200
    places = r.json()
    names = {p["name"] for p in places}
    assert set(client.get("/options").json()["universities"]) <= names
    for p in places:
        assert DUBLIN["lat"][0] <= p["lat"] <= DUBLIN["lat"][1] and DUBLIN["lon"][0] <= p["lon"] <= DUBLIN["lon"][1], p


# ---------------------------------------------------------------- /recommend: valid requests

def test_a_valid_search_gets_three_areas_with_score_rent_and_commute():
    r = client.post("/recommend", json=search())
    assert r.status_code == 200, r.text
    body = r.json()
    recs = body["recommendations"]
    assert len(recs) == 3
    assert [x["rank"] for x in recs] == [1, 2, 3]
    assert len({x["area"] for x in recs}) == 3, "three different districts"
    scores = [x["match_score"] for x in recs]
    assert all(0 <= s <= 100 for s in scores) and scores == sorted(scores, reverse=True)
    for x in recs:
        assert x["rent"] > 0 and x["commute_minutes"] >= 0
        assert x["breakdown"] and x["neighbourhood"]["name"]
    assert body["university"] == UNIVERSITY and body["budget"] == 1000


@pytest.mark.parametrize("university", recommender.load_data()["universities"])
def test_every_university_can_be_searched(university):
    r = client.post("/recommend", json=search(university=university))
    assert r.status_code == 200, (university, r.text)
    assert 1 <= len(r.json()["recommendations"]) <= 3


@pytest.mark.parametrize("accommodation", ["shared_room", "private_room", "one_bed", "two_bed", "student_accommodation"])
@pytest.mark.parametrize("mode", ["public_transport", "walk", "cycle"])
def test_every_room_type_and_way_of_travelling_works(accommodation, mode):
    r = client.post("/recommend", json=search(accommodation=accommodation, travel_mode=mode, budget=1500))
    assert r.status_code == 200, (accommodation, mode, r.text)
    assert r.json()["recommendations"]


def test_the_commute_limit_is_respected():
    r = client.post("/recommend", json=search(max_commute=20))
    assert r.status_code == 200, r.text
    assert all(x["commute_minutes"] <= 20 for x in r.json()["recommendations"])


def test_the_older_1_to_4_ratings_still_work():
    ratings = {"Rent": 1, "Safety": 2, "Commute": 1, "Shopping & Groceries": 2, "Restaurants": 3, "Healthcare": 3,
               "Recreation & Wellness": 3}
    r = client.post("/recommend", json=search(importance=None, ratings=ratings))
    assert r.status_code == 200, r.text
    assert len(r.json()["recommendations"]) == 3


def test_a_category_can_be_rated_by_its_items():
    sliders = {k: v for k, v in SLIDERS.items() if k != "Healthcare"}
    r = client.post("/recommend", json=search(importance={**sliders, "Hospitals": 8, "Pharmacies": 2}))
    assert r.status_code == 200, r.text


def test_a_search_answers_quickly():
    client.post("/recommend", json=search())  # first search warms up
    start = time.perf_counter()
    assert client.post("/recommend", json=search(budget=900)).status_code == 200
    assert time.perf_counter() - start < 5, "a search should take well under 5 seconds"


# ---------------------------------------------------------------- /recommend: invalid requests

@pytest.mark.parametrize("body, says", [
    (search(university=None), None),                                         # missing university
    (search(university="Hogwarts"), "No commute data"),                      # a university we don't have
    (search(budget=None), None),                                             # missing budget
    (search(budget=0), None),                                                # budget must be above 0
    (search(budget=-500), None),
    (search(budget="a lot"), None),                                          # not a number
    (search(accommodation="castle"), "Unknown accommodation"),
    (search(travel_mode="helicopter"), "Unknown travel mode"),
    (search(importance={**SLIDERS, "Rent": 11}), "between 0 and 10"),       # slider above 10
    (search(importance={**SLIDERS, "Rent": -1}), "between 0 and 10"),
    (search(importance=None), "importance"),                                 # neither sliders nor ratings
    (search(importance=None, ratings={**{k: 2 for k in SLIDERS}, "Rent": 5}), "1, 2, 3 or 4"),
    (search(importance={k: v for k, v in SLIDERS.items() if k != "Commute"}), "Missing: Commute"),
    (search(importance={**SLIDERS, "Nightlife": 5}), "Unknown factor"),
    (search(importance={**SLIDERS, "Hospitals": 5}), "either as a whole"),  # a category and its item both rated
    (search(importance={k: 0 for k in SLIDERS}), "nothing to rank"),        # every slider at 0
    (search(max_commute=0), None),
    (search(max_commute=181), None),
])
def test_invalid_searches_get_a_clear_error(body, says):
    detail = check_error(client.post("/recommend", json=body), 422)
    if says:
        assert says in json.dumps(detail), detail


def test_a_search_that_is_not_json_is_refused():
    r = client.post("/recommend", content=b"university=TU Dublin", headers={"Content-Type": "application/json"})
    check_error(r, 422)


def test_a_search_must_be_posted():
    assert client.get("/recommend").status_code == 405


# ---------------------------------------------------------------- the other endpoints

def test_safety_map_for_a_district_and_an_unknown_one():
    r = client.get("/safety-map/D7")
    assert r.status_code == 200
    body = r.json()
    assert body and json.dumps(body).count("Feature") > 0
    assert client.get("/safety-map/d7").status_code == 200, "lower case works too"
    check_error(client.get("/safety-map/D99"), 404)


def test_letting_agencies():
    r = client.get("/agencies")
    assert r.status_code == 200
    agencies = r.json()
    assert isinstance(agencies, list) and len(agencies) > 5


@pytest.mark.parametrize("params, status", [
    ({"from_lat": 51.9, "from_lon": -8.47, "to_lat": 53.35, "to_lon": -6.28}, 422),   # Cork is outside Dublin
    ({"from_lat": 53.35, "from_lon": -6.26, "to_lat": 53.35, "to_lon": -6.28, "mode": "rocket"}, 422),
    ({"from_lat": 53.35, "from_lon": -6.26}, 422),                                   # no destination
    ({"from_lat": "north", "from_lon": -6.26, "to_lat": 53.35, "to_lon": -6.28}, 422),
])
def test_invalid_journeys_get_a_clear_error(params, status):
    check_error(client.get("/route", params=params), status)


@pytest.mark.parametrize("body", [
    {},                                                          # no messages
    {"messages": []},
    {"messages": [{"role": "user", "content": ""}]},            # empty question
    {"messages": [{"role": "robot", "content": "hi"}]},         # unknown role
])
def test_invalid_assistant_requests_get_a_clear_error(body):
    check_error(client.post("/chat", json=body), 422)


def test_the_assistant_without_its_key_says_it_is_not_set_up(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    check_error(client.post("/chat", json={"messages": [{"role": "user", "content": "Is D7 safe?"}]}), 503)


def test_the_assistant_needs_the_last_message_to_be_the_students(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")  # refused before Claude is called
    monkeypatch.setattr(chat, "_allow", lambda visitor: True)
    r = client.post("/chat", json={"messages": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello!"}]})
    check_error(r, 400)


def test_invalid_translation_requests(monkeypatch):
    check_error(client.post("/translate", json={"texts": ["Hello"]}), 422)                       # no language
    check_error(client.post("/translate", json={"texts": ["x"] * 101, "language": "es"}), 422)   # too many texts
    monkeypatch.delenv("TRANSLATOR_KEY", raising=False)
    check_error(client.post("/translate", json={"texts": ["Hello"], "language": "es"}), 502)    # no key: an error, not a crash


@pytest.mark.parametrize("text", ["hello", "12345", "D07"])
def test_text_that_is_not_an_eircode_is_refused(text):
    check_error(client.get(f"/eircode/{text}"), 400)


@pytest.mark.parametrize("path, params", [
    ("/place-info", {"lat": 51.9, "lng": -8.47}),                        # outside Dublin
    ("/place-info", {"lat": 53.35}),                                     # no longitude
    ("/place-photo", {"lat": 53.34, "lng": -6.26}),                      # no name
    ("/place-photo", {"lat": 53.34, "lng": -6.26, "name": "x" * 121}),   # name too long
])
def test_invalid_place_lookups_get_a_clear_error(path, params):
    check_error(client.get(path, params=params), 422)


# ---------------------------------------------------------------- accounts: a login is always needed

@pytest.fixture
def accounts_on(monkeypatch):
    """Accounts switched on, but no database or Google keys needed: these requests are refused before either."""
    monkeypatch.setattr(accounts, "_engine", lambda: object())
    monkeypatch.setattr(accounts, "_google_certs", lambda: {})
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "find-my-dublin-test")


@pytest.mark.parametrize("method, path", [
    ("get", "/account/history"), ("delete", "/account/history"), ("get", "/account/chats"),
    ("get", "/account/saved-areas"), ("delete", "/account/saved-areas/1"), ("delete", "/account"),
])
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-real-token"}, {"Authorization": "Basic abc"}])
def test_account_requests_without_a_valid_login_are_refused(accounts_on, method, path, headers):
    check_error(getattr(client, method)(path, headers=headers), 401)


def test_invalid_saved_areas_are_refused_before_anything_is_saved(accounts_on):
    check_error(client.post("/account/saved-areas", json={"area": "D7"}), 422)                     # no university...
    check_error(client.post("/account/saved-areas", json={"area": "D7", "university": "UCD", "accommodation": "Private room",
                                                          "lat": 40.0, "lon": -6.2}), 422)          # not in Dublin


def test_without_the_database_accounts_say_they_are_unavailable(monkeypatch):
    monkeypatch.setattr(accounts.datastore, "engine", lambda: None)
    check_error(client.get("/account/history", headers={"Authorization": "Bearer x"}), 503)


# ---------------------------------------------------------------- nothing crashes

@pytest.mark.parametrize("value", [None, "", 0, -1, 1e12, "D7", [], {}, True, "' OR 1=1 --", "<script>alert(1)</script>"])
def test_odd_values_never_crash_the_search(value):
    """Whatever ends up in each field, the API answers with a result or a 4xx error, never a 500."""
    for field in ("university", "budget", "accommodation", "travel_mode", "max_commute", "importance"):
        r = client.post("/recommend", json={**search(), field: value})
        assert r.status_code < 500, (field, value, r.status_code, r.text[:200])
