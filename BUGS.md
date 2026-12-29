# Pinmoor Car Hire: answer key (40 planted bugs)

Pinmoor Car Hire is a demo car rental site (search, prices and booking, drivers, invoices, points, settings, and a
branch desk with fleet and reports) with **functional bugs planted on purpose**, for checking what an AI QA scanner
finds. Most bugs break a rule published on the site, so finding them takes the rules, some arithmetic, a download, a
second page or the staff account.

This file is never served, and nothing the site serves (pages, scripts, CSS, images) names or hints at a bug.
Server-side code marks each one with a `BUG-nn` comment; `tests/test_pinmoor.py` keeps the server-side ones in place.
The rules every bug breaks are published on the site's **Hire rules** page (`/help`) and on **Offers** (`/offers`).

## Run it

- **Locally**: `python -m pinmoor` (port 8093, or `PORT`), then open http://localhost:8093.
- **Railway**: New service → GitHub repo → this repository, then **Generate domain**. `railway.json` sets the start
  command and health check; no variables or volume needed.

Every visitor (cookie) gets a private copy of the demo world, dated around today, so parallel scans never see each
other's changes. Logging in as Isla and then Tomas in the same browser shares one world, so what Tomas does shows up
for Isla. A restart resets everything.

## Test data

Days below are counted from the day the session starts ("day 0" is today, UTC).

| What | Value |
|---|---|
| Accounts (password `Pinmoor@2026`, listed on the login page) | `isla@pinmoor.test` Isla Marsh, customer · `tomas@pinmoor.test` Tomas Reed, branch staff |
| Branches | Pinmoor Central (12 cars), Pinmoor Airport (8), Harrow Quay (5), Eastfell (3, closed on Sundays) |
| Saved drivers | Isla Marsh (34) and Rory Marsh (22) |
| Isla's upcoming bookings | PMH-1053 Halden Crest, days 5–8, Plus cover · PMH-1054 Corvid Dart, days 7–10 · PMH-1056 Tarn Ridge PM24 EWP (SUV), days 20–23, satnav. All 14:00 to 09:30 |
| Isla on hire | PMH-1043 Mellor Wren, 40-litre tank, out at 14,302 miles, due back today 10:00 |
| Isla's past and cancelled | PMH-1012 and PMH-1026 (paid), PMH-1034 (INV-3034, due, 2 hours late) · PMH-1040 and PMH-1058 cancelled free of charge |
| Other customers | Owen Pike: PMH-1051 (days 4–7) and PMH-1045 (out, 38,802 miles) · Priya Lorne: PMH-1047, pick-up today · Marta Hale: PMH-1048, pick-up today |
| Maintenance | PM23 NAV Tarn Summit (Central), days 8–16 · PM23 XEA Halden Crest Estate (Harrow Quay), days −1 to 3 |
| Offers | HELLO15 (15%, 3+ days), FLEX20 (20%, 10+ days), SUNNY25 (25%, ended on day −12) |

Difficulty: **Medium** needs a flow or a comparison; **Hard** needs the published rules, a second page, a download,
a reload or the staff account; **Expert** needs arithmetic across several numbers or a calendar edge.

## The bugs

### Searching for a car

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-01 | The 59-minute grace period is ignored | Find a car: Small, a weekday 10:00 to the next day 10:30, Search | 1 day, £32.00 (24 h 30 min is within the grace) | "Hire charge for 2 days", £64.00 | High | Hard | `pricing.py` `rental_days` |
| BUG-02 | Cars in for maintenance are offered | As Tomas, Fleet: PM23 NAV Tarn Summit is in for gearbox repair on days 8–16. As Isla, search Pinmoor Central, SUV, day 9 to day 11 | Tarn Summit not offered | It is offered and can be booked | High | Hard | `server.py` `Store.is_free` |
| BUG-03 | "5 or more" seats leaves out 7-seaters | Pinmoor Central, Seats "5 or more", Search, Show more cars; compare with "7 or more" | 5-seat and 7-seat cars | Only 5-seat cars; the 7-seat Tarn Summit is missing | Medium | Medium | `server.py` `Store.search` |
| BUG-04 | "Show more cars" forgets the gearbox filter | Pinmoor Central, day 30 to day 33, Gearbox Automatic, Search, Show more cars | Only automatic cars | Manual cars are added to the list | Low | Hard | `static/search.js` (gearbox left out of the next page's request) |
| BUG-05 | Eastfell can be booked on a Sunday | Search Eastfell with a pick-up on a Sunday, choose a car, Confirm | Refused: Eastfell is closed on Sundays | Booked with a Sunday pick-up | Low | Hard | `server.py` `Store.check_dates` |
| BUG-06 | A car can be double-booked | Isla has Tarn Ridge PM24 EWP on days 20–23 (PMH-1056). Search Central, SUV, day 18 to day 25, choose Tarn Ridge, Confirm | Not offered: the car is already out on those days (a search for day 21 to 22 hides it) | Offered and booked, so the same car is on two hires at once | Critical | Hard | `server.py` `Store.is_free` (a hire that spans a whole booking gets through) |

### Prices and booking

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-07 | Sundays don't get the weekend rate | Search Central, Small, Saturday 10:00 to Monday 10:00, choose a car | Weekend rate on 2 days: £9.60 | "Weekend rate, 1 day (+15%)", £4.80 | Medium | Expert | `pricing.py` `weekend_days` |
| BUG-08 | No long-hire discount at exactly 7 days | Book any car for exactly 7 days, then for 8 days | 10% off from 7 days | No discount line at 7 days; 8 days has one | Medium | Hard | `pricing.py` `quote` |
| BUG-09 | The young driver fee has no upper limit | Book a Small car for 12 days, Driver: Rory Marsh (22) | £120 (the most per hire) | £144.00 | High | Hard | `pricing.py` `quote` |
| BUG-10 | The one-way fee isn't in the total | Search Central with return to Pinmoor Airport, choose a car | Total includes the £45 one-way fee | The £45 line is shown but the total leaves it out | High | Medium | `pricing.py` `quote` |
| BUG-11 | Only one child seat is charged | Book a car for 3 days, Child seats 2 | £36.00 (2 × £6 × 3 days) | "Child seat × 2", £18.00 | Medium | Medium | `pricing.py` `quote` |
| BUG-12 | Offers also discount extras and cover | Small car, Monday to Saturday (5 days, £160), Zero-excess cover (£75), offer HELLO15 | £24.00 off (15% of the £160 hire charge) | £35.25 off (15% of £235) | Medium | Expert | `pricing.py` `quote` |
| BUG-13 | An ended offer still works | Offers: SUNNY25 is marked Ended. Use SUNNY25 on a booking | Refused | "Offer SUNNY25 added.", 25% off | Medium | Medium | `server.py` `Store._quote` |
| BUG-14 | Offer codes are case-sensitive | Book a car for 3 days or more, offer code `hello15` | Added (capital letters don't matter) | "We don't recognise that offer code." | Low | Medium | `server.py` `Store._quote` |
| BUG-15 | The booking shows the wrong deposit | Book an SUV: the price panel says £400.00 deposit. Confirm and look at the booking (or open PMH-1056) | £400.00 (SUV) | £200.00, whatever the class | Medium | Hard | `server.py` `Store.view` |
| BUG-16 | Under-25s can book SUV and Premium cars | Choose a Premium car, Driver: Rory Marsh (22), Confirm | Refused: 25 or over | Booked | High | Hard | `server.py` `Store._quote` |

### My bookings

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-17 | The Upcoming count includes cancelled bookings | Bookings: compare the number on the Upcoming tab with its list | Upcoming (3) | "Upcoming (5)" over a list of 3 | Low | Medium | `static/bookings.js` (`counts.booked`) |
| BUG-18 | Cancelling costs twice what the dialog says | PMH-1053 (pick-up on day 5): Cancel booking, read the dialog, confirm | 25% of the total, as the dialog and rules say | 50% of the total is charged | Critical | Hard | `server.py` `Store.cancel_booking` |
| BUG-19 | Exactly 7 days' notice isn't free | PMH-1054 (pick-up on day 7): Cancel booking, read the dialog | "Cancelling now is free." | 25% of the booking total | Medium | Hard | `server.py` `Store.cancel_share` |
| BUG-20 | Changing the dates doesn't change the price | PMH-1056: Change dates, return on day 26 instead of 23, Save | The price is worked out for 6 days | Length says 6 days; the lines and total are still for 3 | High | Hard | `server.py` `Store.change_booking` |
| BUG-21 | The calendar file has the wrong return time | PMH-1056: Add to calendar, open the .ics file | Ends at 09:30, the return time | Ends at 14:00, the pick-up time | Low | Hard | `static/booking.js` (`DTEND`) |
| BUG-22 | Other customers' bookings can be opened | As Isla, open `/booking?id=1051` | "We couldn't find that booking" | Owen Pike's booking with phone, email and licence number | Critical | Hard | `server.py` `Store.booking` |
| BUG-23 | An unknown booking hangs on "Loading…" | Open `/booking?id=999` | "We couldn't find that booking" | "Loading…" forever and a JavaScript error | Low | Medium | `static/booking.js` (no check on the response) |

### Drivers

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-24 | Expired licences are accepted | Drivers: add someone aged 30 with a 16-character licence that expired last month | Refused: the licence must be valid | "… added." | High | Medium | `server.py` `Store.add_driver` |
| BUG-25 | People pass as 21 a few days early | Drivers: add someone who turns 21 in 3 days (all else valid) | "Drivers must be 21 or over." | Added, and listed as "Age 20" | Medium | Expert | `server.py` `Store.add_driver` (days ÷ 365) |
| BUG-26 | Licence numbers aren't checked | Drivers: add a driver with licence number `ABC` | Refused: 16 letters and numbers | "… added." | Low | Medium | `server.py` `Store.add_driver` |

### Invoices and points

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-27 | VAT is worked out on the wrong amount | Open INV-3034 and compare the VAT with the total | Total ÷ 6 (prices include 20% VAT): a £120 invoice has £20 | 20% of the total: a £120 invoice would show £24 | High | Expert | `static/invoice.js` |
| BUG-28 | "Left to pay" counts paid invoices | Invoices: compare Left to pay with the invoices marked Due | INV-3034 only | All three invoices, two of them paid | Medium | Medium | `static/invoices.js` |
| BUG-29 | You can use points you don't have | Points: use 5000 | Refused: the balance is under 2,000 | A £100 voucher and a negative balance | High | Medium | `server.py` `Store.redeem` |
| BUG-30 | Cancelled hires earn points | Points: History lists PMH-1040 and PMH-1058; both are under Cancelled in Bookings | Nothing for cancelled hires | Points added for both | Medium | Hard | `server.py` `Store.points` |

### Settings

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-31 | Saving contact details turns text reminders off | Settings: "Text me a reminder" is ticked. Change the mobile number, Save contact details, reload | Reminders still on | Reminders off | Low | Hard | `server.py` `Store.save_contact` |

### Branch desk (Tomas)

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-32 | Cars go out without a licence check | Branch desk: Hand over PMH-1047, leave the licence box unticked, Hand over car | Refused until the box is ticked | "PMH-1047 is out on hire." | High | Medium | `server.py` `Store.hand_over` |
| BUG-33 | The odometer can go backwards | Take back PMH-1045 (out at 38,802 miles) with odometer 100 | Refused | Accepted: miles driven −38,702 | Medium | Medium | `server.py` `Store.take_back` |
| BUG-34 | Late fees drop the last part hour | Take back PMH-1043 (due today 10:00) at 12:20 | 3 started hours, £45.00 | "Late return, 2 hours", £30.00 | High | Hard | `server.py` `Store.take_back` |
| BUG-35 | Fuel is charged for what's left in the tank | Take back PMH-1043 (40-litre tank) with fuel 6/8 | 10 litres missing, £21.00 (plus the £18 service) | "Fuel, 30 litres", £63.00 | High | Expert | `server.py` `Store.take_back` |
| BUG-36 | Goodwill credits over £50 are accepted | Goodwill credit: INV-3034, amount 80, any reason | Refused: up to £50 per hire | "£80.00 credited." | High | Medium | `server.py` `Store.credit` |

### Fleet and reports

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-37 | Fleet pages repeat a car | Fleet: look at the last car on page 1, then Next | Page 2 starts with the next car | Page 2 starts with the same car (PM23 NAV) | Low | Medium | `server.py` `Store.fleet` |
| BUG-38 | A booked car can be taken off the road | Fleet: PM24 EWP Tarn Ridge, day 21 to day 22, any reason, Add maintenance | Refused: it's booked on days 20–23 (PMH-1056) | "… is off the road for those days." | High | Hard | `server.py` `Store.add_block` |
| BUG-39 | The CSV breaks on customer names | Reports: Download CSV, open it as a spreadsheet | 8 columns, as in the heading row | Names like Marsh, Isla aren't quoted, so rows have 9 cells and shift one column | Medium | Hard | `server.py` `Store.reports_csv` |
| BUG-40 | Customers can open the staff reports | As Isla, open `/reports` | "Not for this account" | Takings by month and every customer's bookings, with the CSV | Critical | Hard | `server.py` `PAGES`, `Store.reports` |

## What is not a planted bug

- Console errors that come with a bug or a page: 400 on a refused form (such as BUG-14), 401 on a wrong password, 404
  and the JavaScript error on an unknown booking (BUG-23), 403 on `/staff` or `/fleet` as Isla and on customer pages as
  Tomas, 404 on unknown pages.
- Bugs that combine: BUG-07 also lowers the seeded bookings and invoices that cover a Sunday; BUG-01 also changes the
  length after a date change; BUG-10 carries on to the booking and its invoice; BUG-02 also lets dates be changed onto
  maintenance days; BUG-04 can list a car twice; BUG-30 also adds points as soon as a booking is cancelled; the second
  Tarn Ridge booking made for BUG-06 also gets the BUG-15 deposit.
- BUG-22 is about viewing: cancelling or changing another customer's booking is refused.
- BUG-35 can't show at 4/8, where the missing fuel equals the fuel left, or with a full tank.
- BUG-40: the menu doesn't link customers to `/reports`; the address has to be opened directly.
- Amounts on seeded bookings change with the weekday the session starts on, because of the weekend rate.
- Date pickers show dates in the browser's format.
- Each visitor has a private world: changes in one browser session do not show in another.
- "Demo site for QA testing" in the footer and the demo accounts on the login page.

By area: searching for a car 6, prices and booking 10, my bookings 7, drivers 3, invoices and points 4, settings 1, branch desk (Tomas) 5, fleet and reports 4.
By difficulty: Medium 15, Hard 20, Expert 5. By severity: Critical 4, High 14, Medium 13, Low 9.
