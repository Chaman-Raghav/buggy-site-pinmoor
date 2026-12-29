"""Pinmoor Car Hire's demo world: branches, cars, drivers, bookings, invoices and points, dated from today.

Every visitor gets a fresh copy (see server.Store), so scans never disturb each other.
"""

import datetime as dt
import hashlib

from . import pricing

PASSWORD = "Pinmoor@2026"
SALT = b"pinmoor-demo-salt"
GOODWILL_MAX = 50.0
MAX_DAYS = 60
POINTS_STEP, POINTS_VALUE = 500, 10
MIN_AGE = 21

BRANCHES = [
    {"id": 1, "name": "Pinmoor Central", "address": "14 Station Parade, Pinmoor", "closed": None},
    {"id": 2, "name": "Pinmoor Airport", "address": "Arrivals Hall, Pinmoor Airport", "closed": None},
    {"id": 3, "name": "Harrow Quay", "address": "2 Dockside Row, Harrow Quay", "closed": None},
    {"id": 4, "name": "Eastfell", "address": "The Old Garage, Eastfell", "closed": 6},
]

# branch, class, model, seats, gearbox, plate, tank litres, odometer
CARS = [
    (1, "Small", "Corvid Dart", 4, "Manual", "PM21 KTA", 40, 31240),
    (1, "Small", "Corvid Dart", 4, "Automatic", "PM22 HVC", 40, 22815),
    (1, "Small", "Mellor Wren", 5, "Automatic", "PM23 ODL", 40, 14302),
    (1, "Family", "Mellor Finch", 5, "Manual", "PM22 RWE", 48, 27760),
    (1, "Family", "Mellor Finch", 5, "Automatic", "PM23 TGN", 48, 16944),
    (1, "Family", "Halden Crest", 5, "Automatic", "PM24 BXU", 48, 9120),
    (1, "Estate", "Halden Crest Estate", 5, "Manual", "PM21 YLF", 56, 40118),
    (1, "Estate", "Orrin Vale", 5, "Automatic", "PM23 CJK", 56, 18407),
    (1, "SUV", "Tarn Ridge", 5, "Automatic", "PM24 EWP", 60, 11873),
    (1, "SUV", "Tarn Summit", 7, "Automatic", "PM23 NAV", 64, 20551),
    (1, "Van", "Dray 200", 3, "Manual", "PM20 LDG", 70, 52390),
    (1, "Premium", "Orrin Regent", 5, "Automatic", "PM24 VRT", 62, 7015),
    (2, "Small", "Corvid Dart", 4, "Manual", "PM22 AKS", 40, 25630),
    (2, "Small", "Mellor Wren", 5, "Automatic", "PM24 GHY", 40, 6248),
    (2, "Family", "Mellor Finch", 5, "Manual", "PM21 UPO", 48, 38802),
    (2, "Family", "Halden Troupe", 7, "Automatic", "PM23 JRD", 58, 19376),
    (2, "Estate", "Orrin Vale", 5, "Automatic", "PM22 WZE", 56, 29911),
    (2, "SUV", "Tarn Ridge", 5, "Automatic", "PM23 FBM", 60, 17289),
    (2, "SUV", "Tarn Summit", 7, "Automatic", "PM24 KCX", 64, 8437),
    (2, "Premium", "Orrin Regent", 5, "Automatic", "PM23 SLB", 62, 13650),
    (3, "Small", "Mellor Wren", 5, "Manual", "PM21 DNH", 40, 34127),
    (3, "Family", "Halden Crest", 5, "Automatic", "PM22 PTV", 48, 24093),
    (3, "Estate", "Halden Crest Estate", 5, "Manual", "PM23 XEA", 56, 15508),
    (3, "SUV", "Tarn Ridge", 5, "Automatic", "PM22 MUR", 60, 28754),
    (3, "Van", "Dray 200", 3, "Manual", "PM21 GOW", 70, 47266),
    (4, "Small", "Corvid Dart", 4, "Manual", "PM20 ZKN", 40, 45981),
    (4, "Family", "Mellor Finch", 5, "Manual", "PM22 CSY", 48, 26370),
    (4, "Van", "Dray 350", 3, "Manual", "PM22 THB", 80, 33845),
]


def password_hash(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 20_000).hex()


DEMO_HASH = password_hash(PASSWORD, SALT)


def world(today: dt.date) -> dict:
    """A fresh copy of everything one visitor can see and change."""

    def day(n: int) -> str:
        return (today + dt.timedelta(days=n)).isoformat()

    keys = ("branch", "class", "model", "seats", "gearbox", "plate", "tank", "odometer")
    cars = [{"id": i} | dict(zip(keys, row, strict=True)) for i, row in enumerate(CARS, start=1)]
    bookings: list[dict] = []
    invoices: list[dict] = []

    def book(bid, customer, car_id, start, end, status, back="09:30", **opts):
        car = cars[car_id - 1]
        begin, finish = f"{day(start)}T14:00", f"{day(end)}T{back}"
        q = pricing.quote(car, dt.datetime.fromisoformat(begin), dt.datetime.fromisoformat(finish), opts)
        b = {
            "id": bid,
            "ref": f"PMH-{bid}",
            "customer": customer,
            "car": car_id,
            "driver": next(c["name"] for c in customers if c["id"] == customer),
            "start": begin,
            "end": finish,
            "from": car["branch"],
            "to": car["branch"],
            "status": status,
            "cover": opts.get("cover") or "basic",
            "cancel_fee": None,
            "cancelled_on": None,
            "odometer_out": car["odometer"] if status == "out" else None,
            "charges": [],
            "damage_note": "",
        } | {k: q[k] for k in ("days", "lines", "hire", "total", "excess")}
        bookings.append(b)
        return b

    def invoice(b, paid, charges=()):
        b["charges"] = [{"key": k, "label": label, "amount": amount} for k, label, amount in charges]
        lines = b["lines"] + b["charges"]
        invoices.append(
            {
                "id": 2000 + b["id"],
                "number": f"INV-{2000 + b['id']}",
                "booking": b["id"],
                "customer": b["customer"],
                "issued": b["end"][:10],
                "status": "paid" if paid else "due",
                "lines": lines,
                "total": pricing.money(sum(x["amount"] for x in lines)),
            }
        )

    customers = [
        {"id": 1, "name": "Isla Marsh", "phone": "01632 960114", "email": "isla@pinmoor.test",
         "licence": "MARSH952147IL9KT"},
        {"id": 3, "name": "Owen Pike", "phone": "01632 960358", "email": "owen.pike@post.test",
         "licence": "PIKE9806239OW4RB"},
        {"id": 4, "name": "Marta Hale", "phone": "01632 960771", "email": "marta.hale@post.test",
         "licence": "HALE9755108MA2DN"},
        {"id": 5, "name": "Priya Lorne", "phone": "01632 960902", "email": "priya.lorne@post.test",
         "licence": "LORNE861094PR7XC"},
    ]  # fmt: skip

    invoice(book(1012, 1, 8, -75, -70, "completed", satnav=True), True)
    invoice(book(1019, 4, 17, -52, -47, "completed", cover="plus"), True)
    invoice(book(1026, 1, 5, -40, -36, "completed", cover="plus"), True)
    invoice(book(1031, 3, 11, -33, -31, "completed"), True)
    invoice(book(1034, 1, 7, -20, -17, "completed"), False, [("late", "Late return, 2 hours", 30.0)])
    invoice(book(1037, 5, 20, -15, -12, "completed", cover="zero"), True)
    cancelled = book(1040, 1, 18, -10, -7, "cancelled")
    cancelled.update(cancel_fee=0.0, cancelled_on=day(-19))
    book(1043, 1, 3, -3, 0, "out", back="10:00")
    book(1045, 3, 15, -2, 2, "out", cover="plus")
    book(1047, 5, 4, 0, 3, "booked", cover="plus")
    book(1048, 4, 14, 0, 2, "booked")
    book(1051, 3, 19, 4, 7, "booked", cover="zero")
    book(1053, 1, 6, 5, 8, "booked", cover="plus")
    book(1054, 1, 2, 7, 10, "booked")
    book(1056, 1, 9, 20, 23, "booked", satnav=True)
    called_off = book(1058, 1, 13, 12, 14, "cancelled")
    called_off.update(cancel_fee=0.0, cancelled_on=day(-1))
    bookings.sort(key=lambda b: b["start"])

    def born(years: int, extra_days: int) -> str:
        return (today - dt.timedelta(days=round(years * 365.25) + extra_days)).isoformat()

    return {
        "today": today.isoformat(),
        "users": [
            {"id": 1, "name": "Isla Marsh", "email": "isla@pinmoor.test", "role": "customer", "salt": SALT.hex(),
             "hash": DEMO_HASH},
            {"id": 2, "name": "Tomas Reed", "email": "tomas@pinmoor.test", "role": "staff", "salt": SALT.hex(),
             "hash": DEMO_HASH},
        ],
        "customers": customers,
        "cars": cars,
        "bookings": bookings,
        "invoices": invoices,
        "blocks": [
            {"id": 1, "car": 10, "from": day(8), "to": day(16), "reason": "Gearbox repair"},
            {"id": 2, "car": 23, "from": day(-1), "to": day(3), "reason": "Annual service"},
        ],
        "drivers": [
            {"id": 1, "name": "Isla Marsh", "born": born(34, 90), "licence": "MARSH952147IL9KT",
             "since": born(15, 20), "expires": day(1460), "main": True},
            {"id": 2, "name": "Rory Marsh", "born": born(22, 120), "licence": "MARSH004127RO3ZP",
             "since": born(3, 40), "expires": day(2190), "main": False},
        ],
        "offers": [
            {"code": "HELLO15", "percent": 15, "min_days": 3, "ends": day(60), "about": "15% off the hire charge"},
            {"code": "FLEX20", "percent": 20, "min_days": 10, "ends": day(45), "about": "20% off the hire charge"},
            {"code": "SUNNY25", "percent": 25, "min_days": 1, "ends": day(-12), "about": "25% off the hire charge"},
        ],
        "points": [{"date": day(-90), "label": "Welcome bonus", "points": 500}],
        "vouchers": [],
        "settings": {"email": "isla@pinmoor.test", "phone": "01632 960114", "reminders": True, "news": False},
        "next_id": 1100,
    }  # fmt: skip
