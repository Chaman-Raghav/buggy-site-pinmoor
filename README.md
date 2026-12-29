# buggy-site-pinmoor: Pinmoor Car Hire

Pinmoor Car Hire is a demo car rental site (search, prices and booking, drivers, invoices, points, settings, and a
branch desk with fleet and reports) with **40 functional bugs planted on purpose**, to measure how many an AI QA
scanner finds. Its bugs break car hire rules: rental days and grace periods, weekend and long-hire rates, driver ages
and licences, offers, cancellation fees, late returns and fuel, double bookings, and who may see what.

It is not a real company: no real cars, bookings or payments, and it says so on every page.

[BUGS.md](BUGS.md) is the answer key: for each bug, the steps to reproduce, what should happen, what happens, its
severity, how hard it is to notice and where it is in the code. The site never serves that file, and nothing it
serves names or hints at a bug. The rules each bug breaks are published on the site (`/help` and `/offers`).

## Run it

```sh
python -m pinmoor          # http://localhost:8093 (PORT changes the port)
```

Standard library only (Python 3.11+); no install step.

- Accounts (password `Pinmoor@2026`, shown on the login page): `isla@pinmoor.test` (customer),
  `tomas@pinmoor.test` (branch staff: pick-ups, returns, fleet and reports).
- Every visitor (cookie) gets a private copy of the demo world, dated around today, so parallel scans never see each
  other's changes. Both accounts share that copy within one browser. A restart or redeploy resets everything.

## Deploy on Railway

New service → GitHub repo → [this repository](https://github.com/Chaman-Raghav/buggy-site-pinmoor), then **Generate
domain** under Networking. `railway.json` sets the start command and health check (`/healthz`); no variables or volume
are needed. Avoid redeploying while a scan runs.

## Development

```sh
pip install ruff pytest
ruff check . && ruff format --check .
pytest -q
```

`tests/test_pinmoor.py` keeps the server-side bugs in place and checks that nothing served gives a bug away.
Server-side code marks each bug with a `BUG-nn` comment; the served files must not.
