# SPDX-License-Identifier: MIT
"""CSV loading with tolerant header aliases (courier exports vary).

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path

from .models import Parcel, StatementLine
from .money import parse_money

_PARCEL_ALIASES = {
    "consignment": ("consignment", "consignment_id", "tracking_id",
                    "tracking", "parcel_id", "order_id", "id"),
    "courier": ("courier", "courier_name"),
    "status": ("status", "delivery_status"),
    "cod_amount": ("cod_amount", "cod", "amount", "order_value", "total"),
    "advance": ("advance", "advance_paid", "prepaid"),
    "expected_delivery_charge": ("expected_delivery_charge",
                                 "delivery_charge", "shipping_charge"),
    "expected_cod_fee": ("expected_cod_fee", "cod_fee", "cod_charge"),
    "expected_return_charge": ("expected_return_charge", "return_charge"),
    "delivered_on": ("delivered_on", "delivery_date", "delivered_date"),
}
_STATEMENT_ALIASES = {
    "consignment": _PARCEL_ALIASES["consignment"],
    "cod_collected": ("cod_collected", "collected", "cod", "cod_amount",
                      "collected_amount"),
    "delivery_charge": ("delivery_charge", "shipping_charge"),
    "cod_fee": ("cod_fee", "cod_charge"),
    "return_charge": ("return_charge",),
    "other_charge": ("other_charge", "other_charges", "misc_charge"),
}
_STATUS_ALIASES = {
    "delivered": "delivered", "complete": "delivered", "completed": "delivered",
    "partial": "partial", "partially_delivered": "partial",
    "partial_delivery": "partial",
    "returned": "returned", "return": "returned", "rto": "returned",
    "refused": "returned", "cancelled": "returned", "canceled": "returned",
    "pending": "pending", "in_transit": "pending", "processing": "pending",
    "shipped": "pending",
}


def _rows(text: str) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if reader.fieldnames is None:
        raise ValueError("CSV has no header row")
    out = []
    for raw in reader:
        row = {(k or "").strip().lower().replace(" ", "_"): (v or "").strip()
               for k, v in raw.items() if k}
        if any(row.values()):
            out.append(row)
    return out


def _pick(row: dict[str, str], aliases: tuple[str, ...]) -> str:
    for name in aliases:
        if row.get(name):
            return row[name]
    return ""


def _parse_date(value: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError as exc:
        raise ValueError(f"cannot parse date (want YYYY-MM-DD): {value!r}") from exc


def load_parcels(text: str) -> list[Parcel]:
    parcels = []
    for i, row in enumerate(_rows(text), start=2):
        cid = _pick(row, _PARCEL_ALIASES["consignment"])
        if not cid:
            raise ValueError(f"parcels CSV line {i}: missing consignment id")
        status_raw = _pick(row, _PARCEL_ALIASES["status"]).lower().replace(" ", "_")
        status = _STATUS_ALIASES.get(status_raw, "delivered" if not status_raw else "")
        if not status:
            raise ValueError(f"parcels CSV line {i}: unknown status {status_raw!r}")
        parcels.append(Parcel(
            consignment=cid,
            courier=_pick(row, _PARCEL_ALIASES["courier"]),
            status=status,
            cod_amount=parse_money(_pick(row, _PARCEL_ALIASES["cod_amount"])),
            advance=parse_money(_pick(row, _PARCEL_ALIASES["advance"])),
            expected_delivery_charge=parse_money(
                _pick(row, _PARCEL_ALIASES["expected_delivery_charge"])),
            expected_cod_fee=parse_money(
                _pick(row, _PARCEL_ALIASES["expected_cod_fee"])),
            expected_return_charge=parse_money(
                _pick(row, _PARCEL_ALIASES["expected_return_charge"])),
            delivered_on=_parse_date(_pick(row, _PARCEL_ALIASES["delivered_on"])),
        ))
    return parcels


def load_statement(text: str) -> list[StatementLine]:
    lines = []
    for i, row in enumerate(_rows(text), start=2):
        cid = _pick(row, _STATEMENT_ALIASES["consignment"])
        if not cid:
            raise ValueError(f"statement CSV line {i}: missing consignment id")
        lines.append(StatementLine(
            consignment=cid,
            cod_collected=parse_money(_pick(row, _STATEMENT_ALIASES["cod_collected"])),
            delivery_charge=parse_money(_pick(row, _STATEMENT_ALIASES["delivery_charge"])),
            cod_fee=parse_money(_pick(row, _STATEMENT_ALIASES["cod_fee"])),
            return_charge=parse_money(_pick(row, _STATEMENT_ALIASES["return_charge"])),
            other_charge=parse_money(_pick(row, _STATEMENT_ALIASES["other_charge"])),
        ))
    return lines


def load_parcels_file(path: str | Path) -> list[Parcel]:
    return load_parcels(Path(path).read_text(encoding="utf-8-sig"))


def load_statement_file(path: str | Path) -> list[StatementLine]:
    return load_statement(Path(path).read_text(encoding="utf-8-sig"))
