"""How a hire is priced: rental days, rates, extras, cover, fees and offers."""

import datetime as dt

CLASSES = {
    "Small": {"rate": 32.0, "deposit": 200.0, "min_age": 21},
    "Family": {"rate": 44.0, "deposit": 200.0, "min_age": 21},
    "Estate": {"rate": 52.0, "deposit": 200.0, "min_age": 21},
    "Van": {"rate": 58.0, "deposit": 300.0, "min_age": 21},
    "SUV": {"rate": 64.0, "deposit": 400.0, "min_age": 25},
    "Premium": {"rate": 95.0, "deposit": 750.0, "min_age": 25},
}
COVERS = {
    "basic": {"name": "Basic cover", "per_day": 0.0, "excess": 1200.0},
    "plus": {"name": "Plus cover", "per_day": 9.0, "excess": 400.0},
    "zero": {"name": "Zero-excess cover", "per_day": 15.0, "excess": 0.0},
}
GRACE_MINUTES = 59
WEEKEND_RATE = 0.15
CHILD_SEAT, SATNAV, EXTRA_DRIVER, ROOF_BOX = 6.0, 4.0, 7.0, 25.0
YOUNG_FEE, YOUNG_MAX_DAYS, YOUNG_UNDER = 12.0, 10, 25
ONE_WAY_FEE = 45.0
MILES_PER_DAY, EXTRA_MILE = 200, 0.18
LATE_PER_HOUR = 15.0
FUEL_PER_LITRE, REFUEL_SERVICE = 2.10, 18.0


def money(x: float) -> float:
    return round(x + (1e-9 if x >= 0 else -1e-9), 2)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def rental_days(start: dt.datetime, end: dt.datetime) -> int:
    minutes = int((end - start).total_seconds() // 60)
    # BUG-01: the 59-minute grace period is ignored, so one minute over a 24-hour period adds a day
    return max(1, -(-minutes // 1440))


def weekend_days(start: dt.datetime, days: int) -> int:
    # BUG-07: only Saturdays count; rental days that start on a Sunday should carry the weekend rate too
    return sum(1 for i in range(days) if (start + dt.timedelta(days=i)).weekday() == 5)


def age_on(born: dt.date, day: dt.date) -> int:
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def quote(car: dict, start: dt.datetime, end: dt.datetime, opts: dict) -> dict:
    """Price a hire. opts: one_way, age, child_seats, satnav, extra_driver, roof_box, cover and promo (an offer)."""
    rate = CLASSES[car["class"]]["rate"]
    days = rental_days(start, end)
    lines = [{"key": "hire", "label": f"{plural(days, 'day')} at £{rate:.2f}", "amount": money(rate * days)}]

    def add(key, label, amount):
        lines.append({"key": key, "label": label, "amount": money(amount)})

    weekend = weekend_days(start, days)
    if weekend:
        add("weekend", f"Weekend rate, {plural(weekend, 'day')} (+15%)", rate * WEEKEND_RATE * weekend)
    base = sum(x["amount"] for x in lines)
    if days >= 28:
        add("long", "Long hire, 20% off", -base * 0.20)
    elif days > 7:  # BUG-08: a hire of exactly 7 days misses the 10% discount
        add("long", "Long hire, 10% off", -base * 0.10)
    hire = money(sum(x["amount"] for x in lines))
    seats = opts.get("child_seats") or 0
    if seats:
        add("child", f"Child seat × {seats}", CHILD_SEAT * days)  # BUG-11: the number of seats is left out
    if opts.get("satnav"):
        add("satnav", "Satnav", SATNAV * days)
    if opts.get("extra_driver"):
        add("extra_driver", "Extra driver", EXTRA_DRIVER * days)
    if opts.get("roof_box"):
        add("roof_box", "Roof box", ROOF_BOX)
    cover = COVERS[opts.get("cover") or "basic"]
    if cover["per_day"]:
        add("cover", cover["name"], cover["per_day"] * days)
    if (opts.get("age") or 99) < YOUNG_UNDER:
        add("young", "Young driver fee", YOUNG_FEE * days)  # BUG-09: should stop at 10 days (£120)
    promo = opts.get("promo")
    if promo:
        # BUG-12: taken off extras, cover and fees as well; offers only cover the hire charge
        add(
            "promo",
            f"Offer {promo['code']}, {promo['percent']}% off",
            -sum(x["amount"] for x in lines) * promo["percent"] / 100,
        )
    total = money(sum(x["amount"] for x in lines))
    if opts.get("one_way"):
        add("one_way", "One-way fee", ONE_WAY_FEE)  # BUG-10: listed after the total is added up, so never charged
    return {
        "days": days,
        "lines": lines,
        "hire": hire,
        "total": total,
        "deposit": CLASSES[car["class"]]["deposit"],
        "excess": cover["excess"],
    }
