# SPDX-License-Identifier: MIT
"""Human (EN/BN), JSON and exceptions-CSV rendering + dispute message.

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations

import csv
import io
import json
from decimal import Decimal

from .models import Report
from .money import format_bdt

_LABELS = {
    "en": {
        "title": "COD payout reconciliation",
        "verdict": "Verdict",
        "expected": "Expected net (your list)",
        "statement": "Statement net (courier)",
        "received": "Received (bank/bKash)",
        "diff": "Statement - expected",
        "at_stake": "Money at stake in exceptions",
        "exceptions": "Exceptions to chase",
        "none": "No exceptions. This payout matches.",
        "matched": "MATCHED", "short": "SHORT", "over": "OVER",
        "exceptions_v": "EXCEPTIONS FOUND",
    },
    "bn": {
        "title": "COD পেআউট মিলকরণ (রিকনসিলিয়েশন)",
        "verdict": "ফলাফল",
        "expected": "প্রত্যাশিত নিট (আপনার তালিকা)",
        "statement": "স্টেটমেন্ট নিট (কুরিয়ার)",
        "received": "প্রাপ্ত (ব্যাংক/বিকাশ)",
        "diff": "স্টেটমেন্ট − প্রত্যাশিত",
        "at_stake": "আপত্তিতে আটকে থাকা টাকা",
        "exceptions": "যে বিষয়গুলো খোঁজ নিতে হবে",
        "none": "কোনো গরমিল নেই। এই পেআউট মিলেছে।",
        "matched": "মিলেছে", "short": "কম এসেছে", "over": "বেশি এসেছে",
        "exceptions_v": "গরমিল পাওয়া গেছে",
    },
}


def render_text(report: Report, lang: str = "en") -> str:
    if lang not in _LABELS:
        raise ValueError("lang must be 'en' or 'bn'")
    t = _LABELS[lang]
    verdict = {"matched": t["matched"], "short": t["short"],
               "over": t["over"], "exceptions": t["exceptions_v"]}[report.verdict]
    lines = [
        f"== {t['title']} ==",
        f"{t['verdict']}: {verdict}",
        f"{t['expected']}: {format_bdt(report.expected_net_total)}",
        f"{t['statement']}: {format_bdt(report.statement_net_total)}",
        f"{t['diff']}: {format_bdt(report.statement_vs_expected)}",
    ]
    if report.received is not None:
        lines.append(f"{t['received']}: {format_bdt(report.received)}")
    lines.append(f"{t['at_stake']}: {format_bdt(report.money_at_stake)}")
    lines.append("")
    if not report.exceptions:
        lines.append(t["none"])
    else:
        lines.append(f"{t['exceptions']} ({len(report.exceptions)}):")
        for e in report.exceptions:
            where = e.consignment or "-"
            lines.append(f"  [{e.kind}] {where}: {e.detail} "
                         f"({format_bdt(e.amount)})")
    return "\n".join(lines)


def _num(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


def render_json(report: Report) -> str:
    data = {
        "verdict": report.verdict,
        "expected_net_total": _num(report.expected_net_total),
        "statement_net_total": _num(report.statement_net_total),
        "statement_vs_expected": _num(report.statement_vs_expected),
        "received": _num(report.received),
        "received_vs_statement": _num(report.received_vs_statement),
        "money_at_stake": _num(report.money_at_stake),
        "parcels": [
            {"consignment": p.consignment, "status": p.status,
             "expected_collection": _num(p.expected_collection),
             "expected_net": _num(p.expected_net),
             "statement_net": _num(p.statement_net),
             "variance": _num(p.variance)}
            for p in report.parcels
        ],
        "exceptions": [
            {"kind": e.kind, "consignment": e.consignment,
             "detail": e.detail, "amount": _num(e.amount)}
            for e in report.exceptions
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False)


def render_exceptions_csv(report: Report) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["kind", "consignment", "amount_bdt", "detail"])
    for e in report.exceptions:
        writer.writerow([e.kind, e.consignment, str(e.amount), e.detail])
    return buf.getvalue()


def dispute_message(report: Report, lang: str = "en",
                    courier: str = "the courier") -> str:
    """A polite, ready-to-send message listing every exception."""
    if lang not in ("en", "bn"):
        raise ValueError("lang must be 'en' or 'bn'")
    if not report.exceptions:
        return ("No exceptions — nothing to dispute." if lang == "en"
                else "কোনো গরমিল নেই — আপত্তি জানানোর কিছু নেই।")
    items = "\n".join(
        f"- {e.consignment or 'payout total'}: {e.kind} "
        f"({format_bdt(e.amount)}) — {e.detail}"
        for e in report.exceptions)
    if lang == "bn":
        return (f"আসসালামু আলাইকুম, {courier} টিম।\n"
                f"আমার COD পেআউট মিলিয়ে দেখেছি, নিচের বিষয়গুলোতে গরমিল "
                f"পেয়েছি (মোট {format_bdt(report.money_at_stake)}):\n"
                f"{items}\n"
                f"অনুগ্রহ করে প্রতিটি কনসাইনমেন্ট যাচাই করে জানাবেন। ধন্যবাদ।")
    return (f"Hello {courier} team,\n"
            f"I reconciled my COD payout and found the following "
            f"differences (total {format_bdt(report.money_at_stake)}):\n"
            f"{items}\n"
            f"Please check each consignment and let me know. Thank you.")
