# Changelog

## v0.1.0 — 2026-12-18
- Initial release: Decimal-exact reconciliation of courier COD payout
  statements against a seller parcel list.
- Exceptions: missing, duplicate (both sides), unknown, COD shortfall,
  charge overcharge vs rate card, unexpected return charge, stale unpaid,
  received-amount mismatch.
- EN/BN text reports, JSON output, exceptions CSV, ready-to-send dispute
  message, CI-friendly exit codes (0 matched / 2 exceptions / 1 error).
- Tolerant CSV headers, Bengali-digit and ৳/Tk money parsing.
