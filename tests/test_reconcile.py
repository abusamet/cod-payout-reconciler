# SPDX-License-Identifier: MIT
"""Tests for the reconciliation engine. Author: Abu Samet Ibna Haque"""
import unittest
from datetime import date
from decimal import Decimal

from cod_payout_reconciler import Parcel, StatementLine, reconcile

D = Decimal


def kinds(report):
    return [e.kind for e in report.exceptions]


class TestReconcile(unittest.TestCase):
    def test_clean_match(self):
        r = reconcile(
            [Parcel("A1", status="delivered", cod_amount=D(1000),
                    expected_delivery_charge=D(100))],
            [StatementLine("A1", cod_collected=D(1000), delivery_charge=D(100))],
            received=D(900))
        self.assertEqual(r.verdict, "matched")
        self.assertEqual(r.exceptions, [])
        self.assertEqual(r.expected_net_total, D(900))

    def test_advance_reduces_expected_collection(self):
        p = Parcel("A1", cod_amount=D(2450), advance=D(200),
                   expected_delivery_charge=D(120))
        self.assertEqual(p.expected_collection, D(2250))
        r = reconcile([p], [StatementLine("A1", D(2250), D(120))])
        self.assertEqual(r.verdict, "matched")

    def test_missing_from_statement(self):
        r = reconcile([Parcel("A1", cod_amount=D(1500),
                              expected_delivery_charge=D(120))], [])
        self.assertIn("missing_from_statement", kinds(r))
        self.assertEqual(r.money_at_stake, D(1380))
        self.assertEqual(r.verdict, "exceptions")

    def test_pending_missing_is_not_exception(self):
        r = reconcile([Parcel("A1", status="pending", cod_amount=D(1500))], [])
        self.assertEqual(r.exceptions, [])

    def test_returned_with_expected_return_charge(self):
        r = reconcile(
            [Parcel("A1", status="returned", cod_amount=D(990),
                    expected_return_charge=D(60))],
            [StatementLine("A1", return_charge=D(60))])
        self.assertEqual(r.verdict, "matched")
        self.assertEqual(r.statement_net_total, D(-60))

    def test_unexpected_charge_on_return(self):
        r = reconcile(
            [Parcel("A1", status="returned", cod_amount=D(990),
                    expected_return_charge=D(0))],
            [StatementLine("A1", return_charge=D(60))])
        self.assertIn("unexpected_charge_on_return", kinds(r))
        self.assertEqual(r.money_at_stake, D(60))

    def test_charge_overcharge(self):
        r = reconcile(
            [Parcel("A1", cod_amount=D(1320), expected_delivery_charge=D(120))],
            [StatementLine("A1", D(1320), D(180))])
        self.assertIn("charge_overcharge", kinds(r))
        self.assertEqual(r.money_at_stake, D(60))

    def test_cod_shortfall(self):
        r = reconcile(
            [Parcel("A1", cod_amount=D(1000), expected_delivery_charge=D(100))],
            [StatementLine("A1", D(800), D(100))])
        self.assertIn("cod_shortfall", kinds(r))
        self.assertEqual(r.money_at_stake, D(200))

    def test_unknown_in_statement_counts_in_total(self):
        r = reconcile([], [StatementLine("ZZ9", D(500), D(50))])
        self.assertIn("unknown_in_statement", kinds(r))
        self.assertEqual(r.statement_net_total, D(450))

    def test_duplicates_flagged_both_sides(self):
        p = Parcel("A1", cod_amount=D(100))
        s = StatementLine("A1", D(100))
        r = reconcile([p, p], [s, s])
        self.assertIn("duplicate_parcel", kinds(r))
        self.assertIn("duplicate_statement", kinds(r))

    def test_received_mismatch(self):
        r = reconcile([Parcel("A1", cod_amount=D(1000))],
                      [StatementLine("A1", D(1000))], received=D(900))
        self.assertIn("received_mismatch", kinds(r))
        self.assertEqual(r.received_vs_statement, D(-100))

    def test_stale_unpaid_not_double_counted(self):
        r = reconcile(
            [Parcel("A1", cod_amount=D(1500), expected_delivery_charge=D(120),
                    delivered_on=date(2026, 12, 1))],
            [], as_of=date(2026, 12, 18), stale_days=7)
        self.assertIn("stale_unpaid", kinds(r))
        self.assertEqual(r.money_at_stake, D(1380))

    def test_fresh_unpaid_not_stale(self):
        r = reconcile(
            [Parcel("A1", cod_amount=D(1500), delivered_on=date(2026, 12, 17))],
            [], as_of=date(2026, 12, 18), stale_days=7)
        self.assertNotIn("stale_unpaid", kinds(r))

    def test_partial_delivery(self):
        p = Parcel("A1", status="partial", cod_amount=D(700),
                   expected_delivery_charge=D(120))
        r = reconcile([p], [StatementLine("A1", D(700), D(120))])
        self.assertEqual(r.verdict, "matched")

    def test_tolerance_absorbs_paisa_rounding(self):
        r = reconcile(
            [Parcel("A1", cod_amount=D("1000.00"))],
            [StatementLine("A1", D("1000.00"), cod_fee=D("0.005"))],
            tolerance=D("0.01"))
        self.assertEqual(r.exceptions, [])

    def test_variance_per_parcel(self):
        r = reconcile([Parcel("A1", cod_amount=D(1000))],
                      [StatementLine("A1", D(1000), D(100))])
        self.assertEqual(r.parcels[0].variance, D(-100))

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            Parcel("", cod_amount=D(1))
        with self.assertRaises(ValueError):
            Parcel("A1", status="lost")
        with self.assertRaises(ValueError):
            Parcel("A1", cod_amount=D(100), advance=D(200))
        with self.assertRaises(ValueError):
            StatementLine("A1", cod_collected=D(-1))
        with self.assertRaises(ValueError):
            reconcile([], [], tolerance=D(-1))


if __name__ == "__main__":
    unittest.main()
