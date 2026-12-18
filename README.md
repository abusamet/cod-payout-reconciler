<p align="center">
  <img src="assets/banner.svg" alt="cod-payout-reconciler" width="100%">
</p>

<h1 align="center">cod-payout-reconciler</h1>

<p align="center"><strong>Did the courier actually pay you for every parcel? Match each COD payout statement against your own parcel list and find the money that quietly went missing.</strong></p>

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License: MIT">
  <img src="https://img.shields.io/github/actions/workflow/status/abusamet/cod-payout-reconciler/ci.yml?branch=main&label=CI" alt="CI">
  <img src="https://img.shields.io/badge/version-0.1.0-blue" alt="Version 0.1.0">
  <img src="https://img.shields.io/badge/python-3.10%2B-blue" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs Welcome">
</p>

## Why this exists

Bangladesh F-commerce runs on cash on delivery. The courier collects the cash, keeps delivery/COD/return charges, and pays the seller in lump sums days later. Matching that lump sum back to individual parcels is where money leaks:

- a **delivered parcel never appears** in any payout,
- a **return charge** is kept that you never agreed to,
- the **delivery charge creeps above your rate card**,
- an **advance** the buyer paid by bKash was never recorded, so the expected COD looks wrong,
- the amount that **arrived in bank/bKash differs** from the statement net.

Sellers usually discover this weeks later, if ever, and write the difference off as a mystery. `cod-payout-reconciler` does the matching in seconds, Decimal-exact, fully offline, with zero dependencies — and drafts the message to send the courier.

> Companion tool: [cod-profit-guard](https://github.com/abusamet/cod-profit-guard) prices an order *before* you ship (courier + COD fee + returns + ads). This repo reconciles the money *after* the courier pays.

## Key features

- **Parcel-by-parcel matching** by consignment id between your list and the courier statement.
- **8 exception types**: `missing_from_statement`, `stale_unpaid` (delivered long ago, still unpaid), `duplicate_parcel`, `duplicate_statement`, `unknown_in_statement`, `cod_shortfall`, `charge_overcharge` (vs your rate card), `unexpected_charge_on_return`, plus `received_mismatch` when the bank/bKash credit differs from the statement.
- **Advances and partial deliveries handled**: expected collection = COD − advance; returned parcels expect only the agreed return charge.
- **Money at stake** total, so you chase the biggest leak first.
- **English and Bangla reports**, JSON output, exceptions CSV audit trail.
- **Ready-to-send dispute message** (EN/BN) listing every exception by consignment.
- **CI/cron friendly exit codes**: `0` matched, `2` exceptions found, `1` input error.
- **Forgiving CSV input**: header aliases (`tracking_id`, `collected`, …), status aliases (`rto`, `refused`, `in_transit`, …), Bengali digits, `৳`/`Tk`/comma money formats.
- **No invented rates**: expected charges come from *your* rate card input; the tool ships no courier price table as fact.

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="Architecture: parcel list and courier statement feed the reconcile engine, producing exceptions, reports and a dispute message" width="100%">
</p>

Flow: `csv_io` loads both CSVs with tolerant headers → `reconcile` matches by consignment and raises typed exceptions → `report` renders EN/BN text, JSON, exceptions CSV, or a dispute message → `cli` wires it together with exit codes. All money is `Decimal`; there are no network calls and no credentials.

## Quick start

Requires Python 3.10+. No dependencies, nothing to install from PyPI (this project is not published there) — clone and run:

```bash
git clone https://github.com/abusamet/cod-payout-reconciler.git
cd cod-payout-reconciler
python -m cod_payout_reconciler reconcile \
  --parcels examples/parcels.csv \
  --statement examples/statement.csv \
  --received 4940 --as-of 2026-12-18
```

Output (demo data — the statement overcharged one parcel and never paid for DEMO-1005):

```text
== COD payout reconciliation ==
Verdict: EXCEPTIONS FOUND
Expected net (your list): ৳6,380.00
Statement net (courier): ৳4,940.00
Statement - expected: -৳1,440.00
Received (bank/bKash): ৳4,940.00
Money at stake in exceptions: ৳1,440.00

Exceptions to chase (3):
  [charge_overcharge] DEMO-1003: courier kept 180 in charges, rate card allows 120 (৳60.00)
  [missing_from_statement] DEMO-1005: delivered parcel not in this payout statement (৳1,380.00)
  [stale_unpaid] DEMO-1005: delivered 2026-12-01, still unpaid after 17 days (same money as missing_from_statement) (৳0.00)
```

Add `--dispute --courier <name>` for a ready-to-send message, `--lang bn` for a Bangla report, `--format json` for machine output, `--exceptions-csv exceptions.csv` for an audit file, `--tolerance` and `--stale-days` to tune the checks.

### Your CSVs

`parcels.csv` (your list — record advances *before* booking):

```csv
consignment,courier,status,cod_amount,advance,expected_delivery_charge,expected_cod_fee,expected_return_charge,delivered_on
DEMO-1001,DemoCourier,delivered,1850,0,120,0,0,2026-12-10
```

`statement.csv` (from the courier):

```csv
consignment,cod_collected,delivery_charge,cod_fee,return_charge,other_charge
DEMO-1001,1850,120,0,0,0
```

### Library use

```python
from decimal import Decimal
from cod_payout_reconciler import load_parcels_file, load_statement_file, reconcile, render_text

report = reconcile(load_parcels_file("parcels.csv"),
                   load_statement_file("statement.csv"),
                   received=Decimal("4940"))
print(render_text(report, lang="bn"))
print(report.verdict, report.money_at_stake)
```

Run the tests:

```bash
python -m unittest discover -s tests -v
```

## Agentic prompts & automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for an AI agent that runs this CLI, explains exceptions in the seller's language (English/Bangla/Banglish), and drafts — never sends — the courier dispute message. The agent must take all arithmetic from the tool, never from prose.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — weekly payout-check workflow with a cron sketch: export parcels, save the statement, reconcile on every payout, chase `stale_unpaid` first, keep `exceptions.csv` as the audit trail.

## Honest limitations

- Matching is by consignment id only. If the courier renumbers parcels or your ids have typos, they surface as `unknown_in_statement` + `missing_from_statement` pairs for you to confirm — the tool does not fuzzy-match money.
- The overcharge check is only as good as the expected charges you enter; with no rate-card input it can only compare collections, not charges.
- One statement at a time: a parcel paid in a later payout shows as missing until that later run. Keep your parcel list cumulative.
- CSV only — no courier API integration, no Excel parsing (export to CSV first).
- This is a reconciliation aid, not accounting software and not financial advice.

## Roadmap

- Multi-statement runs (match a parcel against any of several payouts).
- Optional fuzzy consignment suggestions for typo'd ids (suggest, never auto-match).
- Per-courier summary (effective charge rate, average days-to-pay).
- Banglish report wording alongside EN/BN.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Zero runtime dependencies and `Decimal` money are deliberate — please keep both. Sample data must be obviously fictional.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Abu Samet Ibna Haque.
