# SPDX-License-Identifier: MIT
"""Typed domain models for COD payout reconciliation.

Author: Abu Samet Ibna Haque
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

ZERO = Decimal("0")
STATUSES = ("delivered", "partial", "returned", "pending")


@dataclass(frozen=True)
class Parcel:
    """One parcel on the seller's own list.

    ``cod_amount`` is the order value the courier should collect cash for
    (for a partial delivery: the value of the items the buyer kept).
    ``advance`` is money the buyer already paid the seller directly
    (e.g. a bKash/Nagad advance), so the courier must collect only the rest.
    Expected charges are what the seller's rate card says the courier may
    keep; they default to zero when the seller does not track them.
    """

    consignment: str
    courier: str = ""
    status: str = "delivered"
    cod_amount: Decimal = ZERO
    advance: Decimal = ZERO
    expected_delivery_charge: Decimal = ZERO
    expected_cod_fee: Decimal = ZERO
    expected_return_charge: Decimal = ZERO
    delivered_on: date | None = None

    def __post_init__(self) -> None:
        if not self.consignment.strip():
            raise ValueError("consignment must not be empty")
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}, got {self.status!r}")
        for name in ("cod_amount", "advance", "expected_delivery_charge",
                     "expected_cod_fee", "expected_return_charge"):
            if getattr(self, name) < ZERO:
                raise ValueError(f"{name} must not be negative")
        if self.advance > self.cod_amount:
            raise ValueError("advance must not exceed cod_amount")

    @property
    def expected_collection(self) -> Decimal:
        """Cash the courier should have collected from the buyer."""
        if self.status in ("returned", "pending"):
            return ZERO
        return self.cod_amount - self.advance

    @property
    def expected_charges(self) -> Decimal:
        if self.status == "returned":
            return self.expected_return_charge
        if self.status == "pending":
            return ZERO
        return self.expected_delivery_charge + self.expected_cod_fee

    @property
    def expected_net(self) -> Decimal:
        """What this parcel should contribute to the payout."""
        return self.expected_collection - self.expected_charges


@dataclass(frozen=True)
class StatementLine:
    """One line of the courier's payout statement."""

    consignment: str
    cod_collected: Decimal = ZERO
    delivery_charge: Decimal = ZERO
    cod_fee: Decimal = ZERO
    return_charge: Decimal = ZERO
    other_charge: Decimal = ZERO

    def __post_init__(self) -> None:
        if not self.consignment.strip():
            raise ValueError("consignment must not be empty")
        for name in ("cod_collected", "delivery_charge", "cod_fee",
                     "return_charge", "other_charge"):
            if getattr(self, name) < ZERO:
                raise ValueError(f"{name} must not be negative")

    @property
    def charges(self) -> Decimal:
        return (self.delivery_charge + self.cod_fee
                + self.return_charge + self.other_charge)

    @property
    def net(self) -> Decimal:
        return self.cod_collected - self.charges


@dataclass(frozen=True)
class Exception_:
    """A single reconciliation exception worth chasing."""

    kind: str
    consignment: str
    detail: str
    amount: Decimal = ZERO  # money at stake, always >= 0


@dataclass
class ParcelResult:
    consignment: str
    status: str
    expected_collection: Decimal
    expected_net: Decimal
    statement_net: Decimal | None  # None when absent from the statement
    variance: Decimal | None       # statement_net - expected_net


@dataclass
class Report:
    parcels: list[ParcelResult] = field(default_factory=list)
    exceptions: list[Exception_] = field(default_factory=list)
    expected_net_total: Decimal = ZERO
    statement_net_total: Decimal = ZERO
    received: Decimal | None = None
    tolerance: Decimal = ZERO

    @property
    def statement_vs_expected(self) -> Decimal:
        return self.statement_net_total - self.expected_net_total

    @property
    def received_vs_statement(self) -> Decimal | None:
        if self.received is None:
            return None
        return self.received - self.statement_net_total

    @property
    def money_at_stake(self) -> Decimal:
        return sum((e.amount for e in self.exceptions), ZERO)

    @property
    def verdict(self) -> str:
        """matched | short | over | exceptions (exceptions always win)."""
        if self.exceptions:
            return "exceptions"
        diff = self.statement_vs_expected
        if abs(diff) <= self.tolerance:
            if self.received_vs_statement is not None and \
                    abs(self.received_vs_statement) > self.tolerance:
                return "short" if self.received_vs_statement < 0 else "over"
            return "matched"
        return "short" if diff < 0 else "over"
