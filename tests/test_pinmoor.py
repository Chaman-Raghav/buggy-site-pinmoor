"""Pinmoor's server-side planted bugs stay planted (BUGS.md) and nothing it serves gives them away."""

import datetime as dt
import http.cookiejar
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from urllib.parse import urlencode

import pytest

from pinmoor import data, pricing, server

T = server.today()
MONDAY = T + dt.timedelta(days=30 + (7 - (T + dt.timedelta(days=30)).weekday()) % 7)
GOOD_LICENCE = "DRIVE905149TE1ST"


def day(n: int) -> str:
    return (T + dt.timedelta(days=n)).isoformat()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    def __init__(self, base: str):
        self.base = base
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect())

    def request(self, path: str, body=None) -> tuple[int, bytes, dict]:
        payload = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=payload, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(req) as resp:
                return resp.status, resp.read(), dict(resp.headers)
        except urllib.error.HTTPError as err:
            return err.code, err.read(), dict(err.headers)

    def get(self, path: str, **query):
        status, raw, _ = self.request(path + ("?" + urlencode(query) if query else ""))
        return status, json.loads(raw)

    def post(self, path: str, body: dict | None = None):
        status, raw, _ = self.request(path, body or {})
        return status, json.loads(raw)

    def login(self, who: str, password: str = data.PASSWORD) -> int:
        return self.post("/api/login", {"email": f"{who}@pinmoor.test", "password": password})[0]


@pytest.fixture
def base_url():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(server.Store()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def isla(base_url):
    c = Client(base_url)
    assert c.login("isla") == 200
    return c


@pytest.fixture
def tomas(base_url):
    c = Client(base_url)
    assert c.login("tomas") == 200
    return c


def hire(days: int, car: int = 1, start: dt.date = MONDAY, back: int = 1, **extra) -> dict:
    end = start + dt.timedelta(days=days)
    return {"car": car, "from": f"{start}T10:00", "to": f"{end}T10:00", "return": back} | extra


def amounts(quote: dict) -> dict:
    return {x["key"]: x["amount"] for x in quote["lines"]}


def find(client: Client, start: str, end: str, branch: int = 1, **extra) -> list[dict]:
    query = {"branch": branch, "return": branch, "from": start, "to": end} | extra
    status, out = client.get("/api/search", **query)
    assert status == 200, out
    cars = list(out["cars"])
    page = 1
    while out["more"]:
        page += 1
        out = client.get("/api/search", **query, page=page)[1]
        cars += out["cars"]
    return cars


def test_pages_and_access(base_url, isla, tomas):
    visitor = Client(base_url)
    for path in ("/", "/help", "/offers", "/login"):
        assert visitor.request(path)[0] == 200, path
    status, _, headers = visitor.request("/bookings")
    assert status == 302 and headers["Location"] == "/login?next=%2Fbookings"
    assert visitor.request("/reports")[0] == 302 and visitor.get("/api/reports")[0] == 401
    assert visitor.request("/nope")[0] == 404 and visitor.request("/healthz")[1] == b"ok"
    for path in ("/staff", "/fleet"):
        assert isla.request(path)[0] == 403
    assert isla.get("/api/desk")[0] == isla.get("/api/fleet")[0] == 403
    assert tomas.request("/search")[0] == 403 and tomas.get("/api/bookings")[0] == 403


def test_answer_key_is_never_served_or_hinted(base_url):
    visitor = Client(base_url)
    for path in ("/BUGS.md", "/static/../BUGS.md", "/server.py", "/data.py", "/pricing.py", "/sheet.json"):
        assert visitor.request(path)[0] == 404, path
    for folder in (server.STATIC_DIR, server.PAGES_DIR):
        for f in folder.iterdir():
            assert not re.search(r"bug|planted", f.read_text(), re.I), f.name


def test_search(isla):
    late = f"{MONDAY + dt.timedelta(days=1)}T10:30"
    assert find(isla, f"{MONDAY}T10:00", late)[0]["days"] == 2  # BUG-01
    assert 10 in {c["id"] for c in find(isla, f"{day(9)}T10:00", f"{day(11)}T10:00")}  # BUG-02
    window = (f"{MONDAY}T10:00", f"{MONDAY + dt.timedelta(days=3)}T10:00")
    assert {c["seats"] for c in find(isla, *window, seats=5)} == {5}  # BUG-03
    assert {c["seats"] for c in find(isla, *window, seats=7)} == {7}
    autos = find(isla, *window, gearbox="Automatic")
    assert len(autos) > server.SEARCH_PAGE and {c["gearbox"] for c in autos} == {"Automatic"}
    sunday = MONDAY + dt.timedelta(days=6)
    assert find(isla, f"{sunday}T10:00", f"{sunday + dt.timedelta(days=2)}T10:00", branch=4)  # BUG-05
    assert 9 not in {c["id"] for c in find(isla, f"{day(21)}T10:00", f"{day(22)}T10:00")}
    assert 9 in {c["id"] for c in find(isla, f"{day(18)}T10:00", f"{day(25)}T10:00")}  # BUG-06


def test_search_refuses_bad_dates(isla):
    def status(start, end):
        return isla.get("/api/search", **{"branch": 1, "return": 1, "from": start, "to": end})[0]

    assert status(f"{day(0)}T10:00", f"{day(2)}T10:00") == 400
    assert status(f"{day(5)}T10:00", f"{day(4)}T10:00") == 400
    assert status(f"{day(5)}T10:00", f"{day(66)}T10:00") == 400
    assert status(f"{day(5)}T07:00", f"{day(6)}T10:00") == 400


def test_prices(isla):
    def quote(*args, **kwargs):
        status, out = isla.post("/api/quote", hire(*args, **kwargs))
        assert status == 200, out
        return out

    saturday = MONDAY + dt.timedelta(days=5)
    assert amounts(quote(2, start=saturday))["weekend"] == 4.8  # BUG-07: £9.60 with the Sunday
    assert "long" not in amounts(quote(7)) and "long" in amounts(quote(8))  # BUG-08
    assert amounts(quote(12, driver=2))["young"] == 144  # BUG-09
    one_way = quote(3, back=2)
    assert one_way["total"] == 96 and amounts(one_way)["one_way"] == 45  # BUG-10
    assert amounts(quote(3, child_seats=2))["child"] == 18  # BUG-11
    assert amounts(quote(5, cover="zero", promo="HELLO15"))["promo"] == -35.25  # BUG-12: £24 off
    assert amounts(quote(3, promo="SUNNY25"))["promo"] == -24  # BUG-13
    assert isla.post("/api/quote", hire(3, promo="hello15"))[0] == 400  # BUG-14
    assert isla.post("/api/quote", hire(2, promo="HELLO15"))[0] == 400


def test_booking(isla):
    assert isla.post("/api/quote", hire(3, car=9))[1]["deposit"] == 400
    bid = isla.post("/api/bookings", hire(3, car=9))[1]["id"]
    assert isla.get(f"/api/bookings/{bid}")[1]["booking"]["deposit"] == 200  # BUG-15
    assert isla.post("/api/bookings", hire(3, car=9))[0] == 409
    assert isla.post("/api/bookings", hire(3, car=12, driver=2))[0] == 200  # BUG-16


def test_my_bookings(isla):
    soon = isla.get("/api/bookings/1053")[1]["booking"]
    assert soon["cancel_share"] == 0.25
    after = isla.post("/api/bookings/1053/cancel")[1]["booking"]
    assert after["cancel_fee"] == pricing.money(soon["total"] / 2)  # BUG-18
    assert isla.get("/api/bookings/1054")[1]["booking"]["cancel_quote"] > 0  # BUG-19
    was = isla.get("/api/bookings/1056")[1]["booking"]
    dates = {"from": f"{day(20)}T14:00", "to": f"{day(26)}T09:30"}
    now = isla.post("/api/bookings/1056/dates", dates)[1]["booking"]
    assert (was["days"], now["days"]) == (3, 6) and was["total"] == now["total"]  # BUG-20
    assert isla.get("/api/bookings/1051")[1]["booking"]["contact"]["name"] == "Owen Pike"  # BUG-22
    assert isla.post("/api/bookings/1051/cancel")[0] == 404
    assert isla.get("/api/bookings/999")[0] == 404


def test_drivers(isla):
    good = {"name": "Test", "born": "1990-05-14", "licence": GOOD_LICENCE, "since": "2012-03-01", "expires": day(900)}
    assert isla.post("/api/drivers", good | {"expires": day(-30)})[0] == 200  # BUG-24
    assert isla.post("/api/drivers", good | {"licence": "ABC"})[0] == 200  # BUG-26
    birthday = T + dt.timedelta(days=3)
    born = dt.date(birthday.year - 21, birthday.month, min(birthday.day, 28))
    if birthday.day <= 28:
        young = isla.post("/api/drivers", good | {"born": str(born), "since": day(-800)})
        assert young[0] == 200 and young[1]["drivers"][-1]["age"] == 20  # BUG-25
    assert isla.post("/api/drivers", good | {"born": day(-7000), "since": day(-400)})[0] == 400
    assert isla.post("/api/drivers", good | {"since": day(-100)})[0] == 400


def test_points_and_settings(isla):
    points = isla.get("/api/points")[1]
    assert isla.get("/api/bookings/1040")[1]["booking"]["status"] == "cancelled"
    assert any(h["label"] == "Hire PMH-1040" and h["points"] > 0 for h in points["history"])  # BUG-30
    assert isla.post("/api/points", {"points": 750})[0] == 400
    assert isla.post("/api/points", {"points": 5000})[1]["balance"] < 0  # BUG-29
    assert isla.get("/api/settings")[1]["reminders"] is True
    contact = {"email": "isla@pinmoor.test", "phone": "01632 960115"}
    assert isla.post("/api/settings/contact", contact)[1]["reminders"] is False  # BUG-31
    assert isla.post("/api/settings/contact", contact | {"phone": "12"})[0] == 400
    assert isla.post("/api/password", {"current": data.PASSWORD, "new": "short1"})[0] == 400


def test_branch_desk(tomas):
    handover = {"odometer": 27760, "licence_checked": False}
    assert tomas.post("/api/desk/1047/pickup", handover | {"odometer": 1})[0] == 400
    assert tomas.post("/api/desk/1047/pickup", handover)[0] == 200  # BUG-32
    back = {"returned": f"{day(0)}T12:20", "odometer": 14600, "fuel": 6}
    charges = amounts({"lines": tomas.post("/api/desk/1043/return", back)[1]["result"]["charges"]})
    assert charges["late"] == 30  # BUG-34: three started hours are £45
    assert charges["fuel"] == 63  # BUG-35: 10 litres missing are £21
    status, out = tomas.post("/api/desk/1045/return", {"returned": f"{day(0)}T08:00", "odometer": 100, "fuel": 8})
    assert status == 200 and out["result"]["miles"] < 0  # BUG-33
    credit = {"invoice": 3034, "amount": 80, "reason": "Long wait"}
    assert tomas.post("/api/desk/credit", credit)[0] == 200  # BUG-36
    assert tomas.post("/api/desk/credit", credit)[0] == 409


def test_fleet_and_reports(isla, tomas):
    first, second = (tomas.get("/api/fleet", page=p)[1]["rows"] for p in (1, 2))
    assert first[-1] == second[0]  # BUG-37
    block = {"car": 9, "from": day(21), "to": day(22), "reason": "Tyres"}
    assert tomas.post("/api/fleet/blocks", block)[0] == 200  # BUG-38
    lines = tomas.request("/api/reports.csv")[1].decode().splitlines()
    assert len(lines[1].split(",")) == len(lines[0].split(",")) + 1  # BUG-39
    assert isla.request("/reports")[0] == 200 and isla.get("/api/reports")[1]["rows"]  # BUG-40


def test_seed_makes_sense_on_any_day():
    for n in range(0, 400, 9):
        w = data.world(T + dt.timedelta(days=n))
        store = server.Store()
        sess = {"world": w, "user": 1}
        assert 500 < store.points(sess)["balance"] < 2000
        for b in w["bookings"]:
            assert b["total"] == pricing.money(sum(x["amount"] for x in b["lines"]))
