"""Pinmoor Car Hire: a demo car rental site with planted functional bugs, for checking what an AI QA scanner finds.

The bugs are listed in BUGS.md (the answer key), which is never served. Comments marking a planted bug (BUG-nn)
only appear in server-side code; the pages and scripts the scanner reads carry none.

Each visitor (cookie) gets a private copy of the demo world, kept in memory, so parallel scans never see each
other's changes. Logging in as the customer or the staff member in the same browser shares that world.
"""

import datetime as dt
import hmac
import html
import json
import os
import re
import secrets
import threading
from collections import OrderedDict
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from . import data, pricing

HERE = Path(__file__).resolve().parent
PAGES_DIR = HERE / "pages"
STATIC_DIR = HERE / "static"
STATIC_TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"
    ),
}
MAX_BODY = 1024 * 1024
MAX_SESSIONS = 1500
SEARCH_PAGE = 6
FLEET_PAGE = 10
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PHONE = re.compile(r"\+?[0-9 ]{10,16}")
LIVE = ("booked", "out")

# path -> (page, title, who may open it)
PAGES = {
    "/": ("landing", "Welcome", None),
    "/login": ("login", "Log in", None),
    "/help": ("help", "Hire rules", None),
    "/offers": ("offers", "Offers", None),
    "/search": ("search", "Find a car", "customer"),
    "/book": ("book", "Book this car", "customer"),
    "/bookings": ("bookings", "My bookings", "customer"),
    "/booking": ("booking", "Booking", "customer"),
    "/drivers": ("drivers", "Drivers", "customer"),
    "/invoices": ("invoices", "Invoices", "customer"),
    "/invoice": ("invoice", "Invoice", "customer"),
    "/points": ("points", "Points", "customer"),
    "/settings": ("settings", "Settings", "customer"),
    "/staff": ("staff", "Branch desk", "staff"),
    "/fleet": ("fleet", "Fleet", "staff"),
    "/reports": ("reports", "Reports", "any"),  # BUG-40: customers can open it too; it should be staff only
}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


def _text(body: dict, key: str, limit: int = 200) -> str:
    value = body.get(key, "")
    return value.strip()[:limit] if isinstance(value, str) else ""


def _date(value, message: str) -> dt.date:
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        raise ApiError(400, message) from None


def _when(value, message: str) -> dt.datetime:
    text = str(value or "")
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", text):
        raise ApiError(400, message)
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        raise ApiError(400, message) from None


def _int(value, message: str, low: int = 0, high: int = 10_000_000) -> int:
    if isinstance(value, str) and re.fullmatch(r"\d{1,8}", value):
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ApiError(400, message)
    return value


def stamp(when: dt.datetime) -> str:
    return when.isoformat(timespec="minutes")


money = pricing.money


def final_total(b: dict) -> float:
    return money(b["total"] + sum(x["amount"] for x in b["charges"]))


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.sessions: OrderedDict[str, dict] = OrderedDict()

    def session(self, sid: str | None) -> tuple[str, dict]:
        if sid and sid in self.sessions:
            self.sessions.move_to_end(sid)
            return sid, self.sessions[sid]
        sid = secrets.token_urlsafe(24)
        self.sessions[sid] = {"world": None, "user": None}
        while len(self.sessions) > MAX_SESSIONS:
            self.sessions.popitem(last=False)
        return sid, self.sessions[sid]

    @staticmethod
    def world(sess: dict) -> dict:
        if sess["world"] is None:
            sess["world"] = data.world(today())
        return sess["world"]

    def user(self, sess: dict) -> dict | None:
        if sess["user"] is None:
            return None
        return next((u for u in self.world(sess)["users"] if u["id"] == sess["user"]), None)

    def signed_in(self, sess: dict, role: str = "customer") -> dict:
        user = self.user(sess)
        if not user:
            raise ApiError(401, "Please log in.")
        if role != "any" and user["role"] != role:
            raise ApiError(403, "That is for " + ("customers." if role == "customer" else "branch staff."))
        return self.world(sess)

    def me(self, sess: dict) -> dict:
        user = self.user(sess)
        out = {"today": self.world(sess)["today"]}
        return out | {"user": {k: user[k] for k in ("id", "name", "email", "role")} if user else None}

    def login(self, sess: dict, body: dict) -> dict:
        w = self.world(sess)
        email = _text(body, "email").lower()
        u = next((u for u in w["users"] if u["email"] == email), None)
        password = body.get("password")
        if not (u and isinstance(password, str)) or not hmac.compare_digest(
            u["hash"], data.password_hash(password, bytes.fromhex(u["salt"]))
        ):
            raise ApiError(401, "Incorrect email or password.")
        sess["user"] = u["id"]
        return self.me(sess)

    # looking things up

    @staticmethod
    def find(rows: list[dict], rid, what: str) -> dict:
        found = next((r for r in rows if str(r["id"]) == str(rid)), None)
        if not found:
            raise ApiError(404, f"We couldn't find that {what}.")
        return found

    @staticmethod
    def branch(bid: int) -> dict:
        found = next((b for b in data.BRANCHES if b["id"] == bid), None)
        if not found:
            raise ApiError(400, "Choose a branch.")
        return found

    def offers(self, sess: dict) -> dict:
        w = self.world(sess)
        return {"offers": [o | {"ended": o["ends"] < w["today"]} for o in w["offers"]]}

    # searching and booking

    def check_dates(self, w: dict, start: dt.datetime, end: dt.datetime) -> None:
        now = dt.date.fromisoformat(w["today"])
        if start.date() <= now:
            raise ApiError(400, "Bookings start from tomorrow. Choose a later pick-up date.")
        if end <= start:
            raise ApiError(400, "The return must be after the pick-up.")
        if any(not "08:00" <= stamp(d)[11:] <= "18:00" for d in (start, end)):
            raise ApiError(400, "Branches are open from 08:00 to 18:00.")
        if start.date() > now + dt.timedelta(days=365):
            raise ApiError(400, "You can book up to 12 months ahead.")
        if end - start > dt.timedelta(days=data.MAX_DAYS):
            raise ApiError(400, "The longest hire is 60 days.")
        # BUG-05: Eastfell's Sunday closing isn't checked for the pick-up or the return

    @staticmethod
    def is_free(w: dict, car_id: int, start: dt.datetime, end: dt.datetime, ignore: int | None = None) -> bool:
        a, z = stamp(start), stamp(end)
        for b in w["bookings"]:
            if b["car"] != car_id or b["status"] not in LIVE or b["id"] == ignore:
                continue
            # BUG-06: only the two ends of the new hire are checked, so one that spans a whole booking gets through
            if b["start"] <= a < b["end"] or b["start"] < z <= b["end"]:
                return False
        # BUG-02: maintenance blocks are never looked at
        return True

    def search(self, sess: dict, query: dict) -> dict:
        w = self.signed_in(sess)
        arg = {k: (query.get(k) or [""])[0] for k in query}
        pick = self.branch(_int(arg.get("branch"), "Choose a pick-up branch."))
        self.branch(_int(arg.get("return"), "Choose a return branch."))
        start = _when(arg.get("from"), "Choose a pick-up date and time.")
        end = _when(arg.get("to"), "Choose a return date and time.")
        self.check_dates(w, start, end)
        cars = [c for c in w["cars"] if c["branch"] == pick["id"] and self.is_free(w, c["id"], start, end)]
        if arg.get("class"):
            cars = [c for c in cars if c["class"] == arg["class"]]
        if arg.get("gearbox"):
            cars = [c for c in cars if c["gearbox"] == arg["gearbox"]]
        if arg.get("seats"):
            wanted = _int(arg["seats"], "Bad number of seats.")
            cars = [c for c in cars if c["seats"] == wanted]  # BUG-03: "5 or more" leaves out the 7-seaters
        rows = []
        for c in cars:
            q = pricing.quote(c, start, end, {})
            rows.append(
                {k: c[k] for k in ("id", "class", "model", "seats", "gearbox")}
                | {"days": q["days"], "price": q["hire"], "rate": pricing.CLASSES[c["class"]]["rate"]}
            )
        rows.sort(key=lambda r: (r["price"], r["id"]))
        page = _int(arg.get("page") or 1, "Bad page.", 1, 1000)
        first = (page - 1) * SEARCH_PAGE
        return {"cars": rows[first : first + SEARCH_PAGE], "count": len(rows), "more": first + SEARCH_PAGE < len(rows)}

    def _quote(self, sess: dict, body: dict) -> tuple[dict, dict, dict, dict]:
        """Check a booking request; returns the world, the car, the driver and the priced quote."""
        w = self.signed_in(sess)
        car = self.find(w["cars"], body.get("car"), "car")
        start = _when(body.get("from"), "Choose a pick-up date and time.")
        end = _when(body.get("to"), "Choose a return date and time.")
        self.check_dates(w, start, end)
        back = self.branch(_int(body.get("return"), "Choose a return branch."))
        if not self.is_free(w, car["id"], start, end):
            raise ApiError(409, "That car has just been taken for those dates. Search again.")
        driver = self.find(w["drivers"], body.get("driver") or 1, "driver")
        if driver["expires"] < stamp(end)[:10]:
            raise ApiError(400, f"{driver['name']}'s licence runs out before the end of this hire.")
        # BUG-16: SUV and Premium cars are for drivers aged 25 or over, but the class's min_age isn't checked
        cover = body.get("cover") or "basic"
        if cover not in pricing.COVERS:
            raise ApiError(400, "Choose your cover.")
        promo, code = None, _text(body, "promo", 20)
        if code:
            promo = next((o for o in w["offers"] if o["code"] == code), None)  # BUG-14: "hello15" is refused
            if not promo:
                raise ApiError(400, "We don't recognise that offer code.")
            # BUG-13: the offer's end date isn't checked
            if pricing.rental_days(start, end) < promo["min_days"]:
                raise ApiError(400, f"{promo['code']} is for hires of {promo['min_days']} days or more.")
        opts = {
            "one_way": back["id"] != car["branch"],
            "age": pricing.age_on(dt.date.fromisoformat(driver["born"]), start.date()),
            "child_seats": _int(body.get("child_seats") or 0, "Choose up to 3 child seats.", 0, 3),
            "satnav": bool(body.get("satnav")),
            "extra_driver": bool(body.get("extra_driver")),
            "roof_box": bool(body.get("roof_box")),
            "cover": cover,
            "promo": promo,
        }
        q = pricing.quote(car, start, end, opts)
        return w, car, driver, q | {"start": stamp(start), "end": stamp(end), "to": back["id"], "cover": cover}

    def quote(self, sess: dict, body: dict) -> dict:
        w, car, driver, q = self._quote(sess, body)
        return {
            "car": {k: car[k] for k in ("id", "class", "model", "seats", "gearbox")},
            "from_name": self.branch(car["branch"])["name"],
            "to_name": self.branch(q["to"])["name"],
            "drivers": [{k: d[k] for k in ("id", "name")} for d in w["drivers"]],
            "driver": driver["id"],
        } | q

    def book(self, sess: dict, body: dict) -> dict:
        w, car, driver, q = self._quote(sess, body)
        bid = w["next_id"]
        w["next_id"] += 1
        w["bookings"].append(
            {
                "id": bid,
                "ref": f"PMH-{bid}",
                "customer": 1,
                "car": car["id"],
                "driver": driver["name"],
                "from": car["branch"],
                "status": "booked",
                "cancel_fee": None,
                "cancelled_on": None,
                "odometer_out": None,
                "charges": [],
                "damage_note": "",
            }
            | {k: q[k] for k in ("start", "end", "to", "cover", "days", "lines", "hire", "total", "excess")}
        )
        return {"id": bid}

    # my bookings

    @staticmethod
    def notice(w: dict, b: dict) -> int:
        """Whole days from today to the pick-up date."""
        return (dt.date.fromisoformat(b["start"][:10]) - dt.date.fromisoformat(w["today"])).days

    def cancel_share(self, w: dict, b: dict) -> float:
        n = self.notice(w, b)
        if n > 7:  # BUG-19: exactly 7 days' notice should be free as well
            return 0.0
        return 0.25 if n >= 3 else 0.5

    def view(self, w: dict, b: dict) -> dict:
        car = self.find(w["cars"], b["car"], "car")
        customer = self.find(w["customers"], b["customer"], "customer")
        share = self.cancel_share(w, b)
        keep = (
            "id", "ref", "driver", "start", "end", "status", "cover", "days", "lines", "total", "excess",
            "charges", "cancel_fee", "cancelled_on",
        )  # fmt: skip
        return {k: b[k] for k in keep} | {
            "car": {k: car[k] for k in ("id", "class", "model", "seats", "gearbox", "plate")},
            "from_name": self.branch(b["from"])["name"],
            "to_name": self.branch(b["to"])["name"],
            "final": final_total(b),
            "cover_name": pricing.COVERS[b["cover"]]["name"],
            "deposit": pricing.CLASSES["Small"]["deposit"],  # BUG-15: every class shows the £200 deposit
            "contact": {k: customer[k] for k in ("name", "phone", "email", "licence")},
            "cancel_share": share,
            "cancel_quote": money(b["total"] * share),
            "can_change": b["status"] == "booked" and self.notice(w, b) >= 3,
        }

    def bookings(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        mine = sorted((b for b in w["bookings"] if b["customer"] == 1), key=lambda b: b["start"])
        return {"bookings": [self.view(w, b) for b in mine]}

    def booking(self, sess: dict, bid: int) -> dict:
        w = self.signed_in(sess)
        b = self.find(w["bookings"], bid, "booking")  # BUG-22: other customers' bookings are returned too
        invoice = next((i["id"] for i in w["invoices"] if i["booking"] == b["id"]), None)
        return {"booking": self.view(w, b) | {"invoice": invoice}}

    def my_booking(self, w: dict, bid: int) -> dict:
        b = self.find([b for b in w["bookings"] if b["customer"] == 1], bid, "booking")
        if b["status"] != "booked":
            raise ApiError(409, "That booking can't be changed any more.")
        return b

    def cancel_booking(self, sess: dict, bid: int) -> dict:
        w = self.signed_in(sess)
        b = self.my_booking(w, bid)
        share = self.cancel_share(w, b)
        if self.notice(w, b) < 7:
            share = 0.5  # BUG-18: 3 to 6 days' notice is charged at 50%, though the dialog and the rules say 25%
        b.update(status="cancelled", cancel_fee=money(b["total"] * share), cancelled_on=w["today"])
        return self.booking(sess, bid)

    def change_booking(self, sess: dict, bid: int, body: dict) -> dict:
        w = self.signed_in(sess)
        b = self.my_booking(w, bid)
        if self.notice(w, b) < 3:
            raise ApiError(409, "Dates can be changed up to 3 days before the pick-up.")
        start = _when(body.get("from"), "Choose a pick-up date and time.")
        end = _when(body.get("to"), "Choose a return date and time.")
        self.check_dates(w, start, end)
        if not self.is_free(w, b["car"], start, end, ignore=b["id"]):
            raise ApiError(409, "That car is already booked for some of those dates.")
        # BUG-20: the price isn't worked out again for the new dates
        b.update(start=stamp(start), end=stamp(end), days=pricing.rental_days(start, end))
        return self.booking(sess, bid)

    # drivers

    def drivers(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        now = dt.date.fromisoformat(w["today"])
        return {"drivers": [d | {"age": pricing.age_on(dt.date.fromisoformat(d["born"]), now)} for d in w["drivers"]]}

    def add_driver(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        now = dt.date.fromisoformat(w["today"])
        name = _text(body, "name", 60)
        if not name:
            raise ApiError(400, "Enter the driver's name.")
        born = _date(body.get("born"), "Enter the driver's date of birth.")
        if born >= now:
            raise ApiError(400, "Enter the driver's date of birth.")
        # BUG-25: dividing by 365 forgets leap days, so people pass as 21 a few days before their birthday
        if (now - born).days // 365 < data.MIN_AGE:
            raise ApiError(400, "Drivers must be 21 or over.")
        # BUG-26: the licence number isn't checked (it should be 16 letters and numbers)
        licence = re.sub(r"\s", "", _text(body, "licence", 30)).upper()
        if not licence:
            raise ApiError(400, "Enter the licence number.")
        since = _date(body.get("since"), "Enter the date the licence was first held.")
        if since > now or since <= born:
            raise ApiError(400, "Enter the date the licence was first held.")
        if pricing.age_on(since, now) < 1:
            raise ApiError(400, "Drivers must have held their licence for at least 12 months.")
        # BUG-24: a licence that has already run out is accepted
        expires = _date(body.get("expires"), "Enter the licence's expiry date.")
        if len(w["drivers"]) >= 5:
            raise ApiError(400, "You can save up to 5 drivers.")
        w["drivers"].append(
            {
                "id": w["next_id"],
                "name": name,
                "born": born.isoformat(),
                "licence": licence,
                "since": since.isoformat(),
                "expires": expires.isoformat(),
                "main": False,
            }
        )
        w["next_id"] += 1
        return self.drivers(sess)

    def remove_driver(self, sess: dict, did: int) -> dict:
        w = self.signed_in(sess)
        d = self.find(w["drivers"], did, "driver")
        if d["main"]:
            raise ApiError(400, "You can't remove yourself.")
        w["drivers"].remove(d)
        return self.drivers(sess)

    # invoices

    def invoices(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        mine = sorted((i for i in w["invoices"] if i["customer"] == 1), key=lambda i: i["issued"], reverse=True)
        refs = {b["id"]: b["ref"] for b in w["bookings"]}
        return {"invoices": [i | {"ref": refs[i["booking"]]} for i in mine]}

    def invoice(self, sess: dict, iid: int) -> dict:
        w = self.signed_in(sess)
        i = self.find([i for i in w["invoices"] if i["customer"] == 1], iid, "invoice")
        return {"invoice": i, "booking": self.view(w, self.find(w["bookings"], i["booking"], "booking"))}

    def pay_invoice(self, sess: dict, iid: int) -> dict:
        w = self.signed_in(sess)
        i = self.find([i for i in w["invoices"] if i["customer"] == 1], iid, "invoice")
        if i["status"] == "paid":
            raise ApiError(409, "That invoice is already paid.")
        i["status"] = "paid"
        return self.invoice(sess, iid)

    # points

    def points(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        rows = list(w["points"])
        for b in w["bookings"]:
            if b["customer"] != 1:
                continue
            if b["status"] in ("completed", "cancelled"):  # BUG-30: cancelled hires earn nothing
                when = b["cancelled_on"] or b["end"][:10]
                rows.append({"date": when, "label": f"Hire {b['ref']}", "points": int(b["hire"])})
        rows.sort(key=lambda r: r["date"], reverse=True)
        return {"balance": sum(r["points"] for r in rows), "history": rows, "vouchers": w["vouchers"]}

    def redeem(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        n = _int(body.get("points"), "Enter how many points to use.", 1, 100_000)
        if n % data.POINTS_STEP:
            raise ApiError(400, "Points are used 500 at a time.")
        # BUG-29: the balance isn't checked, so it can go below zero
        value = n // data.POINTS_STEP * data.POINTS_VALUE
        w["points"].append({"date": w["today"], "label": f"£{value} voucher", "points": -n})
        w["vouchers"].insert(0, {"code": f"PMV-{w['next_id']}", "value": value, "date": w["today"]})
        w["next_id"] += 1
        return self.points(sess)

    # settings

    def settings(self, sess: dict) -> dict:
        return self.signed_in(sess)["settings"]

    def save_contact(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        email, phone = _text(body, "email", 120), _text(body, "phone", 20)
        if not EMAIL.fullmatch(email):
            raise ApiError(400, "Enter a valid email address.")
        if not PHONE.fullmatch(phone):
            raise ApiError(400, "Enter a phone number with at least 10 digits.")
        # BUG-31: the contact form doesn't send the reminder choice, so saving it turns text reminders off
        w["settings"].update(email=email, phone=phone, reminders=bool(body.get("reminders")))
        w["customers"][0].update(email=email, phone=phone)
        return w["settings"]

    def save_messages(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        w["settings"].update(reminders=bool(body.get("reminders")), news=bool(body.get("news")))
        return w["settings"]

    def change_password(self, sess: dict, body: dict) -> dict:
        self.signed_in(sess)
        user = self.user(sess)
        current, new = body.get("current"), body.get("new")
        salt = bytes.fromhex(user["salt"])
        if not isinstance(current, str) or not hmac.compare_digest(user["hash"], data.password_hash(current, salt)):
            raise ApiError(400, "Your current password is wrong.")
        if not isinstance(new, str) or len(new) < 10 or not re.search(r"\d", new):
            raise ApiError(400, "Use at least 10 characters, including a number.")
        if new == current:
            raise ApiError(400, "Choose a password you aren't using now.")
        user["hash"] = data.password_hash(new, salt)
        return {"ok": True}

    # branch desk

    def staff_row(self, w: dict, b: dict) -> dict:
        car = self.find(w["cars"], b["car"], "car")
        return {k: b[k] for k in ("id", "ref", "driver", "start", "end", "status", "excess", "odometer_out")} | {
            "customer": self.find(w["customers"], b["customer"], "customer")["name"],
            "car": f"{car['model']} · {car['plate']}",
            "odometer": car["odometer"],
            "tank": car["tank"],
            "from_name": self.branch(b["from"])["name"],
            "to_name": self.branch(b["to"])["name"],
        }

    def desk(self, sess: dict) -> dict:
        w = self.signed_in(sess, "staff")
        refs = {b["id"]: b for b in w["bookings"]}
        due = [i for i in w["invoices"] if i["status"] == "due"]
        return {
            "today": w["today"],
            "pickups": [
                self.staff_row(w, b) for b in w["bookings"] if b["status"] == "booked" and b["start"][:10] <= w["today"]
            ],
            "out": sorted(
                (self.staff_row(w, b) for b in w["bookings"] if b["status"] == "out"), key=lambda r: r["end"]
            ),
            "invoices": [
                {
                    "id": i["id"],
                    "number": i["number"],
                    "total": i["total"],
                    "ref": refs[i["booking"]]["ref"],
                    "customer": self.find(w["customers"], i["customer"], "customer")["name"],
                }
                for i in due
            ],
        }

    def hand_over(self, sess: dict, bid: int, body: dict) -> dict:
        w = self.signed_in(sess, "staff")
        b = self.find(w["bookings"], bid, "booking")
        if b["status"] != "booked" or b["start"][:10] > w["today"]:
            raise ApiError(409, "That booking isn't ready for pick-up.")
        car = self.find(w["cars"], b["car"], "car")
        odometer = _int(body.get("odometer"), "Enter the odometer reading.")
        if odometer < car["odometer"]:
            raise ApiError(400, f"The odometer can't be lower than {car['odometer']:,} miles.")
        # BUG-32: body["licence_checked"] is ignored, so cars go out without a licence check
        car["odometer"] = odometer
        b.update(status="out", odometer_out=odometer)
        return self.desk(sess)

    def take_back(self, sess: dict, bid: int, body: dict) -> dict:
        w = self.signed_in(sess, "staff")
        b = self.find(w["bookings"], bid, "booking")
        if b["status"] != "out":
            raise ApiError(409, "That car isn't out on hire.")
        car = self.find(w["cars"], b["car"], "car")
        back = _when(body.get("returned"), "Enter when the car came back.")
        if stamp(back) <= b["start"] or back.date() > dt.date.fromisoformat(w["today"]):
            raise ApiError(400, "Enter when the car came back: after the pick-up and no later than today.")
        # BUG-33: a reading below the one at pick-up is accepted
        odometer = _int(body.get("odometer"), "Enter the odometer reading.")
        fuel = _int(body.get("fuel"), "Choose the fuel level.", 0, 8)
        damage = body.get("damage") or 0
        if isinstance(damage, bool) or not isinstance(damage, int | float) or not 0 <= damage <= b["excess"]:
            raise ApiError(400, f"Damage charges can't go over the £{b['excess']:,.0f} excess on this hire.")
        charges = []
        late = int((back - dt.datetime.fromisoformat(b["end"])).total_seconds() // 60)
        if late > pricing.GRACE_MINUTES:
            hours = late // 60  # BUG-34: a part hour should count as a started hour
            charges.append(("late", f"Late return, {pricing.plural(hours, 'hour')}", hours * pricing.LATE_PER_HOUR))
        miles = odometer - b["odometer_out"]
        over = miles - b["days"] * pricing.MILES_PER_DAY
        if over > 0:
            charges.append(("miles", f"{over:,} extra miles", over * pricing.EXTRA_MILE))
        if fuel < 8:
            litres = car["tank"] * fuel / 8  # BUG-35: charges for the fuel still in the tank, not the missing fuel
            charges.append(("fuel", f"Fuel, {litres:g} litres", litres * pricing.FUEL_PER_LITRE))
            charges.append(("refuel", "Refuelling service", pricing.REFUEL_SERVICE))
        if damage:
            charges.append(("damage", "Damage charge", float(damage)))
        b["charges"] = [{"key": k, "label": label, "amount": money(amount)} for k, label, amount in charges]
        b.update(status="completed", damage_note=_text(body, "note", 500))
        car.update(odometer=odometer, branch=b["to"])
        lines = b["lines"] + b["charges"]
        w["invoices"].append(
            {
                "id": 2000 + b["id"],
                "number": f"INV-{2000 + b['id']}",
                "booking": b["id"],
                "customer": b["customer"],
                "issued": w["today"],
                "status": "due",
                "lines": lines,
                "total": final_total(b),
            }
        )
        result = {"ref": b["ref"], "miles": miles, "charges": b["charges"], "invoice": w["invoices"][-1]["number"]}
        return self.desk(sess) | {"result": result}

    def credit(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess, "staff")
        i = self.find([i for i in w["invoices"] if i["status"] == "due"], body.get("invoice"), "invoice")
        amount = body.get("amount")
        if isinstance(amount, bool) or not isinstance(amount, int | float) or not 0 < amount <= i["total"]:
            raise ApiError(400, "Enter an amount up to the invoice total.")
        if not _text(body, "reason"):
            raise ApiError(400, "Give a reason for the credit.")
        if any(x["key"] == "credit" for x in i["lines"]):
            raise ApiError(409, "This hire has already had a goodwill credit.")
        # BUG-36: the £50 limit (data.GOODWILL_MAX) isn't applied
        line = {"key": "credit", "label": "Goodwill credit", "amount": -money(amount)}
        b = self.find(w["bookings"], i["booking"], "booking")
        i["lines"], b["charges"] = i["lines"] + [line], b["charges"] + [line]
        i["total"] = money(i["total"] - amount)
        return self.desk(sess) | {"credited": i["number"], "total": i["total"]}

    # fleet

    def fleet(self, sess: dict, query: dict) -> dict:
        w = self.signed_in(sess, "staff")
        arg = {k: (query.get(k) or [""])[0] for k in query}
        rows = []
        for c in w["cars"]:
            if any(b["car"] == c["id"] and b["status"] == "out" for b in w["bookings"]):
                state = "out"
            elif any(x["car"] == c["id"] and x["from"] <= w["today"] <= x["to"] for x in w["blocks"]):
                state = "maintenance"
            else:
                state = "available"
            keep = ("id", "class", "model", "plate", "gearbox", "seats", "odometer")
            rows.append({k: c[k] for k in keep} | {"branch": self.branch(c["branch"])["name"], "status": state})
        cars = [{"id": r["id"], "label": f"{r['plate']} · {r['model']}"} for r in rows]
        if arg.get("status"):
            rows = [r for r in rows if r["status"] == arg["status"]]
        if arg.get("q"):
            needle = re.sub(r"\s", "", arg["q"]).lower()
            rows = [r for r in rows if needle in re.sub(r"\s", "", r["plate"] + "|" + r["model"]).lower()]
        page = _int(arg.get("page") or 1, "Bad page.", 1, 1000)
        first = (page - 1) * (FLEET_PAGE - 1)  # BUG-37: each page starts with the last car of the page before
        plates = {c["id"]: c["label"] for c in cars}
        blocks = sorted(w["blocks"], key=lambda x: x["from"])
        return {
            "rows": rows[first : first + FLEET_PAGE],
            "count": len(rows),
            "page": page,
            "pages": max(1, -(-len(rows) // FLEET_PAGE)),
            "cars": cars,
            "blocks": [x | {"label": plates[x["car"]]} for x in blocks],
        }

    def add_block(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess, "staff")
        car = self.find(w["cars"], body.get("car"), "car")
        start = _date(body.get("from"), "Choose the first day.")
        end = _date(body.get("to"), "Choose the last day.")
        if start.isoformat() < w["today"]:
            raise ApiError(400, "The first day can't be in the past.")
        if end < start:
            raise ApiError(400, "The last day can't be before the first day.")
        reason = _text(body, "reason", 100)
        if not reason:
            raise ApiError(400, "Say what the car is in for.")
        # BUG-38: bookings on those days aren't checked, so a booked car can be taken off the road
        w["blocks"].append({"id": w["next_id"], "car": car["id"], "from": str(start), "to": str(end), "reason": reason})
        w["next_id"] += 1
        return self.fleet(sess, {})

    def remove_block(self, sess: dict, xid: int) -> dict:
        w = self.signed_in(sess, "staff")
        w["blocks"].remove(self.find(w["blocks"], xid, "maintenance block"))
        return self.fleet(sess, {})

    # reports

    def report_rows(self, w: dict, status: str) -> list[dict]:
        rows = []
        for b in sorted(w["bookings"], key=lambda b: b["start"], reverse=True):
            if status and b["status"] != status:
                continue
            first, _, last = self.find(w["customers"], b["customer"], "customer")["name"].rpartition(" ")
            car = self.find(w["cars"], b["car"], "car")
            rows.append(
                {k: b[k] for k in ("ref", "start", "end", "status")}
                | {
                    "total": final_total(b),
                    "customer": f"{last}, {first}",
                    "car": car["model"],
                    "branch": self.branch(b["from"])["name"],
                }
            )
        return rows

    def reports(self, sess: dict, query: dict) -> dict:
        w = self.signed_in(sess, "any")  # BUG-40: should be "staff"
        months: dict[str, dict] = {}
        for i in w["invoices"]:
            m = months.setdefault(i["issued"][:7], {"month": i["issued"][:7] + "-01", "hires": 0, "total": 0.0})
            m["hires"] += 1
            m["total"] = money(m["total"] + i["total"])
        return {
            "months": [months[k] for k in sorted(months, reverse=True)],
            "rows": self.report_rows(w, (query.get("status") or [""])[0]),
        }

    def reports_csv(self, sess: dict, query: dict) -> bytes:
        w = self.signed_in(sess, "any")
        lines = ["Reference,Customer,Car,Branch,Pick-up,Return,Status,Total (GBP)"]
        for r in self.report_rows(w, (query.get("status") or [""])[0]):
            cells = [r[k] for k in ("ref", "customer", "car", "branch", "start", "end", "status")]
            # BUG-39: "Marsh, Isla" isn't quoted, so its comma pushes the rest of the row one column along
            lines.append(",".join([*cells, f"{r['total']:.2f}"]))
        return ("\n".join(lines) + "\n").encode()


def render(path: str, store: Store, sess: dict, status_page: str | None = None) -> bytes:
    name, title, _ = PAGES[path] if not status_page else (status_page, "Page not found", None)
    if status_page == "403":
        title = "Not for this account"
    user = store.user(sess)
    if not user:
        links = [("/", "landing", "Welcome"), ("/offers", "offers", "Offers"), ("/help", "help", "Hire rules")]
        nav = "".join(f'<a href="{h}" data-nav="{k}">{t}</a>' for h, k, t in links)
        account = '<a href="/login" id="login-link">Log in</a>'
    else:
        if user["role"] == "customer":
            links = [
                ("/search", "search", "Find a car"),
                ("/bookings", "bookings", "Bookings"),
                ("/drivers", "drivers", "Drivers"),
                ("/invoices", "invoices", "Invoices"),
                ("/points", "points", "Points"),
                ("/offers", "offers", "Offers"),
            ]
        else:
            links = [
                ("/staff", "staff", "Branch desk"),
                ("/fleet", "fleet", "Fleet"),
                ("/reports", "reports", "Reports"),
            ]
        nav = "".join(f'<a href="{h}" data-nav="{k}">{t}</a>' for h, k, t in links)
        nav += '<a href="/help" data-nav="help">Hire rules</a>'
        first = html.escape(user["name"].split()[0])
        account = (
            f'<a href="/settings" class="who">{first}</a>'
            if user["role"] == "customer"
            else f'<span class="who">{first}</span>'
        )
        account += '<button type="button" id="logout" class="link">Log out</button>'
    script = f'<script src="/static/{name}.js" defer></script>' if (STATIC_DIR / f"{name}.js").exists() else ""
    out = (PAGES_DIR / "_layout.html").read_text()
    values = {
        "title": html.escape(title),
        "page": name,
        "role": user["role"] if user else "",
        "nav": nav,
        "account": account,
        "content": (PAGES_DIR / f"{name}.html").read_text(),
        "scripts": script,
    }
    for k, v in values.items():
        out = out.replace("{{" + k + "}}", v)
    return out.encode()


def make_handler(store: Store | None = None):
    store = store or Store()
    static = {f.name: f for f in STATIC_DIR.iterdir() if f.is_file() and f.suffix in STATIC_TYPES}

    class Handler(BaseHTTPRequestHandler):
        server_version = "pinmoor"

        def log_message(self, fmt, *args):
            pass

        def _session(self) -> tuple[str, dict, bool]:
            sid = None
            try:
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                sid = cookie["pi_sid"].value if "pi_sid" in cookie else None
            except CookieError:
                pass
            new_sid, sess = store.session(sid)
            return new_sid, sess, new_sid != sid

        def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in {**SECURITY_HEADERS, **(extra or {})}.items():
                self.send_header(k, v)
            if self._new_sid:
                secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
                self.send_header("Set-Cookie", f"pi_sid={self._sid}; Path=/; HttpOnly; SameSite=Lax{secure}")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, status: int, payload: dict):
            self._send(status, json.dumps(payload).encode(), "application/json")

        def _body(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ApiError(400, "Bad request.") from None
            if length > MAX_BODY:
                raise ApiError(413, "Request too large.")
            raw = self.rfile.read(length) if length > 0 else b""
            try:
                payload = json.loads(raw or b"{}")
            except ValueError:
                raise ApiError(400, "Send JSON.") from None
            if not isinstance(payload, dict):
                raise ApiError(400, "Send a JSON object.")
            return payload

        def do_HEAD(self):
            self._handle("GET")

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def _handle(self, method: str):
            self._sid, self._new_sid = None, False
            url = urlsplit(self.path)
            path = url.path.rstrip("/") or "/"
            query = parse_qs(url.query)
            try:
                if path == "/healthz":
                    return self._send(200, b"ok", "text/plain")
                if path == "/robots.txt":
                    return self._send(200, b"User-agent: *\nAllow: /\n", "text/plain")
                if path.startswith("/static/") and path[8:] in static:
                    f = static[path[8:]]
                    return self._send(200, f.read_bytes(), STATIC_TYPES[f.suffix])
                with store.lock:
                    self._sid, sess, self._new_sid = self._session()
                    if path.startswith("/api/"):
                        body = self._body() if method == "POST" else {}
                        result = self._api(sess, method, path, body, query)
                        if isinstance(result, bytes):
                            extra = {"Content-Disposition": 'attachment; filename="pinmoor-bookings.csv"'}
                            return self._send(200, result, "text/csv; charset=utf-8", extra)
                        return self._json(200, result)
                    if method != "GET":
                        return self._send(405, b"Method not allowed", "text/plain", {"Allow": "GET, HEAD"})
                    if path not in PAGES:
                        return self._send(404, render("/", store, sess, "404"), "text/html; charset=utf-8")
                    role = PAGES[path][2]
                    user = store.user(sess)
                    if role and not user:
                        location = "/login?next=" + quote(self.path, safe="")
                        return self._send(302, b"", "text/plain", {"Location": location})
                    if role and role != "any" and user["role"] != role:
                        return self._send(403, render("/", store, sess, "403"), "text/html; charset=utf-8")
                    return self._send(200, render(path, store, sess), "text/html; charset=utf-8")
            except ApiError as err:
                return self._json(err.status, {"ok": False, "error": str(err)})
            except Exception:
                return self._json(500, {"ok": False, "error": "Internal Server Error"})

        def _api(self, sess: dict, method: str, path: str, body: dict, query: dict):
            if method == "GET":
                gets = {
                    "/api/me": lambda: store.me(sess),
                    "/api/offers": lambda: store.offers(sess),
                    "/api/search": lambda: store.search(sess, query),
                    "/api/bookings": lambda: store.bookings(sess),
                    "/api/drivers": lambda: store.drivers(sess),
                    "/api/invoices": lambda: store.invoices(sess),
                    "/api/points": lambda: store.points(sess),
                    "/api/settings": lambda: store.settings(sess),
                    "/api/desk": lambda: store.desk(sess),
                    "/api/fleet": lambda: store.fleet(sess, query),
                    "/api/reports": lambda: store.reports(sess, query),
                    "/api/reports.csv": lambda: store.reports_csv(sess, query),
                }
                if path in gets:
                    return gets[path]()
                routes = (
                    (r"/api/bookings/(\d+)", lambda i: store.booking(sess, int(i))),
                    (r"/api/invoices/(\d+)", lambda i: store.invoice(sess, int(i))),
                )
            else:
                posts = {
                    "/api/login": lambda: store.login(sess, body),
                    "/api/logout": lambda: sess.update(user=None) or {"ok": True},
                    "/api/quote": lambda: store.quote(sess, body),
                    "/api/bookings": lambda: store.book(sess, body),
                    "/api/drivers": lambda: store.add_driver(sess, body),
                    "/api/points": lambda: store.redeem(sess, body),
                    "/api/settings/contact": lambda: store.save_contact(sess, body),
                    "/api/settings/messages": lambda: store.save_messages(sess, body),
                    "/api/password": lambda: store.change_password(sess, body),
                    "/api/desk/credit": lambda: store.credit(sess, body),
                    "/api/fleet/blocks": lambda: store.add_block(sess, body),
                }
                if path in posts:
                    return posts[path]()
                routes = (
                    (r"/api/bookings/(\d+)/cancel", lambda i: store.cancel_booking(sess, int(i))),
                    (r"/api/bookings/(\d+)/dates", lambda i: store.change_booking(sess, int(i), body)),
                    (r"/api/drivers/(\d+)/remove", lambda i: store.remove_driver(sess, int(i))),
                    (r"/api/invoices/(\d+)/pay", lambda i: store.pay_invoice(sess, int(i))),
                    (r"/api/desk/(\d+)/pickup", lambda i: store.hand_over(sess, int(i), body)),
                    (r"/api/desk/(\d+)/return", lambda i: store.take_back(sess, int(i), body)),
                    (r"/api/fleet/blocks/(\d+)/remove", lambda i: store.remove_block(sess, int(i))),
                )
            for pattern, run in routes:
                m = re.fullmatch(pattern, path)
                if m:
                    return run(m.group(1))
            raise ApiError(404, "Not found.")

    return Handler


def serve(env: dict[str, str] | None = None) -> None:
    env = dict(os.environ if env is None else env)
    port = int(env.get("PORT", "8093"))
    httpd = ThreadingHTTPServer(("0.0.0.0", port), make_handler())
    print(f"Pinmoor Car Hire listening on :{port}", flush=True)
    httpd.serve_forever()
