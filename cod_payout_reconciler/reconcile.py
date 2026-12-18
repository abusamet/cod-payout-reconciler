# SPDX-License-Identifier: MIT
"""Core reconciliation engine: seller parcel list vs courier statement.

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations

from collections import Counter
from datetime import date
from decimal import Decimal

from .models import ZERO, Exception_, Parcel, ParcelResult, Report, StatementLine


def reconcile(
    parcels: list[Parcel],
    statement: list[StatementLine],
    received: Decimal | None = None,
    tolerance: Decimal = Decimal("0.01"),
    as_of: date | None = None,
    stale_days: int = 7,
) -> Report:
    """Match parcels to statement lines by consignment id.

    Exceptions raised: duplicate_parcel, duplicate_statement,
    missing_from_statement (delivered/partial parcel the courier has not
    paid for), unknown_in_statement, cod_shortfall (courier collected less
    than expected), charge_overcharge (courier kept more than the rate
    card), unexpected_charge_on_return, stale_unpaid (delivered long ago,
    still unpaid), received_mismatch (bank/bKash credit != statement net).
    """
    if tolerance < ZERO:
        raise ValueError("tolerance must not be negative")
    if stale_days < 0:
        raise ValueError("stale_days must not be negative")
    report = Report(received=received, tolerance=tolerance)
    as_of = as_of or date.today()

    parcel_counts = Counter(p.consignment for p in parcels)
    stmt_counts = Counter(s.consignment for s in statement)
    for cid, n in sorted(parcel_counts.items()):
        if n > 1:
            report.exceptions.append(Exception_(
                "duplicate_parcel", cid,
                f"consignment appears {n} times in the parcel list"))
    for cid, n in sorted(stmt_counts.items()):
        if n > 1:
            report.exceptions.append(Exception_(
                "duplicate_statement", cid,
                f"consignment appears {n} times in the courier statement"))

    # First occurrence wins for matching; duplicates are already flagged.
    parcel_by_id: dict[str, Parcel] = {}
    for p in parcels:
        parcel_by_id.setdefault(p.consignment, p)
    stmt_by_id: dict[str, StatementLine] = {}
    for s in statement:
        stmt_by_id.setdefault(s.consignment, s)

    for cid in sorted(set(stmt_by_id) - set(parcel_by_id)):
        line = stmt_by_id[cid]
        report.exceptions.append(Exception_(
            "unknown_in_statement", cid,
            "in courier statement but not in your parcel list",
            abs(line.net)))

    for cid in sorted(parcel_by_id):
        parcel = parcel_by_id[cid]
        line = stmt_by_id.get(cid)
        report.expected_net_total += parcel.expected_net
        if line is None:
            report.parcels.append(ParcelResult(
                cid, parcel.status, parcel.expected_collection,
                parcel.expected_net, None, None))
            if parcel.status in ("delivered", "partial"):
                report.exceptions.append(Exception_(
                    "missing_from_statement", cid,
                    f"{parcel.status} parcel not in this payout statement",
                    max(parcel.expected_net, ZERO)))
                if parcel.delivered_on is not None and \
                        (as_of - parcel.delivered_on).days > stale_days:
                    report.exceptions.append(Exception_(
                        "stale_unpaid", cid,
                        f"delivered {parcel.delivered_on.isoformat()}, "
                        f"still unpaid after {(as_of - parcel.delivered_on).days} days "
                        f"(same money as missing_from_statement)",
                        ZERO))
            continue

        report.statement_net_total += line.net
        variance = line.net - parcel.expected_net
        report.parcels.append(ParcelResult(
            cid, parcel.status, parcel.expected_collection,
            parcel.expected_net, line.net, variance))

        shortfall = parcel.expected_collection - line.cod_collected
        if shortfall > tolerance:
            report.exceptions.append(Exception_(
                "cod_shortfall", cid,
                f"courier collected {line.cod_collected} but "
                f"{parcel.expected_collection} was expected "
                f"(advance already recorded: {parcel.advance})",
                shortfall))
        overcharge = line.charges - parcel.expected_charges
        if overcharge > tolerance and parcel.status != "returned":
            report.exceptions.append(Exception_(
                "charge_overcharge", cid,
                f"courier kept {line.charges} in charges, rate card "
                f"allows {parcel.expected_charges}",
                overcharge))
        if parcel.status == "returned" and \
                line.charges - parcel.expected_return_charge > tolerance:
            report.exceptions.append(Exception_(
                "unexpected_charge_on_return", cid,
                f"returned parcel charged {line.charges}, expected "
                f"return charge {parcel.expected_return_charge}",
                line.charges - parcel.expected_return_charge))

    # Statement lines with no matching parcel still move real money.
    for cid in sorted(set(stmt_by_id) - set(parcel_by_id)):
        report.statement_net_total += stmt_by_id[cid].net

    if received is not None:
        gap = received - report.statement_net_total
        if abs(gap) > tolerance:
            report.exceptions.append(Exception_(
                "received_mismatch", "",
                f"received {received} but statement nets "
                f"{report.statement_net_total}",
                abs(gap)))
    return report
