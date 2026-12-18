# Automation workflow — weekly payout check

Goal: no delivered parcel goes unpaid unnoticed, and no charge quietly
exceeds the rate card.

## Trigger
Every time a courier payout lands (bank/bKash credit), or weekly on a
fixed day.

## Steps
1. Export/maintain `parcels.csv` (consignment, status, cod_amount, advance,
   expected charges, delivered_on). Record advances BEFORE booking so the
   expected collection is right.
2. Save the courier statement as `statement.csv`
   (consignment, cod_collected, delivery_charge, cod_fee, return_charge).
3. Run:
   ```bash
   python -m cod_payout_reconciler reconcile \
     --parcels parcels.csv --statement statement.csv \
     --received <amount that arrived> \
     --exceptions-csv exceptions.csv --dispute
   ```
4. Exit code 0 = matched, file it and stop. Exit code 2 = read the
   exceptions: `stale_unpaid` and `missing_from_statement` first (biggest
   money), then overcharges and shortfalls.
5. Send the dispute message to the courier (human reviews first), quoting
   consignment ids. Keep `exceptions.csv` as the audit trail.
6. When the courier pays a missing parcel in a later statement, it simply
   matches next run — remove nothing by hand.

## Scheduling sketch (cron, weekly)
```cron
0 10 * * 6  cd ~/shop && python -m cod_payout_reconciler reconcile --parcels parcels.csv --statement statement.csv --exceptions-csv exceptions.csv || true
```

## Agent variant
Give an AI agent `prompts/system_agent.md`, the two CSVs, and shell access
to this CLI. The agent runs the tool, explains exceptions in the seller's
language, and drafts — never sends — the courier message.
